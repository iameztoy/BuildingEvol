"""Selección de la fuente de edificios y caché de sus descargas oficiales."""
import difflib
import hashlib
import logging
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin

import requests

from atlas.municipios import LugarAusente, localizar
from atlas.red import clave, sesion

from . import b5m, nyc
from .fuentes import BIZKAIA, DGC, GIPUZKOA, NYC, Fuente

CATALOGO = DGC.catalogo
LICENCIA = DGC.licencia
COBERTURA = "Edificios cubre los municipios de la DGC, Bizkaia y Gipuzkoa, y la ciudad de Nueva York y sus cinco distritos."


class MunicipioAusente(ValueError):
    """La consulta no corresponde a una entrada del índice."""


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
    fuente: Fuente = DGC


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
    proximos = difflib.get_close_matches(buscado, por_clave, n=4, cutoff=0.75)
    sugeridos = ", ".join(f"{por_clave[k].nombre} ({por_clave[k].codigo})" for k in proximos)
    detalle = f" Nombres próximos en la DGC: {sugeridos}." if sugeridos else ""
    raise MunicipioAusente(f"No se ha encontrado el municipio «{consulta}». {COBERTURA}{detalle}")


def capa_gml(nombre: str, fuente: Fuente) -> bool:
    if fuente == BIZKAIA:
        return Path(nombre).name.lower() == "es.bfa.bu.gml"
    return nombre.lower().endswith(".building.gml")


def escribir_descarga(respuesta: requests.Response, ruta: Path, avance=None) -> None:
    longitud = respuesta.headers.get("Content-Length", "")
    total = int(longitud) if isinstance(longitud, str) and longitud.isdecimal() and not respuesta.headers.get("Content-Encoding") else None
    recibidos = 0
    if avance:
        avance("descarga", recibidos, total)
    with ruta.open("wb") as salida:
        for bloque in respuesta.iter_content(1024 * 1024):
            salida.write(bloque)
            if avance:
                recibidos += len(bloque)
                avance("descarga", recibidos, total)


def guardar_zip(cliente: requests.Session, url: str, destino: Path, fuente: Fuente, avance=None) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.is_file() and zipfile.is_zipfile(destino):
        return
    logging.info("Descargando %s…", destino.name)
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False) as temporal:
        ruta = Path(temporal.name)
    try:
        with cliente.get(url, stream=True, timeout=(15, 120)) as respuesta:
            respuesta.raise_for_status()
            escribir_descarga(respuesta, ruta, avance)
        with zipfile.ZipFile(ruta) as z:
            if not any(capa_gml(n, fuente) for n in z.namelist()):
                raise ValueError("El ZIP descargado no contiene la capa Building.")
        ruta.replace(destino)
    finally:
        ruta.unlink(missing_ok=True)


def cache_b5m(carpeta: Path):
    formato = "%Y%m%dT%H%M%S"
    anterior = max(carpeta.glob("edificios-????????T??????.gpkg"), default=None)
    cabeceras = {}
    if anterior:
        fecha = datetime.strptime(anterior.stem.removeprefix("edificios-"), formato).replace(tzinfo=timezone.utc)
        cabeceras["If-Modified-Since"] = format_datetime(fecha, usegmt=True)
    return anterior, cabeceras


def descargar_b5m(cliente: requests.Session, carpeta: Path, avance=None) -> tuple[Path, str]:
    """Revalida el archivo provincial y toma la edición de la propia capa B5M."""
    carpeta.mkdir(parents=True, exist_ok=True)
    formato = "%Y%m%dT%H%M%S"
    anterior, cabeceras = cache_b5m(carpeta)
    with cliente.get(b5m.URL, headers=cabeceras, stream=True, timeout=(15, 120)) as r:
        if r.status_code == 304 and anterior:
            return anterior, b5m.edicion(anterior)
        r.raise_for_status()
        with tempfile.NamedTemporaryFile(dir=carpeta, delete=False) as temporal:
            ruta = Path(temporal.name)
        try:
            escribir_descarga(r, ruta, avance)
            edicion = b5m.edicion(ruta)
            if r.headers.get("Last-Modified"):
                version = parsedate_to_datetime(r.headers["Last-Modified"]).astimezone(timezone.utc).strftime(formato)
            else:
                fecha_capa = datetime.fromisoformat(edicion.replace("Z", "+00:00"))
                version = "capa-" + fecha_capa.strftime(formato)
            destino = carpeta / f"edificios-{version}.gpkg"
            ruta.replace(destino)
            return destino, edicion
        finally:
            ruta.unlink(missing_ok=True)


