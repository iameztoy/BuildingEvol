"""Empaqueta escena, motor, tipografía y cronología para reproducirlos sin red."""

import base64
import gzip
import html
import json
import re
from pathlib import Path
from dataclasses import asdict, dataclass

import numpy as np

from atlas.paletas import ATLAS, Paleta
from atlas.camara import AMPLIACION_CENITAL, PAUSA_MUNICIPAL, SEGUNDOS_CENITAL, ZOOM_MUNICIPAL
from atlas.estilo import FONT_DIR
from atlas.terreno import CREDITOS, Terreno
from visualizaciones.edificios.cartografia import CREDITO, colores_base
from visualizaciones.edificios.mapa import (
    ETIQUETAS,
    LIMITES,
    anio_parcial,
    limites_acumulados,
    nota_recuentos,
    serie_acumulada,
)

WEB = Path(__file__).with_name("web")
TONO_INICIAL = "grafito"
TONOS_TERRENO = {"grafito": "#292D31", "mineral": "#8F998F"}


@dataclass(frozen=True)
class Atmosfera:
    rasante: bool = False
    bruma: bool = False
    reflejo: bool = False

    @classmethod
    def leer(cls, valor: dict) -> "Atmosfera":
        if (not isinstance(valor, dict) or valor.keys() - {"rasante", "bruma", "reflejo"}
                or any(type(v) is not bool for v in valor.values())):
            raise ValueError("Elige efectos de atmósfera válidos.")
        return cls(**valor)

    def validar_mapa(self, mapa_base: str) -> None:
        if self.reflejo and mapa_base == "clasico":
            raise ValueError("El reflejo requiere un mapa base con agua.")


def validar_tono(tono: str) -> str:
    if not isinstance(tono, str) or tono not in TONOS_TERRENO:
        raise ValueError("Elige un tono de terreno válido.")
    return tono


def guardar_visor(
    carpeta,
    escena,
    vista,
    nombre,
    datos,
    inicio,
    fin,
    idioma,
    tr,
    metodo,
    camara,
    acumulativo=False,
    paleta: Paleta = ATLAS,
    *, terreno: Terreno | None = None, seleccion=None, tono_terreno: str = TONO_INICIAL,
    base_cierre=None, aspecto_salida=None, navegacion=None, radio_fondo=0, atmosfera: Atmosfera = Atmosfera(), censo=None, editor=False,
):
    # Las coordenadas ya están en metros locales; el formato es little-endian.
    bloques = getattr(escena, "bloques", None)
    if bloques is None:
        anios, cuentas = np.unique(escena.anios, return_counts=True)
    else:
        anios = cuentas = np.array([], dtype=int)
    censo = censo or vista
    anios_dato, totales = np.unique(censo.anios[censo.anios <= fin], return_counts=True)
    texto = {
        k: tr(k)
        for k in (
            "Reproducir",
            "Pausar",
            "Año de construcción",
            "Edificios hasta ese año",
            "Edificios por año",
            "Explorar en 3D",
            "Reiniciar vista",
            "Acercar",
            "Alejar",
            "Total acumulado",
            "Edificios del encuadre",
            "Edificios del plano final",
            "Edificios del municipio",
            "AÑO DE CONSTRUCCIÓN",
            "Periodo",
            "parcial",
            "Arrastra para girar. Mayús y arrastre para desplazar.",
            "La vista interactiva requiere WebGL 2. Puedes reproducir el vídeo en el estudio.",
        )
    }
    config = {
        "anios": anios.tolist(),
        "vertices": (3 * np.cumsum(cuentas)).tolist(),
        "serie": list(zip(anios_dato.tolist(), totales.tolist())),
        "ancho": escena.ancho,
        "altoEncuadre": vista.limites[3] - vista.limites[1],
        "segundosCenital": camara.segundos_cierre,
        "detalle": vista.detalle,
        "recuentoMunicipal": not censo.detalle,
        "centro": vista.centro_geo,
        "inicio": inicio,
        "fin": fin,
        "finParcial": anio_parcial(fin, datos.edicion),
        "zoom": camara.zoom,
        "barrido": camara.barrido,
        "idioma": idioma,
        "textos": texto,
        "colores": paleta.epocas,
        "limitesEpoca": LIMITES,
        "camara": asdict(camara),
        "atmosfera": asdict(atmosfera),
        "etiquetas": list(map(tr, ETIQUETAS)),
    }
    if camara.cierre_cenital:
        x0, y0, x1, y1 = base_cierre or vista.limites
        config["mapaCenital"] = {"ancho": x1 - x0, "alto": y1 - y0}
        config["aspectoSalida"] = aspecto_salida
        config["radioFondo"] = radio_fondo
        if navegacion is not None:
            config["limitesNavegacion"] = navegacion
        if seleccion:
            config["detalle"] = seleccion.detalle
            config["centro"] = seleccion.centro_geo
    if camara.cierre_municipal:
        a, b, c, d = seleccion.limites
        config["mapaMunicipal"] = {
            **config["mapaCenital"], "este": (x0+x1-a-c)/2, "norte": (y0+y1-b-d)/2,
            "primerCierre": SEGUNDOS_CENITAL, "pausa": PAUSA_MUNICIPAL, "movimiento": ZOOM_MUNICIPAL,
        }
        factor = min(AMPLIACION_CENITAL, .85 * (x1-x0) / (c-a))
        config["mapaCenital"] = {"ancho": (c-a)*factor, "alto": (d-b)*factor}
    if terreno is not None:
        config["terreno"] = terreno.visor()
        config["terreno"]["etiqueta"] = tr("Relieve del terreno")
        config["terreno"]["tierra"] = TONOS_TERRENO[validar_tono(tono_terreno)]
        config["terreno"]["tono"] = tono_terreno
    if vista.fondo:
        tierra, agua = colores_base(vista.fondo.estilo, "#28353B")
        config["baseMapa"] = {
            "tierra": tierra, "agua": agua, "etiqueta": tr("Agua"), "credito": CREDITO,
            "capas": [{"ancho": c.limites[2]-c.limites[0], "imagen": c.png()} for c in vista.fondo.capas],
        }
    if acumulativo:
        acumulados = serie_acumulada(censo.anios, inicio, fin)
        config["acumulado"] = acumulados
        config["ejeAcumulado"] = limites_acumulados(acumulados[0], acumulados[-1])
    if bloques is not None:
        config["bloques"] = [ficha for ficha, _ in bloques]
        malla = "\n".join(contenido for _, contenido in bloques)
    else:
        paquete = np.asarray(escena.vertices, dtype="<f4")
        malla = base64.b64encode(gzip.compress(paquete.tobytes(), compresslevel=4, mtime=0)).decode()
    if getattr(vista.inventario, "distrito", False):
        config["distrito"] = True
        config["textos"]["Edificios del municipio"] = tr("Edificios del distrito")
    empaquetar(
        carpeta,
        config,
        malla,
        nombre,
        datos.fuente.credito,
        datos.edicion,
        tr,
        tr(metodo), editor=editor,
    )


