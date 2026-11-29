# HU-033: periodicidad de la póliza, plan de cuotas y pagos aplicados a cuotas (design D1, D4, D6).
#
# Los pagos existentes (HU-029) quedan con `recibido_por = sin_dato` y `medio` vacío: no se
# inventa quién los recibió (design D6). Las cuotas de las pólizas existentes las crea
# `manage.py generar_cuotas` (design D8). Reversible: la reversa borra tablas y columnas nuevas.

import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('polizas', '0011_archivopoliza_tipo_documento'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='pagocobro',
            name='medio',
            field=models.CharField(blank=True, choices=[('efectivo', 'Efectivo'), ('transferencia', 'Transferencia'), ('consignacion', 'Consignación'), ('tarjeta', 'Tarjeta'), ('link_aseguradora', 'Link de pago de la aseguradora'), ('otro', 'Otro')], max_length=20, verbose_name='medio de pago'),
        ),
        migrations.AddField(
            model_name='pagocobro',
            name='recibido_por',
            field=models.CharField(choices=[('amer', 'AMER'), ('aseguradora', 'Aseguradora directo'), ('sin_dato', 'Sin dato')], default='sin_dato', max_length=12, verbose_name='recibido por'),
        ),
        # Los existentes quedaron en `sin_dato`; los nuevos nacen en `amer` por omisión.
        migrations.AlterField(
            model_name='pagocobro',
            name='recibido_por',
            field=models.CharField(choices=[('amer', 'AMER'), ('aseguradora', 'Aseguradora directo'), ('sin_dato', 'Sin dato')], default='amer', max_length=12, verbose_name='recibido por'),
        ),
        migrations.AddField(
            model_name='poliza',
            name='periodicidad',
            field=models.CharField(blank=True, choices=[('Unica', 'Única (contado)'), ('Anual', 'Anual'), ('Semestral', 'Semestral'), ('Trimestral', 'Trimestral'), ('Bimestral', 'Bimestral'), ('Mensual', 'Mensual')], max_length=12, verbose_name='periodicidad del pago'),
        ),
        migrations.CreateModel(
            name='Cuota',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='creado en')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='actualizado en')),
                ('numero', models.PositiveSmallIntegerField(verbose_name='número de cuota')),
                ('fecha_vencimiento', models.DateField(db_index=True, verbose_name='fecha de vencimiento')),
                ('valor', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='valor')),
                ('valor_pagado', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='valor pagado')),
                ('actualizado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_actualizados', to=settings.AUTH_USER_MODEL, verbose_name='actualizado por')),
                ('creado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_creados', to=settings.AUTH_USER_MODEL, verbose_name='creado por')),
                ('poliza', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cuotas', to='polizas.poliza', verbose_name='póliza')),
            ],
            options={
                'verbose_name': 'cuota',
                'verbose_name_plural': 'cuotas',
                'ordering': ['poliza', 'numero'],
            },
        ),
        migrations.CreateModel(
            name='AplicacionPago',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('valor', models.DecimalField(decimal_places=2, max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0.01'), 'El valor aplicado debe ser positivo')], verbose_name='valor aplicado')),
                ('pago', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='aplicaciones', to='polizas.pagocobro', verbose_name='pago')),
                ('cuota', models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name='aplicaciones', to='polizas.cuota', verbose_name='cuota')),
            ],
            options={
                'verbose_name': 'aplicación de pago',
                'verbose_name_plural': 'aplicaciones de pago',
                'ordering': ['pago', 'cuota__numero'],
            },
        ),
        migrations.AddConstraint(
            model_name='cuota',
            constraint=models.UniqueConstraint(fields=('poliza', 'numero'), name='polizas_cuota_consecutiva'),
        ),
        migrations.AddConstraint(
            model_name='aplicacionpago',
            constraint=models.UniqueConstraint(fields=('pago', 'cuota'), name='polizas_aplicacion_unica'),
        ),
    ]
