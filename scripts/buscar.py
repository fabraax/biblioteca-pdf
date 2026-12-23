#!/usr/bin/env python3
"""Busca en tu biblioteca local de libros (texto extraído por preparar.py).

Uso:
  buscar.py listar [--tema TEXTO] [--autor TEXTO]
      Muestra los libros del índice (id, título, autor, tema, páginas).
  buscar.py buscar TÉRMINO [TÉRMINO ...] [--tema TEXTO] [--top N] [--fragmentos N]
      Ordena los libros por cuántas veces aparecen los términos y muestra
      fragmentos con su número de página. Sin distinguir mayúsculas ni tildes.
  buscar.py libro ID TÉRMINO [TÉRMINO ...] [--fragmentos N]
      Busca solo dentro de un libro.
  buscar.py resumen ID [ID ...]
      Muestra el resumen escrito del libro (si ya existe).
  buscar.py leer ID PÁGINA [--hasta PÁGINA]
      Muestra el texto completo de una o varias páginas de un libro.

Solo usa la biblioteca estándar de Python.
"""
import argparse, csv, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import carpeta_datos, norm  # noqa: E402

BIBLIOTECA = carpeta_datos()
INDICE = os.path.join(BIBLIOTECA, "indice.tsv")
TEXTO = os.path.join(BIBLIOTECA, "texto")
PAG_RE = re.compile(r"\[\[pág (\d+)\]\]")


def cargar_indice():
    with open(INDICE, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def filtrar(libros, tema=None, autor=None):
    if tema:
        libros = [l for l in libros if norm(tema) in norm(l["tema"])]
    if autor:
        libros = [l for l in libros if norm(autor) in norm(l["autor"])]
    return libros


def leer_texto(lid):
    with open(os.path.join(TEXTO, lid + ".txt"), encoding="utf-8") as fh:
        return fh.read()


def pagina_en(texto, pos):
    ult = None
    for m in PAG_RE.finditer(texto, 0, pos + 1):
        ult = m.group(1)
    return ult or "?"


def fragmentos(texto, patron, maximo, ancho=220):
    ntexto = texto
    out, ultimo_fin = [], -1
    for m in patron.finditer(ntexto):
        if m.start() < ultimo_fin:
            continue
        a, b = max(0, m.start() - ancho), min(len(ntexto), m.end() + ancho)
        frag = re.sub(r"\s+", " ", ntexto[a:b]).strip()
        pag = pagina_en(ntexto, m.start())
        out.append((pag, frag))
        ultimo_fin = b
        if len(out) >= maximo:
            break
    return out


VARIANTES = {"a": "aáàäâ", "e": "eéèëê", "i": "iíìïî", "o": "oóòöô", "u": "uúùüû", "n": "nñ", "c": "cç"}


def patron_de(terminos):
    """Patrón que ignora mayúsculas y tildes, aplicado sobre el texto original."""
    partes = []
    for t in terminos:
        trozos = []
        for ch in norm(t):
            if ch.isspace():
                trozos.append(r"\s+")
            elif ch in VARIANTES:
                trozos.append("[" + VARIANTES[ch] + "]")
            else:
                trozos.append(re.escape(ch))
        partes.append("".join(trozos))
    return re.compile(r"\b(" + "|".join(partes) + r")", re.I)


def cmd_listar(a):
    libros = filtrar(cargar_indice(), a.tema, a.autor)
    for l in libros:
        print(f"{l['id']}\t{l['titulo']}\t{l['autor']}\t{l['tema']}\t{l['paginas']} pág")
    print(f"\n{len(libros)} libros", file=sys.stderr)


def cmd_buscar(a):
    libros = filtrar(cargar_indice(), a.tema, a.autor)
    pat = patron_de(a.terminos)
    res = []
    for l in libros:
        try:
            t = leer_texto(l["id"])
        except FileNotFoundError:
            continue
        n = len(pat.findall(t))
        if n:
            res.append((n, l, t))
    res.sort(key=lambda x: -x[0])
    print(f"Términos: {', '.join(a.terminos)} — {len(res)} libros con coincidencias\n")
    for n, l, t in res[: a.top]:
        print(f"## {l['titulo']} — {l['autor'] or 'autor desconocido'}  [{l['id']}]  ({n} coincidencias, tema: {l['tema']})")
        for pag, frag in fragmentos(t, pat, a.fragmentos):
            print(f"  · pág {pag}: …{frag}…")
        print()


def cmd_libro(a):
    l = next((x for x in cargar_indice() if x["id"] == a.id), None)
    if not l:
        sys.exit(f"No existe el id '{a.id}'. Usa 'listar' para ver los ids.")
    t = leer_texto(a.id)
    pat = patron_de(a.terminos)
    print(f"## {l['titulo']} — {l['autor']}  ({len(pat.findall(t))} coincidencias)")
    for pag, frag in fragmentos(t, pat, a.fragmentos):
        print(f"  · pág {pag}: …{frag}…")


def cmd_resumen(a):
    for lid in a.ids:
        p = os.path.join(BIBLIOTECA, "resumenes", lid + ".md")
        if os.path.exists(p):
            print(open(p, encoding="utf-8").read())
        else:
            print(f"(Sin resumen todavía para '{lid}'. Usa 'libro' o 'leer' para consultar el texto.)\n")


def cmd_leer(a):
    if not any(x["id"] == a.id for x in cargar_indice()):
        sys.exit(f"No existe el id '{a.id}'. Usa 'listar' para ver los ids.")
    t = leer_texto(a.id)
    hasta = a.hasta or a.pagina
    partes = PAG_RE.split(t)  # ['', '1', texto1, '2', texto2, ...]
    for i in range(1, len(partes) - 1, 2):
        p = int(partes[i])
        if a.pagina <= p <= hasta:
            print(f"--- pág {p} ---\n{partes[i + 1].strip()}\n")


def main():
    ap = argparse.ArgumentParser(description="Consulta la biblioteca local de libros.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("listar"); s.add_argument("--tema"); s.add_argument("--autor"); s.set_defaults(f=cmd_listar)
    s = sub.add_parser("buscar"); s.add_argument("terminos", nargs="+"); s.add_argument("--tema"); s.add_argument("--autor")
    s.add_argument("--top", type=int, default=8); s.add_argument("--fragmentos", type=int, default=3); s.set_defaults(f=cmd_buscar)
    s = sub.add_parser("libro"); s.add_argument("id"); s.add_argument("terminos", nargs="+")
    s.add_argument("--fragmentos", type=int, default=8); s.set_defaults(f=cmd_libro)
    s = sub.add_parser("resumen"); s.add_argument("ids", nargs="+"); s.set_defaults(f=cmd_resumen)
    s = sub.add_parser("leer"); s.add_argument("id"); s.add_argument("pagina", type=int); s.add_argument("--hasta", type=int); s.set_defaults(f=cmd_leer)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
