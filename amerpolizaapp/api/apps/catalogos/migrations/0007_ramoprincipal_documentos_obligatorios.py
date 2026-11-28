# HU-032 D2: documentos que exige cada ramo principal al emitir (lista vacía por omisión).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalogos', '0006_ramo_principal_fk'),
    ]

    operations = [
        migrations.AddField(
            model_name='ramoprincipal',
            name='documentos_obligatorios',
            field=models.JSONField(blank=True, default=list, verbose_name='documentos obligatorios'),
        ),
    ]
