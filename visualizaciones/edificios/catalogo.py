"""Localización y descarga de edificios del servicio ATOM de la DGC."""
import difflib
import hashlib
import logging
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from atlas.red import clave, sesion

CATALOGO = "https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml"
LICENCIA = "https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf"
COBERTURA = "El catálogo de la DGC excluye los catastros forales de Navarra y del País Vasco."


@dataclass(frozen=True)
class Municipio:
    codigo: str
    nombre: str
    oficina: str
    feed: str


@dataclass(frozen=True)
class Descarga:
    municipio: Municipio
    url: str
    edicion: str
    archivo: Path
    sha256: str
    descargado: str


def leer_feed(cliente: requests.Session, url: str) -> ET.Element:
    with cliente.get(url, timeout=(12, 60)) as respuesta:
        respuesta.raise_for_status()
        return ET.fromstring(respuesta.content)


def enlace(entrada: ET.Element, base: str) -> str:
    link = entrada.find("{*}link[@rel='enclosure']")
    if link is None:
        raise ValueError("El catálogo carece del enlace de descarga esperado.")
    return urljoin(base, link.attrib["href"]).replace("http://", "https://", 1)


def municipios(raiz: ET.Element) -> list[Municipio]:
    resultado = []
    for entrada in raiz.findall("{*}entry"):
        tabla = entrada.find(".//*[@id='scrolltable']")
        if tabla is None:
            continue
        oficina = re.sub(r"^Territorial office\s+\d+\s*", "", entrada.findtext("{*}title", "").strip(), flags=re.I)
        feed = enlace(entrada, CATALOGO)
        for trozo in tabla.itertext():
            for codigo, nombre in re.findall(r"(?m)^\s*(\d{5})\s*-\s*([^\r\n<]+)", trozo):
                resultado.append(Municipio(codigo, nombre.strip(), oficina, feed))
    if not resultado:
        raise ValueError("El índice de municipios está vacío o ha cambiado de formato.")
    return resultado


def resolver(consulta: str, candidatos: list[Municipio]) -> Municipio:
    buscado = clave(consulta)
    elegidos = []
    for item in candidatos:
        nombres = {item.codigo, clave(item.nombre), *(clave(n) for n in item.nombre.split("/"))}
        if buscado and buscado in nombres:
            elegidos.append(item)
    if len(elegidos) == 1:
        return elegidos[0]
    if elegidos:
        opciones = ", ".join(f"{m.codigo} {m.nombre} ({m.oficina})" for m in elegidos)
        raise ValueError(f"Hay varios municipios con ese nombre. Usa su código catastral: {opciones}.")
    por_clave = {clave(m.nombre): m for m in candidatos}
    parecidos = difflib.get_close_matches(buscado, por_clave, n=4, cutoff=0.6)
    sugeridos = ", ".join(f"{por_clave[k].nombre} ({por_clave[k].codigo})" for k in parecidos)
    raise ValueError(f"Municipio ausente del índice: {consulta}. {COBERTURA}" + (f" Nombres próximos: {sugeridos}." if sugeridos else ""))


def adquirir(consulta: str, cache: Path) -> Descarga:
    """Consulta el índice nacional y sólo la delegación correspondiente."""
    with sesion() as cliente:
        lugar = resolver(consulta, municipios(leer_feed(cliente, CATALOGO)))
        feed = leer_feed(cliente, lugar.feed)
        entrada = next((e for e in feed.findall("{*}entry")
                        if re.match(rf"\s*{lugar.codigo}\s*-", e.findtext("{*}title", ""))), None)
        if entrada is None:
            raise ValueError(f"La delegación no tiene el ZIP anunciado para {lugar.codigo}.")
        url = enlace(entrada, lugar.feed)
        edicion = entrada.findtext("{*}updated", "").strip()
        fecha = datetime.fromisoformat(edicion.replace("Z", "+00:00")).date()
        cache.mkdir(parents=True, exist_ok=True)
        destino = cache / f"{lugar.codigo}-{fecha.isoformat()}.zip"
        if not destino.is_file() or not zipfile.is_zipfile(destino):
            logging.info("Descargando %s (%s)…", lugar.nombre, fecha)
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temporal:
                ruta = Path(temporal.name)
            try:
                with cliente.get(url, stream=True, timeout=(15, 120)) as respuesta, ruta.open("wb") as salida:
                    respuesta.raise_for_status()
                    for bloque in respuesta.iter_content(1024 * 1024):
                        salida.write(bloque)
                with zipfile.ZipFile(ruta) as z:
                    if not any(n.lower().endswith(".building.gml") for n in z.namelist()):
                        raise ValueError("El ZIP descargado no contiene la capa Building.")
                ruta.replace(destino)
            finally:
                ruta.unlink(missing_ok=True)
        else:
            logging.info("Usando el ZIP local de %s (%s).", lugar.nombre, fecha)
    with destino.open("rb") as f:
        huella = hashlib.file_digest(f, "sha256").hexdigest()
    descargado = datetime.fromtimestamp(destino.stat().st_mtime, timezone.utc).isoformat()
    return Descarga(lugar, url, edicion, destino, huella, descargado)