PROVINCIAS = {"gipuzkoa": "Gipuzkoa", "guipuzcoa": "Gipuzkoa", "bizkaia": "Bizkaia", "vizcaya": "Bizkaia"}
DONOSTIA = Municipio("20069", "Donostia/San Sebastián", "Gipuzkoa", GIPUZKOA.catalogo)
BILBAO = Municipio("48020", "Bilbao", "Bizkaia", BIZKAIA.catalogo)
CAPITALES = {
    **dict.fromkeys(("donostia", "sansebastian", "donostiasansebastian", "sansebastiandonostia", "20069"), DONOSTIA),
    **dict.fromkeys(("bilbao", "bilbo", "48020"), BILBAO),
}


def municipio_foral(consulta: str, cliente: requests.Session) -> Municipio:
    lugar = localizar(consulta, cliente)
    fuentes = {"20": GIPUZKOA, "48": BIZKAIA}
    fuente = fuentes.get(lugar.ine[:2])
    if fuente is None:
        if lugar.ine[:2] in ("01", "31"):
            raise MunicipioAusente(f"Edificios aún no integra el catastro de {lugar.provincia}.")
        raise MunicipioAusente(f"El municipio «{consulta}» no figura en el índice de edificios. {COBERTURA}")
    return Municipio(lugar.ine, lugar.nombre, lugar.provincia, fuente.catalogo)


def seleccionar(consulta: str, cliente: requests.Session) -> Municipio:
    numero = nyc.distrito(consulta)
    if numero is not None:
        return Municipio(f"nyc-{numero}", nyc.BARRIOS[numero], "New York", NYC.catalogo)
    nombre, _, provincia = consulta.partition(",")
    territorio = PROVINCIAS.get(clave(provincia))
    capital = CAPITALES.get(clave(nombre))
    if capital and (not provincia or territorio == capital.oficina):
        return capital
    if not provincia and clave(nombre) in PROVINCIAS:
        raise ValueError("Introduce un municipio de la provincia, por ejemplo Donostia, Getaria, Bilbao o Ea.")
    if territorio:
        return municipio_foral(f"{nombre.strip()}, {territorio}", cliente)
    if re.fullmatch(r"(20|48)\d{3}", nombre.strip()):
        return municipio_foral(consulta, cliente)
    try:
        return resolver(consulta, municipios(leer_feed(cliente, CATALOGO)))
    except MunicipioAusente as ausente:
        try:
            return municipio_foral(consulta, cliente)
        except LugarAusente:
            raise ausente from None
    except requests.RequestException as error_dgc:
        # Una caída del índice estatal no debe impedir buscar un pueblo foral.
        try:
            return municipio_foral(consulta, cliente)
        except (LugarAusente, MunicipioAusente):
            raise error_dgc


def archivo_zip(cliente: requests.Session, lugar: Municipio, cache: Path):
    fuente = BIZKAIA if lugar.feed == BIZKAIA.catalogo else DGC
    feed = leer_feed(cliente, lugar.feed)
    entrada = next((e for e in feed.findall("{*}entry")
                    if re.match(rf"\s*{lugar.codigo}\s*-", e.findtext("{*}title", ""))), None)
    if entrada is None:
        raise ValueError(f"{fuente.nombre} no publica una descarga para {lugar.nombre} ({lugar.codigo}).")
    url = enlace(entrada, lugar.feed)
    edicion = entrada.findtext("{*}updated", "").strip()
    fecha = datetime.fromisoformat(edicion.replace("Z", "+00:00")).date()
    carpeta = cache / "bizkaia" if fuente == BIZKAIA else cache
    destino = carpeta / f"{lugar.codigo}-{fecha.isoformat()}.zip"
    return fuente, url, edicion, destino


