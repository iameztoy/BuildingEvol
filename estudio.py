"""Estudio local de Atlas urbano. Ejecutar con python estudio.py."""

import argparse
import hashlib
import secrets
import webbrowser
from collections import OrderedDict
from dataclasses import dataclass
import json
import logging
import mimetypes
import re
import sqlite3
import threading
import xml.etree.ElementTree as ET
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import unquote, urlsplit

import requests

from atlas.camara import Camara, leer_camara, PAUSA_MUNICIPAL, SEGUNDOS_CENITAL, ZOOM_MUNICIPAL
from atlas.exportacion import FPS, FPS_MIN, FPS_MAX, AvanceVideo, validar_fps
from atlas.formato import dimensiones
from atlas.paletas import PALETAS, PREDETERMINADA, obtener_paleta
from atlas.idiomas import INGLES, mensaje_error, traductor, validar_idioma
from visualizaciones.clima.generar import validar_estilo
from visualizaciones.clima.paletas import PALETAS_TERMICAS, PREDETERMINADA as TERMICA_INICIAL, obtener_paleta_termica
from visualizaciones.edificios.cartografia import BASE_INICIAL, BASES, CREDITO, cargar_fondo, validar_base
from visualizaciones.edificios.fuentes import NYC
from visualizaciones.edificios.catalogo import adquirir, prever_archivo
from atlas.red import guardar_atomico
from visualizaciones.edificios.generar import Opciones, generar, periodo
from visualizaciones.edificios.superpuesto import DISENO_INICIAL, validar_diseno
from visualizaciones.edificios.mapa import ETIQUETAS, MAP_H, W, cargar_fondo_plano, encuadrar, encuadrar_limites, limites_del_plano, validar_ambito, vista_recuento
from visualizaciones.edificios.municipal import vistas_municipales, rectangulo_relativo
from visualizaciones.edificios.referencia import Referencia, Zona, inventario, miniatura, preparar, vista_zona
from visualizaciones.edificios3d.generar import cierre_local, preparar as preparar_3d, recortar_cierre, reeditar, vista_cenital
from visualizaciones.edificios3d.visor import Atmosfera, TONO_INICIAL, validar_tono
from visualizaciones.registro import APLICACIONES, CACHE, RAIZ, SALIDAS, Aplicacion

PUBLICABLES = {"timelapse.mp4", "portada.jpg", "datos.json", "publicacion.txt"}
OCUPADO = threading.Lock()


REFERENCIAS: OrderedDict[str, Referencia] = OrderedDict()
MAPA_OCUPADO = threading.Lock()
TRABAJOS = OrderedDict()
ESTADO = threading.Lock()


@dataclass(frozen=True)
class ReferenciaCierre(Referencia):
    ajustes: tuple
    total_municipal: tuple[int, int] | None = None


def guardar_referencia(ref):
    ident = secrets.token_hex(12)
    with ESTADO:
        if len(REFERENCIAS) >= 16:
            REFERENCIAS.popitem(last=False)
        REFERENCIAS[ident] = ref
    return ident


def zona_solicitada(ciudad: str, seleccion: dict) -> Zona:
    if not isinstance(seleccion, dict) or not isinstance(seleccion.get("referencia"), str):
        raise ValueError("Vuelve a elegir la zona en el mapa.")
    with ESTADO:
        ref = REFERENCIAS.get(seleccion["referencia"])
    if not ref or ref.consulta != ciudad:
        raise ValueError("La referencia del municipio ha cambiado. Abre el mapa y elige la zona de nuevo.")
    return ref.zona(seleccion)


