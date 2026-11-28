# HU-032 D1: tipo de documento opcional del archivo de la póliza (vacío en los anteriores).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('polizas', '0010_siniestros'),
    ]

    operations = [
        migrations.AddField(
            model_name='archivopoliza',
            name='tipo_documento',
            field=models.CharField(blank=True, choices=[('poliza', 'Póliza'), ('tarjeta_propiedad', 'Tarjeta de propiedad'), ('cedula', 'Cédula'), ('otro', 'Otro')], default='', max_length=20, verbose_name='tipo de documento'),
        ),
    ]
