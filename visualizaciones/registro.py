"""Catálogo del estudio. Cada aplicación declara su formulario, ejemplo y generador."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from atlas.exportacion import FPS, ObservadorVideo
from atlas.camara import CamaraPlana
from atlas.paletas import PREDETERMINADA
from .clima.paletas import PREDETERMINADA as TERMICA_INICIAL
from .clima.generar import ESTILO_INICIAL, ESTILOS, generar as render_clima
from .edificios.cartografia import BASE_INICIAL
from .edificios.superpuesto import DISENO_INICIAL
from .edificios.generar import Opciones, generar as render_edificios
from .edificios3d.camara import Camara
from .edificios3d.generar import generar as render_3d
from .edificios3d.visor import Atmosfera, TONO_INICIAL
from .edificios.referencia import Zona, inventario

RAIZ = Path(__file__).resolve().parents[1]
SALIDAS = RAIZ / "salidas"
CACHE = RAIZ / ".atlas-cache"
ARCHIVOS = ("timelapse.mp4", "portada.jpg", "publicacion.txt", "datos.json")
Progreso = Callable[[str], None]


def edificios(ciudad: str, desde: int | None, hasta: int | None, progreso: Progreso, fps: int = FPS,
              *, zona: Zona | None = None, acumulativo: bool = False, idioma: str = "es", orientacion: str = "vertical", paleta: str = PREDETERMINADA, mapa_base: str = BASE_INICIAL,
              al_avanzar: ObservadorVideo | None = None, camara: CamaraPlana = CamaraPlana(), diseno: str = DISENO_INICIAL,
              ambito: str = "municipio") -> Path:
    return render_edificios(
        Opciones(ciudad, desde, hasta, fps=fps, acumulativo=acumulativo, idioma=idioma, orientacion=orientacion, paleta=paleta, mapa_base=mapa_base, centro=zona.centro if zona else None,
                 ancho_km=zona.ancho_km if zona else None, ambito=ambito),
        preparado=(zona.datos, inventario(zona.datos)) if zona else None,
        cache=CACHE,
        directorio_base=SALIDAS / "edificios",
        progreso=progreso, al_avanzar=al_avanzar, camara=camara, diseno=diseno,
    )


def edificios_3d(ciudad: str, desde: int | None, hasta: int | None, progreso: Progreso, fps: int = FPS,
                 *, zona: Zona | None = None, camara: Camara = Camara(), idioma: str = "es",
                 orientacion: str = "vertical", acumulativo: bool = False, paleta: str = PREDETERMINADA, mapa_base: str = BASE_INICIAL,
                 al_avanzar: ObservadorVideo | None = None, con_terreno: bool = False, tono_terreno: str = TONO_INICIAL,
                 atmosfera: Atmosfera = Atmosfera(), ambito: str = "municipio") -> Path:
    op = Opciones(ciudad, desde, hasta, fps=fps, idioma=idioma, orientacion=orientacion, paleta=paleta, mapa_base=mapa_base, acumulativo=acumulativo, centro=zona.centro if zona else None,
                  ancho_km=zona.ancho_km if zona else None, ambito=ambito)
    return render_3d(op, camara, cache=CACHE, directorio_base=SALIDAS / "edificios3d", progreso=progreso, al_avanzar=al_avanzar, con_terreno=con_terreno,
                     preparado=(zona.datos, inventario(zona.datos)) if zona else None, tono_terreno=tono_terreno, atmosfera=atmosfera)


def clima(ciudad: str, desde: int | None, hasta: int | None, progreso: Progreso, fps: int = FPS,
          *, estilo: str = ESTILO_INICIAL, idioma: str = "es", orientacion: str = "vertical", paleta: str = TERMICA_INICIAL,
          al_avanzar: ObservadorVideo | None = None) -> Path:
    return render_clima(
        ciudad, desde, hasta, cache=CACHE / "clima", directorio_base=SALIDAS / "clima",
        progreso=progreso, al_avanzar=al_avanzar, fps=fps, estilo=estilo, idioma=idioma, orientacion=orientacion, paleta=paleta
    )


@dataclass(frozen=True)
class Aplicacion:
    id: str
    etiqueta: str
    titulo: str
    descripcion: str
    metodo: str
    fuente: str
    ejemplo: Path
    ejecutar: Callable[[str, int | None, int | None, Progreso, int], Path]
    archivos: tuple[str, ...] = ARCHIVOS
    anio_min: int = 1
    estilos: dict[str, str] = field(default_factory=dict)

    muestras: dict[str, Path] = field(default_factory=dict)

    @property
    def ejemplos(self) -> dict[str, Path]:
        rutas = {"ejemplo": self.ejemplo} | {f"ejemplo-{k}": v for k,v in self.muestras.items()}
        for estilo in self.estilos:
            if estilo != ESTILO_INICIAL:
                rutas[f"ejemplo-{estilo}"] = self.ejemplo.with_name(f"{self.ejemplo.name}-{estilo}")
        return rutas | {alias + "-en": ruta.with_name(ruta.name + "-en") for alias, ruta in rutas.items()}

    def archivos_publicables(self, ejemplo: Path | None = None) -> tuple[str, ...]:
        if self.id == "edificios3d" and ejemplo is not None and (ejemplo / "vuelo.mp4").is_file():
            return (*self.archivos, "vuelo.mp4")
        return self.archivos

    def edicion(self, carpeta: Path, es_ejemplo: bool = False) -> dict:
        meta = json.loads((carpeta / "datos.json").read_text(encoding="utf-8"))
        nombre = meta.get("nombre") or (
            meta["lugar"]["nombre"] if "lugar" in meta else meta["municipio"]["nombre"].title()
        )
        alias = next(k for k, ruta in self.ejemplos.items() if ruta == carpeta) if es_ejemplo else carpeta.name
        ambito = meta.get("ambito_recuento")
        if self.id != "clima" and ambito in (None, "seleccion"):
            ambito = "seleccion" if (meta.get("opciones") or {}).get("ancho_km") else "municipio_completo"
        archivos = self.archivos_publicables(carpeta if es_ejemplo else None)
        return {
            "carpeta": alias,
            "idioma": meta.get("idioma", "es"),
            "estilo": meta.get("estilo", ESTILO_INICIAL) if self.estilos else None,
            "nombre": nombre,
            "desde": meta["desde"],
            "hasta": meta["hasta"],
            "hastaMes": meta.get("hasta_mes"),
            "mesEnCurso": meta.get("mes_en_curso", False),
            "segundos": meta["segundos"],
            "fps": meta.get("fps", FPS),
            "archivos": archivos,
            "bytes": {f: (carpeta / f).stat().st_size for f in archivos if (carpeta / f).is_file()},
            "distrito": str(meta.get("municipio", {}).get("codigo", "")) in {f"nyc-{i}" for i in range(1, 6)},
            "orientacion": meta.get("orientacion", "vertical"),
            "diseno": meta.get("diseno", "clasico") if self.id == "edificios" else None,
            "mapaBase": meta.get("mapa_base", "clasico") if self.id != "clima" else None,
            "paleta": meta.get("paleta", TERMICA_INICIAL if self.id == "clima" else PREDETERMINADA),
            "revisionColor": meta.get("revision_color"),
            "terreno": bool(meta.get("terreno")),
            "tonoTerreno": (meta.get("terreno") or {}).get("tono"),
            "atmosfera": meta.get("atmosfera", {}),
            "cierrePantallaCompleta": meta.get("composicion_cierre") == "fotograma_completo",
            "cierreCenital": (meta.get("camara") or {}).get("cierre_cenital", False),
            "cierreMunicipal": (meta.get("camara") or {}).get("cierre_municipal", False),
            "acumulativo": (meta.get("opciones") or {}).get("acumulativo", False),
            "ambitoRecuento": ambito,
            "anchoKm": (meta.get("opciones") or {}).get("ancho_km"),
            "anchoCenitalKm": meta.get("ancho_cenital_km", (meta["bbox_m"][2] - meta["bbox_m"][0]) / 1000
                                       if meta.get("ambito_recuento") == "vista_cenital_final" else None),
            "fuente": meta.get("catalogo", self.fuente),
            "base": f"/ediciones/{self.id}/{alias}/",
        }

    def ficha(self) -> dict:
        rutas = self.ejemplos
        ejemplos = []
        for alias, ruta in rutas.items():
            if not alias.endswith("-en"):
                ejemplo = self.edicion(ruta, True)
                ejemplo["en"] = self.edicion(rutas[alias + "-en"], True)
                ejemplos.append(ejemplo)
        return {
            "id": self.id,
            "etiqueta": self.etiqueta,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "metodo": self.metodo,
            "fuente": self.fuente,
            "anioMin": self.anio_min,
            "ejemplo": ejemplos[0],
            "muestras": ejemplos if self.muestras else [],
            "estilos": [{"id": e["estilo"], "nombre": self.estilos[e["estilo"]], "ejemplo": e}
                        for e in ejemplos if e["estilo"]],
        }


APLICACIONES = {
    a.id: a
    for a in (
        Aplicacion(
            "edificios",
            "Edificios",
            "Edificios por año de construcción",
            "Mira cómo aparece la trama de una ciudad al ordenar sus edificios actuales por año de construcción.",
            "El estudio elige la fuente según el municipio. Gipuzkoa aporta el año de construcción, Bizkaia el de finalización y la DGC el de la unidad más antigua. Nueva York ofrece el año de fin de construcción para la ciudad y sus cinco distritos. Se muestran las huellas actuales con fecha. Álava y Navarra están pendientes de integración.",
            "https://www.catastro.hacienda.gob.es/webinspire/index.html",
            RAIZ / "ejemplo/barcelona",
            edificios,
            muestras={"bilbao-superpuesto": RAIZ / "ejemplo/edificios/bilbao-superpuesto",
                      "bilbao-lamina": RAIZ / "ejemplo/edificios/bilbao-lamina",
                      "bilbao": RAIZ / "ejemplo/edificios/bilbao-acumulado"},
        ),
        Aplicacion(
            "edificios3d", "Edificios 3D", "La ciudad en tres dimensiones",
            "Elige un barrio y recorre sus edificios por año de construcción con una cámara en movimiento.",
            "Nueva York publica la altura de cubierta sobre el suelo y Gipuzkoa la altura media en metros. En Bizkaia y en los municipios de la DGC se estiman 3 m por planta. El color indica la época de construcción. Las partes sin altura se dibujan a ras de suelo.",
            "https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios",
            RAIZ / "ejemplo/edificios3d/eixample", edificios_3d, ARCHIVOS + ("escena.html",),
            muestras={k: RAIZ / "ejemplo/edificios3d" / k for k in ("donostia", "bilbao", "brooklyn")},
        ),
        Aplicacion(
            "clima",
            "Clima",
            "El calendario térmico",
            "Recorre la historia térmica de tu municipio. Elige un estilo para ver cómo cambia la temperatura mes a mes.",
            "Los dos estilos usan la misma serie hasta el último mes publicado y comparan cada mes con su media de 1991–2020. MERRA-2 estima la temperatura del aire a 2 m en una celda regional de 0,5° × 0,625° localizada mediante CartoCiudad.",
            "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/",
            RAIZ / "ejemplo/clima/sevilla",
            clima,
            ARCHIVOS + ("fuente.json",),
            1981,
            ESTILOS,
        ),
    )
}
