"""HU-048 (design D7): `app/src/data/limites.ts` refleja los límites de los esquemas del API."""

import pytest
from django.core.management import call_command

from apps.core import limites_frontend
from apps.core.limites_frontend import ARCHIVO, generar


def test_hu048_ca11_los_limites_del_frontend_coinciden_con_el_api():
    assert ARCHIVO.exists(), "Falta app/src/data/limites.ts: corre manage.py limites_frontend"
    assert ARCHIVO.read_text(encoding="utf-8") == generar(), (
        "Los límites del API cambiaron: corre `python manage.py limites_frontend`"
    )


def test_hu048_ca11_cada_formulario_tiene_sus_limites():
    calculados = limites_frontend.calcular()
    assert calculados["cliente"]["documento"] == 20
    assert calculados["sede"]["nombre"] == 80
    assert calculados["poliza"]["numero"] == 40
    assert all(v > 0 for campos in calculados.values() for v in campos.values())


def test_hu048_ca11_un_campo_sin_max_length_no_se_publica():
    from apps.cobros.schemas import GiroIn

    with pytest.raises(ValueError, match="no declara max_length"):
        limites_frontend.max_length(GiroIn, "todo")


def test_hu048_ca11_el_comando_revisa(capsys):
    call_command("limites_frontend", "--revisar")
    assert "coinciden" in capsys.readouterr().out
