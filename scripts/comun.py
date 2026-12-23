"""Utilidades compartidas: dónde está la biblioteca y normalización de texto."""
import json
import os
import sys
import unicodedata

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(SKILL_DIR, "config.json")
PAG_MARCA = "[[pág {n}]]"


def norm(s):
    """Minúsculas y sin tildes, para comparar y buscar."""
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def nfc(s):
    """macOS guarda los nombres de archivo con las tildes descompuestas: unifícalos."""
    return unicodedata.normalize("NFC", s)


def leer_config():
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def guardar_config(carpeta_libros):
    datos = os.path.join(carpeta_libros, "_BIBLIOTECA")
    with open(CONFIG, "w", encoding="utf-8") as fh:
        json.dump({"carpeta_libros": carpeta_libros, "datos": datos}, fh, ensure_ascii=False, indent=2)
    return datos


def carpeta_datos():
    """Carpeta _BIBLIOTECA: variable BIBLIOTECA_DIR o, si no, la que guardó preparar.py."""
    d = os.environ.get("BIBLIOTECA_DIR") or leer_config().get("datos")
    if not d or not os.path.exists(os.path.join(d, "indice.tsv")):
        sys.exit(
            "La biblioteca no está preparada todavía.\n"
            "Ejecuta primero:  python3 scripts/preparar.py \"/ruta/a/tu/carpeta/de/libros\"\n"
            "(necesita pypdf: pip install -r requirements.txt)"
        )
    return d


def carpeta_libros():
    return leer_config().get("carpeta_libros")
