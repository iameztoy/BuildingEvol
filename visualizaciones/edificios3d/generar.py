"""Generación de vídeo y escena 3D interactiva para el mismo encuadre."""

import json
import logging
from collections import Counter
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import shapely

from atlas.paletas import obtener_paleta
from atlas.camara import AMPLIACION_CENITAL, PAUSA_MUNICIPAL, SEGUNDOS_CENITAL, ZOOM_FINAL_MIN, ZOOM_MUNICIPAL
from atlas.formato import dimensiones
from atlas.exportacion import ObservadorVideo, guardar_edicion, pasos_animados, secuencia
from atlas.idiomas import traductor
from atlas.red import clave
from atlas.terreno import ATRIBUCION, Terreno, cargar_terreno
from visualizaciones.edificios.cartografia import CREDITO, cargar_fondo, nivelar_mar
from visualizaciones.edificios.catalogo import Descarga, adquirir
from visualizaciones.edificios.edificios import Inventario, cargar
from visualizaciones.edificios.fuentes import DGC, GIPUZKOA, NYC
from visualizaciones.edificios.generar import Opciones, periodo, validar
from visualizaciones.edificios.municipal import vistas_municipales
from visualizaciones.edificios.mapa import (
    MAP_H, W,
    ETIQUETAS,
    Vista,
    encuadrar,
    encuadrar_limites,
    limites_del_plano,
    serie_acumulada,
    vista_recuento,
)
from .alturas import METODOS, METROS_PLANTA, Volumenes, leer_volumenes
from .camara import Camara, leer_camara
from .escena import Escena, crear
from .bloques import EscenaPorBloques, crear_bloques
from .lamina import capturar
from .visor import Atmosfera, TONO_INICIAL, guardar_visor, validar_tono

# La ficha conserva esta clave para reconocer también las ediciones anteriores.
REVISION_COLOR = 4


def vista_cenital(inv: Inventario, centro: tuple[float, float] | None, ancho_km: float,
                 *, orientacion: str = "vertical", permitir_vacia: bool = False) -> Vista:
    """Área común de la selección en el estudio, el mapa de cierre y las series."""
    ancho, alto = dimensiones(orientacion)
    aspecto = ancho / alto
    ancho_final = AMPLIACION_CENITAL * ancho_km * max(1, aspecto * MAP_H / W)
    return encuadrar(inv, centro, ancho_final, aspecto=aspecto, permitir_vacia=permitir_vacia)


def recortar_cierre(base, final, aspecto, *, municipal=False, permitir_vacia=False):
    """Aplica el rectángulo exportado al censo y conserva el ámbito municipal cuando cabe completo."""
    if final is None:
        return base
    rect = final.limites(base.limites, aspecto, municipal)
    caja = shapely.box(*rect)
    if permitir_vacia and not caja.intersects(shapely.box(*shapely.total_bounds(base.inventario.geometrias))):
        raise ValueError("No hay edificios fechados en el encuadre.")
    if municipal and (final.aumento is None or caja.covers(shapely.box(*base.limites))):
        return base
    return encuadrar_limites(base.inventario, rect, huellas_completas=True, permitir_vacia=permitir_vacia)


def cierre_local(inv, op, final, *, permitir_vacia=False):
    w, h = dimensiones(op.orientacion)
    base = (vista_cenital(inv, op.centro, op.ancho_km, orientacion=op.orientacion, permitir_vacia=permitir_vacia or final is not None)
            if op.ancho_km else encuadrar(inv, None, None, aspecto=w/h))
    return recortar_cierre(base, final, w/h, permitir_vacia=permitir_vacia), base.limites


