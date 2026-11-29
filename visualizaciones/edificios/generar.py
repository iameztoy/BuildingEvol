"""Exportación de vídeo, portada y procedencia en un único directorio."""
from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from collections.abc import Callable
from PIL import Image, ImageDraw
from pyproj import Transformer

from atlas.paletas import ATLAS, PREDETERMINADA, Paleta, obtener_paleta
from atlas.formato import dimensiones, en_columnas
from atlas.idiomas import traductor, validar_idioma
from atlas.camara import CamaraPlana, PAUSA_MUNICIPAL, SEGUNDOS_CENITAL, ZOOM_MUNICIPAL
from atlas.exportacion import FPS, ObservadorVideo, guardar_edicion, pasos_animados, secuencia, validar_fps
import numpy as np

from .cartografia import BASE_INICIAL, CREDITO, validar_base
from .catalogo import Descarga, adquirir, clave
from .fuentes import DGC, GIPUZKOA, NYC, Fuente
from .edificios import Inventario, cargar
from .municipal import rectangulo_relativo, vistas_municipales
from .mapa import ETIQUETAS, MAP_Y, MAP_H, W, Lamina, Plano, Vista, anio_parcial, cargar_fondo_plano, cifra, encuadrar, limites_del_plano, pie_mapa, serie_acumulada
from .superpuesto import DISENO_INICIAL, Superposicion, validar_diseno
from .mapa import validar_ambito, vista_recuento


@dataclass(frozen=True)
class Opciones:
    ciudad: str
    desde: int | None = None
    hasta: int | None = None
    segundos: int = 18
    centro: tuple[float, float] | None = None
    ancho_km: float | None = None
    fps: int = FPS
    acumulativo: bool = False
    idioma: str = "es"
    orientacion: str = "vertical"
    paleta: str = PREDETERMINADA
    mapa_base: str = BASE_INICIAL
    ambito: str = "municipio"


def validar(op: Opciones) -> None:
    validar_idioma(op.idioma)
    validar_fps(op.fps)
    obtener_paleta(op.paleta)
    validar_base(op.mapa_base)
    validar_ambito(op.ambito)
    dimensiones(op.orientacion)
    if type(op.acumulativo) is not bool:
        raise ValueError("La opción del gráfico acumulado debe ser verdadera o falsa.")
    if not op.ciudad.strip():
        raise ValueError("Escribe un nombre o un código catastral.")
    if not 5 <= op.segundos <= 120:
        raise ValueError("La duración debe estar entre 5 y 120 segundos.")
    if (op.centro is None) != (op.ancho_km is None):
        raise ValueError("Indica tanto --centro LON LAT como --ancho-km.")
    if op.ancho_km is not None and not 0.05 <= op.ancho_km <= 500:
        raise ValueError("La anchura debe estar entre 0,05 y 500 km.")
    if op.centro and not (-180 <= op.centro[0] <= 180 and -85 <= op.centro[1] <= 85):
        raise ValueError("Centro geográfico inválido.")
    for anio in (op.desde, op.hasta):
        if anio is not None and not 1 <= anio <= 9999:
            raise ValueError("Indica años entre 1 y 9999.")


