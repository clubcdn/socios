"""Utilidades para el RUT chileno (módulo 11)."""
import re

from django.core.exceptions import ValidationError


def limpiar(valor: str) -> str:
    """Deja solo dígitos y K, en mayúscula: '12.345.678-k' -> '12345678K'."""
    return re.sub(r"[^0-9kK]", "", valor or "").upper()


def digito_verificador(cuerpo: str) -> str:
    suma, factor = 0, 2
    for d in reversed(cuerpo):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    return {11: "0", 10: "K"}.get(resto, str(resto))


def normalizar(valor: str) -> str:
    """Forma canónica para guardar: '12345678-5' (sin puntos ni ceros iniciales)."""
    c = limpiar(valor)
    return f"{c[:-1].lstrip('0')}-{c[-1]}"


def formatear(valor: str) -> str:
    """Forma para mostrar: '12.345.678-5'."""
    c = limpiar(valor)
    if len(c) < 2:
        return c
    cuerpo = f"{int(c[:-1]):,}".replace(",", ".")
    return f"{cuerpo}-{c[-1]}"


def validar_rut(valor: str) -> None:
    c = limpiar(valor)
    if not re.fullmatch(r"\d{7,8}[0-9K]", c):
        raise ValidationError("Formato no válido. Ej.: 12.345.678-5", code="formato")
    if digito_verificador(c[:-1]) != c[-1]:
        raise ValidationError("Dígito verificador incorrecto.", code="dv")
