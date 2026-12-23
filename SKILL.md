---
name: biblioteca-pdf
description: Consulta la biblioteca personal de libros en PDF del usuario (texto extraído e indexado en su ordenador) para responder citando libro, autor y página. Úsala siempre que el usuario pregunte qué dicen "mis libros", "mi biblioteca" o un autor concreto sobre un tema, pida recomendaciones de lectura de su colección, quiera comparar lo que dicen varios autores, resumir uno de sus libros o sacar ideas, frases o ejercicios de sus libros para contenido, cursos o su negocio, aunque no nombre la skill. También cuando quiera preparar, actualizar o añadir libros a su biblioteca.
---

# Biblioteca de PDF

Esta skill convierte una carpeta de libros en PDF en una biblioteca consultable: el texto de cada libro se extrae una vez, con su número de página, y después se puede buscar en todos a la vez. Sirve para responder **con lo que dicen los libros del usuario de verdad**, citando la fuente, en lugar de con conocimiento general.

Los scripts están en la carpeta `scripts/` de esta skill. En los ejemplos, `$S` es esa carpeta (por ejemplo `~/.claude/skills/biblioteca-pdf/scripts`).

## Primera vez: preparar la biblioteca

Si `buscar.py` responde que la biblioteca no está preparada, hay que prepararla:

1. Pregunta al usuario en qué carpeta tiene los PDF, si no lo ha dicho.
2. Comprueba que existe `pypdf` (`python3 -c "import pypdf"`). Si falta, propón instalarlo en un entorno virtual: `python3 -m venv ~/.venv-biblioteca && ~/.venv-biblioteca/bin/pip install -r <skill>/requirements.txt`, y usa ese Python para `preparar.py`. Consultar después no lo necesita: `buscar.py` y `resumenes.py` solo usan la biblioteca estándar.
3. Ejecuta `python3 $S/preparar.py "/ruta/a/la/carpeta"`. Con cientos de libros tarda unos minutos: lánzalo en segundo plano si puedes.

`preparar.py` no mueve, renombra ni borra ningún PDF. Crea una carpeta `_BIBLIOTECA/` dentro de la carpeta de libros y recuerda la ruta en `config.json` (junto a esta skill). El **tema** de cada libro es el nombre de su subcarpeta de primer nivel; los PDF sueltos van a "General". Título y autor salen del nombre del archivo (`Título - Autor.pdf`) o de los metadatos del PDF. Detecta duplicados (archivos idénticos o mismo título y autor) y PDF escaneados sin texto, y los deja fuera del índice con su motivo en `excluidos.tsv`.

Para **añadir o quitar libros** basta con cambiar los PDF de la carpeta y volver a ejecutar `preparar.py` sin argumentos: solo procesa lo nuevo o cambiado.

## Qué hay en `_BIBLIOTECA/`

- `indice.tsv`: un libro por fila con `id`, `titulo`, `autor`, `tema`, `paginas`, `en_una_frase` (si tiene resumen), `palabras_clave` (automáticas) y `archivo_pdf` (ruta relativa a la carpeta de libros).
- `indice.md`: el mismo índice agrupado por tema, fácil de leer.
- `texto/<id>.txt`: el texto de cada libro, con una marca `[[pág N]]` al principio de cada página.
- `resumenes/<id>.md`: resúmenes escritos (opcionales, ver abajo).
- `catalogo.tsv` y `excluidos.tsv`: todos los PDF encontrados, su estado y por qué se excluyeron los que no están en el índice.

## Buscar y leer

Una biblioteca grande suma decenas de miles de páginas: busca primero y lee después solo las páginas relevantes.

```bash
python3 $S/buscar.py listar --tema ventas                      # libros de un tema (también --autor)
python3 $S/buscar.py buscar "precio" "fijar precios" --top 8   # qué libros tratan algo, con fragmentos y página
python3 $S/buscar.py buscar "objeciones" --tema ventas         # restringido a un tema
python3 $S/buscar.py resumen <id>                              # resumen escrito del libro, si existe
python3 $S/buscar.py libro <id> "activos" "pasivos"            # buscar dentro de un libro
python3 $S/buscar.py leer <id> 45 --hasta 47                   # leer páginas concretas completas
```

La búsqueda ignora mayúsculas y tildes. Busca varios sinónimos y variantes en una sola llamada ("cliente", "clientes", "comprador"), porque cada autor usa sus palabras. Las raíces cortas funcionan como prefijo: "negoci" encuentra negocio, negociar y negociación.

## Cómo responder

1. **Entiende qué se pide**: una respuesta concreta, una comparación entre autores, una recomendación de lectura, el resumen de un libro o material para crear contenido.
2. **Localiza los libros**: usa `buscar` con 3–6 términos y sinónimos. Si la pregunta es amplia, mira también `listar --tema` o `indice.md`; para un autor, `listar --autor`.
3. **Oriéntate con los resúmenes** si existen: sirven para elegir libros y recomendar, no para citar páginas.
4. **Lee antes de afirmar**: los fragmentos de 2–3 líneas pueden engañar. Abre con `leer` las páginas que vayas a citar y un poco de contexto alrededor, para no atribuir a un autor algo que en realidad critica o cita de otro.
5. **Responde citando**: cada idea importante con su fuente, por ejemplo *(Título — Autor, pág. 72)*. Parafrasea casi siempre; las citas textuales, cortas y entre comillas. Si varios autores coinciden o se contradicen, dilo.
6. **Sé honesto con los huecos**: si la biblioteca no trata el tema o solo lo roza, dilo antes de añadir conocimiento general, y marca ese añadido como tal.

Para recomendar lecturas, propón entre 3 y 5 libros de la colección con una línea sobre por qué encaja cada uno y su número de páginas. Para resumir un libro entero, empieza por su resumen si existe; si no, lee el índice o la introducción (primeras 5–15 páginas), busca los conceptos centrales con `libro` y lee las páginas clave de cada capítulo.

## Resúmenes (opcional)

Si el usuario quiere conocer su biblioteca a nivel de ideas clave, escribe resúmenes por tandas, por ejemplo un tema cada vez:

```bash
python3 $S/resumenes.py estado                     # cuántos hay por tema
python3 $S/resumenes.py pendientes --tema ventas   # cuáles faltan
python3 $S/resumenes.py muestra <id> <id> …        # índice e inicio de cada libro, para resumirlo
python3 $S/resumenes.py guardar < tanda.txt        # guarda los resúmenes escritos
python3 $S/preparar.py                             # actualiza el índice con la frase de cada resumen
```

Formato de cada bloque para `guardar`: una línea `=== <id>`, la idea del libro en una frase, `## Ideas clave` (4–6 viñetas) y `## Útil para`. Los resúmenes salen del índice y la introducción, más lo que se sepa del libro: no inventes números de página y avisa si el texto extraído es ilegible o si el título o el autor del archivo parecen equivocados.

## Ojo con

- Algunos PDF tienen saltos de línea raros o palabras partidas por la extracción. Al citar, limpia el formato sin cambiar el sentido.
- El número de página es el del PDF, que puede no coincidir con el impreso en el libro; es el que le sirve al usuario para abrirlo.
- Los PDF escaneados no tienen texto: aparecen en `excluidos.tsv` y necesitarían OCR.
- Las `palabras_clave` son automáticas: sirven de pista, pero no resumen el libro.
- Los textos extraídos son copias de libros con derechos de autor: son para uso personal del usuario. No los publiques ni los envíes a servicios externos.
