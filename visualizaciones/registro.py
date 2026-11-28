"""Catálogo del estudio. Cada aplicación declara su formulario, ejemplo y generador."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from atlas.exportacion import FPS
from .clima.generar import generar as render_clima
from .edificios.generar import Opciones, generar as render_edificios
from .edificios.referencia import Zona, inventario

RAIZ = Path(__file__).resolve().parents[1]
SALIDAS = RAIZ / "salidas"
CACHE = RAIZ / ".atlas-cache"
ARCHIVOS = ("timelapse.mp4", "portada.jpg", "publicacion.txt", "datos.json")
Progreso = Callable[[str], None]


def edificios(ciudad: str, desde: int | None, hasta: int | None, progreso: Progreso, fps: int = FPS,
              *, zona: Zona | None = None, acumulativo: bool = False) -> Path:
    return render_edificios(
        Opciones(ciudad, desde, hasta, fps=fps, acumulativo=acumulativo, centro=zona.centro if zona else None,
                 ancho_km=zona.ancho_km if zona else None),
        preparado=(zona.datos, inventario(zona.datos)) if zona else None,
        cache=CACHE,
        directorio_base=SALIDAS / "edificios",
        progreso=progreso,
    )


def clima(ciudad: str, desde: int | None, hasta: int | None, progreso: Progreso, fps: int = FPS) -> Path:
    return render_clima(
        ciudad, desde, hasta, cache=CACHE / "clima", directorio_base=SALIDAS / "clima", progreso=progreso, fps=fps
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

    def edicion(self, carpeta: Path, es_ejemplo: bool = False) -> dict:
        meta = json.loads((carpeta / "datos.json").read_text(encoding="utf-8"))
        nombre = meta.get("nombre") or (
            meta["lugar"]["nombre"] if "lugar" in meta else meta["municipio"]["nombre"].title()
        )
        return {
            "carpeta": "ejemplo" if es_ejemplo else carpeta.name,
            "nombre": nombre,
            "desde": meta["desde"],
            "hasta": meta["hasta"],
            "hastaMes": meta.get("hasta_mes"),
            "mesEnCurso": meta.get("mes_en_curso", False),
            "segundos": meta["segundos"],
            "fps": meta.get("fps", FPS),
            "archivos": self.archivos,
            "acumulativo": (meta.get("opciones") or {}).get("acumulativo", False),
            "anchoKm": (meta.get("opciones") or {}).get("ancho_km"),
            "fuente": meta.get("catalogo", self.fuente),
            "base": f"/ediciones/{self.id}/{'ejemplo' if es_ejemplo else carpeta.name}/",
        }

    def ficha(self) -> dict:
        return {
            "id": self.id,
            "etiqueta": self.etiqueta,
            "titulo": self.titulo,
            "descripcion": self.descripcion,
            "metodo": self.metodo,
            "fuente": self.fuente,
            "anioMin": self.anio_min,
            "ejemplo": self.edicion(self.ejemplo, True),
        }


APLICACIONES = {
    a.id: a
    for a in (
        Aplicacion(
            "edificios",
            "Edificios",
            "La edad de los edificios",
            "Mira cómo aparece la trama de una ciudad al ordenar sus edificios actuales por año de construcción.",
            "El estudio elige la fuente según el municipio. Gipuzkoa aporta el año de construcción, Bizkaia el de finalización y la DGC el de la unidad más antigua. Se muestran las huellas actuales con fecha. Álava y Navarra están pendientes de integración.",
            "https://www.catastro.hacienda.gob.es/webinspire/index.html",
            RAIZ / "ejemplo/barcelona",
            edificios,
        ),
        Aplicacion(
            "clima",
            "Clima",
            "El calendario térmico",
            "Recorre la temperatura mes a mes. Cada anillo añade un año a la historia climática del entorno de tu ciudad.",
            "El periodo automático llega al último mes publicado. Cada mes se compara con su media de 1991–2020. La curva anual incluye los años con doce meses y pondera por días. MERRA-2 estima la temperatura del aire a 2 m en una celda regional de 0,5° × 0,625° localizada mediante CartoCiudad.",
            "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/",
            RAIZ / "ejemplo/clima/sevilla",
            clima,
            ARCHIVOS + ("fuente.json",),
            1981,
        ),
    )
}
