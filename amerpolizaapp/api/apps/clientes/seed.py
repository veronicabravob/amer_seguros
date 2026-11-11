"""Semilla de clientes: los 12 clientes anonimizados del prototipo (`app/src/data/mockData.ts`).

Datos ficticios (ver `docs/DATOS.md`). Los NIT del prototipo no cumplían el dígito de
verificación de la DIAN: aquí se conserva la base y se usa el DV correcto. Los clientes se
crean en orden inverso para que el listado (más recientes primero) muestre C01 arriba, como
el prototipo. Se identifican por (tipo de documento, documento), así que la semilla es
idempotente.
"""

from apps.clientes.models import Cliente

CLIENTES = [
    # (tipo, nombres o razón social, apellidos, tipo doc, documento, teléfono, correo, ciudad,
    #  estado)
    (
        "Empresa",
        "Andina Construcciones SAS",
        "",
        "NIT",
        "800.451.223-2",
        "+57 310 200 1101",
        "contacto@andinaconstrucciones.co",
        "Duitama",
        "Cliente",
    ),
    (
        "Persona",
        "Alberto",
        "Guzmán Latorre",
        "C.C.",
        "79.512.334",
        "+57 310 200 1102",
        "",
        "Tunja",
        "Cliente",
    ),
    (
        "Persona",
        "Adriana Lucía",
        "Rendón Parra",
        "C.C.",
        "1.010.555.201",
        "+57 310 200 1103",
        "",
        "Sogamoso",
        "Prospecto",
    ),
    (
        "Persona",
        "Amparo",
        "Gil Rojas",
        "C.C.",
        "41.887.220",
        "+57 310 200 1104",
        "",
        "Duitama",
        "Cliente",
    ),
    (
        "Empresa",
        "Estructuras Livianas SAS",
        "",
        "NIT",
        "901.222.334-6",
        "+57 310 200 1105",
        "contacto@estructuraslivianas.co",
        "Bogotá",
        "Cliente",
    ),
    (
        "Persona",
        "Alonso",
        "Serrano Guerra",
        "C.C.",
        "79.664.108",
        "+57 310 200 1106",
        "",
        "Paipa",
        "Cliente",
    ),
    (
        "Persona",
        "Álvaro",
        "Salgado Guzmán",
        "C.C.",
        "19.334.556",
        "+57 310 200 1107",
        "a.salgado@correo.co",
        "Tunja",
        "Cliente",
    ),
    (
        "Empresa",
        "AMER Consultoría de Seguros SAS",
        "",
        "NIT",
        "901.900.100-9",
        "+57 310 200 1108",
        "ejecutivo@amerseguros.com",
        "Duitama",
        "Cliente",
    ),
    (
        "Empresa",
        "Ágora Soluciones SAS",
        "",
        "NIT",
        "901.333.555-3",
        "+57 310 200 1109",
        "contacto@agorasoluciones.co",
        "Bogotá",
        "Prospecto",
    ),
    (
        "Persona",
        "Ana Carolina",
        "Herrera Vela",
        "C.C.",
        "1.020.777.313",
        "+57 310 200 1110",
        "",
        "Sogamoso",
        "Inactivo",
    ),
    (
        "Consorcio",
        "Consorcio Vía Andina",
        "",
        "NIT",
        "901.777.222-1",
        "+57 310 200 1111",
        "contacto@consorcioviaandina.co",
        "Duitama",
        "Cliente",
    ),
    (
        "Empresa",
        "Ingeniería Vial del Norte SAS",
        "",
        "NIT",
        "901.444.888-7",
        "+57 310 200 1112",
        "contacto@ingvialnorte.co",
        "Tunja",
        "Cliente",
    ),
]


def _valores(fila) -> dict:
    tipo, nombre, apellidos, tipo_doc, documento, telefono, correo, ciudad, estado = fila
    persona = tipo == Cliente.Tipo.PERSONA
    return {
        "tipo": tipo,
        "tipo_documento": tipo_doc,
        "documento": documento,
        "nombres": nombre if persona else "",
        "apellidos": apellidos,
        "razon_social": "" if persona else nombre,
        "telefono": telefono,
        "correo": correo,
        "ciudad": ciudad,
        "direccion": "",
        "estado": estado,
    }


def _documentos() -> list[str]:
    return [fila[4] for fila in CLIENTES]


def sembrar(stdout) -> None:
    """Crea los clientes que falten y repone sus datos. Idempotente."""
    creados = actualizados = 0
    for fila in reversed(CLIENTES):
        valores = _valores(fila)
        cliente = Cliente.objects.filter(
            tipo_documento=valores["tipo_documento"], documento=valores["documento"]
        ).first()
        if cliente is None:
            cliente = Cliente()
            creados += 1
        else:
            actualizados += 1
        for campo, valor in valores.items():
            setattr(cliente, campo, valor)
        cliente.save()
    stdout.write(f"clientes: creados {creados} · actualizados {actualizados}")


def limpiar(stdout) -> None:
    """Borra los clientes de demostración."""
    borrados, _ = Cliente.objects.filter(documento__in=_documentos()).delete()
    stdout.write(f"clientes: registros borrados {borrados}")
