"""HU-019 (D4), paso 2: asigna la sede por nombre y deriva el nombre de usuario.

- `sede_ref`: la sede cuyo nombre coincide con el texto de `sede` sin distinguir mayúsculas,
  acentos ni espacios sobrantes. Si ninguna coincide, queda sin sede (el Administrador la
  corrige al editar la cuenta).
- `nombre_usuario`: la parte local del correo, con un sufijo numérico si ya está tomada.
- `nombre_normalizado`: para la búsqueda sin acentos.

Las funciones se copian aquí (no se importan del modelo) para que la migración no cambie si el
código del modelo cambia.
"""

import re
import unicodedata

from django.db import migrations


def normalizar(texto):
    if not texto:
        return ""
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_marcas = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return " ".join(sin_marcas.casefold().split())


def base_nombre_usuario(correo):
    local = (correo or "").strip().lower().split("@", 1)[0]
    base = re.sub(r"[^a-z0-9._-]", "", local)[:36]
    return base if len(base) >= 3 else f"{base}usr"


def adelante(apps, schema_editor):
    Usuario = apps.get_model("usuarios", "Usuario")
    Sede = apps.get_model("sedes", "Sede")
    sedes = {s.nombre_normalizado: s for s in Sede.objects.all()}
    tomados = set()
    for usuario in Usuario.objects.order_by("pk"):
        usuario.sede_ref = sedes.get(normalizar(usuario.sede))
        base = base_nombre_usuario(usuario.correo)
        candidato, n = base, 1
        while candidato in tomados:
            n += 1
            candidato = f"{base}{n}"
        tomados.add(candidato)
        usuario.nombre_usuario = candidato
        usuario.nombre_normalizado = normalizar(usuario.nombre)
        usuario.save(update_fields=["sede_ref", "nombre_usuario", "nombre_normalizado"])


def atras(apps, schema_editor):
    Usuario = apps.get_model("usuarios", "Usuario")
    for usuario in Usuario.objects.select_related("sede_ref"):
        usuario.sede = usuario.sede_ref.nombre if usuario.sede_ref_id else ""
        usuario.save(update_fields=["sede"])


class Migration(migrations.Migration):

    dependencies = [
        ("usuarios", "0003_usuario_campos_hu019"),
    ]

    operations = [migrations.RunPython(adelante, atras)]
