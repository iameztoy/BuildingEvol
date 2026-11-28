"""Cliente de descarga y normalización de nombres."""

from pathlib import Path
from tempfile import NamedTemporaryFile
import unicodedata
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def clave(nombre: str) -> str:
    texto = unicodedata.normalize("NFKD", nombre.casefold())
    return "".join(c for c in texto if c.isalnum())


def sesion() -> requests.Session:
    cliente = requests.Session()
    cliente.headers["User-Agent"] = "AtlasUrbano/2.0 (estudio de visualizaciones)"
    reintentos = Retry(total=3, backoff_factor=1, status_forcelist=(429, 502, 503, 504))
    cliente.mount("https://", HTTPAdapter(max_retries=reintentos))
    return cliente


def guardar_atomico(ruta: Path, contenido: bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
        temporal = Path(f.name)
        try:
            f.write(contenido)
            f.close()
            temporal.replace(ruta)
        finally:
            temporal.unlink(missing_ok=True)
