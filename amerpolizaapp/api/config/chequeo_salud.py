"""Chequeo de salud del contenedor del API (HU-046): `python -m config.chequeo_salud`.

Lo usa el `HEALTHCHECK` del `Dockerfile` (la imagen slim no trae curl). Llama a
`GET http://127.0.0.1:8000/api/salud` con el primer host de `DJANGO_ALLOWED_HOSTS` (si no, Django
respondería 400 por el `Host`) y `X-Forwarded-Proto: https` (como lo envía nginx, para que
producción no redirija a HTTPS). Sale con 0 si responde 200 y con 1 en cualquier otro caso.
Sólo usa la biblioteca estándar: no carga Django.
"""

import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("AMER_SALUD_URL", "http://127.0.0.1:8000/api/salud")
TIEMPO_LIMITE = float(os.environ.get("AMER_SALUD_TIMEOUT", "5"))


def host_permitido(valor: str | None) -> str:
    """El primer host de `DJANGO_ALLOWED_HOSTS` usable como cabecera `Host`."""
    for host in (valor or "").split(","):
        host = host.strip().lstrip(".")
        if host and host != "*":
            return host
    return "localhost"


def main() -> int:
    peticion = urllib.request.Request(
        URL,
        headers={
            "Host": host_permitido(os.environ.get("DJANGO_ALLOWED_HOSTS")),
            "X-Forwarded-Proto": "https",
        },
    )
    try:
        with urllib.request.urlopen(peticion, timeout=TIEMPO_LIMITE) as respuesta:
            return 0 if respuesta.status == 200 else 1
    except (urllib.error.URLError, OSError, ValueError) as error:
        print(f"chequeo de salud: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
