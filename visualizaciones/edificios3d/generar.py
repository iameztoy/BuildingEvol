"""Generación de vídeo vertical y escena 3D interactiva para el mismo encuadre."""

import json
import logging
from dataclasses import replace
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from atlas.exportacion import TAM, guardar_edicion, pasos_animados, secuencia
from atlas.idiomas import traductor
from atlas.red import clave
from visualizaciones.edificios.catalogo import adquirir
from visualizaciones.edificios.edificios import cargar
from visualizaciones.edificios.fuentes import DGC, GIPUZKOA
from visualizaciones.edificios.generar import Opciones, periodo, validar
from visualizaciones.edificios.mapa import ETIQUETAS, encuadrar
from .alturas import METODOS, METROS_PLANTA, leer_volumenes
from .camara import Camara
from .escena import COLORES, GRIS, crear
from .lamina import capturar
from .visor import guardar_visor


def generar(
    op: Opciones,
    camara: Camara = Camara(),
    salida: Path | None = None,
    cache: Path = Path(".atlas-cache"),
    directorio_base: Path = Path("salidas/edificios3d"),
    progreso=logging.info,
    preparado=None,
) -> Path:
    validar(op)
    tr = traductor(op.idioma)
    if op.acumulativo:
        raise ValueError("La curva acumulada está disponible en la vista 2D.")
    progreso(tr("Localizando el municipio y obteniendo su inventario de edificios…"))
    datos, inv = preparado if preparado else (adquirir(op.ciudad, cache), None)
    if inv is None:
        inv = cargar(datos)
    vista = encuadrar(inv, op.centro, op.ancho_km)
    inicio, fin = periodo(vista, op, datos.edicion)
    ids = set(vista.ids[vista.anios <= fin])
    progreso(tr("Preparando alturas, cubiertas y fachadas…"))
    entorno = encuadrar(inv, op.centro, 1.8 * op.ancho_km) if op.ancho_km else vista
    huellas = {
        i: g
        for i, g, a in zip(entorno.ids, entorno.geometria, entorno.anios)
        if a <= fin
    }
    volumenes = leer_volumenes(datos, huellas, inv.epsg)
    con_altura = len(ids.intersection(volumenes.alturas))
    if not con_altura:
        raise ValueError(
            "Ningún edificio fechado de esta zona y periodo tiene altura o plantas utilizables. Amplía el encuadre o elige la vista 2D."
        )
    metodo = METODOS[datos.fuente]
    nombre = (
        datos.municipio.nombre.title()
        if datos.fuente == DGC
        else datos.municipio.nombre
    )
    escena = crear(entorno, volumenes, fin, ids)
    escena = replace(escena, ancho=vista.limites[2] - vista.limites[0])
    salida = salida or directorio_base / f"{clave(nombre)}-{datos.municipio.codigo}"
    pasos = pasos_animados(op.segundos, op.fps)

    def escribir(carpeta):
        guardar_visor(
            carpeta,
            escena,
            vista,
            nombre,
            datos,
            inicio,
            fin,
            op.idioma,
            tr,
            metodo,
            camara,
        )
        progreso(tr("Renderizando el recorrido de cámara y el vídeo…"))
        with capturar(carpeta / "escena.html", tr) as dibujar:
            secuencia(
                carpeta,
                dibujar(1),
                lambda i: dibujar(i / (pasos - 1)),
                0,
                pasos - 1,
                op.segundos,
                op.fps,
                intro_portada=False,
            )
        lectura = tr(
            "Cada edificio aparece en su año registrado. Se representan las huellas y alturas de la edición actual sobre un plano horizontal. Los edificios demolidos antes de la edición quedan fuera."
        )
        faltantes = tr(
            "Las huellas fechadas sin altura se dibujan en gris a ras de suelo."
        )
        tecnica = (
            tr("Altura media publicada en metros para cada huella.")
            if datos.fuente == GIPUZKOA
            else (
                tr(
                    "Cada parte conserva su huella y sus retranqueos. Su altura se estima a 3 m por planta sobre rasante."
                )
                if datos.fuente == DGC
                else tr(
                    "Se estima la altura a partir de las plantas sobre rasante de cada edificio, a 3 m por planta."
                )
            )
        )
        detalle = tr(
            "La iluminación y la textura de las fachadas son recursos gráficos. El entorno en gris oscuro sitúa el encuadre y queda fuera del recuento."
        )
        meta = {
            "motor": "Three.js r180 · WebGL 2",
            "representacion": detalle,
            "partes_con_altura": sum(len(volumenes.partes.get(i, ())) for i in ids),
            "nombre": nombre,
            "idioma": op.idioma,
            "municipio": asdict(datos.municipio),
            "opciones": asdict(op),
            "desde": inicio,
            "hasta": fin,
            "fps": op.fps,
            "segundos": op.segundos,
            "pixeles": TAM,
            "camara": asdict(camara),
            "proyeccion_camara": "perspectiva",
            "crs": f"EPSG:{inv.epsg}",
            "bbox_m": vista.limites,
            "centro_lonlat": vista.centro_geo,
            "fuente": datos.fuente.nombre,
            "credito": datos.fuente.credito,
            "licencia": datos.fuente.licencia,
            "catalogo": datos.fuente.catalogo,
            "archivo_url": datos.url,
            "archivo_sha256": datos.sha256,
            "edicion": datos.edicion,
            "descarga_utc": datos.descargado,
            "campo_temporal": datos.fuente.campo,
            "fecha": tr(datos.fuente.fecha),
            "interpretacion": lectura,
            "altura": {
                "metodo": tr(metodo),
                "descripcion": tecnica,
                "campo": "AVERAGE_HEIGHT"
                if datos.fuente == GIPUZKOA
                else "numberOfFloorsAboveGround",
                "metros_por_planta": None
                if datos.fuente == GIPUZKOA
                else METROS_PLANTA,
                "con_altura_hasta_fin": con_altura,
                "sin_altura_hasta_fin": len(ids) - con_altura,
            },
            "encuadre_por_anio": dict(sorted(Counter(map(int, vista.anios)).items())),
            "encuadre_sin_anio": vista.sin_fecha,
            "recuento_al_final": len(ids),
            "leyenda": dict(zip(map(tr, ETIQUETAS), COLORES))
            | {tr("Sin altura"): GRIS},
        }
        (carpeta / "datos.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        caption = (
            f"{nombre} · {inicio}–{fin}\n{tr('Edificios por año de construcción')} · 3D\n\n"
            f"{lectura} {tr(datos.fuente.fecha)}.\n\n{tecnica} {faltantes} {detalle}\n\n"
            f"{datos.fuente.credito} · {datos.edicion[:10]}\n{datos.fuente.catalogo}\n"
        )
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")

    return guardar_edicion(salida, escribir)
