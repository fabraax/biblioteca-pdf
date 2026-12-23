#!/usr/bin/env python3
"""Ayuda a escribir resúmenes de los libros por tandas.

  resumenes.py estado                      # cuántos resúmenes hay por tema
  resumenes.py pendientes [--tema TEXTO]   # libros sin resumen (tema, id, páginas)
  resumenes.py muestra ID [ID ...]         # índice del libro + inicio de la introducción, para resumirlo
  resumenes.py guardar < resumenes.txt     # guarda resúmenes escritos en bloques (ver abajo)

Formato de entrada de "guardar" (uno o varios bloques):

  === id-del-libro
  La idea del libro en una frase.
  ## Ideas clave
  - Idea 1
  - Idea 2
  ## Útil para
  Para qué te sirve.

Los resúmenes se guardan en _BIBLIOTECA/resumenes/<id>.md. Después ejecuta preparar.py
(sin argumentos) para que la frase de cada resumen aparezca en el índice.
Variables opcionales para "muestra": TOC (caracteres de índice, 1500) e INTRO (caracteres de inicio, 900).
"""
import csv
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import carpeta_datos, norm  # noqa: E402

BIB = carpeta_datos()
RES = os.path.join(BIB, "resumenes")
PAG = re.compile(r"\[\[pág (\d+)\]\]\n")
TOC = re.compile(r"(índice|indice|contenido|sumario|contents|cap[ií]tulo\s+(1|uno|i)\b|chapter\s+(1|one)\b)", re.I)


def indice():
    with open(os.path.join(BIB, "indice.tsv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def hecho(lid):
    return os.path.exists(os.path.join(RES, lid + ".md"))


def paginas(lid):
    t = open(os.path.join(BIB, "texto", lid + ".txt"), encoding="utf-8").read()
    partes = PAG.split(t)
    return [(int(partes[i]), re.sub(r"\s+", " ", partes[i + 1]).strip()) for i in range(1, len(partes) - 1, 2)]


def muestra(libro, toc_max, intro_max):
    lid = libro["id"]
    ps = paginas(lid)
    print(f"=== {lid}\n{libro['titulo']} — {libro['autor']} · {libro['paginas']} pág · {libro['tema']}\n"
          f"claves: {libro['palabras_clave']}")
    primeras = [p for p in ps[:20] if p[1]]
    usados, buf = set(), ""
    for n, t in [p for p in primeras if TOC.search(p[1][:400])][:3]:
        if len(buf) >= toc_max:
            break
        buf += f" [p{n}] {t}"
        usados.add(n)
    if buf:
        print("ÍNDICE:", buf[:toc_max])
    intro = ""
    for n, t in primeras:  # primeras páginas con texto corrido, sin portada, créditos ni índice
        if n in usados or len(t) < 400 or re.search(r"isbn|copyright|derechos reservados|all rights reserved", norm(t)):
            continue
        intro += f" [p{n}] {t}"
        if len(intro) >= intro_max:
            break
    print("INICIO:", intro[:intro_max])
    print()


def guardar(libros):
    idx = {l["id"]: l for l in libros}
    bloques = re.split(r"^=== (\S+)\s*$", sys.stdin.read(), flags=re.M)
    os.makedirs(RES, exist_ok=True)
    n = 0
    for i in range(1, len(bloques), 2):
        lid, cuerpo = bloques[i], bloques[i + 1].strip()
        if lid not in idx:
            print(f"Aviso: no existe el id '{lid}', lo salto.", file=sys.stderr)
            continue
        r = idx[lid]
        frase, *resto = cuerpo.split("\n", 1)
        md = (f"# {r['titulo']}\n\n**Autor:** {r['autor'] or 'desconocido'} · **Tema:** {r['tema']} · "
              f"**Páginas:** {r['paginas']}\n\n**En una frase:** {frase.strip()}\n\n"
              f"{resto[0].strip() if resto else ''}\n\n"
              "_Resumen orientativo hecho a partir del índice y la introducción del PDF; "
              "para citar, busca en el texto con buscar.py._\n")
        with open(os.path.join(RES, lid + ".md"), "w", encoding="utf-8") as fh:
            fh.write(md)
        n += 1
    print(f"{n} resúmenes guardados. Ejecuta preparar.py para actualizar el índice.")


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("estado", "pendientes", "muestra", "guardar"):
        sys.exit(__doc__)
    cmd, libros = sys.argv[1], indice()
    if cmd == "muestra":
        por_id = {l["id"]: l for l in libros}
        for lid in sys.argv[2:]:
            if lid in por_id:
                muestra(por_id[lid], int(os.environ.get("TOC", 1500)), int(os.environ.get("INTRO", 900)))
            else:
                print(f"(No existe el id '{lid}')\n")
    elif cmd == "pendientes":
        tema = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == "--tema" else None
        for l in libros:
            if not hecho(l["id"]) and (not tema or norm(tema) in norm(l["tema"])):
                print(f"{l['tema']}\t{l['id']}\t{l['paginas']}")
    elif cmd == "estado":
        tot, ok = Counter(), Counter()
        for l in libros:
            tot[l["tema"]] += 1
            ok[l["tema"]] += hecho(l["id"])
        for t in sorted(tot):
            print(f"{ok[t]:4}/{tot[t]:<4} {t}")
        print(f"{sum(ok.values()):4}/{sum(tot.values())} en total")
    elif cmd == "guardar":
        guardar(libros)


if __name__ == "__main__":
    main()
