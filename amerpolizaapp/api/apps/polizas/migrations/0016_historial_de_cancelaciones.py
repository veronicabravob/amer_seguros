# HU-045 (respuesta de AMER): la cancelación pasa de campos de la póliza a un historial
# (`CancelacionPoliza`) para poder reactivarla sin perder la anterior. Los datos de 0015 se copian
# al historial antes de quitar los campos; la reversa devuelve a la póliza la cancelación vigente.

import django.core.validators
import django.db.models.deletion
from decimal import Decimal
from django.conf import settings
from django.db import migrations, models


def pasar_a_historial(apps, schema_editor):
    Poliza = apps.get_model('polizas', 'Poliza')
    CancelacionPoliza = apps.get_model('polizas', 'CancelacionPoliza')
    for poliza in Poliza.objects.filter(motivo_cancelacion__isnull=False):
        registro = CancelacionPoliza.objects.create(
            poliza=poliza,
            fecha=poliza.fecha_cancelacion or poliza.fecha_inicio,
            motivo_id=poliza.motivo_cancelacion_id,
            observacion=poliza.observacion_cancelacion,
            creado_por_id=poliza.cancelada_por_id,
            actualizado_por_id=poliza.cancelada_por_id,
        )
        if poliza.cancelada_en is not None:
            CancelacionPoliza.objects.filter(pk=registro.pk).update(creado_en=poliza.cancelada_en)


def volver_a_la_poliza(apps, schema_editor):
    CancelacionPoliza = apps.get_model('polizas', 'CancelacionPoliza')
    for registro in CancelacionPoliza.objects.filter(reactivada_en__isnull=True).select_related('poliza'):
        poliza = registro.poliza
        poliza.fecha_cancelacion = registro.fecha
        poliza.motivo_cancelacion_id = registro.motivo_id
        poliza.observacion_cancelacion = registro.observacion
        poliza.cancelada_por_id = registro.creado_por_id
        poliza.cancelada_en = registro.creado_en
        poliza.save(update_fields=[
            'fecha_cancelacion', 'motivo_cancelacion', 'observacion_cancelacion',
            'cancelada_por', 'cancelada_en',
        ])


class Migration(migrations.Migration):

    dependencies = [
        ('parametros', '0001_catalogos_simples'),
        ('polizas', '0015_cancelacion_de_poliza'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='CancelacionPoliza',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='creado en')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='actualizado en')),
                ('fecha', models.DateField(verbose_name='fecha de cancelación')),
                ('observacion', models.TextField(verbose_name='observación')),
                ('dias_vigencia', models.PositiveIntegerField(default=0, verbose_name='días de vigencia')),
                ('dias_no_causados', models.PositiveIntegerField(default=0, verbose_name='días no causados')),
                ('devolucion_sugerida', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='devolución sugerida')),
                ('valor_devolucion', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='devolución registrada')),
                ('ajuste_comision_sugerido', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='ajuste de comisión sugerido')),
                ('ajuste_comision', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, validators=[django.core.validators.MinValueValidator(Decimal('0'), 'El valor no puede ser negativo')], verbose_name='ajuste de comisión registrado')),
                ('fecha_reactivacion', models.DateField(blank=True, null=True, verbose_name='fecha de reactivación')),
                ('observacion_reactivacion', models.TextField(blank=True, verbose_name='observación de la reactivación')),
                ('reactivada_en', models.DateTimeField(blank=True, null=True, verbose_name='reactivación registrada en')),
                ('actualizado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_actualizados', to=settings.AUTH_USER_MODEL, verbose_name='actualizado por')),
                ('creado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_creados', to=settings.AUTH_USER_MODEL, verbose_name='creado por')),
                ('motivo', models.ForeignKey(limit_choices_to={'cancelacion': True}, on_delete=django.db.models.deletion.PROTECT, related_name='cancelaciones_de_poliza', to='parametros.motivopoliza', verbose_name='motivo')),
                ('poliza', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cancelaciones', to='polizas.poliza', verbose_name='póliza')),
                ('reactivada_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='polizas_reactivadas', to=settings.AUTH_USER_MODEL, verbose_name='reactivada por')),
            ],
            options={
                'verbose_name': 'cancelación de póliza',
                'verbose_name_plural': 'cancelaciones de póliza',
                'ordering': ['-creado_en', '-id'],
            },
        ),
        migrations.RunPython(pasar_a_historial, volver_a_la_poliza),
        migrations.RemoveField(
            model_name='poliza',
            name='cancelada_en',
        ),
        migrations.RemoveField(
            model_name='poliza',
            name='cancelada_por',
        ),
        migrations.RemoveField(
            model_name='poliza',
            name='fecha_cancelacion',
        ),
        migrations.RemoveField(
            model_name='poliza',
            name='motivo_cancelacion',
        ),
        migrations.RemoveField(
            model_name='poliza',
            name='observacion_cancelacion',
        ),
    ]
