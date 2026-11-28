# HU-005 D13: Ramo.ramo_principal queda como llave obligatoria a RamoPrincipal y vuelve la
# unicidad ramo principal + subramo (sin distinguir mayúsculas). Ver 0004 y 0005.

import django.db.models.deletion
import django.db.models.functions.text
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0005_ramos_principales_datos'),
    ]

    operations = [
        # Con valor por omisión, para que la reversa pueda volver a crear la columna de texto
        # (que 0005 rellena después) en una tabla con filas.
        migrations.AlterField(
            model_name='ramo',
            name='ramo_principal',
            field=models.CharField(blank=True, default='', max_length=40, verbose_name='ramo principal'),
        ),
        migrations.RemoveField(
            model_name='ramo',
            name='ramo_principal',
        ),
        migrations.RenameField(
            model_name='ramo',
            old_name='ramo_principal_nuevo',
            new_name='ramo_principal',
        ),
        migrations.AlterField(
            model_name='ramo',
            name='ramo_principal',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='ramos', to='catalogos.ramoprincipal', verbose_name='ramo principal'),
        ),
        migrations.AlterModelOptions(
            name='ramo',
            options={'ordering': ['ramo_principal__nombre', 'subramo', 'id'], 'verbose_name': 'ramo', 'verbose_name_plural': 'ramos'},
        ),
        migrations.AddConstraint(
            model_name='ramo',
            constraint=models.UniqueConstraint(models.F('ramo_principal'), django.db.models.functions.text.Lower('subramo'), name='ramo_principal_subramo_unico', violation_error_message='Ya existe un ramo con este ramo principal y subramo'),
        ),
    ]