def periodo(vista: Vista, op: Opciones, edicion: str) -> tuple[int, int]:
    fin = op.hasta if op.hasta is not None else int(vista.anios[-1])
    disponibles = vista.anios[vista.anios <= fin]
    if not disponibles.size:
        raise ValueError("No hay edificios fechados antes del final solicitado.")
    inicio = op.desde if op.desde is not None else max(1, int(np.quantile(disponibles, 0.01)) // 10 * 10)
    if inicio > fin or fin > int(edicion[:4]):
        raise ValueError(f"El periodo debe ser ascendente y terminar como máximo en {edicion[:4]}.")
    return inicio, fin


def exportar_video(destino: Path, vista: Vista, nombre: str, edicion: str, inicio: int, fin: int, segundos: int, fps: int = FPS, origen: Fuente = DGC,
                   acumulados: list[int] | None = None, idioma: str = "es", orientacion: str = "vertical", paleta: Paleta = ATLAS,
                   al_avanzar: ObservadorVideo | None = None, camara: CamaraPlana = CamaraPlana(),
                   seleccion: Vista | None = None, diseno: str = DISENO_INICIAL, censo: Vista | None = None) -> None:
    superpuesto = validar_diseno(diseno) == "superpuesto"
    tam = dimensiones(orientacion) if superpuesto else (W, MAP_H)
    datos = vista, nombre, edicion, inicio, fin, origen, acumulados, idioma, paleta
    censo = censo or vista
    lamina = Superposicion(*datos, orientacion, censo=censo) if superpuesto else Lamina(*datos, censo=censo)
    inicial, final = camara.extremos()
    completa = (0, 0, 1, 1)
    geograficas = Transformer.from_crs(vista.inventario.epsg, 4326, always_xy=True)

    def componer(plano, anio, ventana, portada=False, mapa=None):
        mapa = plano.avanzar(anio, ventana) if mapa is None else mapa
        if superpuesto:
            return lamina.componer(mapa, anio, portada=portada, metros_pixel=(ventana[2] - ventana[0]) / plano.escala)
        imagen = lamina.componer(mapa, anio, portada=portada)
        if ventana != completa or plano.vista is not vista:
            x0, y0, x1, y1 = plano.vista.limites
            izq, sup, der, inf = ventana
            centro = geograficas.transform(x0 + (izq + der)/2*(x1-x0), y1 - (sup + inf)/2*(y1-y0))
            pie_mapa(ImageDraw.Draw(imagen), plano.vista, paleta, idioma, 1 / (der - izq), centro)
        if orientacion == "horizontal":
            return en_columnas(imagen, MAP_Y, MAP_Y + MAP_H + 71, fondo_principal=paleta.fondo_mapa)
        return imagen

    general = Plano(vista, paleta, tam, censo=censo if superpuesto else None)
    portada = componer(general, fin, completa if camara.cierre_cenital else final, portada=True)
    plano = Plano(seleccion if seleccion is not None else vista, paleta, tam, censo=censo if superpuesto else None)
    if not camara.animada:
        secuencia(destino, portada, lambda anio: componer(plano, anio, inicial), inicio, fin, segundos, fps=fps, al_avanzar=al_avanzar)
        return
    pasos = pasos_animados(segundos, fps)
    cierre = camara.segundos_cierre * fps
    if seleccion is not None:
        barrio = rectangulo_relativo(seleccion.limites, vista.limites)
        barrio_imagen = rectangulo_relativo(plano.limites, general.limites)
        detalle_final = None

    def segundo_zoom(t):
        nonlocal detalle_final
        k = t*t*(3-2*t)
        inicial = barrio[2]-barrio[0]
        lado = inicial ** (1-k)
        pan = (lado-inicial)/(1-inicial)
        cx = (1-pan)*(barrio[0]+barrio[2])/2 + pan/2
        cy = (1-pan)*(barrio[1]+barrio[3])/2 + pan/2
        ventana = (cx-lado/2, cy-lado/2, cx+lado/2, cy+lado/2)
        mapa = general.avanzar(fin, ventana)
        # Conservar el detalle del barrio mientras entra la cartografía de menor escala.
        izq, sup, _, _ = general.ventana_imagen(ventana)
        caja = (
            round((barrio_imagen[0]-izq)/lado*mapa.width), round((barrio_imagen[1]-sup)/lado*mapa.height),
            round((barrio_imagen[2]-izq)/lado*mapa.width), round((barrio_imagen[3]-sup)/lado*mapa.height))
        a, b, c, d = caja
        if c>a and d>b and k<1:
            if detalle_final is None:
                detalle_final = plano.avanzar(fin)
            parche = detalle_final.resize((c-a, d-b), Image.Resampling.LANCZOS)
            mapa.paste(Image.blend(mapa.crop(caja), parche, 1-k), (a,b))
        return componer(general, fin, ventana, mapa=mapa)

    def fotograma(i):
        if i < pasos:
            t, a, b = i / (pasos - 1), inicial, final
            anio = inicio + (fin - inicio) * i // (pasos - 1)
        else:
            tiempo = (i - pasos + 1) / fps
            if seleccion is not None and tiempo > SEGUNDOS_CENITAL + PAUSA_MUNICIPAL:
                return segundo_zoom(min(1, (tiempo-SEGUNDOS_CENITAL-PAUSA_MUNICIPAL)/ZOOM_MUNICIPAL))
            t, a, b = min(1, tiempo / SEGUNDOS_CENITAL), final, completa
            anio = fin
        k = t * t * (3 - 2 * t)
        ventana = tuple((1-k)*u + k*v for u, v in zip(a, b))
        return componer(plano, anio, ventana)

    secuencia(destino, portada, fotograma, 0, pasos + cierre - 1, segundos, fps=fps, intro_portada=False,
              segundos_extra=camara.segundos_cierre, al_avanzar=al_avanzar)


def generar(op: Opciones, salida: Path | None = None, cache: Path = Path(".atlas-cache"),
            directorio_base: Path = Path("salidas"), progreso: Callable[[str], None] = logging.info,
            preparado: tuple[Descarga, Inventario] | None = None, *, al_avanzar: ObservadorVideo | None = None,
            camara: CamaraPlana = CamaraPlana(), diseno: str = DISENO_INICIAL) -> Path:
    validar(op)
    validar_diseno(diseno)
    tr = traductor(op.idioma)
    paleta = obtener_paleta(op.paleta)
    progreso(tr("Localizando el municipio y obteniendo su inventario de edificios…"))
    datos = preparado[0] if preparado else adquirir(op.ciudad, cache)
    origen = datos.fuente
    nombre = datos.municipio.nombre.title() if origen == DGC else datos.municipio.nombre
    if origen == DGC and clave(op.ciudad) == clave(nombre) and not op.ciudad.isupper() and not op.ciudad.islower():
        nombre = op.ciudad.strip()
    progreso(tr("Leyendo las huellas y comprobando los años de construcción…"))
    inv = preparado[1] if preparado else cargar(datos)
    vista = encuadrar(inv, op.centro, op.ancho_km, permitir_vacia=camara.cierre_municipal)
    tam = dimensiones(op.orientacion) if diseno == "superpuesto" else (W, MAP_H)
    seleccion = None
    if camara.cierre_municipal:
        seleccion, vista, limite_municipal = vistas_municipales(datos, vista, cache)
        seleccion.fondo = cargar_fondo_plano(seleccion, op.mapa_base, cache, tam)
    censo = vista_recuento(vista, op.ambito)
    inicio, fin = periodo(censo, op, datos.edicion)
    if op.mapa_base != "clasico":
        progreso(tr("Cargando la hidrografía del encuadre…"))
    vista.fondo = cargar_fondo_plano(vista, op.mapa_base, cache, tam)
    totales = serie_acumulada(censo.anios, inicio, fin) if op.acumulativo else None
    acumulado = int(censo.anios.searchsorted(fin, side="right"))
    inicio_n = int(censo.anios.searchsorted(inicio, side="right"))
    salida = salida or directorio_base / f"{clave(nombre)}-{datos.municipio.codigo}"
    def escribir(carpeta: Path) -> None:
        progreso(tr("Dibujando los edificios y codificando el vídeo…"))
        exportar_video(carpeta, vista, nombre, datos.edicion, inicio, fin, op.segundos, fps=op.fps, origen=origen, acumulados=totales, idioma=op.idioma, orientacion=op.orientacion, paleta=paleta, al_avanzar=al_avanzar, camara=camara, seleccion=seleccion, diseno=diseno, censo=censo)
        anual = {str(a): n for a, n in sorted(Counter(map(int, vista.anios)).items())}
        meta = {
            "nombre": nombre, "idioma": op.idioma, "diseno": diseno,
            "municipio": asdict(datos.municipio), "opciones": asdict(op),
            "fuente": origen.nombre, "credito": origen.credito, "catalogo": origen.catalogo,
            "licencia": origen.licencia, "archivo_url": datos.url, "archivo_sha256": datos.sha256,
            "edicion": datos.edicion, "descarga_utc": datos.descargado,
            "capa": "GFA_DSET_BU" if origen == GIPUZKOA else "BUILDING" if origen == NYC else "Building",
            "campo_temporal": origen.campo,
            "interpretacion": tr("Huellas actuales. {fecha}. Las demoliciones anteriores a la edición quedan fuera.").format(fecha=tr(origen.fecha)),
            "crs": f"EPSG:{inv.epsg}", "bbox_m": vista.limites, "centro_lonlat": vista.centro_geo,
            "encuadre": tr("detalle" if vista.detalle else "municipio completo"),
            "control_municipal": inv.control,
            "encuadre_fechados": len(vista.anios), "encuadre_sin_anio": vista.sin_fecha,
            "encuadre_por_anio": anual, "recuento_al_inicio": inicio_n, "recuento_al_final": acumulado,
            "ambito_recuento": "seleccion" if censo.detalle else "municipio_completo",
            "bbox_recuento_m": censo.limites, "recuento_sin_anio": censo.sin_fecha,
            "recuento_por_anio": dict(sorted(Counter(map(int, censo.anios)).items())),
            "desde": inicio, "hasta": fin, "segundos": op.segundos + camara.segundos_cierre, "fps": op.fps, "pixeles": dimensiones(op.orientacion), "orientacion": op.orientacion,
            "camara": asdict(camara), "segundos_cierre_cenital": camara.segundos_cierre,
            "mapa_base": op.mapa_base, "hidrografia": vista.fondo.ficha() if vista.fondo else None,
            "paleta": op.paleta, "leyenda": dict(zip(map(tr, ETIQUETAS), paleta.epocas)),
        }
        nota_curva = ""
        if diseno == "superpuesto":
            meta["bbox_plano_completo_m"] = limites_del_plano(vista.limites, dimensiones(op.orientacion))
        if seleccion is not None:
            meta.update(ambito_recuento="municipio_completo", bbox_seleccion_m=seleccion.limites, limite_municipal=limite_municipal,
                        segundos_cierre_cenital=SEGUNDOS_CENITAL, pausa_entre_cierres_s=PAUSA_MUNICIPAL,
                        segundos_zoom_municipal=ZOOM_MUNICIPAL)
        if totales is not None:
            meta["acumulado_por_anio"] = dict(zip(range(inicio, fin + 1), totales))
            meta["recuento_anterior_al_periodo"] = int(censo.anios.searchsorted(inicio))
            nota_curva = tr("La línea suma los edificios actuales fechados hasta cada año. En los tramos más planos hay menos edificios con fecha de construcción en esos años. Cada edificio cuenta una vez, sea cual sea su uso o su número de viviendas.") + "\n\n"
            if anio_parcial(fin, datos.edicion):
                nota_curva += tr("El último año es parcial. La edición es del {fecha}.").format(fecha=datos.edicion[:10]) + "\n\n"
        if origen not in (GIPUZKOA, NYC):
            meta.update(zip_url=datos.url, zip_sha256=datos.sha256, edicion_atom=datos.edicion)
        (carpeta / "datos.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ambito = tr("este encuadre de" if censo.detalle else "el distrito de" if inv.distrito else "el municipio de")
        introduccion = tr("¿Cuándo se construyeron los edificios que hoy ves en {nombre}?").format(nombre=nombre)
        lectura = tr("En {ambito} {nombre}, {n} edificios actuales están fechados hasta {inicio} y {total} hasta {fin}. Cada color corresponde a una época.").format(
            ambito=ambito, nombre=nombre, inicio=inicio, fin=fin,
            n=cifra(inicio_n, op.idioma), total=cifra(acumulado, op.idioma))
        cobertura = tr("El plano usa las huellas del inventario actual. Los edificios desaparecidos antes de esa edición quedan fuera, y algunas fechas del inventario son aproximadas. Huellas sin año utilizable en el ámbito estadístico: {n}.").format(n=cifra(censo.sin_fecha, op.idioma))
        credito = tr("Elaboración de Atlas urbano con datos de {fuente} ({producto}, {fecha}).").format(
            fuente=origen.credito, producto=origen.producto, fecha=datos.edicion[:10])
        caption = f"{introduccion}\n\n{lectura}\n\n{nota_curva}{tr(origen.fecha)}. {cobertura}\n\n{credito}\n{origen.catalogo}\n"
        if diseno == "superpuesto" and censo.detalle:
            caption += tr("Las huellas atenuadas fuera del área seleccionada sirven de referencia y quedan fuera de los recuentos.") + "\n"
        if vista.fondo:
            caption += f"{tr('Hidrografía actual')} · {CREDITO} · https://www.openstreetmap.org/copyright\n"
        if seleccion is not None and limite_municipal.get("url"):
            caption += f"{limite_municipal['fuente']} · {limite_municipal['url']}\n"
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")
    return guardar_edicion(salida, escribir)
