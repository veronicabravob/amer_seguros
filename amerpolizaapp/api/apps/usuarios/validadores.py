"""Política de contraseña de las cuentas (HU-019 RN-2, design D3).

Se suma a los validadores de HU-001 en `AUTH_PASSWORD_VALIDATORS` (longitud mínima y contraseña
común), de modo que `validate_password` aplica la política completa.
"""

from django.core.exceptions import ValidationError

MENSAJE_LETRAS_Y_NUMEROS = "La contraseña debe combinar letras y números"


class LetrasYNumerosValidator:
    """La contraseña debe tener al menos una letra y al menos un número."""

    def validate(self, password, user=None):
        texto = password or ""
        if not (any(c.isalpha() for c in texto) and any(c.isdigit() for c in texto)):
            raise ValidationError(MENSAJE_LETRAS_Y_NUMEROS, code="password_sin_letras_y_numeros")

    def get_help_text(self):
        return MENSAJE_LETRAS_Y_NUMEROS
