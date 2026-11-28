"""Exportación reproducible de la visualización climática por municipio."""

import hashlib
import json
import logging
from dataclasses import asdict
from pathlib import Path
from statistics import fmean

from atlas.exportacion import FPS, TAM, guardar_edicion, secuencia, validar_fps
from atlas.red import clave
from .datos import obtener
from .lamina import LaminaClima, grados

DOC_POWER = "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/"
DOC_OMM = "https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/climate-services/wmo-climatological-normals"


def generar(
    ciudad: str,
    desde: int | None = None,
    hasta: int | None = None,
    *,
    cache: Path = Path(".atlas-cache/clima"),
    directorio_base: Path = Path("salidas/clima"),
    salida: Path | None = None,
    segundos: int = 18,
    fps: int = FPS,
    progreso=logging.info,
) -> Path:
    validar_fps(fps)
    lugar, fuente, analisis = obtener(ciudad, cache, desde, hasta, progreso)
    destino = salida or directorio_base / f"{clave(lugar.nombre)}-{lugar.ine}"
    serie = analisis["serie"]
    inicio, fin = analisis["desde"], analisis["hasta"]
    nombre = lugar.nombre

    def escribir(carpeta: Path) -> None:
        progreso("Dibujando los anillos mensuales y codificando el vídeo…")
        lamina = LaminaClima(nombre, analisis)
        secuencia(carpeta, lamina.dibujar(fin), lamina.dibujar, inicio, fin, segundos, fps=fps)
        meta = {
            "nombre": nombre,
            "visualizacion": "clima",
            "lugar": asdict(lugar),
            **analisis,
            "fuente": "NASA POWER · MERRA-2",
            "variable": "T2M",
            "unidades": "°C",
            "consulta": fuente.consulta,
            "descarga_utc": fuente.fecha,
            "respuesta_sha256": hashlib.sha256(fuente.contenido).hexdigest(),
            "resolucion_grados_lat_lon": [0.5, 0.625],
            "documentacion": [DOC_POWER, DOC_OMM],
            "metodo": "Cada mes menos la media de ese mismo mes en los 30 años 1991–2020. La media anual pondera por días naturales. Su anomalía resta la media de las 30 medias anuales de referencia.",
            "cobertura": "Celda de reanálisis consultada con el punto municipal de CartoCiudad. Se exigen 12 meses por año y 360 meses en la referencia.",
            "escala_color_c": [-3, 3],
            "segundos": segundos,
            "fps": fps,
            "pixeles": TAM,
        }
        comparacion = ""
        if len(serie) >= 20:
            diferencia = fmean(r["media_anual_c"] for r in serie[-10:]) - fmean(
                r["media_anual_c"] for r in serie[:10]
            )
            meta["diferencia_ultimos_menos_primeros_10_anios_c"] = diferencia
            comparacion = (
                f"La diferencia entre las medias de {fin - 9}–{fin} y {inicio}–{inicio + 9} "
                f"fue de {grados(diferencia)}. "
            )
        (carpeta / "fuente.json").write_bytes(fuente.contenido)
        (carpeta / "datos.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        caption = (
            f"¿Cómo ha cambiado la temperatura en el entorno de {nombre}?\n\n"
            f"Lee los anillos del centro hacia fuera, desde {inicio} hasta {fin}. Enero está arriba. "
            "Cada sector compara un mes con su propia media de 1991–2020. El azul indica meses más fríos y el coral, más cálidos.\n\n"
            f"{comparacion}En {fin} la anomalía media anual fue de {grados(serie[-1]['anomalia_anual_c'])}.\n\n"
            "Temperatura del aire a 2 metros estimada en una celda regional de 0,5° de latitud por 0,625° de longitud. "
            "La ciudad localiza la consulta. La escala espacial limita el detalle dentro del municipio.\n\n"
            "Fuente: NASA Langley Research Center, proyecto POWER, reanálisis MERRA-2. Localización: CartoCiudad (IGN). "
            f"Elaboración: Atlas urbano.\n{DOC_POWER}\n"
        )
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")

    return guardar_edicion(destino, escribir)
