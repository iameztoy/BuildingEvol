"""Prepara el entorno, inicia el estudio local y abre el navegador."""

import argparse
import json
import os
import subprocess
import sys
import urllib.request
import venv
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def disponible(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "/api/estudio", timeout=2) as r:
            return json.load(r).get("estudio") == "atlas-visualizaciones"
    except (OSError, ValueError, AttributeError):
        return False


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--puerto", type=int, default=8765)
    p.add_argument("--sin-navegador", action="store_true")
    args = p.parse_args()
    if not 1 <= args.puerto <= 65535:
        p.error("Indica un puerto entre 1 y 65535.")
    url = f"http://127.0.0.1:{args.puerto}"
    if disponible(url):
        print(f"Estudio disponible en {url}", flush=True)
        if not args.sin_navegador:
            webbrowser.open(url)
        return 0
    if sys.version_info < (3, 11):
        p.exit(1, "Se necesita Python 3.11 o superior para preparar el estudio.\n")
    entorno = RAIZ / ".venv"
    python = entorno / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Preparando el entorno de Atlas urbano…", flush=True)
        venv.create(entorno, with_pip=True)
    requisitos = RAIZ / "requirements.txt"
    revisar = """from importlib.metadata import version, PackageNotFoundError
import sys
try:
    ok = all(version(n) == v for n, v in (r.split('==') for r in sys.argv[1:]))
except PackageNotFoundError:
    ok = False
sys.exit(0 if ok else 1)
"""
    deps = [
        linea.strip()
        for linea in requisitos.read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.startswith("#")
    ]
    if subprocess.run([python, "-c", revisar, *deps]).returncode:
        subprocess.run([python, "-m", "pip", "install", "-r", requisitos], check=True)
    cmd = [str(python), str(RAIZ / "estudio.py"), "--puerto", str(args.puerto)]
    if not args.sin_navegador:
        cmd.append("--abrir")
    os.execv(str(python), cmd)


if __name__ == "__main__":
    raise SystemExit(main())
