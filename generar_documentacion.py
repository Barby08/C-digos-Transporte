"""Genera Documentacion_Proceso_Marine.html y .docx a partir de Documentacion_Proceso_Marine.md.

El .md es la UNICA fuente: se edita ahi y se regeneran los otros dos. Al terminar guarda la linea base
de revisar_documentacion.py (el codigo tal como esta hoy), de modo que la revision mensual no vuelva a
avisar por estos cambios.

Uso:
    python generar_documentacion.py              # genera html + docx y marca la linea base
    python generar_documentacion.py --sin-marcar # genera sin marcar la linea base
"""
import html
import re
import sys
import unicodedata
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

AQUI = Path(__file__).resolve().parent
MD = AQUI / 'Documentacion_Proceso_Marine.md'
HTML = AQUI / 'Documentacion_Proceso_Marine.html'
DOCX = AQUI / 'Documentacion_Proceso_Marine.docx'
PLANTILLA = AQUI / 'plantilla_documentacion.html'

RE_LI = re.compile(r'^(\s*)(\d+\.|-)\s+(.*)$')
RE_INLINE = re.compile(r'(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*)')


# ----------------------------------------------------------------------------- parser de bloques
def parsear(texto: str):
    """Lista de bloques: (tipo, datos). Tipos: h1,h2,h3,p,ul,ol,table,quote,code,hr."""
    lineas = texto.split('\n')
    i, bloques = 0, []
    while i < len(lineas):
        l = lineas[i]
        if not l.strip():
            i += 1
        elif l.startswith('```'):
            j = i + 1
            while not lineas[j].startswith('```'):
                j += 1
            bloques.append(('code', '\n'.join(lineas[i + 1:j])))
            i = j + 1
        elif re.match(r'^---+\s*$', l):
            bloques.append(('hr', None)); i += 1
        elif l.startswith('### '):
            bloques.append(('h3', l[4:].strip())); i += 1
        elif l.startswith('## '):
            bloques.append(('h2', l[3:].strip())); i += 1
        elif l.startswith('# '):
            bloques.append(('h1', l[2:].strip())); i += 1
        elif l.startswith('|'):
            j = i
            while j < len(lineas) and lineas[j].startswith('|'):
                j += 1
            filas = [[c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', r.strip())[1:-1]]
                     for r in lineas[i:j] if not re.match(r'^\|[-| :]+\|$', r)]
            bloques.append(('table', filas)); i = j
        elif l.startswith('>'):
            j = i
            while j < len(lineas) and lineas[j].startswith('>'):
                j += 1
            bloques.append(('quote', ' '.join(x.lstrip('> ').strip() for x in lineas[i:j]))); i = j
        elif RE_LI.match(l):
            j, items = i, []
            while j < len(lineas) and RE_LI.match(lineas[j]):
                m = RE_LI.match(lineas[j])
                items.append((len(m[1]) // 2, m[2].endswith('.'), m[3])); j += 1
            bloques.append(('list', items)); i = j
        else:
            j = i
            while j < len(lineas) and lineas[j].strip() and not re.match(r'^(#|\||>|```|---)', lineas[j]) \
                    and not RE_LI.match(lineas[j]):
                j += 1
            bloques.append(('p', ' '.join(x.strip() for x in lineas[i:j]))); i = j
    return bloques


# ----------------------------------------------------------------------------- HTML
def inline_html(s: str) -> str:
    out, pos = [], 0
    for m in RE_INLINE.finditer(s):
        out.append(html.escape(s[pos:m.start()], quote=False))
        tok = m[0]
        if tok.startswith('**'):
            out.append(f'<strong>{inline_html(tok[2:-2])}</strong>')
        elif tok.startswith('`'):
            out.append(f'<code>{html.escape(tok[1:-1], quote=False)}</code>')
        else:
            out.append(f'<em>{html.escape(tok[1:-1], quote=False)}</em>')
        pos = m.end()
    out.append(html.escape(s[pos:], quote=False))
    return ''.join(out)


def slug(s: str) -> str:
    s = re.sub(r'[`*]', '', s).lower()
    s = unicodedata.normalize('NFC', s)
    return re.sub(r'[^\w]+', '-', s).strip('-')


def lista_html(items) -> str:
    out, pila = [], []  # pila de (nivel, etiqueta)
    for nivel, ordenada, txt in items:
        tag = 'ol' if ordenada else 'ul'
        while pila and pila[-1][0] > nivel:
            out.append(f'</li></{pila.pop()[1]}>')
        if pila and pila[-1][0] == nivel:
            out.append('</li>')
        if not pila or pila[-1][0] < nivel:
            out.append(f'<{tag}>'); pila.append((nivel, tag))
        out.append(f'<li>{inline_html(txt)}')
    while pila:
        out.append(f'</li></{pila.pop()[1]}>')
    return ''.join(out)


def a_html(bloques) -> str:
    out = []
    for tipo, d in bloques:
        if tipo in ('h1', 'h2', 'h3'):
            out.append(f'<{tipo} id="{slug(d)}">{inline_html(d)}</{tipo}>')
        elif tipo == 'p':
            out.append(f'<p>{inline_html(d)}</p>')
        elif tipo == 'quote':
            out.append(f'<blockquote><p>{inline_html(d)}</p></blockquote>')
        elif tipo == 'hr':
            out.append('<hr />')
        elif tipo == 'code':
            out.append(f'<pre><code>{html.escape(d, quote=False)}</code></pre>')
        elif tipo == 'list':
            out.append(lista_html(d))
        elif tipo == 'table':
            cab, *filas = d
            h = ''.join(f'<th>{inline_html(c)}</th>' for c in cab)
            f = ''.join('<tr>' + ''.join(f'<td>{inline_html(c)}</td>' for c in fila) + '</tr>' for fila in filas)
            out.append(f'<table><thead><tr>{h}</tr></thead><tbody>{f}</tbody></table>')
    return '\n'.join(out)


# ----------------------------------------------------------------------------- DOCX
def runs(par, s: str, base_mono=False):
    pos = 0
    for m in RE_INLINE.finditer(s):
        if m.start() > pos:
            r = par.add_run(s[pos:m.start()])
            if base_mono: r.font.name = 'Consolas'
        tok = m[0]
        if tok.startswith('**'):
            runs_bold(par, tok[2:-2])
        elif tok.startswith('`'):
            r = par.add_run(tok[1:-1]); r.font.name = 'Consolas'; r.font.size = Pt(9.5)
        else:
            r = par.add_run(tok[1:-1]); r.italic = True
        pos = m.end()
    if pos < len(s):
        par.add_run(s[pos:])


def runs_bold(par, s: str):
    for part in re.split(r'(`[^`]+`)', s):
        if part.startswith('`'):
            r = par.add_run(part[1:-1]); r.font.name = 'Consolas'; r.font.size = Pt(9.5); r.bold = True
        elif part:
            par.add_run(part).bold = True


def sombrear(celda, color):
    tcPr = celda._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), color)
    tcPr.append(sh)


def a_docx(bloques, ruta: Path):
    doc = Document()
    st = doc.styles['Normal']; st.font.name = 'Calibri'; st.font.size = Pt(11)
    sec = doc.sections[0]
    for lado in ('left_margin', 'right_margin'):
        setattr(sec, lado, Pt(60))
    ENC = {'h1': 1, 'h2': 2, 'h3': 3}
    for tipo, d in bloques:
        if tipo in ENC:
            h = doc.add_heading(level=ENC[tipo]); runs(h, d)
            for r in h.runs: r.font.color.rgb = RGBColor(0x0F, 0x4C, 0x81)
        elif tipo == 'p':
            runs(doc.add_paragraph(), d)
        elif tipo == 'quote':
            p = doc.add_paragraph(); p.paragraph_format.left_indent = Pt(18); runs(p, d)
            for r in p.runs: r.italic = True
        elif tipo == 'hr':
            pass
        elif tipo == 'code':
            for l in d.split('\n'):
                p = doc.add_paragraph(); p.paragraph_format.left_indent = Pt(14)
                p.paragraph_format.space_after = Pt(0)
                r = p.add_run(l or ' '); r.font.name = 'Consolas'; r.font.size = Pt(9.5)
            doc.add_paragraph()
        elif tipo == 'list':
            for nivel, ordenada, txt in d:
                estilo = ('List Number' if ordenada else 'List Bullet') + (f' {nivel + 1}' if nivel else '')
                try:
                    p = doc.add_paragraph(style=estilo)
                except KeyError:
                    p = doc.add_paragraph(style='List Number' if ordenada else 'List Bullet')
                    p.paragraph_format.left_indent = Pt(18 * (nivel + 1))
                runs(p, txt)
        elif tipo == 'table':
            cab, *filas = d
            ncol = len(cab)
            t = doc.add_table(rows=1, cols=ncol); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
            for c, txt in zip(t.rows[0].cells, cab):
                c.text = ''; runs_bold(c.paragraphs[0], txt); sombrear(c, 'E8F0F8')
            for fila in filas:
                cells = t.add_row().cells
                for c, txt in zip(cells, fila + [''] * (ncol - len(fila))):
                    c.text = ''; runs(c.paragraphs[0], txt)
            for fila in t.rows:
                for c in fila.cells:
                    for p in c.paragraphs:
                        for r in p.runs: r.font.size = Pt(9.5)
            doc.add_paragraph()
    doc.save(ruta)


# ----------------------------------------------------------------------------- main
def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    bloques = parsear(MD.read_text(encoding='utf-8'))
    # los dos primeros parrafos (titulo y subtitulo) van en la cabecera de la plantilla
    titulo = bloques[0][1] if bloques[0][0] == 'p' else 'Documentacion del Proceso Marine'
    cuerpo = bloques[2:] if bloques[0][0] == 'p' and bloques[1][0] == 'p' else bloques
    HTML.write_text(PLANTILLA.read_text(encoding='utf-8').replace('{{CONTENIDO}}', a_html(cuerpo)), encoding='utf-8')
    doc_bloques = ([('h1', titulo)] if False else []) + cuerpo
    a_docx([('p', f'**{titulo}**'), bloques[1]] + doc_bloques if bloques[1][0] == 'p' else doc_bloques, DOCX)
    print(f'Generados: {HTML.name} y {DOCX.name}  ({len(bloques)} bloques)')
    if '--sin-marcar' not in sys.argv:
        import revisar_documentacion
        revisar_documentacion.marcar()


if __name__ == '__main__':
    main()
