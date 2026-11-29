"""HU-040 — `unificar_clientes`: unir duplicados y sugerirlos (datos inventados)."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.clientes.models import ArchivoCliente, Cliente
from apps.clientes.sugerencias import AMBIGUO, CLARO, HOMONIMOS, sugerir
from apps.clientes.unificacion import Rechazo, unificar
from apps.core.models import Bitacora
from apps.importacion.models import RegistroImportado
from apps.notificaciones.models import Notificacion
from apps.polizas.models import Poliza

P = Cliente.Tipo.PERSONA


@pytest.fixture
def persona(db):
    def _crear(nombres="ANA", apellidos="PRUEBA", documento="", **extra):
        valores = {
            "tipo": P,
            "tipo_documento": "C.C.",
            "documento": documento,
            "nombres": nombres,
            "apellidos": apellidos,
            "estado": Cliente.Estado.CLIENTE,
        }
        valores.update(extra)
        return Cliente.objects.create(**valores)

    return _crear


@pytest.fixture
def empresa(db):
    def _crear(razon="ACME SAS", nit="900.123.456-7", **extra):
        return Cliente.objects.create(
            tipo=Cliente.Tipo.EMPRESA, tipo_documento="NIT", documento=nit, razon_social=razon,
            estado=Cliente.Estado.CLIENTE, **extra,
        )  # fmt: skip

    return _crear


def _origen(cliente, identificador, fuente="clientes"):
    return RegistroImportado.objects.create(
        fuente=fuente, identificador=identificador, entidad="clientes.Cliente",
        objeto_id=cliente.pk, archivo="origen.xlsx", hoja="Clientes", fila=2,
    )  # fmt: skip


def _archivo(cliente):
    return ArchivoCliente.objects.create(
        cliente=cliente, archivo=f"clientes/{cliente.pk}/x.pdf", nombre="cedula.pdf", tamano=10,
        tipo_contenido="application/pdf", sha256="0" * 64,
    )  # fmt: skip


# --- unificar ---------------------------------------------------------------------------------


def test_mueve_cada_relacion_y_borra_los_absorbidos(persona, crear_poliza, usuario):
    conservar = persona(telefono="3001234567", observaciones="propia")
    sin_doc = persona(
        nombres="- ANA", documento="52.111.222", correo="ana@ejemplo.test", observaciones="otra"
    )
    tel_como_doc = persona(documento="3.001.234.567", telefono="3001234567")
    como_tomador = crear_poliza(cliente=sin_doc)
    como_asegurado = crear_poliza(asegurado=tel_como_doc, relacion_asegurado="Familiar")
    tomador_y_asegurado = crear_poliza(
        cliente=conservar, asegurado=sin_doc, relacion_asegurado="Familiar"
    )
    archivo = _archivo(sin_doc)
    aviso = Notificacion.objects.create(
        tipo=Notificacion.Tipo.COBRO_POR_VENCER, cliente=tel_como_doc, asunto="A", cuerpo="C"
    )
    _origen(conservar, "100")
    _origen(sin_doc, "poliza:52111222")
    _origen(tel_como_doc, "101")

    r = unificar(conservar.pk, [sin_doc.pk, tel_como_doc.pk], usuario, aplicar=True)

    assert r.aplicado and [a["id"] for a in r.absorbidos] == [sin_doc.pk, tel_como_doc.pk]
    assert not Cliente.objects.filter(pk__in=[sin_doc.pk, tel_como_doc.pk]).exists()
    como_tomador.refresh_from_db()
    como_asegurado.refresh_from_db()
    tomador_y_asegurado.refresh_from_db()
    assert como_tomador.cliente_id == conservar.pk
    assert como_asegurado.asegurado_id == conservar.pk
    # Tomador y asegurado quedan iguales: la póliza pasa a «Tomador y asegurado».
    assert tomador_y_asegurado.asegurado_id is None
    assert tomador_y_asegurado.relacion_asegurado == Poliza.Relacion.MISMA_PERSONA
    archivo.refresh_from_db()
    aviso.refresh_from_db()
    assert archivo.cliente_id == conservar.pk and aviso.cliente_id == conservar.pk
    assert set(
        RegistroImportado.objects.filter(objeto_id=conservar.pk).values_list(
            "identificador", flat=True
        )
    ) == {"100", "poliza:52111222", "101"}

    conservar.refresh_from_db()
    assert conservar.documento == ""  # sin --documento no se elige ninguno
    assert conservar.correo == "ana@ejemplo.test"  # completa lo vacío
    assert conservar.telefono == "3001234567"  # no sobrescribe
    assert "Unificado con el cliente" in conservar.observaciones
    assert "Documento: C.C. 52.111.222" in conservar.observaciones
    assert "Documento: C.C. 3.001.234.567" in conservar.observaciones
    assert "Nombre: - ANA PRUEBA" in conservar.observaciones
    assert conservar.observaciones.startswith("propia")
    assert "Observaciones: otra" in conservar.observaciones
    editar = Bitacora.objects.get(accion="editar", entidad_id=str(conservar.pk))
    assert editar.datos["absorbidos"] == [sin_doc.pk, tel_como_doc.pk]
    assert Bitacora.objects.filter(accion="eliminar", entidad="clientes.Cliente").count() == 2


def test_fija_el_documento_confirmado_aunque_lo_tenga_un_absorbido(persona, usuario):
    conservar = persona(telefono="3001234567")
    a = persona(nombres="- ANA", documento="41.235.765")
    b = persona(nombres="- ANA", documento="41.235.675")

    r = unificar(
        conservar.pk, [a.pk, b.pk], usuario, documento="41235765", tipo_documento="C.C.",
        aplicar=True,
    )  # fmt: skip

    conservar.refresh_from_db()
    assert conservar.documento == "41.235.765"
    assert r.documento == ("", "41.235.765")
    assert "Documento: C.C. 41.235.675" in conservar.observaciones
    assert "Documento: C.C. 41.235.765" not in conservar.observaciones


def test_sin_aplicar_es_una_simulacion(persona, usuario):
    conservar, otro = persona(), persona(documento="52.111.222")

    r = unificar(conservar.pk, [otro.pk], usuario)

    assert not r.aplicado
    assert Cliente.objects.filter(pk=otro.pk).exists()
    assert not Bitacora.objects.exists()


def test_repetirlo_es_seguro(persona, usuario):
    conservar, otro = persona(), persona(documento="52.111.222")
    unificar(conservar.pk, [otro.pk], usuario, aplicar=True)

    r = unificar(conservar.pk, [otro.pk], usuario, aplicar=True)

    assert r.ausentes == [otro.pk] and r.absorbidos == []


def test_completa_autorizacion_estado_y_no_toca_campos_de_persona_en_empresa(
    persona, empresa, usuario
):
    conservar = persona(estado=Cliente.Estado.PROSPECTO)
    otro = persona(documento="52.111.222", autoriza_datos=True, ciudad="Tunja")
    unificar(conservar.pk, [otro.pk], usuario, aplicar=True)
    conservar.refresh_from_db()
    assert conservar.autoriza_datos and conservar.estado == Cliente.Estado.CLIENTE
    assert conservar.ciudad == "Tunja"

    acme = empresa()
    como_persona = persona(nombres="ACME SAS 900.123.456-7", apellidos="", genero="Femenino")
    unificar(acme.pk, [como_persona.pk], usuario, aplicar=True)
    acme.refresh_from_db()
    assert acme.tipo == Cliente.Tipo.EMPRESA and acme.genero == ""


@pytest.mark.parametrize(
    ("datos_otro", "mensaje"),
    [
        ({"documento": "80.111.222"}, "documentos válidos distintos"),
        ({"nombres": "ANDREA"}, "corrige el nombre"),
    ],
)
def test_rechaza_lo_que_perderia_datos(persona, usuario, datos_otro, mensaje):
    conservar = persona(documento="52.111.222")
    otro = persona(**datos_otro)

    with pytest.raises(Rechazo, match=mensaje):
        unificar(conservar.pk, [otro.pk], usuario, aplicar=True)
    assert Cliente.objects.filter(pk=otro.pk).exists()


def test_rechaza_empresas_con_nit_distinto_y_tipos_distintos_con_documento(
    empresa, persona, usuario
):
    a, b = empresa(nit="900.123.456-7"), empresa(nit="901.000.002-0")
    with pytest.raises(Rechazo, match="NIT distintos"):
        unificar(a.pk, [b.pk], usuario)
    otra = persona(nombres="ACME SAS", apellidos="", documento="52.111.222")
    with pytest.raises(Rechazo, match="es Persona"):
        unificar(a.pk, [otra.pk], usuario)


def test_acepta_el_mismo_nit_mal_escrito(empresa, usuario):
    bien = empresa(razon="ACME S.A.S.", nit="900.123.456-7")
    mal = empresa(razon="ACME S A S", nit="9001234561-3")

    unificar(bien.pk, [mal.pk], usuario, aplicar=True)

    assert not Cliente.objects.filter(pk=mal.pk).exists()


def test_rechazos_de_entrada(persona, usuario):
    conservar = persona()
    with pytest.raises(Rechazo, match="no puede estar"):
        unificar(conservar.pk, [conservar.pk], usuario)
    with pytest.raises(Rechazo, match="No existe"):
        unificar(999999, [conservar.pk], usuario)
    with pytest.raises(Rechazo, match="Documento no válido"):
        unificar(conservar.pk, [], usuario, documento="12")
    persona(nombres="OTRA", documento="52.111.222")
    with pytest.raises(Rechazo, match="ya es del cliente"):
        unificar(conservar.pk, [], usuario, documento="52111222", aplicar=True)


# --- sugerir ----------------------------------------------------------------------------------


def test_sugerir_clasifica_los_grupos(persona, empresa):
    # Claro: el «documento» es el celular y el teléfono es el mismo.
    sofia = persona("SOFIA", "PRUEBA", "52.111.222", telefono="3119990011")
    persona("SOFIA", "PRUEBA", "3.119.990.011", telefono="3119990011")
    # Claro con documento por confirmar: uno sin documento y dos con un error de digitación.
    marta = persona("MARTA", "PRUEBA", telefono="3059990022")
    _origen(marta, "200")
    persona("- MARTA", "PRUEBA", "41.235.765")
    persona("- MARTA", "PRUEBA", "41.235.675")
    # Homónimos: documentos válidos distintos y nada más en común.
    persona("LUIS", "PRUEBA", "80.111.222")
    persona("LUIS", "PRUEBA", "79.333.444")
    # Ambiguo: documentos válidos distintos pero el mismo teléfono (sólo de ellos).
    persona("JUAN", "PRUEBA", "80.555.666", telefono="3159990001")
    persona("JUAN", "PRUEBA", "79.777.888", telefono="3159990001")
    # Empresas: NIT distintos (homónimas) y una sin NIT con sólo el nombre igual (ambigua).
    empresa("COMERCIAL UNO SAS", "900.123.456-7")
    empresa("COMERCIAL UNO SAS", "901.000.002-0")
    empresa("COMERCIAL DOS SAS", "830.000.001-9")
    empresa("COMERCIAL DOS SAS", "")
    # Mismo documento con otro tipo y otro nombre.
    persona("PEDRO", "PRUEBA", "123456789", tipo_documento="C.E.")
    persona("PEDRO", "OTRO", "123.456.789")
    # Correo compartido por muchos (de la agencia) no es evidencia.
    for n in range(4):
        persona(f"P{n}", "AGENCIA", f"7{n}.000.000", correo="agencia@ejemplo.test")

    grupos, con_sobrante = sugerir()

    por_nombre = {g.nombre: g for g in grupos}
    assert por_nombre["sofia prueba"].clase == CLARO
    assert por_nombre["sofia prueba"].conservar == sofia
    assert por_nombre["sofia prueba"].comando.endswith(f"--absorber {sofia.pk + 1}")
    m = por_nombre["marta prueba"]
    assert m.clase == CLARO and m.conservar == marta and "confirma" in m.motivo
    assert por_nombre["luis prueba"].clase == HOMONIMOS
    assert por_nombre["juan prueba"].clase == AMBIGUO
    assert por_nombre["comercial uno sas"].clase == HOMONIMOS
    assert por_nombre["comercial dos sas"].clase == AMBIGUO
    assert por_nombre["pedro prueba"].clase == AMBIGUO
    assert "mismo documento con otro tipo" in por_nombre["pedro prueba"].evidencias
    assert not any("agencia" in g.nombre for g in grupos)
    assert {c.nombre for c in con_sobrante} == {"- MARTA PRUEBA"}


# --- comando ----------------------------------------------------------------------------------


def _comando(*args):
    salida = StringIO()
    call_command("unificar_clientes", *args, stdout=salida)
    return salida.getvalue()


def test_comando_simula_aplica_y_repite(persona, crear_poliza, usuario):
    conservar = persona(telefono="3001234567")
    otro = persona(documento="52.111.222", correo="ana@ejemplo.test", observaciones="nota")
    crear_poliza(cliente=otro)
    args = ["--conservar", str(conservar.pk), "--absorber", str(otro.pk)]

    simulada = _comando(*args, "--documento", "52111222")
    assert "SIMULACIÓN" in simulada and "--aplicar" in simulada
    assert "movidos: pólizas (cliente): 1" in simulada
    assert "completado: correo = ana@ejemplo.test" in simulada
    assert "documento: «sin documento» → «52.111.222»" in simulada
    assert Cliente.objects.filter(pk=otro.pk).exists()

    aplicada = _comando(*args, "--aplicar", "--usuario", usuario.correo)
    assert "APLICADA" in aplicada and "completado: observaciones = nota" in aplicada
    repetida = _comando(*args, "--aplicar")
    assert "ya no existe" in repetida and "Nada que unificar" in repetida


def test_comando_errores(persona, usuario):
    with pytest.raises(CommandError, match="Indica --conservar"):
        _comando("--conservar", "1")
    conservar = persona(documento="52.111.222")
    otro = persona(documento="80.111.222")
    with pytest.raises(CommandError, match="documentos válidos distintos"):
        _comando("--conservar", str(conservar.pk), "--absorber", str(otro.pk))


def test_comando_sugerir(persona, empresa, usuario):
    persona("SOFIA", "PRUEBA", "52.111.222", telefono="3119990011")
    persona("- SOFIA", "PRUEBA", "3.119.990.011", telefono="3119990011")
    empresa("COMERCIAL UNO SAS", "900.123.456-7")
    empresa("COMERCIAL UNO SAS", "901.000.002-0")
    persona("JUAN", "PRUEBA", "80.555.666", telefono="3159990001")
    persona("JUAN", "PRUEBA", "79.777.888", telefono="3159990001")

    salida = _comando("--sugerir")

    assert "Duplicados claros (se sugiere unificar): 1 grupos" in salida
    assert "→ unificar_clientes --conservar" in salida
    assert "NIT distintos" in salida
    assert "Nombres con puntuación sobrante: 1" in salida
    assert "Listo: 1 claros, 1 ambiguos, 1 homónimos, 1 nombres por limpiar." in salida
