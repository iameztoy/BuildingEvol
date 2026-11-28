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
from .lamina import LaminaClima, NOMBRES_MESES, grados
from .pulso import LaminaPulso

ESTILO_INICIAL = "anillos"
ESTILOS = {"anillos": "Calendario radial", "pulso": "Pulso estacional"}
DOC_POWER = "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/"
DOC_OMM = "https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/climate-services/wmo-climatological-normals"


def validar_estilo(estilo: str) -> str:
    if not isinstance(estilo, str) or estilo not in ESTILOS:
        raise ValueError("Elige un estilo climático válido. Opciones disponibles: " + ", ".join(ESTILOS) + ".")
    return estilo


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
    estilo: str = ESTILO_INICIAL,
    progreso=logging.info,
) -> Path:
    validar_fps(fps)
    validar_estilo(estilo)
    lugar, fuente, analisis = obtener(ciudad, cache, desde, hasta, progreso)
    destino = salida or directorio_base / f"{clave(lugar.nombre)}-{lugar.ine}"
    serie = analisis["serie"]
    inicio, fin = analisis["desde"], analisis["hasta"]
    nombre = lugar.nombre

    def escribir(carpeta: Path) -> None:
        progreso(f"Dibujando {ESTILOS[estilo]} y codificando el vídeo…")
        lamina = LaminaPulso(nombre, analisis) if estilo == "pulso" else LaminaClima(nombre, analisis)
        pasos = []
        for fila in serie:
            meses = len(fila["temperaturas_c"])
            if estilo == "pulso" or fila["media_anual_c"] is None or len(serie) == 1:
                pasos.extend((fila["anio"], m) for m in range(1, meses + 1))
            else:
                pasos.append((fila["anio"], 12))
        secuencia(carpeta, lamina.dibujar(fin), lambda i: lamina.dibujar(*pasos[i]),
                  0, len(pasos) - 1, segundos, fps=fps)
        meta = {
            "nombre": nombre,
            "visualizacion": "clima",
            "estilo": estilo,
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
            "cobertura": "Celda de reanálisis consultada con el punto municipal de CartoCiudad. La serie llega hasta el último mes con valor publicado. Un mes en curso se identifica como tal. Los indicadores anuales requieren 12 meses cerrados y la referencia requiere 360.",
            "escala_color_c": [-3, 3],
            "segundos": segundos,
            "fps": fps,
            "pixeles": TAM,
        }
        comparacion = ""
        completos = [r for r in serie if r["media_anual_c"] is not None]
        if len(completos) >= 20:
            diferencia = fmean(r["media_anual_c"] for r in completos[-10:]) - fmean(
                r["media_anual_c"] for r in completos[:10]
            )
            meta["diferencia_ultimos_menos_primeros_10_anios_c"] = diferencia
            comparacion = (
                f"La diferencia entre las medias de {completos[-10]['anio']}–{completos[-1]['anio']} y {inicio}–{inicio + 9} "
                f"fue de {grados(diferencia)}. "
            )
        (carpeta / "fuente.json").write_bytes(fuente.contenido)
        (carpeta / "datos.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        mes = NOMBRES_MESES[analisis["hasta_mes"] - 1]
        hasta_texto = f"{mes} de {fin}"
        if serie[-1]["media_anual_c"] is None:
            cierre = (f"La anomalía de {hasta_texto} fue de {grados(serie[-1]['anomalias_c'][-1])} "
                      f"respecto a la media de {mes} de 1991–2020.")
            if analisis["mes_en_curso"]:
                cierre += " El mes seguía en curso en la fecha de consulta."
        else:
            cierre = f"En {fin} la anomalía media anual fue de {grados(serie[-1]['anomalia_anual_c'])}."
        if estilo == "pulso":
            lectura = ("La línea oscura sigue la temperatura mes a mes. La línea discontinua muestra "
                       "la media de cada mes de 1991–2020. En la matriz, cada columna es un año y "
                       "cada fila es un mes, con enero arriba. Los tonos azules indican meses más fríos "
                       "que su media y los corales, más cálidos.")
        else:
            lectura = ("Lee los anillos del centro hacia fuera. Enero está arriba. Cada sector compara "
                       "un mes con su propia media de 1991–2020. El azul indica meses más fríos y el coral, más cálidos.")
        caption = (
            f"¿Cómo ha cambiado la temperatura en el entorno de {nombre}?\n\n"
            f"De enero de {inicio} a {hasta_texto}. {lectura}\n\n"
            f"{comparacion}{cierre}\n\n"
            "Temperatura del aire a 2 metros estimada en una celda regional de 0,5° de latitud por 0,625° de longitud. "
            "La ciudad localiza la consulta. La escala espacial limita el detalle dentro del municipio.\n\n"
            "Fuente: NASA Langley Research Center, proyecto POWER, reanálisis MERRA-2. Localización: CartoCiudad (IGN). "
            f"Elaboración: Atlas urbano.\n{DOC_POWER}\n"
        )
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")

    return guardar_edicion(destino, escribir)