@dataclass
class Preparacion:
    datos: Descarga
    vista: Vista
    censo: Vista
    escena: Escena | EscenaPorBloques
    nombre: str
    inicio: int
    fin: int
    con_altura: int
    partes: int
    edificios_entorno: int
    seleccion: Vista
    terreno: Terreno | None
    limite_municipal: dict | None
    tono_terreno: str
    base_cierre: tuple | None
    navegacion: tuple | None
    radio_fondo: float

    def visor(self, carpeta, op, camara, atmosfera: Atmosfera = Atmosfera(), *, editor=False):
        ancho, alto = dimensiones(op.orientacion)
        guardar_visor(
            carpeta,
            self.escena,
            self.vista,
            self.nombre,
            self.datos,
            self.inicio,
            self.fin,
            op.idioma,
            traductor(op.idioma),
            METODOS[self.datos.fuente],
            camara,
            op.acumulativo,
            obtener_paleta(op.paleta),
            terreno=self.terreno,
            tono_terreno=self.tono_terreno,
            seleccion=self.seleccion,
            base_cierre=self.base_cierre,
            aspecto_salida=ancho / alto,
            navegacion=self.navegacion, radio_fondo=self.radio_fondo,
            atmosfera=atmosfera,
            censo=self.censo, editor=editor,
        )


def preparar(op, cache, progreso=logging.info, preparado=None, *, camara: Camara = Camara(), con_terreno: bool = False,
             tono_terreno: str = TONO_INICIAL, editar_final: bool = False, avance=None):
    validar(op)
    validar_tono(tono_terreno)
    tr = traductor(op.idioma)
    progreso(tr("Localizando el municipio y obteniendo su inventario de edificios…"))
    datos, inv = preparado if preparado else (adquirir(op.ciudad, cache, avance), None)
    if avance:
        avance("inventario")
    if inv is None:
        inv = cargar(datos, avance)
    if avance:
        avance("encuadre")
    seleccion = encuadrar(inv, op.centro, op.ancho_km,
                          permitir_vacia=camara.cierre_cenital and op.ancho_km is not None)
    vista = seleccion
    limite_municipal = None
    radio = 0
    w, h = dimensiones(op.orientacion)
    base_cierre = None
    ciudad = None
    navegacion = None
    cierre_vacio = editar_final or op.ambito == "municipio"
    if camara.cierre_municipal:
        seleccion, ciudad, limite_municipal = vistas_municipales(datos, seleccion, cache)
        base_cierre = ciudad.limites
        vista = recortar_cierre(ciudad, camara.encuadre_final, w/h, municipal=True, permitir_vacia=cierre_vacio)
    elif camara.cierre_cenital:
        vista, base_cierre = cierre_local(inv, op, camara.encuadre_final, permitir_vacia=cierre_vacio)
    x0, y0, x1, y1 = seleccion.limites
    cx, cy = (x0+x1)/2, (y0+y1)/2
    radio_final = 0
    if base_cierre:
        rect = limites_del_plano(base_cierre, (w, h))
        if camara.encuadre_final:
            rect = camara.encuadre_final.limites(base_cierre, w/h, camara.cierre_municipal)
        marcos = [rect]
        if editar_final:
            # Se puede recorrer todo el inventario, también al empezar en un barrio pequeño.
            ciudad = ciudad or encuadrar(inv, None, None)
            a, b, c, d = ciudad.limites
            navegacion = (a-cx, b-cy, c-cx, d-cy)
            oeste, sur, este, norte = limites_del_plano(base_cierre, (w, h))
            ancho, alto = (este-oeste)/ZOOM_FINAL_MIN, (norte-sur)/ZOOM_FINAL_MIN
            marcos.append((a-ancho, b-alto, c+ancho, d+alto))
        radio_final = max(max(cx-a, c-cx, cy-b, d-cy) for a, b, c, d in marcos)
        if camara.cierre_municipal or camara.encuadre_final or editar_final:
            radio = 1.25 * radio_final
    # Durante el arrastre el último año disponible puede pertenecer a otra parte del mapa.
    censo = vista_recuento(vista, op.ambito, ciudad)
    censo_periodo = ciudad if editar_final and ciudad is not None else censo
    inicio, fin = periodo(censo_periodo, op, datos.edicion)
    if op.mapa_base != "clasico":
        if avance:
            avance("agua")
        progreso(tr("Cargando la hidrografía del encuadre…"))
    vista.fondo = cargar_fondo(seleccion, op.mapa_base, cache, perspectiva=True, radio_minimo=radio)
    terreno = None
    if con_terreno:
        if avance:
            avance("terreno")
        progreso(tr("Preparando el relieve del terreno…"))
        terreno = cargar_terreno(seleccion.limites, inv.epsg, cache, ancho_minimo=2*radio)
        nivelar_mar(terreno, cache)
    ids = set(vista.ids[vista.anios <= fin])
    progreso(tr("Preparando alturas, cubiertas y fachadas…"))
    # El entorno da continuidad a la perspectiva durante el recorrido.
    margen = 4 if camara.cierre_cenital else 1.8
    if ciudad is not None:
        entorno = replace(ciudad, limites=seleccion.limites)
    elif (camara.encuadre_final or editar_final) and camara.cierre_cenital:
        if op.ancho_km:
            ancho = max(margen * op.ancho_km, 2*radio_final/1000)
            entorno = encuadrar(inv, seleccion.centro_geo, ancho, aspecto=1, huellas_completas=True, permitir_vacia=cierre_vacio)
        else:
            entorno = encuadrar(inv, None, None)
        entorno = replace(entorno, limites=seleccion.limites)
    else:
        entorno = (encuadrar(inv, op.centro, margen * op.ancho_km, huellas_completas=camara.cierre_cenital, permitir_vacia=cierre_vacio)
                   if op.ancho_km else vista)
    huellas = {
        i: g
        for i, g, a in zip(entorno.ids, entorno.geometria, entorno.anios)
        if a <= fin
    }
    if not huellas and censo.detalle:
        raise ValueError("No hay edificios fechados antes del final solicitado.")
    if avance:
        avance("alturas")
    volumenes = leer_volumenes(datos, huellas, inv.epsg, avance) if huellas else Volumenes()
    con_altura = len(ids.intersection(volumenes.alturas))
    nombre = (
        datos.municipio.nombre.title()
        if datos.fuente == DGC
        else datos.municipio.nombre
    )
    if avance:
        avance("malla")
    construir = crear_bloques if datos.fuente == NYC and len(huellas) > 18000 else crear
    escena = construir(entorno, volumenes, fin, terreno, avance)
    escena = replace(escena, ancho=seleccion.limites[2] - seleccion.limites[0])
    partes = sum(len(volumenes.partes.get(i, ())) for i in ids)
    return Preparacion(
        datos,
        vista,
        censo,
        escena,
        nombre,
        inicio,
        fin,
        con_altura,
        partes,
        len(huellas.keys() - ids) if censo.detalle else 0,
        seleccion,
        terreno,
        limite_municipal,
        tono_terreno,
        base_cierre,
        navegacion, radio,
    )


