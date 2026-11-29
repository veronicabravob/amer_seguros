"""Fixtures de las pruebas de pólizas: datos ficticios, fechas relativas a `HOY`."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.catalogos.models import Aseguradora, Ramo
from apps.catalogos.tests.lineas import Linea, linea
from apps.clientes.models import Cliente
from apps.polizas.models import Poliza

# Un día fijo para las pruebas: `services.hoy` se reemplaza por éste (fixture `hoy_fijo`).
HOY = date(2026, 6, 15)

NITS = ["860.026.182-5", "860.002.184-6", "900.814.916-1", "860.004.875-6"]


@pytest.fixture(autouse=True)
def sin_documentos_obligatorios(request):
    """HU-032 D9: por omisión ninguna línea exige documentos en estas pruebas.

    La migración 0008 deja Autos/Vehículos (la línea de `crear_ramo`) con tres documentos
    obligatorios; las pruebas de emisión anteriores a HU-032 no los cargan. Las de HU-032
    configuran la línea explícitamente. Sólo corre en pruebas con acceso a la base.
    """
    nombres = set(request.fixturenames)
    if "transactional_db" in nombres:
        request.getfixturevalue("transactional_db")
    elif "db" in nombres or request.node.get_closest_marker("django_db"):
        request.getfixturevalue("db")
    else:
        return
    from apps.catalogos.models import RamoPrincipal

    RamoPrincipal.objects.exclude(documentos_obligatorios=[]).update(documentos_obligatorios=[])


@pytest.fixture(autouse=True)
def sede_de_caja(request):
    """HU-034 D3: un pago recibido por AMER numera su recibo en una sede. Estas pruebas tienen
    siempre la sede principal (Duitama, la de las cuentas de `crear_usuario`), como la semilla."""
    nombres = set(request.fixturenames)
    if "transactional_db" in nombres:
        request.getfixturevalue("transactional_db")
    elif "db" in nombres or request.node.get_closest_marker("django_db"):
        request.getfixturevalue("db")
    else:
        return
    from apps.sedes.models import Sede

    if not Sede.objects.exists():
        Sede.objects.create(
            nombre="Duitama",
            correo="duitama@amerseguros.com",
            telefono="+57 (608) 700 1000",
            direccion="Cra 1 # 2-3",
            ciudad="Duitama",
            es_principal=True,
        )


@pytest.fixture
def hoy_fijo(monkeypatch):
    """Congela la fecha del sistema en `HOY` para los servicios y los modelos."""
    from apps.polizas import services

    monkeypatch.setattr(services, "hoy", lambda: HOY)
    monkeypatch.setattr("django.utils.timezone.localdate", lambda *a, **k: HOY)
    return HOY


@pytest.fixture
def crear_aseguradora(db):
    def _crear(nombre="Aseguradora Uno", nit=None, **extra) -> Aseguradora:
        nit = nit or NITS[Aseguradora.objects.count() % len(NITS)]
        return Aseguradora.objects.create(nombre=nombre, nit=nit, **extra)

    return _crear


@pytest.fixture
def crear_ramo(db):
    def _crear(principal=Linea.AUTOS, subramo="Livianos", **extra) -> Ramo:
        """`principal` es el nombre de la línea (o un `RamoPrincipal`): ver `lineas.linea`."""
        return Ramo.objects.create(ramo_principal=linea(principal), subramo=subramo, **extra)

    return _crear


@pytest.fixture
def crear_cliente_poliza(db):
    """Clientes mínimos para las pólizas (la fábrica de clientes vive en otra app)."""
    contador = {"n": 0}

    def _crear(nombre=None, estado=Cliente.Estado.CLIENTE, **extra) -> Cliente:
        contador["n"] += 1
        n = contador["n"]
        return Cliente.objects.create(
            tipo=Cliente.Tipo.EMPRESA,
            tipo_documento="NIT",
            documento=extra.pop("documento", f"900.000.{n:03d}-0"),
            razon_social=nombre or f"Tomador {n} SAS",
            telefono="+57 310 000 0000",
            estado=estado,
            **extra,
        )

    return _crear


@pytest.fixture
def crear_poliza(db, crear_aseguradora, crear_ramo, crear_cliente_poliza):
    """Fábrica: `crear_poliza(inicio=-10, fin=200, ...)` con días relativos a `HOY`.

    Crea la aseguradora, el ramo y el cliente si no se pasan. Guarda sin pasar por servicios.
    """
    contador = {"n": 0}
    base = {}

    def _crear(inicio=-30, fin=200, **extra) -> Poliza:
        contador["n"] += 1
        if "aseguradora" not in extra:
            if "aseguradora" not in base:
                base["aseguradora"] = crear_aseguradora()
            extra["aseguradora"] = base["aseguradora"]
        if "ramo" not in extra:
            if "ramo" not in base:
                base["ramo"] = crear_ramo()
            extra["ramo"] = base["ramo"]
        if "cliente" not in extra:
            extra["cliente"] = crear_cliente_poliza()
        valores = {
            "numero": f"POL-{contador['n']:04d}",
            "fecha_inicio": HOY + timedelta(days=inicio),
            "fecha_fin": HOY + timedelta(days=fin),
            "prima_neta": Decimal("1000000"),
            "valor_iva": Decimal("190000"),
            "prima_total": Decimal("1190000"),
            "total_pagar": Decimal("1190000"),
            "pct_iva": Decimal("19"),
            "pct_comision": Decimal("15"),
            "valor_comision": Decimal("150000"),
        }
        valores.update(extra)
        poliza = Poliza(**valores)
        poliza.full_clean()
        poliza.save()
        return poliza

    return _crear
