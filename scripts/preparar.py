#!/usr/bin/env python3
"""Prepara (o actualiza) la biblioteca: detecta PDF, quita duplicados, extrae el texto y crea el índice.

Uso:
  python3 preparar.py "/ruta/a/mi carpeta de libros"   # la primera vez
  python3 preparar.py                                   # después: actualiza la misma carpeta

Qué hace:
  - Recorre la carpeta y sus subcarpetas buscando PDF (ignora las carpetas que empiezan por "_" o ".").
  - El tema de cada libro es el nombre de su subcarpeta de primer nivel ("General" si está suelto).
  - Título y autor salen del nombre del archivo ("Título - Autor.pdf") o de los metadatos del PDF.
  - Marca como duplicados los archivos idénticos y los que tienen el mismo título y autor.
  - Marca como "escaneado" los PDF sin texto (necesitarían OCR) y como "error" los dañados.
  - Extrae el texto con una marca [[pág N]] por página en <carpeta>/_BIBLIOTECA/texto/<id>.txt.
  - Crea indice.tsv, indice.md y excluidos.tsv con palabras clave automáticas.
Es incremental: solo procesa los PDF nuevos o cambiados. No mueve ni borra ningún PDF.

Requiere pypdf (pip install -r requirements.txt).
"""
import csv
import hashlib
import logging
import math
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import guardar_config, leer_config, nfc, norm  # noqa: E402

logging.disable(logging.CRITICAL)
COLS = ["id", "sha1", "ruta", "titulo", "autor", "tema", "paginas", "estado", "motivo"]


# ---------- utilidades ----------

def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")[:80] or "libro"