def generar(
    op: Opciones,
    camara: Camara = Camara(),
    salida: Path | None = None,
    cache: Path = Path(".atlas-cache"),
    directorio_base: Path = Path("salidas/edificios3d"),
    progreso=logging.info,
    preparado=None,
    *, al_avanzar: ObservadorVideo | None = None, con_terreno: bool = False, tono_terreno: str = TONO_INICIAL,
    atmosfera: Atmosfera = Atmosfera(),
) -> Path:
    atmosfera.validar_mapa(op.mapa_base)
    prep = preparar(op, cache, progreso, preparado, camara=camara, con_terreno=con_terreno, tono_terreno=tono_terreno)
    datos, vista, nombre, inicio, fin = (
        prep.datos,
        prep.vista,
        prep.nombre,
        prep.inicio,
        prep.fin,
    )
    censo = prep.censo
    total = int(censo.anios.searchsorted(fin, side="right"))
    metodo = METODOS[datos.fuente]
    tr = traductor(op.idioma)
    salida = salida or directorio_base / f"{clave(nombre)}-{datos.municipio.codigo}"
    pasos = pasos_animados(op.segundos, op.fps)
    pasos_cierre = camara.segundos_cierre * op.fps

    def escribir(carpeta):
        prep.visor(carpeta, op, camara, atmosfera)
        progreso(tr("Renderizando el recorrido de cámara y el vídeo…"))
        with capturar(
            carpeta / "escena.html", tr, dimensiones(op.orientacion)
        ) as dibujar:
            def fotograma(i: int):
                if i < pasos:
                    return dibujar(i / (pasos - 1))
                return dibujar(1 + (i - pasos + 1) / pasos_cierre)

            secuencia(
                carpeta,
                dibujar(2 if pasos_cierre else 1),
                fotograma,
                0,
                pasos + pasos_cierre - 1,
                op.segundos,
                op.fps,
                intro_portada=False, segundos_extra=camara.segundos_cierre, al_avanzar=al_avanzar,
            )
        lectura = tr(
            "Cada edificio aparece en su año registrado. Las huellas actuales se apoyan sobre el mismo relieve durante toda la cronología. Los edificios demolidos antes de la edición quedan fuera."
            if con_terreno else "Cada edificio aparece en su año registrado. Se representan las huellas y alturas de la edición actual sobre un plano horizontal. Los edificios demolidos antes de la edición quedan fuera."
        )
        faltantes = tr(
            "Las huellas fechadas sin altura conservan el color de su época y se dibujan a ras de suelo."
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
            "El contador, el histograma y la curva se refieren al mapa cenital final durante toda la cronología. Cada edificio fechado del municipio cuya huella ocupa superficie en ese mapa cuenta una vez."
            if camara.cierre_cenital else "El color indica el año de construcción. Los gráficos cuentan los edificios del encuadre elegido. La escena incluye también los edificios fechados del entorno. La iluminación y las fachadas son ilustrativas."
        )
        if datos.fuente == NYC:
            tecnica = tr("Altura de la cubierta sobre el suelo publicada en pies por NYC OTI y convertida a metros.")
            lectura += " " + tr("Antes de 2002, muchos años de construcción son aproximados.")
        if not censo.detalle:
            detalle = tr("Los gráficos cuentan los edificios fechados del municipio completo durante toda la cronología.")
        if datos.fuente == NYC and datos.municipio.codigo != "nyc-0" and not censo.detalle:
            detalle = tr("Los gráficos cuentan los edificios fechados de todo el distrito.")
        meta = {
            "motor": "Three.js r180 · WebGL 2",
            "revision_color": REVISION_COLOR,
            "representacion": detalle,
            "partes_con_altura": prep.partes,
            "fechados_entorno_fuera_del_recuento": prep.edificios_entorno,
            "nombre": nombre,
            "idioma": op.idioma,
            "municipio": asdict(datos.municipio),
            "opciones": asdict(op),
            "desde": inicio,
            "hasta": fin,
            "fps": op.fps,
            "segundos": op.segundos + camara.segundos_cierre,
            "segundos_cierre_cenital": camara.segundos_cierre,
            "pixeles": dimensiones(op.orientacion),
            "orientacion": op.orientacion,
            "camara": asdict(camara),
            "atmosfera": asdict(atmosfera),
            "proyeccion_camara": "perspectiva",
            "crs": f"EPSG:{vista.inventario.epsg}",
            "bbox_m": vista.limites,
            "ambito_recuento": ("municipio_completo" if not censo.detalle else
                               "vista_cenital_final" if camara.cierre_cenital else "seleccion"),
            "bbox_recuento_m": censo.limites,
            "recuento_por_anio": dict(sorted(Counter(map(int, censo.anios)).items())),
            "recuento_sin_anio": censo.sin_fecha,
            "bbox_seleccion_m": prep.seleccion.limites,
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
                "campo": "HEIGHT_ROOF" if datos.fuente == NYC else "AVERAGE_HEIGHT"
                if datos.fuente == GIPUZKOA
                else "numberOfFloorsAboveGround",
                "metros_por_planta": None
                if datos.fuente in (GIPUZKOA, NYC)
                else METROS_PLANTA,
                "con_altura_hasta_fin": prep.con_altura,
                "sin_altura_hasta_fin": int(vista.anios.searchsorted(fin, side="right")) - prep.con_altura,
                "ambito": "encuadre_cartografico",
            },
            "encuadre_por_anio": dict(sorted(Counter(map(int, vista.anios)).items())),
            "encuadre_sin_anio": vista.sin_fecha,
            "recuento_al_final": total,
            "mapa_base": op.mapa_base,
            "hidrografia": vista.fondo.ficha() if vista.fondo else None,
            "paleta": op.paleta,
            "leyenda": dict(zip(map(tr, ETIQUETAS), obtener_paleta(op.paleta).epocas)),
        }
        if camara.cierre_cenital:
            meta["ancho_cenital_km"] = (vista.limites[2] - vista.limites[0]) / 1000 if vista.detalle else None
            meta["proyeccion_cierre"] = "ortografica"
            meta["composicion_cierre"] = "fotograma_completo"
            tam = dimensiones(op.orientacion)
            meta["bbox_camara_final_m"] = (camara.encuadre_final.limites(prep.base_cierre, tam[0]/tam[1], camara.cierre_municipal)
                                           if camara.encuadre_final else limites_del_plano(prep.base_cierre, tam))
        if camara.cierre_municipal:
            meta.update(limite_municipal=prep.limite_municipal,
                        segundos_cierre_cenital=SEGUNDOS_CENITAL, pausa_entre_cierres_s=PAUSA_MUNICIPAL,
                        segundos_zoom_municipal=ZOOM_MUNICIPAL)
        if prep.terreno is not None:
            meta["terreno"] = {**prep.terreno.ficha(), "tono": tono_terreno}
        if op.acumulativo:
            meta["acumulado_por_anio"] = dict(
                zip(range(inicio, fin + 1), serie_acumulada(censo.anios, inicio, fin))
            )
            meta["recuento_anterior_al_periodo"] = int(censo.anios.searchsorted(inicio))
        (carpeta / "datos.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        caption = (
            f"{nombre} · {inicio}–{fin}\n{tr('Edificios por año de construcción')} · 3D\n\n"
            f"{lectura} {tr(datos.fuente.fecha)}.\n\n{tecnica} {faltantes} {detalle}\n\n"
            f"{datos.fuente.credito} · {datos.edicion[:10]}\n{datos.fuente.catalogo}\n"
        )
        if vista.fondo:
            caption += f"{tr('Hidrografía actual')} · {CREDITO} · https://www.openstreetmap.org/copyright\n"
        if con_terreno:
            caption += f"{tr('Relieve del terreno')} · Mapzen Terrain Tiles · {ATRIBUCION}\n"
        if prep.limite_municipal and prep.limite_municipal.get("url"):
            caption += f"{prep.limite_municipal['fuente']} · {prep.limite_municipal['url']}\n"
        (carpeta / "publicacion.txt").write_text(caption, encoding="utf-8")

    return guardar_edicion(salida, escribir)


