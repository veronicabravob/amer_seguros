# HU-005 D13 (datos): siembra las ocho líneas del prototipo y enlaza cada ramo con la línea de
# su texto. Sirve igual en una base nueva (sin ramos), en la de demostración y en la migrada:
# una línea que no esté entre las ocho (no debería: el campo tenía opciones fijas) se crea con su
# propio nombre en lugar de perder el ramo.

from django.db import migrations

from apps.core.busqueda import normalizar

# (nombre, admite beneficiario oneroso): la regla que antes vivía fija en
# apps.polizas.services.RAMOS_CON_BENEFICIARIO_ONEROSO (HU-013 design D5).
LINEAS = [
    ('Autos/Vehículos', True),
    ('Cumplimiento', True),
    ('Responsabilidad Civil', False),
    ('Vida', False),
    ('Salud', False),
    ('Transporte', False),
    ('Todo Riesgo', False),
    ('Manejo', False),
]
SIN_LINEA = 'Sin ramo principal'


def adelante(apps, schema_editor):
    RamoPrincipal = apps.get_model('catalogos', 'RamoPrincipal')
    Ramo = apps.get_model('catalogos', 'Ramo')
    lineas = {}
    for nombre, oneroso in LINEAS:
        linea, _ = RamoPrincipal.objects.get_or_create(
            nombre_normalizado=normalizar(nombre),
            defaults={'nombre': nombre, 'admite_beneficiario_oneroso': oneroso},
        )
        lineas[linea.nombre_normalizado] = linea
    ramos = list(Ramo.objects.all())
    for ramo in ramos:
        nombre = ' '.join((ramo.ramo_principal or '').split()) or SIN_LINEA
        clave = normalizar(nombre)
        if clave not in lineas:
            lineas[clave] = RamoPrincipal.objects.create(
                nombre=nombre[:120], nombre_normalizado=clave[:120]
            )
        ramo.ramo_principal_nuevo = lineas[clave]
    Ramo.objects.bulk_update(ramos, ['ramo_principal_nuevo'], batch_size=500)


def atras(apps, schema_editor):
    Ramo = apps.get_model('catalogos', 'Ramo')
    ramos = list(Ramo.objects.select_related('ramo_principal_nuevo'))
    for ramo in ramos:
        linea = ramo.ramo_principal_nuevo
        ramo.ramo_principal = linea.nombre[:40] if linea is not None else ''
    Ramo.objects.bulk_update(ramos, ['ramo_principal'], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0004_ramoprincipal'),
    ]

    operations = [
        migrations.RunPython(adelante, atras),
    ]
