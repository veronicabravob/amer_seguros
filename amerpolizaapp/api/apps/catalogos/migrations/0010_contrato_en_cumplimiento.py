# HU-044 (respuesta de AMER, 30-nov): la línea Cumplimiento exige el Contrato. Se reconoce por su
# nombre normalizado sin separadores («Cumplimiento», «CUMPLIMIENTO»…); en una base sin esa línea
# no hace nada. Idempotente: no lo repite si ya está y conserva los demás documentos de la línea.
# La reversa sólo quita el Contrato. Después se cambia en Configuración › Ramos principales.

import re

from django.db import migrations

from apps.core.busqueda import normalizar

CLAVE = 'cumplimiento'
CONTRATO = 'contrato'
ORDEN = ['poliza', 'tarjeta_propiedad', 'cedula', 'contrato']


def es_cumplimiento(nombre: str) -> bool:
    return re.sub(r'[^a-z0-9]', '', normalizar(nombre)) == CLAVE


def _lineas(apps):
    RamoPrincipal = apps.get_model('catalogos', 'RamoPrincipal')
    return [
        linea
        for linea in RamoPrincipal.objects.all()
        if es_cumplimiento(linea.nombre_normalizado or linea.nombre)
    ]


def adelante(apps, schema_editor):
    for linea in _lineas(apps):
        actuales = list(linea.documentos_obligatorios or [])
        if CONTRATO in actuales:
            continue
        elegidos = set(actuales) | {CONTRATO}
        linea.documentos_obligatorios = [t for t in ORDEN if t in elegidos]
        linea.save(update_fields=['documentos_obligatorios'])


def atras(apps, schema_editor):
    for linea in _lineas(apps):
        actuales = list(linea.documentos_obligatorios or [])
        if CONTRATO not in actuales:
            continue
        linea.documentos_obligatorios = [t for t in actuales if t != CONTRATO]
        linea.save(update_fields=['documentos_obligatorios'])


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0009_aseguradora_gira_neto'),
    ]

    operations = [
        migrations.RunPython(adelante, atras),
    ]