def ejecutar_trabajo(ident: str, app: Aplicacion, ciudad: str, fechas: list, fps: int,
                     zona: Zona | None = None, acumulativo: bool = False, estilo: str | None = None,
                     idioma: str = "es", camara: Camara | None = None, orientacion: str = "vertical",
                     anterior: Path | None = None, paleta: str | None = None, mapa_base: str | None = None,
                     con_terreno: bool = False, tono_terreno: str | None = None, diseno: str = DISENO_INICIAL,
                     atmosfera: Atmosfera | None = None, ambito: str | None = None) -> None:
    def actualizar(**campos):
        with ESTADO:
            trabajo = TRABAJOS[ident]
            if "estado" in campos:
                campos["transcurridoSegundos"] = int(monotonic() - trabajo.pop("_inicio"))
            trabajo.update(campos)

    def al_avanzar(avance: AvanceVideo):
        campos = dict(fotogramas=avance.enviados, totalFotogramas=avance.total,
                      restanteSegundos=avance.segundos_restantes, fase="renderizado")
        if avance.enviados == avance.total:
            campos.update(fase="finalizacion", mensaje=traductor(idioma)("Comprobando el vídeo y guardando los archivos…"))
        actualizar(**campos)

    try:
        opciones = {"zona": zona} if zona else {}
        opciones["idioma"] = idioma
        opciones["orientacion"] = orientacion
        if paleta is not None:
            opciones["paleta"] = paleta
        if app.id in ("edificios", "edificios3d"):
            opciones["mapa_base"] = mapa_base or BASE_INICIAL
            opciones["ambito"] = ambito or "municipio"
        if app.id == "edificios":
            opciones["diseno"] = diseno
        if camara is not None:
            opciones["camara"] = camara
        if con_terreno:
            opciones["con_terreno"] = True
            opciones["tono_terreno"] = tono_terreno or TONO_INICIAL
        if atmosfera is not None:
            opciones["atmosfera"] = atmosfera
        if acumulativo:
            opciones["acumulativo"] = True
        if estilo is not None:
            opciones["estilo"] = estilo
        def progreso(mensaje):
            actualizar(mensaje=mensaje)
        if anterior is not None:
            ruta = reeditar(anterior, CACHE, progreso, paleta=paleta, mapa_base=mapa_base,
                            tono_terreno=tono_terreno, atmosfera=atmosfera, ambito=ambito, al_avanzar=al_avanzar)
        else:
            ruta = app.ejecutar(ciudad, *fechas, progreso, fps, al_avanzar=al_avanzar, **opciones)
        actualizar(estado="listo", fase="listo", restanteSegundos=None, resultado=app.edicion(ruta))
    except Exception as exc:
        logging.exception("No se ha podido terminar la edición de %s", app.id)
        actualizar(estado="error", fase="error", restanteSegundos=None,
                   mensaje=mensaje_error(str(exc) or "La generación se ha interrumpido.", idioma))
    finally:
        OCUPADO.release()


