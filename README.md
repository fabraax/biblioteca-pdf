# biblioteca-pdf

**Convierte tu carpeta de libros en PDF en una biblioteca que Claude puede consultar, citando libro, autor y página.**

¿Tienes cientos de PDF y no recuerdas qué libro decía qué? Con esta skill de Claude Code le preguntas a tu biblioteca:

> "¿Qué dicen mis libros sobre fijar precios?"
> "Compara lo que dicen Kiyosaki y Graham sobre invertir."
> "Recomiéndame 3 libros de mi colección para mejorar en negociación."
> "Sácame 5 ideas de mis libros de ventas para un carrusel."

Claude busca en el texto de todos tus libros, lee las páginas relevantes y te responde con las fuentes, por ejemplo *(Padre rico, padre pobre — Kiyosaki, pág. 72)*. Si tu biblioteca no trata el tema, te lo dice en vez de inventárselo.

## Qué hace

- **Extrae el texto** de cada PDF una sola vez, con su número de página, y crea un índice con título, autor, tema y palabras clave.
- **Limpia la colección**: detecta duplicados (archivos idénticos o mismo título y autor) y PDF escaneados sin texto, y los deja fuera del índice explicando por qué.
- **Busca en todos los libros a la vez**, sin distinguir mayúsculas ni tildes, y muestra fragmentos con su página.
- **Escribe resúmenes** de ideas clave por libro, si los pides, y los añade al índice.
- **Es incremental**: añade libros nuevos a la carpeta y vuelve a ejecutar la preparación; solo procesa lo nuevo.
- **No toca tus PDF**: no mueve, renombra ni borra nada. Todo lo que genera va a una carpeta `_BIBLIOTECA/` aparte.
- **Todo se queda en tu ordenador.** Nada se sube a ningún servidor aparte de lo que Claude lee para responderte.

## Requisitos

- [Claude Code](https://claude.com/claude-code) (la app de escritorio o la terminal).
- Python 3.9 o posterior.
- `pypdf`, solo para preparar la biblioteca (consultar no necesita nada más).

## Instalación

```bash
git clone https://github.com/fabraax/biblioteca-pdf.git ~/.claude/skills/biblioteca-pdf
python3 -m venv ~/.venv-biblioteca
~/.venv-biblioteca/bin/pip install -r ~/.claude/skills/biblioteca-pdf/requirements.txt
```

## Preparar tu biblioteca

Organiza tus PDF en subcarpetas por tema (opcional pero recomendable): el nombre de cada subcarpeta será el tema de sus libros.

```
Mis libros/
├── Ventas/
│   ├── Los secretos del cierre - Zig Ziglar.pdf
│   └── ...
├── Finanzas/
└── Liderazgo/
```

Si los archivos se llaman `Título - Autor.pdf`, el índice tendrá el autor correcto. Después:

```bash
~/.venv-biblioteca/bin/python ~/.claude/skills/biblioteca-pdf/scripts/preparar.py "/ruta/a/Mis libros"
```

O simplemente dile a Claude: *"prepara mi biblioteca, los libros están en Escritorio/Mis libros"*.

Con 400 libros tarda unos minutos. Al terminar verás cuántos se indexaron y cuántos quedaron fuera (duplicados, escaneados o dañados), con el motivo en `_BIBLIOTECA/excluidos.tsv`.

## Usarla

Abre una conversación nueva en Claude Code y pregunta con normalidad. La skill se activa sola cuando hablas de "mis libros" o "mi biblioteca"; si no, escribe `/biblioteca-pdf` al principio.

También puedes usar el buscador directamente:

```bash
S=~/.claude/skills/biblioteca-pdf/scripts
python3 $S/buscar.py listar --tema ventas
python3 $S/buscar.py buscar "objeciones" "precio caro" --top 5
python3 $S/buscar.py leer <id-del-libro> 45 --hasta 47
```

## Resúmenes

Pídele a Claude *"haz resúmenes de mis libros de ventas"* y los irá escribiendo por tandas, con la idea principal, las ideas clave y para qué sirve cada libro. Se guardan en `_BIBLIOTECA/resumenes/` y la frase resumen aparece en el índice. Son orientativos: salen del índice y la introducción de cada libro, no de leerlo entero.

## Limitaciones

- **Los PDF escaneados** (imágenes sin texto) no se pueden leer: necesitarían OCR antes.
- Algunos PDF tienen el texto mal codificado y salen palabras rotas; Claude avisa cuando lo detecta.
- El número de página es el del PDF, que puede no coincidir con el impreso.
- Solo funciona donde están tus libros: en tu ordenador, con Claude Code.

## Derechos de autor

Esta herramienta sirve para consultar **tus propios libros, para uso personal**. El texto extraído es una copia de libros protegidos por derechos de autor: no lo compartas ni lo publiques. El `.gitignore` del proyecto excluye los PDF y la carpeta `_BIBLIOTECA/` para que no los subas por error.

## Licencia

MIT. Consulta [LICENSE](LICENSE).