def prever_archivo(consulta: str, cache: Path, datos: Descarga | None = None) -> dict:
    """Consulta catálogos y cabeceras sin descargar el cuerpo del inventario."""
    if datos:
        if datos.fuente == NYC:
            return prevision_nyc_local(datos)
        return dict(archivoBytes=datos.archivo.stat().st_size, descargaBytes=0, provincial=datos.fuente == GIPUZKOA, partes=datos.fuente == DGC)
    with sesion() as cliente:
        lugar = seleccionar(consulta, cliente)
        if lugar.feed == NYC.catalogo:
            numero = int(lugar.codigo[-1])
            ruta, fecha = nyc.version(cliente, cache, numero)
            if ruta.is_file():
                with ruta.open("rb") as f:
                    huella = hashlib.file_digest(f, "sha256").hexdigest()
                return prevision_nyc_local(Descarga(lugar, nyc.url_consulta(numero), fecha, ruta, huella, "", NYC))
            cuenta = nyc.respuesta(cliente, NYC.catalogo + "/query",
                                   {"where": nyc.filtro(numero), "returnCountOnly": "true", "f": "json"})["count"]
            return dict(archivoBytes=None, descargaBytes=None, provincial=False, partes=False,
                        discoBytes=round(cuenta * (nyc.ZIP_POR_HUELLA + nyc.INDICE_POR_HUELLA)), discoEstimado=True)
        provincial = lugar.feed == GIPUZKOA.catalogo
        cabeceras = {}
        if provincial:
            fuente = GIPUZKOA
            url = b5m.URL
            ruta, cabeceras = cache_b5m(cache / "gipuzkoa")
        else:
            fuente, url, _, ruta = archivo_zip(cliente, lugar, cache)
            if ruta.is_file() and zipfile.is_zipfile(ruta):
                return dict(archivoBytes=ruta.stat().st_size, descargaBytes=0, provincial=False, partes=fuente == DGC)
        try:
            with cliente.head(url, headers={"Accept-Encoding": "identity", **cabeceras},
                              allow_redirects=True, timeout=(4, 6)) as r:
                if r.status_code == 304 and ruta and ruta.is_file():
                    return dict(archivoBytes=ruta.stat().st_size, descargaBytes=0, provincial=provincial, partes=False)
                r.raise_for_status()
                longitud = r.headers.get("Content-Length", "")
                tam = int(longitud) if longitud.isdecimal() and int(longitud) > 0 else None
        except requests.RequestException:
            tam = None
        return dict(archivoBytes=tam, descargaBytes=tam, provincial=provincial, partes=fuente == DGC)


def prevision_nyc_local(datos: Descarga) -> dict:
    from .edificios import indice_local
    tam = datos.archivo.stat().st_size
    indice = indice_local(datos)
    presente = indice.is_file()
    indice_bytes = indice.stat().st_size if presente else round(tam * nyc.INDICE_POR_HUELLA / nyc.ZIP_POR_HUELLA)
    return dict(archivoBytes=tam, descargaBytes=0, provincial=False, partes=False,
                discoBytes=tam + indice_bytes, discoEstimado=not presente)


def adquirir(consulta: str, cache: Path, avance=None) -> Descarga:
    with sesion() as cliente:
        lugar = seleccionar(consulta, cliente)
        if lugar.feed == NYC.catalogo:
            fuente = NYC
            destino, edicion, url = nyc.descargar(cliente, cache, int(lugar.codigo[-1]), avance)
        elif lugar.feed == GIPUZKOA.catalogo:
            fuente, url = GIPUZKOA, b5m.URL
            destino, edicion = descargar_b5m(cliente, cache / "gipuzkoa", avance)
        else:
            fuente, url, edicion, destino = archivo_zip(cliente, lugar, cache)
            guardar_zip(cliente, url, destino, fuente, avance)
    with destino.open("rb") as f:
        huella = hashlib.file_digest(f, "sha256").hexdigest()
    descargado = datetime.fromtimestamp(destino.stat().st_mtime, timezone.utc).isoformat()
    return Descarga(lugar, url, edicion, destino, huella, descargado, fuente)
