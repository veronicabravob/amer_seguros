# HU-032 D2 (datos): la línea Autos/Vehículos exige la póliza, la tarjeta de propiedad y la
# cédula. Se reconoce por su nombre normalizado sin separadores («Autos/Vehículos»,
# «AUTOS / VEHICULOS»…); en una base sin esa línea no hace nada. Las demás líneas quedan sin
# documentos obligatorios. La reversa los vacía.

import re

from django.db import migrations

from apps.core.busqueda import normalizar

CLAVE_AUTOS = 'autosvehiculos'
DOCUMENTOS = ['poliza', 'tarjeta_propiedad', 'cedula']


def es_autos(nombre_normalizado: str) -> bool:
    return re.sub(r'[^a-z0-9]', '', normalizar(nombre_normalizado)) == CLAVE_AUTOS


def _lineas_autos(apps):
    RamoPrincipal = apps.get_model('catalogos', 'RamoPrincipal')
    return [
        linea
        for linea in RamoPrincipal.objects.all()
        if es_autos(linea.nombre_normalizado or linea.nombre)
    ]


def adelante(apps, schema_editor):
    for linea in _lineas_autos(apps):
        linea.documentos_obligatorios = list(DOCUMENTOS)
        linea.save(update_fields=['documentos_obligatorios'])


def atras(apps, schema_editor):
    for linea in _lineas_autos(apps):
        linea.documentos_obligatorios = []
        linea.save(update_fields=['documentos_obligatorios'])


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0007_ramoprincipal_documentos_obligatorios'),
    ]

    operations = [
        migrations.RunPython(adelante, atras),
    ]
