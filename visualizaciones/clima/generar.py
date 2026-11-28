"""Exportación reproducible de la visualización climática por municipio."""

import hashlib
import json
import logging
from dataclasses import asdict
from pathlib import Path
from statistics import fmean

from atlas.formato import dimensiones, en_columnas
from atlas.exportacion import FPS, ObservadorVideo, guardar_edicion, secuencia, validar_fps
from atlas.idiomas import MESES, traductor
from atlas.red import clave
from .datos import obtener
from .lamina import LaminaClima, grados
from .paletas import PREDETERMINADA, obtener_paleta_termica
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
    idioma: str = "es",
    orientacion: str = "vertical",
    paleta: str = PREDETERMINADA,
    progreso=logging.info,
    al_avanzar: ObservadorVideo | None = None,
) -> Path:
    tr = traductor(idioma)
    validar_fps(fps)
    validar_estilo(estilo)
    colores = obtener_paleta_termica(paleta)
    tam = dimensiones(orientacion)
    lugar, fuente, analisis = obtener(ciudad, cache, desde, hasta, lambda mensaje: progreso(tr(mensaje)))
    destino = salida or directorio_base / f"{clave(lugar.nombre)}-{lugar.ine}"
    serie = analisis["serie"]
    inicio, fin = analisis["desde"], analisis["hasta"]
    nombre = lugar.nombre

    def escribir(carpeta: Path) -> None:
        progreso(tr("Dibujando {estilo} y codificando el vídeo…").format(estilo=tr(ESTILOS[estilo])))
        tipo_lamina = LaminaPulso if estilo == "pulso" else LaminaClima
        lamina = tipo_lamina(nombre, analisis, idioma, colores)
        def componer(anio, mes=None):
            imagen = lamina.dibujar(anio, mes)
            if orientacion == "horizontal":
                # Separar entre bloques de contenido, sin cortar ejes, títulos ni leyendas.
                franjas = (389, 1195) if estilo == "pulso" else (392, 1289)
                return en_columnas(imagen, *franjas)
            return imagen

        pasos = []
        for fila in serie:
            meses = len(fila["temperaturas_c"])
            if estilo == "pulso" or fila["media_anual_c"] is None or len(serie) == 1:
                pasos.extend((fila["anio"], m) for m in range(1, meses + 1))
            else:
                pasos.append((fila["anio"], 12))
        secuencia(carpeta, componer(fin), lambda i: componer(*pasos[i]),
                  0, len(pasos) - 1, segundos, fps=fps, al_avanzar=al_avanzar)
        meta = {
            "nombre": nombre,
            "visualizacion": "clima",
            "idioma": idioma,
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
            "metodo": tr("Cada mes menos la media de ese mismo mes en los 30 años 1991–2020. La media anual pondera por días naturales. Su anomalía resta la media de las 30 medias anuales de referencia."),
            "cobertura": tr("Celda de reanálisis consultada con el punto municipal de CartoCiudad. La serie llega hasta el último mes con valor publicado. Un mes en curso se identifica como tal. Los indicadores anuales requieren 12 meses cerrados y la referencia requiere 360."),
            "escala_color_c": [-3, 3],
            "paleta": paleta,
            "colores_anomalia": colores.anomalias,
            "segundos": segundos,
            "fps": fps,
            "pixeles": tam, "orientacion": orientacion,
        }
        comparacion = ""
        completos = [r for r in serie if r["media_anual_c"] is not None]
        if len(completos) >= 20:
            diferencia = fmean(r["media_anual_c"] for r in completos[-10:]) - fmean(
                r["media_anual_c"] for r in completos[:10]
            )
            meta["diferencia_ultimos_menos_primeros_10_anios_c"] = diferencia
            comparacion = tr("La diferencia entre las medias de {ultimos} y {primeros} fue de {delta}.").format(
                ultimos=f"{completos[-10]['anio']}–{completos[-1]['anio']}", primeros=f"{inicio}–{inicio + 9}",
                delta=grados(diferencia, idioma=idioma)) + " "
        (carpeta / "fuente.json").write_bytes(fuente.contenido)
        (carpeta / "datos.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        mes = MESES[idioma][analisis["hasta_mes"] - 1]
        fecha = tr("{mes} de {anio}").format(mes=mes, anio=fin)
        if serie[-1]["media_anual_c"] is None:
            cierre = tr("La anomalía de {fecha} fue de {delta} respecto a la media de {mes} de 1991–2020.").format(
                fecha=fecha, mes=mes, delta=grados(serie[-1]["anomalias_c"][-1], idioma=idioma))
            if analisis["mes_en_curso"]:
                cierre += " " + tr("El mes seguía en curso en la fecha de consulta.")
        else:
            cierre = tr("En {anio} la anomalía media anual fue de {delta}.").format(
                anio=fin, delta=grados(serie[-1]["anomalia_anual_c"], idioma=idioma))
        if estilo == "pulso":
            lectura = tr("La línea oscura sigue la temperatura mes a mes. La línea discontinua muestra la media de cada mes de 1991–2020. En la matriz, cada columna es un año y cada fila es un mes, con enero arriba. Los tonos fríos indican meses por debajo de su media y los cálidos, por encima.")
        else:
            lectura = tr("Lee los anillos del centro hacia fuera. Enero está arriba. Cada sector compara un mes con su propia media de 1991–2020. Los tonos fríos indican meses por debajo de su media y los cálidos, por encima.")
        caption = "\n\n".join([
            tr("¿Cómo ha cambiado la temperatura en el entorno de {nombre}?").format(nombre=nombre),
            tr("De enero de {inicio} a {fecha}.").format(inicio=inicio, fecha=fecha) + " " + lectura,
            comparacion + cierre,
            tr("Temperatura del aire a 2 metros estimada en una celda regional de 0,5° de latitud por 0,625° de longitud. La ciudad localiza la consulta. La escala espacial limita el detalle dentro del municipio."),
            tr("Fuente: NASA Langley Research Center, proyecto POWER, reanálisis MERRA-2. Localización: CartoCiudad (IGN). Elaboración: Atlas urbano."),
        ]) + f"\n{DOC_POWER}\n"
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")

    return guardar_edicion(destino, escribir)