class Estudio(BaseHTTPRequestHandler):
    def respuesta_json(self, codigo: int, objeto: dict) -> None:
        cuerpo = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def servir_previa(self, op, camara, zona, terreno, tono, atmosfera, final, ajustes, reloj):
        """Entrega eventos pequeños mientras prepara la escena. El cliente antiguo recibe su JSON habitual."""
        flujo = self.headers.get("Accept") == "application/x-ndjson"
        ultima_fase, ultimo_aviso, inicio_local = None, 0, None
        turno = False

        def emitir(evento):
            self.wfile.write((json.dumps(evento, ensure_ascii=False) + "\n").encode("utf-8"))
            self.wfile.flush()

        def avance(fase, hechos=0, total=None):
            nonlocal ultima_fase, ultimo_aviso, inicio_local
            ahora = monotonic()
            if fase == "inventario" and inicio_local is None:
                inicio_local = ahora
            if fase != ultima_fase or ahora - ultimo_aviso >= 0.45 or (total and hechos == total):
                emitir(dict(tipo="progreso", fase=fase, hechos=hechos, total=total))
                ultima_fase, ultimo_aviso = fase, ahora

        if flujo:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
        try:
            if flujo:
                turno = MAPA_OCUPADO.acquire(blocking=False)
                while not turno:
                    avance("cola")
                    turno = MAPA_OCUPADO.acquire(timeout=1)
                avance("inventario" if zona else "catalogo")
            prep = preparar_3d(op, CACHE, preparado=(zona.datos, inventario(zona.datos)) if zona else None,
                               camara=camara, con_terreno=terreno, tono_terreno=tono or TONO_INICIAL,
                               editar_final=final, avance=avance if flujo else None)
            if flujo:
                avance("empaquetado")
            with TemporaryDirectory() as temporal:
                carpeta = Path(temporal)
                prep.visor(carpeta, op, camara, atmosfera or Atmosfera(), editor=flujo)
                ruta = carpeta / "escena.html"
                resultado = {}
                if final:
                    resultado["referenciaFinal"] = guardar_referencia(ReferenciaCierre(
                        op.ciudad, prep.datos, prep.base_cierre, prep.vista.inventario.epsg, ajustes,
                        (prep.fin, int(prep.censo.anios.searchsorted(prep.fin, side="right"))) if op.ambito == "municipio" else None))
                if not flujo:
                    self.respuesta_json(200, {**resultado, "html": ruta.read_text(encoding="utf-8")})
                    return
                if inicio_local is not None:
                    medicion = dict(segundos=round(monotonic()-inicio_local, 1), archivoBytes=prep.datos.archivo.stat().st_size)
                    try:
                        guardar_atomico(reloj, json.dumps(medicion).encode())
                    except OSError:
                        logging.warning("No se pudo guardar el tiempo de la vista previa.")
                total = ruta.stat().st_size
                emitir(dict(tipo="escena", total=total, **resultado))
                with ruta.open(encoding="utf-8", newline="") as f:
                    while parte := f.read(128 * 1024):
                        emitir(dict(tipo="html", texto=parte, bytes=len(parte.encode("utf-8"))))
                emitir(dict(tipo="fin"))
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            if not flujo:
                raise
            logging.exception("Preparación de la cámara interrumpida")
            try:
                emitir(dict(tipo="error", error=mensaje_error(str(exc) or "No se pudo preparar la escena 3D.", op.idioma)))
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            if turno:
                MAPA_OCUPADO.release()

    def do_POST(self) -> None:
        es_previa = self.path in ("/api/edificios3d/previsualizar", "/api/edificios3d/prevision")
        es_mapa = es_previa or self.path in ("/api/edificios/referencia", "/api/edificios/vista", "/api/edificios/recorrido")
        if not es_mapa and self.path not in ("/generar", "/api/trabajos"):
            self.send_error(404)
            return
        puerto = self.server.server_port
        locales = {f"{nombre}:{puerto}" for nombre in ("localhost", "127.0.0.1")}
        if self.headers.get("Host") not in locales or self.headers.get("Origin") not in {
            None,
            *(f"http://{h}" for h in locales),
        }:
            self.send_error(403)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        delegado = False
        idioma = "en" if self.headers.get("Accept-Language", "").startswith("en") else "es"
        cerrojo = MAPA_OCUPADO if es_mapa else OCUPADO
        adquirido = False
        flujo = self.path == "/api/edificios3d/previsualizar" and self.headers.get("Accept") == "application/x-ndjson"
        if not flujo and self.path not in ("/api/trabajos", "/api/edificios3d/prevision"):
            adquirido = cerrojo.acquire(timeout=60 if es_mapa else 0)
            if not adquirido:
                mensaje = "El mapa está cargando otra vista. Vuelve a intentarlo." if es_mapa else "Ya hay una exportación en curso en este estudio."
                self.respuesta_json(409, {"error": mensaje_error(mensaje, idioma)})
                return
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            if not 0 < longitud <= 2048:
                raise ValueError("Solicitud de municipio inválida.")
            valores = json.loads(self.rfile.read(longitud))
            if not isinstance(valores, dict) or not isinstance(valores.get("ciudad"), str):
                raise ValueError("Escribe un municipio.")
            idioma = validar_idioma(valores.get("idioma", "es"))
            ambito = validar_ambito(valores.get("ambito", "municipio"))
            if "ambito" in valores and valores.get("visualizacion") == "clima":
                raise ValueError("El ámbito estadístico se elige en Edificios.")
            orientacion = valores.get("orientacion", "vertical")
            dimensiones(orientacion)
            if self.path == "/api/trabajos" and valores.get("visualizacion") == "clima":
                paleta = valores.get("paleta", TERMICA_INICIAL)
                obtener_paleta_termica(paleta)
            else:
                paleta = valores.get("paleta", PREDETERMINADA)
                colores = obtener_paleta(paleta)
            mapa_base = validar_base(valores.get("mapaBase", BASE_INICIAL))
            diseno = validar_diseno(valores.get("diseno", DISENO_INICIAL))
            if "diseno" in valores and valores.get("visualizacion", "edificios") != "edificios":
                raise ValueError("El diseño de gráficos se elige en Edificios 2D.")
            terreno = valores.get("terreno", False)
            atmosfera = None
            if "atmosfera" in valores:
                if not es_previa and not (
                        self.path == "/api/trabajos" and valores.get("visualizacion") == "edificios3d"):
                    raise ValueError("La atmósfera está disponible en Edificios 3D.")
                atmosfera = Atmosfera.leer(valores["atmosfera"])
                atmosfera.validar_mapa(mapa_base)
            tono = validar_tono(valores["tonoTerreno"]) if "tonoTerreno" in valores else None
            if type(terreno) is not bool or (terreno and not es_previa
                                             and not (self.path == "/api/trabajos" and valores.get("visualizacion") == "edificios3d")):
                raise ValueError("La opción de relieve está disponible en Edificios 3D.")
            fps = validar_fps(valores.get("fps", FPS))
            ciudad = valores["ciudad"].strip()
            if len(ciudad) > 100:
                raise ValueError("El nombre del municipio es demasiado largo.")
            fechas = [valores.get(k) for k in ("desde", "hasta")]
            if any(v is not None and type(v) is not int for v in fechas):
                raise ValueError("Los años deben ser números enteros.")
            if not ciudad:
                raise ValueError("Escribe un municipio.")
            if self.path == "/api/edificios/recorrido":
                camara = leer_camara(valores.get("camara", {}), plana=True)
                resultado = {"extremos": camara.extremos(), "segundosCierre": camara.segundos_cierre}
                if valores.get("conMapa"):
                    tam = dimensiones(orientacion) if diseno == "superpuesto" else (W, MAP_H)
                    if valores.get("zona") is not None:
                        ref = zona_solicitada(ciudad, valores["zona"])
                        vista = vista_zona(ref)
                    else:
                        ref, vista = preparar(ciudad, CACHE)
                    hasta = fechas[1] if fechas[1] is not None else 9999
                    censo = vista
                    if camara.cierre_municipal:
                        vista, municipio, _ = vistas_municipales(ref.datos, vista, CACHE)
                        censo = municipio
                        municipio.fondo = cargar_fondo_plano(municipio, mapa_base, CACHE, tam)
                        resultado["municipal"] = {"imagen": miniatura(municipio, colores, hasta=hasta, tam=tam)["imagen"],
                                                   "barrio": rectangulo_relativo(limites_del_plano(vista.limites, tam), limites_del_plano(municipio.limites, tam)),
                                                   "primerCierre": SEGUNDOS_CENITAL, "pausa": PAUSA_MUNICIPAL,
                                                   "movimiento": ZOOM_MUNICIPAL}
                    vista.fondo = cargar_fondo_plano(vista, mapa_base, CACHE, tam)
                    resultado.update(miniatura(vista, colores, hasta=hasta, tam=tam,
                                               censo=vista_recuento(censo, ambito) if diseno == "superpuesto" else None))
                    resultado["marcoSeleccion"] = rectangulo_relativo(vista.limites, limites_del_plano(vista.limites, tam))
                    resultado["proporcion"] = tam[0] / tam[1]
                self.respuesta_json(200, resultado)
                return
            if self.path == "/api/edificios/referencia":
                ref, vista = preparar(ciudad, CACHE)
                vista.fondo = cargar_fondo(vista, mapa_base, CACHE)
                resultado = miniatura(vista, colores)
                ident = guardar_referencia(ref)
                self.respuesta_json(200, {**resultado, "referencia": ident, "epsg": ref.epsg,
                                          "nombre": ref.datos.municipio.nombre, "nyc": ref.datos.fuente == NYC, "credito": ref.datos.fuente.credito})
                return
            zona = None
            if self.path == "/api/edificios/vista" or valores.get("zona") is not None:
                if self.path == "/api/trabajos" and valores.get("visualizacion") not in ("edificios", "edificios3d"):
                    raise ValueError("El encuadre está disponible en Edificios.")
                zona = zona_solicitada(ciudad, valores.get("zona"))
            if self.path == "/api/edificios/vista":
                vista = vista_zona(zona)
                vista.fondo = cargar_fondo(vista, mapa_base, CACHE)
                resultado = miniatura(vista, colores)
                if valores.get("cenital") is True:
                    final = vista_cenital(vista.inventario, zona.centro, zona.ancho_km, orientacion=orientacion, permitir_vacia=True)
                    resultado["cenital"] = {"ancho": final.limites[2]-final.limites[0], "fechados": len(final.ids)}
                self.respuesta_json(200, resultado)
                return
            acumulativo = valores.get("acumulativo", False)
            if type(acumulativo) is not bool:
                raise ValueError("La opción del gráfico acumulado debe ser verdadera o falsa.")
            if acumulativo and self.path == "/api/trabajos" and valores.get("visualizacion") not in ("edificios", "edificios3d"):
                raise ValueError("El gráfico acumulado está disponible en Edificios.")
            if es_previa:
                camara = leer_camara(valores.get("camara", {}))
                op = Opciones(ciudad, *fechas, idioma=idioma, orientacion=orientacion, paleta=paleta, mapa_base=mapa_base, acumulativo=acumulativo, ambito=ambito,
                              centro=zona.centro if zona else None, ancho_km=zona.ancho_km if zona else None)
                ajustes = (op.centro, op.ancho_km, orientacion, camara.cierre_municipal, ambito, op.desde, op.hasta)
                final = valores.get("editarFinal") is True and camara.cierre_cenital
                firma = (ciudad.casefold(), ajustes, camara.cierre_cenital, final, mapa_base, terreno, camara.encuadre_final)
                reloj = CACHE / "tiempos-camara" / (hashlib.sha256(repr(firma).encode()).hexdigest() + ".json")
                if self.path == "/api/edificios3d/prevision":
                    info = prever_archivo(ciudad, CACHE, zona.datos if zona else None)
                    try:
                        medicion = json.loads(reloj.read_text(encoding="utf-8"))
                        if info["archivoBytes"] == medicion["archivoBytes"]:
                            info["anteriorSegundos"] = medicion["segundos"]
                    except (OSError, KeyError, ValueError):
                        pass
                    info["zonaLocal"] = bool(zona and not (camara.cierre_municipal or final))
                    self.respuesta_json(200, info)
                    return
                if valores.get("soloRecuentoFinal") is True and camara.cierre_cenital:
                    if flujo:
                        raise ValueError("El recuento de edificios requiere una consulta JSON.")
                    token = valores.get("referenciaFinal")
                    with ESTADO:
                        ref = REFERENCIAS.get(token) if isinstance(token, str) else None
                    if zona:
                        datos = zona.datos
                    elif ref and ref.consulta == ciudad:
                        datos = ref.datos
                    else:
                        datos = adquirir(ciudad, CACHE)
                    inv = inventario(datos)
                    w, h = dimensiones(orientacion)
                    misma_referencia = isinstance(ref, ReferenciaCierre) and ref.consulta == ciudad and ref.ajustes == ajustes
                    if misma_referencia:
                        rect = (camara.encuadre_final.limites(ref.limites, w/h, camara.cierre_municipal)
                                if camara.encuadre_final else ref.limites)
                        vista = encuadrar_limites(inv, rect, huellas_completas=True, permitir_vacia=ambito == "municipio")
                    elif camara.cierre_municipal:
                        seleccion = encuadrar(inv, op.centro, op.ancho_km, permitir_vacia=True)
                        _, completa, _ = vistas_municipales(datos, seleccion, CACHE)
                        vista = recortar_cierre(completa, camara.encuadre_final, w/h, municipal=True, permitir_vacia=ambito == "municipio")
                    else:
                        vista, _ = cierre_local(inv, op, camara.encuadre_final, permitir_vacia=ambito == "municipio")
                    if misma_referencia and ref.total_municipal is not None:
                        fin, total = ref.total_municipal
                    else:
                        censo = vista_recuento(vista, ambito)
                        _, fin = periodo(censo, op, datos.edicion)
                        total = int(censo.anios.searchsorted(fin, side="right"))
                    self.respuesta_json(200, {"fechados": int(vista.anios.searchsorted(fin, side="right")),
                                              "recuento": total, "hasta": fin})
                    return
                self.servir_previa(op, camara, zona, terreno, tono, atmosfera, final, ajustes, reloj)
                return
            if self.path == "/api/trabajos":
                app_id = valores.get("visualizacion")
                if not isinstance(app_id, str) or app_id not in APLICACIONES:
                    raise ValueError("Elige una visualización del catálogo.")
                anterior = None
                if "reeditar" in valores:
                    carpeta = valores["reeditar"]
                    if (app_id != "edificios3d" or not isinstance(carpeta, str)
                            or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", carpeta)):
                        raise ValueError("La edición 3D guardada no está disponible.")
                    anterior = SALIDAS / app_id / carpeta
                    if not (anterior / "datos.json").is_file() or anterior.is_symlink():
                        raise ValueError("La edición 3D guardada no está disponible.")
                camara = None
                if "camara" in valores:
                    c = valores["camara"]
                    if app_id not in ("edificios", "edificios3d"):
                        raise ValueError("Elige un zoom y un desplazamiento válidos para la cámara.")
                    camara = leer_camara(c, plana=app_id == "edificios")
                estilo = None
                if "estilo" in valores:
                    if app_id != "clima":
                        raise ValueError("La selección de estilo está disponible en Clima.")
                    estilo = validar_estilo(valores["estilo"])
                clave_peticion = self.headers.get("Idempotency-Key")
                if clave_peticion is None:
                    ident = secrets.token_hex(12)
                else:
                    if not re.fullmatch(r"[0-9a-f]{32}", clave_peticion):
                        raise ValueError("Identificador de petición inválido.")
                    cuerpo = json.dumps(valores, sort_keys=True)
                    ident = hashlib.sha256((clave_peticion + cuerpo).encode()).hexdigest()[:24]
                with ESTADO:
                    existe = ident in TRABAJOS
                    if not existe:
                        adquirido = cerrojo.acquire(blocking=False)
                        if adquirido:
                            if len(TRABAJOS) >= 32:
                                TRABAJOS.popitem(last=False)
                            TRABAJOS[ident] = {
                                "id": ident, "visualizacion": app_id, "ciudad": ciudad,
                                "estado": "activo", "mensaje": traductor(idioma)("Preparando la consulta…"),
                                "fase": "preparacion", "_inicio": monotonic(),
                            }
                if existe:
                    self.respuesta_json(202, {"id": ident})
                    return
                if not adquirido:
                    self.respuesta_json(409, {"error": traductor(idioma)("Ya hay una exportación en curso en este estudio.")})
                    return
                hilo = threading.Thread(
                    target=ejecutar_trabajo, args=(ident, APLICACIONES[app_id], ciudad, fechas, fps, zona, acumulativo, estilo, idioma, camara, orientacion, anterior, valores.get("paleta"), valores.get("mapaBase"), terreno, tono, diseno, atmosfera, valores.get("ambito")), daemon=True
                )
                try:
                    hilo.start()
                except RuntimeError:
                    with ESTADO:
                        TRABAJOS.pop(ident, None)
                    raise
                delegado = True
                self.respuesta_json(202, {"id": ident})
                return
            opciones_edificios = Opciones(ciudad, *fechas, fps=fps, idioma=idioma, orientacion=orientacion, paleta=paleta, mapa_base=mapa_base, acumulativo=acumulativo, centro=zona.centro if zona else None,
                                         ancho_km=zona.ancho_km if zona else None, ambito=ambito)
            destino = generar(opciones_edificios, cache=CACHE, directorio_base=SALIDAS, diseno=diseno,
                              camara=leer_camara(valores.get("camara", {}), plana=True),
                              preparado=(zona.datos, inventario(zona.datos)) if zona else None)
            meta = json.loads((destino / "datos.json").read_text(encoding="utf-8"))
            self.respuesta_json(
                200,
                {
                    "carpeta": destino.name,
                    "fps": fps,
                    "nombre": meta["municipio"]["nombre"].title(),
                    "desde": meta["desde"],
                    "hasta": meta["hasta"],
                },
            )
        except ValueError as exc:
            self.respuesta_json(400, {"error": mensaje_error(str(exc), idioma)})
        except (
            requests.RequestException,
            OSError,
            RuntimeError,
            sqlite3.Error,
            ET.ParseError,
            zipfile.BadZipFile,
        ) as exc:
            logging.exception("Exportación interrumpida")
            self.respuesta_json(502, {"error": traductor(idioma)("No se ha podido completar la exportación.") + " " + mensaje_error(str(exc), idioma)})
        finally:
            if adquirido and not delegado:
                cerrojo.release()

    def do_GET(self) -> None:
        ruta = unquote(urlsplit(self.path).path)
        if ruta == "/api/estudio":
            self.respuesta_json(
                200,
                {
                    "estudio": "atlas-visualizaciones",
                    "ingles": INGLES,
                    "mapasBase": BASES, "mapaBaseInicial": BASE_INICIAL, "creditoBase": CREDITO,
                    "paletaInicial": PREDETERMINADA,
                    "epocas": ETIQUETAS,
                    "paletas": [{"id": k, "nombre": p.nombre, "epocas": p.epocas}
                                for k, p in PALETAS.items()],
                    "paletaTermicaInicial": TERMICA_INICIAL,
                    "paletasTermicas": [{"id": k, "nombre": p.nombre, "anomalias": p.anomalias}
                                        for k, p in PALETAS_TERMICAS.items()],
                    "fps": {"inicial": FPS, "min": FPS_MIN, "max": FPS_MAX},
                    "aplicaciones": [app.ficha() for app in APLICACIONES.values()],
                },
            )
            return
        if ruta.startswith("/api/trabajos/"):
            with ESTADO:
                trabajo = TRABAJOS.get(ruta.rsplit("/", 1)[1], {}).copy()
            if "_inicio" in trabajo:
                trabajo["transcurridoSegundos"] = int(monotonic() - trabajo.pop("_inicio"))
            self.respuesta_json(
                200 if trabajo else 404, trabajo or {"error": "Esta tarea ya no está en el estudio."}
            )
            return
        if ruta in ("/", "/estudio.css", "/estudio.js", "/encuadre.js", "/camara.js", "/progreso-camara.js", "/plano.js"):
            archivo = RAIZ / "estudio" / ("index.html" if ruta == "/" else ruta[1:])
        elif re.fullmatch(r"/paletas/(edificios|edificios3d|anillos|pulso)/[a-z]+(?:-[a-z]+)?\.webp", ruta):
            archivo = RAIZ / "ejemplo" / ruta.lstrip("/")
        elif ruta in ("/atmosferas/comparativa.mp4", "/atmosferas/reflejo.mp4"):
            archivo = RAIZ / "ejemplo" / "edificios3d" / ruta.lstrip("/")
        elif re.fullmatch(r"/fuentes/[A-Za-z-]+\.ttf", ruta):
            archivo = RAIZ / "assets" / "fonts" / ruta.rsplit("/", 1)[1]
        else:
            partes = ruta.strip("/").split("/")
            if len(partes) == 3 and partes[0] == "ediciones" and partes[-1] in PUBLICABLES:
                _, carpeta, nombre = partes
                raiz, ejemplos = SALIDAS, APLICACIONES["edificios"].ejemplos
            elif len(partes) == 4 and partes[0] == "ediciones" and partes[1] in APLICACIONES:
                _, app_id, carpeta, nombre = partes
                app = APLICACIONES[app_id]
                raiz, ejemplos = SALIDAS / app_id, app.ejemplos
                if nombre not in app.archivos_publicables(ejemplos.get(carpeta)):
                    self.send_error(404)
                    return
            else:
                self.send_error(404)
                return
            if carpeta in ejemplos:
                archivo = ejemplos[carpeta] / nombre
            elif re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", carpeta):
                archivo = raiz / carpeta / nombre
            else:
                self.send_error(404)
                return
        if not archivo.is_file():
            self.send_error(404)
            return
        tam = archivo.stat().st_size
        inicio, fin = 0, tam - 1
        rango = self.headers.get("Range")
        if rango:
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", rango)
            if m and m[1]:
                inicio, fin = int(m[1]), min(fin, int(m[2])) if m[2] else fin
            elif m and m[2]:
                inicio = max(0, tam - int(m[2]))
            if not m or not any(m.groups()) or inicio > fin:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{tam}")
                self.end_headers()
                return
        self.send_response(206 if rango else 200)
        self.send_header(
            "Content-Type", mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
        )
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fin - inicio + 1))
        if rango:
            self.send_header("Content-Range", f"bytes {inicio}-{fin}/{tam}")
        self.end_headers()
        with archivo.open("rb") as f:
            f.seek(inicio)
            restante = fin - inicio + 1
            try:
                while restante:
                    bloque = f.read(min(256 * 1024, restante))
                    if not bloque:
                        break
                    self.wfile.write(bloque)
                    restante -= len(bloque)
            except (BrokenPipeError, ConnectionResetError):
                return


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--abrir", action="store_true", help="abre el estudio en el navegador")
    args = p.parse_args()
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    with ThreadingHTTPServer(("127.0.0.1", args.puerto), Estudio) as servidor:
        print(f"Atlas urbano disponible en http://127.0.0.1:{servidor.server_port}", flush=True)
        if args.abrir:
            webbrowser.open(f"http://127.0.0.1:{servidor.server_port}")
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