def empaquetar(carpeta, config, malla, nombre, credito, edicion, tr, metodo, *, editor=False):
    titulo, _, alias = nombre.partition("/")
    interfaz = ("Vista de los datos", "Panel flotante", "Panel separado", "Solo mapa", "Pantalla completa",
                "Salir de pantalla completa", "El navegador no ha permitido cambiar a pantalla completa.")
    config = {**config, "textos": {**config["textos"], **{k: tr(k) for k in interfaz}}}
    tokens = {
        "LANG": config["idioma"],
        "NOMBRE": html.escape(titulo),
        "ALIAS": html.escape(alias),
        "TITULO": html.escape(nombre),
        "MARCA": html.escape(tr("ATLAS URBANO")),
        "ARQUITECTURA": html.escape(tr("Arquitectura en 3D")),
        "AMBITO": html.escape(tr("Recuentos del distrito completo" if config.get("distrito") else "Recuentos del municipio completo") if config.get("recuentoMunicipal", bool(config.get("mapaMunicipal")))
                              else tr("Recuentos del municipio en la vista cenital final") if config.get("mapaCenital")
                              else nota_recuentos(config["detalle"], config["idioma"])),
        "METODO": html.escape(metodo),
        "CREDITO": html.escape(credito),
        "EDICION": html.escape(edicion[:10]),
        "CONFIG": json.dumps(config, ensure_ascii=False).replace("<", r"\u003c"),
        "MALLA": malla,
        "THREE": (WEB / "three.min.js").read_text().replace("</script", r"<\/script"),
        "MOTOR": (WEB / "motor.js").read_text(),
        "LICENCIAS": "\n".join(
            p.read_text()
            for p in (
                WEB / "THREE-LICENSE.txt",
                FONT_DIR / "Barlow-OFL.txt",
                FONT_DIR / "BarlowCondensed-OFL.txt",
            )
        ),
        "ESTILO": (WEB / "escena.css").read_text(),
    }
    if "bloques" in config:
        tokens["MOTOR"] = (WEB / "bloques.js").read_text(encoding="utf-8") + "\n" + tokens["MOTOR"]
    if config.get("terreno"):
        tokens["MOTOR"] = (WEB / "terreno.js").read_text(encoding="utf-8") + "\n" + tokens["MOTOR"]
        tokens["LICENCIAS"] += "\n" + CREDITOS.read_text(encoding="utf-8")
    for key, archivo in [
        ("FUENTE", "Barlow-Medium.ttf"),
        ("NUMEROS", "BarlowCondensed-Medium.ttf"),
        ("NEGRITA", "Barlow-SemiBold.ttf"),
    ]:
        tokens[key] = base64.b64encode((FONT_DIR / archivo).read_bytes()).decode()
    plantilla = Path(__file__).with_name("visor.html").read_text()
    if editor:
        plantilla = plantilla.replace("<body>", "<body data-editor>", 1)
    contenido = re.sub(r"@([A-Z]+)@", lambda m: tokens[m[1]], plantilla)
    (carpeta / "escena.html").write_text(contenido, encoding="utf-8")
