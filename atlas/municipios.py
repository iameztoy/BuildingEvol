"""Localización y desambiguación de municipios españoles en CartoCiudad."""

import re
from dataclasses import dataclass

import requests
from .red import clave

GEOCODER = "https://www.cartociudad.es/geocoder/api/geocoder"


class LugarAusente(ValueError):
    """CartoCiudad no devolvió coincidencias municipales exactas."""


@dataclass(frozen=True)
class Lugar:
    nombre: str
    provincia: str
    ine: str
    lat: float
    lon: float
    url: str


def localizar(consulta: str, cliente: requests.Session) -> Lugar:
    nombre, _, provincia = consulta.partition(",")
    codigo = nombre.strip()
    if not re.fullmatch(r"\d{5}", codigo):
        r = cliente.get(
            f"{GEOCODER}/candidates",
            params={
                "q": nombre.strip(),
                "limit": 50,
                "no_process": "poblacion,toponimo,calle,carretera,portal,ngbe",
            },
            timeout=(10, 35),
        )
        r.raise_for_status()
        opciones = {}
        for m in r.json():
            if m["type"].lower() != "municipio":
                continue
            nombres = [m["muni"], *m["muni"].split("/")]
            provincias = [m["province"], *m["province"].split("/")]
            if clave(nombre) in map(clave, nombres) and (
                not provincia or clave(provincia) in map(clave, provincias)
            ):
                opciones[str(m["id"])] = m
        if not opciones:
            raise LugarAusente(
                f"CartoCiudad no ha encontrado el municipio «{consulta}». Prueba su nombre oficial o código INE."
            )
        if len(opciones) > 1:
            lista = ", ".join(f"{m['muni']} ({m['province']}, {int(i):05d})" for i, m in opciones.items())
            raise ValueError(f"Hay varios municipios. Introduce uno de estos códigos INE: {lista}.")
        codigo = next(iter(opciones))
    # El servicio omite a veces el cero inicial del identificador autonumérico.
    r = cliente.get(
        f"{GEOCODER}/find", params={"id": str(int(codigo)), "type": "Municipio"}, timeout=(10, 45)
    )
    r.raise_for_status()
    m = r.json()
    if (
        not isinstance(m, dict)
        or str(m.get("type")).lower() != "municipio"
        or str(m.get("id")).zfill(5) != codigo.zfill(5)
    ):
        raise ValueError("CartoCiudad no ha devuelto el municipio solicitado.")
    lat, lon = float(m["lat"]), float(m["lng"])
    if not (27 <= lat <= 44.2 and -19 <= lon <= 5):
        raise ValueError("CartoCiudad ha devuelto coordenadas fuera de España.")
    return Lugar(m["muni"], m["province"], codigo.zfill(5), lat, lon, r.url)
