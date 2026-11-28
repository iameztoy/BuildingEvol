"""Idiomas de edición. Los nombres oficiales, los datos y las claves JSON son estables."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from string import Formatter

IDIOMAS = ("es", "en")
INGLES = json.loads(Path(__file__).with_name("ingles.json").read_text(encoding="utf-8"))
MESES = {
    "es": (
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ),
    "en": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
}


def validar_idioma(idioma: str) -> str:
    if idioma not in IDIOMAS:
        raise ValueError("Elige castellano (es) o inglés (en). Choose Spanish (es) or English (en).")
    return idioma


def traductor(idioma: str) -> Callable[[str], str]:
    validar_idioma(idioma)

    def traducir(texto: str) -> str:
        return INGLES.get(texto, texto) if idioma == "en" else texto

    return traducir


def decimal(valor: float, precision: int, idioma: str, signo: bool = False) -> str:
    s = format(valor, f"{'+' if signo else ''}.{precision}f").replace("-", "−")
    return s.replace(".", ",") if idioma == "es" else s


def mensaje_error(mensaje: str, idioma: str) -> str:
    """Localiza los diagnósticos de los proveedores conservando sus nombres, códigos y fechas."""
    if idioma != "en" or mensaje in INGLES:
        return traductor(idioma)(mensaje)
    for patron, campos, plantilla in ERRORES:
        coincidencia = patron.fullmatch(mensaje)
        if coincidencia:
            return plantilla.format(**dict(zip(campos, coincidencia.groups())))
    return mensaje


def _patrones():
    for original, traduccion in INGLES.items():
        if "{" in original:
            partes = list(Formatter().parse(original))
            campos = [campo for _, campo, _, _ in partes if campo is not None]
            patron = "".join(
                re.escape(literal) + ("(.+?)" if campo is not None else "") for literal, campo, _, _ in partes
            )
            yield re.compile(patron), campos, traduccion


ERRORES = tuple(_patrones())
