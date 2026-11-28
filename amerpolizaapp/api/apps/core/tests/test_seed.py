"""El orquestador `manage.py seed` y la semilla de usuarios (antes tarea 4.7 de HU-001)."""

import sys
import types
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.management.commands import seed as comando_seed
from apps.sedes.models import Sede
from apps.usuarios import services
from apps.usuarios.models import IntentoIngreso, Usuario
from apps.usuarios.seed import PASSWORD_DEMO


@pytest.fixture(autouse=True)
def seed_permitido(monkeypatch, settings):
    """Las pruebas corren con DEBUG=False: se habilita con la variable de entorno."""
    settings.DEBUG = False
    monkeypatch.setenv("AMER_PERMITIR_SEED", "1")


def _seed(*args):
    salida = StringIO()
    call_command("seed", *args, stdout=salida)
    return salida.getvalue()


# --- semilla de usuarios ----------------------------------------------------------------


def test_crea_las_cuatro_cuentas(db):
    _seed()

    assert Usuario.objects.count() == 4


def test_crea_una_cuenta_por_rol(db):
    _seed()

    roles = set(Usuario.objects.values_list("rol", flat=True))
    assert roles == {"Administrador", "Asesor comercial", "Cobros", "Recepción"}


def test_incluye_la_cuenta_inactiva_para_probar_ca3(db):
    _seed()

    paula = Usuario.objects.por_correo("paula.ruiz@amerseguros.com")
    assert paula.estado == Usuario.Estado.INACTIVO


def test_las_cuentas_ingresan_con_la_contrasena_documentada(db):
    _seed()

    usuario = services.autenticar("laura.gomez@amerseguros.com", PASSWORD_DEMO)

    assert usuario.nombre == "Laura Gómez"


def test_ejecutarlo_dos_veces_no_duplica_usuarios(db):
    _seed()
    _seed()

    assert Usuario.objects.count() == 4


def test_la_segunda_ejecucion_repone_los_datos_cambiados(db):
    _seed()
    laura = Usuario.objects.por_correo("laura.gomez@amerseguros.com")
    laura.sede = Sede.objects.get(nombre="Sogamoso")
    laura.save()

    _seed()

    laura.refresh_from_db()
    assert laura.sede.nombre == "Duitama"


def test_no_sobrescribe_la_contrasena_de_una_cuenta_existente(db):
    _seed()
    laura = Usuario.objects.por_correo("laura.gomez@amerseguros.com")
    laura.fijar_password("OtraClave*2026")
    laura.save()

    _seed()

    assert services.autenticar("laura.gomez@amerseguros.com", "OtraClave*2026")


def test_limpiar_restaura_la_contrasena_de_demo_y_borra_los_intentos(db):
    _seed()
    laura = Usuario.objects.por_correo("laura.gomez@amerseguros.com")
    laura.fijar_password("OtraClave*2026")
    laura.save()
    IntentoIngreso.objects.create(correo_normalizado=laura.correo, exito=False)

    _seed("--limpiar")

    assert Usuario.objects.count() == 4
    assert not IntentoIngreso.objects.exists()
    assert services.autenticar("laura.gomez@amerseguros.com", PASSWORD_DEMO)


def test_limpiar_no_toca_otras_cuentas(crear_usuario):
    crear_usuario(correo="otra@amerseguros.com", nombre="Otra Persona")

    _seed("--limpiar")

    assert Usuario.objects.filter(correo="otra@amerseguros.com").exists()


def test_informa_lo_que_hizo(db):
    salida = _seed()

    assert "usuarios: cuentas creadas 4" in salida
    assert "Semilla aplicada (" in salida
    assert "usuarios" in salida.rsplit("Semilla aplicada", 1)[1]


# --- protección --------------------------------------------------------------------------


def test_se_niega_a_correr_sin_debug_ni_permiso(db, monkeypatch):
    monkeypatch.delenv("AMER_PERMITIR_SEED")

    with pytest.raises(CommandError, match="AMER_PERMITIR_SEED"):
        _seed()
    assert not Usuario.objects.exists()


def test_la_variable_debe_valer_1(db, monkeypatch):
    monkeypatch.setenv("AMER_PERMITIR_SEED", "si")

    with pytest.raises(CommandError):
        _seed()


def test_en_desarrollo_corre_sin_la_variable(db, monkeypatch, settings):
    monkeypatch.delenv("AMER_PERMITIR_SEED")
    settings.DEBUG = True

    _seed()

    assert Usuario.objects.count() == 4


# --- descubrimiento y orden ----------------------------------------------------------------


class _AppFalsa:
    def __init__(self, name):
        self.name = name


@pytest.fixture
def apps_falsas(monkeypatch):
    """Simula apps instaladas con su `seed.py` sin tocar INSTALLED_APPS."""

    def _instalar(modulos: dict[str, types.ModuleType | None]):
        nombres = ["django.contrib.auth", *[f"apps.{n}" for n in modulos]]
        monkeypatch.setattr(
            comando_seed.registro_apps,
            "get_app_configs",
            lambda: [_AppFalsa(n) for n in nombres],
        )
        for nombre, modulo in modulos.items():
            paquete = types.ModuleType(f"apps.{nombre}")
            paquete.__path__ = []  # paquete vacío: no hay nada que importar del disco
            monkeypatch.setitem(sys.modules, f"apps.{nombre}", paquete)
            if modulo is not None:
                modulo.__spec__ = types.SimpleNamespace(name=f"apps.{nombre}.seed")
                monkeypatch.setitem(sys.modules, f"apps.{nombre}.seed", modulo)

    return _instalar


def _modulo(registro, nombre, con_limpiar=True):
    modulo = types.ModuleType(f"apps.{nombre}.seed")
    modulo.sembrar = lambda stdout: registro.append(f"sembrar:{nombre}")
    if con_limpiar:
        modulo.limpiar = lambda stdout: registro.append(f"limpiar:{nombre}")
    return modulo


def test_respeta_el_orden_configurado_y_agrega_las_demas_al_final(db, apps_falsas, monkeypatch):
    registro = []
    monkeypatch.setattr(comando_seed, "ORDEN_APPS", ["polizas", "catalogos"])
    apps_falsas(
        {
            "zeta": _modulo(registro, "zeta"),
            "catalogos": _modulo(registro, "catalogos"),
            "sin_semilla": None,
            "polizas": _modulo(registro, "polizas", con_limpiar=False),
            "alfa": _modulo(registro, "alfa"),
        }
    )

    _seed("--limpiar")

    assert registro == [
        "limpiar:zeta",
        "limpiar:alfa",
        "limpiar:catalogos",
        "sembrar:polizas",
        "sembrar:catalogos",
        "sembrar:alfa",
        "sembrar:zeta",
    ]


def test_una_semilla_sin_sembrar_es_un_error(db, apps_falsas):
    apps_falsas({"rota": types.ModuleType("apps.rota.seed")})

    with pytest.raises(CommandError, match="sembrar"):
        _seed()


def test_el_orden_real_siembra_las_sedes_antes_que_los_usuarios():
    # HU-007: los usuarios llevan el nombre de su sede, así que las sedes van primero.
    assert comando_seed.ORDEN_APPS[:2] == ["sedes", "usuarios"]
    reales = comando_seed.apps_con_semilla()
    assert reales.index("sedes") < reales.index("usuarios")