def reeditar(carpeta: Path, cache: Path, progreso=logging.info, *, paleta: str | None = None, mapa_base: str | None = None,
             tono_terreno: str | None = None, atmosfera: Atmosfera | None = None, ambito: str | None = None,
             al_avanzar: ObservadorVideo | None = None) -> Path:
    """Genera una copia con el estilo actual y los parámetros guardados del vídeo."""
    meta = json.loads((carpeta / "datos.json").read_text(encoding="utf-8"))
    op = Opciones(**({"ambito": "encuadre"} | meta["opciones"]))
    # Un periodo que se eligió en automático ya tiene extremos concretos en el MP4.
    op = replace(op, desde=meta["desde"], hasta=meta["hasta"], paleta=paleta or op.paleta,
                 mapa_base=mapa_base or op.mapa_base, ambito=ambito if ambito is not None else op.ambito)
    return generar(
        op,
        leer_camara(meta["camara"]),
        cache=cache,
        directorio_base=carpeta.parent,
        progreso=progreso, al_avanzar=al_avanzar, con_terreno=bool(meta.get("terreno")),
        atmosfera=atmosfera if atmosfera is not None else Atmosfera.leer(meta.get("atmosfera", {})),
        tono_terreno=tono_terreno or (meta.get("terreno") or {}).get("tono") or
                     ("mineral" if meta.get("mapa_base") == "mineral" else TONO_INICIAL),
    )
