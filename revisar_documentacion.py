"""Revisa si el codigo del proceso Marine cambio desde la ultima vez que se actualizo la documentacion.

Compara (ignorando los cambios de periodo AAAAMM y las salidas de los notebooks) los notebooks, los
scripts del proceso y config_marine.py contra la foto guardada en Documentacion_estado/.

Uso:
    python revisar_documentacion.py            # revisa; codigo de salida 0 = sin cambios, 10 = hay cambios, 11 = sin linea base
    python revisar_documentacion.py --marcar   # guarda la foto actual (lo hace generar_documentacion.py)

Salida pensada para la tarea mensual: si dice SIN CAMBIOS no hay nada que hacer.
"""
import difflib
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ESTADO = AQUI / 'Documentacion_estado'
ARCHIVOS = [
    '0.-Previo Marine.ipynb',
    '1.-Carga de Bases Marine.ipynb',
    '2.-Actualizacion Contable Marine.ipynb',
    '3.-Validaciones Contables Marine.ipynb',
    '4.-Limpieza Datos Marine.ipynb',
    '5.-Actualización de Tablas Marine.ipynb',
    'correr_marine.py',
    'run_actualizacion_marine.py',
    'run_actualizacion_marine.bat',
    'traer_contabilidad.py',
    'descargar_adjuntos_outlook.py',
    'procesar_bordereaux_descargas.py',
    'Diccionarios/config_marine.py',
]
RE_PERIODO = re.compile(r'(?<!\d)20\d{2}(?:0[1-9]|1[0-2])(?!\d)')


def normalizado(ruta: Path) -> str:
    """Texto comparable: codigo y markdown de los notebooks (sin salidas) o el texto del script; periodos enmascarados."""
    if ruta.suffix == '.ipynb':
        nb = json.loads(ruta.read_text(encoding='utf-8'))
        partes = [f"#### [{c['cell_type']}]\n" + ''.join(c['source']) for c in nb['cells']]
        txt = '\n'.join(partes)
    else:
        txt = ruta.read_text(encoding='utf-8', errors='replace')
    lineas = [RE_PERIODO.sub('AAAAMM', l.rstrip()) for l in txt.replace('\r\n', '\n').split('\n')]
    return '\n'.join(lineas).strip('\n') + '\n'


def nombre_foto(archivo: str) -> Path:
    return ESTADO / (archivo.replace('/', '__') + '.txt')


def marcar() -> None:
    ESTADO.mkdir(exist_ok=True)
    hashes = {}
    for a in ARCHIVOS:
        r = AQUI / a
        if not r.exists():
            continue
        txt = normalizado(r)
        nombre_foto(a).write_text(txt, encoding='utf-8')
        hashes[a] = hashlib.sha256(txt.encode('utf-8')).hexdigest()
    (ESTADO / 'estado.json').write_text(
        json.dumps({'actualizado': datetime.now().isoformat(timespec='seconds'), 'archivos': hashes}, indent=2),
        encoding='utf-8')
    print(f'Linea base de la documentacion guardada ({len(hashes)} archivos).')


def revisar() -> int:
    f = ESTADO / 'estado.json'
    if not f.exists():
        print('SIN LINEA BASE: la documentacion nunca se ha marcado como actualizada.')
        return 11
    base = json.loads(f.read_text(encoding='utf-8'))
    cambios = []
    for a in ARCHIVOS:
        r = AQUI / a
        foto = nombre_foto(a)
        existe, tenia = r.exists(), a in base['archivos']
        if not existe and tenia:
            cambios.append((a, 'ELIMINADO', []))
        elif existe and not tenia:
            cambios.append((a, 'NUEVO', normalizado(r).splitlines()))
        elif existe:
            nuevo = normalizado(r)
            if hashlib.sha256(nuevo.encode('utf-8')).hexdigest() != base['archivos'][a]:
                viejo = foto.read_text(encoding='utf-8') if foto.exists() else ''
                d = [l for l in difflib.unified_diff(viejo.splitlines(), nuevo.splitlines(), lineterm='', n=0)
                     if not l.startswith(('---', '+++', '@@'))]
                cambios.append((a, 'MODIFICADO', d))
    if not cambios:
        print(f"SIN CAMBIOS: la documentacion esta al dia (ultima actualizacion {base['actualizado']}).")
        return 0
    print(f"HAY CAMBIOS en {len(cambios)} archivo(s) desde la ultima actualizacion ({base['actualizado']}):")
    for a, tipo, d in cambios:
        print(f'\n=== {tipo}: {a} ({len(d)} lineas de diferencia)')
        for l in d[:300]:
            print(l[:240])
        if len(d) > 300:
            print(f'... ({len(d) - 300} lineas mas)')
    return 10


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if '--marcar' in sys.argv:
        marcar()
        sys.exit(0)
    sys.exit(revisar())
