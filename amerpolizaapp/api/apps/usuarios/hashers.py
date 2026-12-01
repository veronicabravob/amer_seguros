"""Hasher de contraseñas con los parámetros de Argon2id que recomienda OWASP (HU-046).

Django 5.2 usa por omisión `memory_cost=102400` KiB (100 MiB) y `parallelism=8`: cada inicio de
sesión reserva unos 100 MiB y ocho intentos simultáneos (los 8 hilos de waitress) casi 800 MiB,
suficiente para que el contenedor se quede sin memoria. OWASP (Password Storage Cheat Sheet)
recomienda como mínimo m=19 MiB, t=2, p=1, que sigue siendo costoso para un atacante.

El nombre del algoritmo sigue siendo `argon2`, así que este hasher también verifica los hashes
creados con los parámetros anteriores (Argon2 lee los parámetros del propio hash) y, como
`must_update` detecta que difieren, Django vuelve a guardar la contraseña con estos al entrar.
"""

from django.contrib.auth.hashers import Argon2PasswordHasher


class Argon2Owasp(Argon2PasswordHasher):
    time_cost = 2
    memory_cost = 19456  # KiB = 19 MiB
    parallelism = 1
