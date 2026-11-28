# HU-005 D13: el ramo principal pasa de lista fija (TextChoices) a catálogo configurable.
#
# Tres pasos para que la conversión sea segura en SQLite y en PostgreSQL (cada migración es su
# propia transacción, así el UPDATE de los datos no comparte transacción con el ALTER):
#   0004 crea RamoPrincipal y la llave temporal Ramo.ramo_principal_nuevo (nula);
#   0005 siembra las ocho líneas del prototipo y enlaza cada ramo con la de su texto;
#   0006 borra el texto, renombra la llave a ramo_principal y la vuelve obligatoria.
# La restricción de unicidad se quita aquí (y no en 0006) para que, al revertir, se recree
# cuando 0005 ya devolvió el texto a cada ramo.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0003_ramo_aplica_iva'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='ramo',
            name='ramo_principal_subramo_unico',
        ),
        migrations.CreateModel(
            name='RamoPrincipal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='creado en')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='actualizado en')),
                ('nombre', models.CharField(max_length=120, verbose_name='nombre')),
                ('nombre_normalizado', models.CharField(editable=False, max_length=120, unique=True, verbose_name='nombre normalizado')),
                ('activo', models.BooleanField(default=True, verbose_name='activo')),
                ('admite_beneficiario_oneroso', models.BooleanField(default=False, verbose_name='admite beneficiario oneroso')),
                ('actualizado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_actualizados', to=settings.AUTH_USER_MODEL, verbose_name='actualizado por')),
                ('creado_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_creados', to=settings.AUTH_USER_MODEL, verbose_name='creado por')),
            ],
            options={
                'verbose_name': 'ramo principal',
                'verbose_name_plural': 'ramos principales',
                'ordering': ['nombre'],
                'abstract': False,
            },
        ),
        migrations.AddField(
            model_name='ramo',
            name='ramo_principal_nuevo',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to='catalogos.ramoprincipal', verbose_name='ramo principal'),
        ),
    ]