def limpiar_nombre(stem):
    s = re.sub(r"^(copia de|copy of)\s+", "", stem, flags=re.I)
    s = re.sub(r"\s*\(\d+\)\s*$", "", s)
    s = re.sub(r"[_]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def bonito(s):
    return s.title() if s.isupper() else s


def titulo_autor(nombre, meta):
    stem = limpiar_nombre(os.path.splitext(nombre)[0])
    partes = [p.strip() for p in re.split(r"\s+[-–—]\s+", stem) if p.strip()]
    if len(partes) >= 2:
        return bonito(partes[0]), bonito(" - ".join(partes[1:]))
    mt, ma = (meta.get("title") or "").strip(), (meta.get("author") or "").strip()
    titulo = mt if len(mt) > 3 and not re.search(r"\.(docx?|indd|pdf)$|untitled|microsoft", mt, re.I) else stem
    return bonito(titulo), bonito(ma if 2 < len(ma) < 80 else "")


# ---------- trabajo por PDF (en paralelo) ----------

def analizar(path):
    import logging
    import pypdf
    logging.disable(logging.CRITICAL)
    try:
        r = pypdf.PdfReader(path, strict=False)
        if r.is_encrypted:
            try:
                r.decrypt("")
            except Exception:
                return {"paginas": 0, "estado": "error", "motivo": "encriptado", "meta": {}}
        n = len(r.pages)
        meta = {}
        try:
            info = r.metadata or {}
            meta = {"title": str(info.get("/Title") or ""), "author": str(info.get("/Author") or "")}
        except Exception:
            pass
        muestras = sorted({min(n - 1, i) for i in (1, 3, 5, n // 3, n // 2, (2 * n) // 3)}) if n else []
        chars = 0
        for i in muestras:
            try:
                chars += len((r.pages[i].extract_text() or "").strip())
            except Exception:
                pass
        media = chars // max(1, len(muestras))
        if n == 0:
            return {"paginas": 0, "estado": "error", "motivo": "sin páginas", "meta": meta}
        if media < 100:
            return {"paginas": n, "estado": "escaneado", "motivo": "sin texto seleccionable (necesita OCR)", "meta": meta}
        return {"paginas": n, "estado": "ok", "motivo": "", "meta": meta}
    except Exception as e:
        return {"paginas": 0, "estado": "error", "motivo": "no se puede abrir: " + type(e).__name__, "meta": {}}


def extraer(args):
    src, dst = args
    import logging
    import pypdf
    logging.disable(logging.CRITICAL)
    try:
        r = pypdf.PdfReader(src, strict=False)
        if r.is_encrypted:
            r.decrypt("")
        partes = []
        for i, p in enumerate(r.pages, 1):
            try:
                t = p.extract_text() or ""
            except Exception:
                t = ""
            t = re.sub(r"[ \t]+", " ", t)
            t = re.sub(r"\n{3,}", "\n\n", t).strip()
            partes.append(f"[[pág {i}]]\n{t}\n")
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write("\n".join(partes))
        return dst, True
    except Exception:
        return dst, False


# ---------- índice ----------

STOP = set("""
para pero como esta este esto estos estas esos esas eso ese esa aquel aquella cual cuales cuando donde quien quienes porque pues
sino tambien tampoco solo siempre nunca mucho muchos mucha muchas poco pocos poca pocas todo todos toda todas otro otros otra
otras mismo misma mismos mismas tanto tanta tantos tantas algo alguien nada nadie cada entre sobre desde hasta hacia durante
mediante segun contra tras ante bajo luego ahora entonces aqui alli asi bien hace hacer hacen hizo hecho puede pueden poder
podemos podria debe deben deber tiene tienen tener tenia tengo tenemos haber habia hemos han has hay sido sera son era eran fue
fueron ser estar estaba estan estamos usted ustedes ellos ellas nosotros vosotros suyo suya suyos suyas nuestro nuestra nuestros
nuestras vuestro tuyo cosa cosas parte forma manera vez veces dice dijo decir digo dicen mientras aunque menos mayor mejor peor
gran grande grandes nuevo nueva primer primera primero cuanto cuanta quiere quieres quiero sabe saber muy mas tan ver años año dia
dias tiempo vida persona personas gente libro libros capitulo pagina paginas www http https com
about after again also because been before being between both could does doing down during each from further have having here
into itself just more most only other over same should some such than that their them then there these they this those through
under until very what when where which while with would your yours will were what
""".split())
STOPN = {norm(w) for w in STOP}
PALABRA = re.compile(r"[a-z]{5,}")


def frase_resumen(datos, lid):
    p = os.path.join(datos, "resumenes", lid + ".md")
    if not os.path.exists(p):
        return ""
    m = re.search(r"\*\*En una frase:\*\* (.+)", open(p, encoding="utf-8").read())
    return m.group(1).strip() if m else ""


def construir_indice(datos, filas):
    incl = [f for f in filas if f["estado"] == "ok"]
    tfs, df = {}, Counter()
    for f in incl:
        p = os.path.join(datos, "texto", f["id"] + ".txt")
        t = norm(open(p, encoding="utf-8").read()) if os.path.exists(p) else ""
        t = re.sub(r"\[\[pag \d+\]\]", " ", t)
        c = Counter(w for w in PALABRA.findall(t) if w not in STOPN)
        tfs[f["id"]] = (c, sum(c.values()) or 1)
        df.update(c.keys())
    n = max(1, len(incl))

    def claves(lid, k=10):
        c, tot = tfs[lid]
        lim = max(2, 0.4 * n)
        sc = {w: (x / tot) * math.log(n / df[w]) for w, x in c.items() if (n < 5 or 2 <= df[w] <= lim) and x >= 3}
        if n < 5:  # con muy pocos libros el TF-IDF no discrimina: usa las palabras más frecuentes
            sc = {w: x for w, x in c.items() if x >= 3}
        return [w for w, _ in sorted(sc.items(), key=lambda x: -x[1])[:k]]

    out = [{"id": f["id"], "titulo": f["titulo"], "autor": f["autor"], "tema": f["tema"], "paginas": f["paginas"],
            "en_una_frase": frase_resumen(datos, f["id"]), "palabras_clave": ", ".join(claves(f["id"])),
            "archivo_pdf": f["ruta"]} for f in incl]
    out.sort(key=lambda x: (x["tema"], x["titulo"]))
    cols = ["id", "titulo", "autor", "tema", "paginas", "en_una_frase", "palabras_clave", "archivo_pdf"]
    with open(os.path.join(datos, "indice.tsv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    with open(os.path.join(datos, "excluidos.tsv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["ruta", "estado", "motivo"])
        for f in sorted(filas, key=lambda x: (x["estado"], x["ruta"])):
            if f["estado"] != "ok":
                w.writerow([f["ruta"], f["estado"], f["motivo"]])
    con = sum(1 for o in out if o["en_una_frase"])
    with open(os.path.join(datos, "indice.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Índice de la biblioteca\n\n{len(out)} libros indexados ({con} con resumen). "
                 "Los no indexados (duplicados, escaneados, dañados) están en excluidos.tsv. "
                 "Los libros sin resumen muestran sus palabras clave automáticas entre paréntesis.\n")
        tema = None
        for o in out:
            if o["tema"] != tema:
                tema = o["tema"]
                fh.write(f"\n## {tema} ({sum(1 for x in out if x['tema'] == tema)})\n\n")
            linea = o["en_una_frase"] or "_(" + o["palabras_clave"] + ")_"
            fh.write(f"- **{o['titulo']}** — {o['autor'] or 'autor desconocido'} · {o['paginas']} pág · `{o['id']}`  \n  {linea}\n")
    return len(out)


# ---------- programa principal ----------

def main():
    if len(sys.argv) > 1:
        carpeta = os.path.abspath(os.path.expanduser(sys.argv[1]))
    else:
        carpeta = leer_config().get("carpeta_libros")
        if not carpeta:
            sys.exit(__doc__)
    if not os.path.isdir(carpeta):
        sys.exit(f"No existe la carpeta: {carpeta}")
    try:
        import pypdf  # noqa: F401
    except ImportError:
        sys.exit("Falta pypdf. Instálalo con:  pip install -r requirements.txt  (mejor dentro de un entorno virtual)")

    datos = guardar_config(carpeta)
    os.makedirs(os.path.join(datos, "texto"), exist_ok=True)
    os.makedirs(os.path.join(datos, "resumenes"), exist_ok=True)

    # 1. PDF presentes
    pdfs = []
    for raiz, dirs, archivos in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if not d.startswith(("_", ".")))
        for a in sorted(archivos):
            if a.lower().endswith(".pdf") and not a.startswith("."):
                pdfs.append(os.path.join(raiz, a))
    if not pdfs:
        sys.exit("No he encontrado ningún PDF en esa carpeta.")

    # 2. Catálogo anterior (para no repetir trabajo)
    cat_path = os.path.join(datos, "catalogo.tsv")
    previo = {}
    if os.path.exists(cat_path):
        for f in csv.DictReader(open(cat_path, newline="", encoding="utf-8"), delimiter="\t"):
            previo.setdefault(f["sha1"], f)

    print(f"{len(pdfs)} PDF encontrados. Calculando huellas…", flush=True)
    filas, nuevos = [], []
    for p in pdfs:
        rel = nfc(os.path.relpath(p, carpeta))
        partes = rel.split(os.sep)
        tema = partes[0] if len(partes) > 1 else "General"
        h = sha1(p)
        f = {"sha1": h, "ruta": rel, "tema": tema, "_abs": p}
        if h in previo and previo[h]["estado"] in ("ok", "escaneado", "error", "duplicado"):
            v = previo[h]
            f.update(id=v["id"], titulo=v["titulo"], autor=v["autor"], paginas=v["paginas"], estado=v["estado"], motivo=v["motivo"])
        else:
            nuevos.append(f)
        filas.append(f)

    # 3. Analizar los nuevos
    if nuevos:
        print(f"Analizando {len(nuevos)} PDF nuevos…", flush=True)
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as ex:
            for f, r in zip(nuevos, ex.map(analizar, [f["_abs"] for f in nuevos], chunksize=2)):
                t, a = titulo_autor(os.path.basename(f["ruta"]), r["meta"])
                f.update(titulo=t, autor=a, paginas=r["paginas"], estado=r["estado"], motivo=r["motivo"], id="")

    # 4. Duplicados: idénticos (misma huella) o mismo título y autor; se queda el de más páginas
    for f in filas:
        if f["estado"] == "duplicado":
            f["estado"], f["motivo"] = "ok", ""
    vistos_hash, vistos_nombre = {}, {}
    candidatos = sorted([f for f in filas if f["estado"] == "ok"],
                        key=lambda f: (-int(f["paginas"] or 0), "copia" in norm(f["ruta"]), len(f["ruta"])))
    for f in candidatos:
        clave = (norm(f["titulo"]), norm(f["autor"]))
        if f["sha1"] in vistos_hash:
            f["estado"], f["motivo"] = "duplicado", "idéntico a " + vistos_hash[f["sha1"]]
        elif clave in vistos_nombre and clave[1]:
            f["estado"], f["motivo"] = "duplicado", "mismo título y autor que " + vistos_nombre[clave]
        else:
            vistos_hash[f["sha1"]] = f["ruta"]
            vistos_nombre[clave] = f["ruta"]

    # 5. Ids únicos y estables
    usados = {f["id"] for f in filas if f.get("id")}
    for f in filas:
        if not f.get("id"):
            base = slug(f["titulo"] + (" " + f["autor"] if f["autor"] else ""))
            lid, k = base, 2
            while lid in usados:
                lid, k = f"{base}-{k}", k + 1
            f["id"] = lid
            usados.add(lid)

    # 6. Extraer el texto que falte
    pendientes = [(f["_abs"], os.path.join(datos, "texto", f["id"] + ".txt")) for f in filas
                  if f["estado"] == "ok" and not os.path.exists(os.path.join(datos, "texto", f["id"] + ".txt"))]
    if pendientes:
        print(f"Extrayendo el texto de {len(pendientes)} libros…", flush=True)
        hechos = 0
        fallidos = set()
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as ex:
            for dst, ok in ex.map(extraer, pendientes, chunksize=1):
                hechos += 1
                if not ok:
                    fallidos.add(dst)
                if hechos % 10 == 0 or hechos == len(pendientes):
                    print(f"  {hechos}/{len(pendientes)}", flush=True)
        for f in filas:
            if os.path.join(datos, "texto", f["id"] + ".txt") in fallidos:
                f["estado"], f["motivo"] = "error", "falló la extracción del texto"

    # 7. Guardar catálogo e índice
    with open(cat_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(filas, key=lambda f: f["ruta"]))
    n = construir_indice(datos, filas)
    est = Counter(f["estado"] for f in filas)
    print(f"\nListo. {n} libros indexados en {datos}")
    print("  " + " · ".join(f"{k}: {v}" for k, v in sorted(est.items())))
    print("Los no indexados y su motivo están en excluidos.tsv.")


if __name__ == "__main__":
    main()
