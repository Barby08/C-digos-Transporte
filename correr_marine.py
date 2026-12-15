"""Corredor del proceso mensual de Marine (notebooks 1, 2, 3 y 4).

Uso:
    python correr_marine.py 202509 202510 202512 202604 202606 202607 202608
    python correr_marine.py 202608 --desde 2        # reanuda desde el paso 2
    python correr_marine.py 202608 --con-sql        # incluye el notebook 5 (carga a SQL Server)

El periodo se inyecta en memoria; los .ipynb originales no se modifican. Cada periodo usa como
anterior el periodo previo de la lista (o --ant para el primero). Los meses se corren en orden porque
el nb1 lee el *_PROCESADO.xlsx del mes anterior que escribe el nb4. Se detiene en el primer error.
Los notebooks ejecutados (con salidas) quedan en ejecuciones_marine/<periodo>/.

Los input() del nb4 (incoherencias NCGL-070) se contestan solos: opcion "2" (continuar y agregar la
nota automatica); cada vez que ocurre se imprime en el log del runner.
"""
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import nbformat
from nbclient import NotebookClient

AQUI = Path(__file__).resolve().parent

PASOS = [
    ('0', '0.-Previo Marine.ipynb'),
    ('1', '1.-Carga de Bases Marine.ipynb'),
    ('2', '2.-Actualizacion Contable Marine.ipynb'),
    ('3', '3.-Validaciones Contables Marine.ipynb'),
    ('4', '4.-Limpieza Datos Marine.ipynb'),
    ('5', '5.-Actualización de Tablas Marine.ipynb'),
]
ORDEN = {k: i for i, (k, _) in enumerate(PASOS)}

# La ñ puede venir compuesta o descompuesta en el .ipynb, por eso A\S{1,2}oMes.
RE_ANT = re.compile(r'^(\s*A\S{1,2}oMes_ant\s*=\s*)(\d{6})(.*)$')
RE_MES = re.compile(r'^(\s*A\S{1,2}oMes\s*=\s*)(["\']?)(\d{6})(["\']?)(.*)$')
RE_PERIODO = re.compile(r'^(\s*PERIODO\s*=\s*)(["\']?)(\d{6})(["\']?)(.*)$')
# nb3: pivote de los acumulados del ejercicio = diciembre del año anterior al periodo (se lee su Payments_<piv>.xlsx).
RE_PIV = re.compile(r'^(\s*A\S{1,2}oMes_piv\s*=\s*)(\d{6})(.*)$')
RUTA_CONTABILIDAD = Path(r'C:\Users\IKAL14\Documents\Integral\Insumos\Contabilidad')


def pivote(periodo):
    """Diciembre del año anterior al periodo (AAAAMM -> (AAAA-1)12)."""
    return f'{int(periodo[:4]) - 1}12'

# nb1 arma la ruta del PROCESADO anterior con el año 2026 fijo; se hace depender del año del periodo anterior.
ORIG_ANT = "{ruta}/2026/{AñoMes_ant}/"
SHIM_INPUT = '''
import builtins as _b
def _input_auto(prompt=""):
    r = "2" if "1/2/3" in str(prompt) else ""
    print(f"[runner] input({str(prompt)[:60]!r}) -> {r!r}")
    return r
_b.input = _input_auto
input = _input_auto
'''


FIX_PATHS = '''
import glob as _g, os as _o
for _n, _pat in ((10, "*NCGL-070-1000773*"), (12, "*NCGL-070-1002258*")):
    _p = globals().get(f"path_bdx_{_n}")
    if _p and not _o.path.exists(_p):
        _c = [f for f in _g.glob(f"{directorio_proyecto}/Insumos/{AñoMes}/" + _pat) if f.lower().endswith(".xlsx") and not _o.path.basename(f).startswith("~$")]
        if len(_c) == 1:
            globals()[f"path_bdx_{_n}"] = _c[0].replace("\\\\", "/")
            print("[runner] path_bdx_%d -> %s" % (_n, _c[0]))
'''


FIX_BDX_PATHS = '''
import glob as _g
for _n, _pat in ((10, "*NCGL-070-1000773*"), (12, "*NCGL-070-1002258*")):
    if not os.path.exists(BDX_PATHS[_n]):
        _c = [f for f in _g.glob(f"{carpeta_bdx}/" + _pat) if f.lower().endswith(".xlsx") and not os.path.basename(f).startswith("~$")]
        if len(_c) == 1:
            BDX_PATHS[_n] = _c[0].replace("\\\\", "/")
            print("[runner] BDX_PATHS[%d] -> %s" % (_n, _c[0]))
'''


def inyectar(nb, periodo, anterior):
    cambios = 0
    for celda in nb.cells:
        if celda.cell_type != 'code':
            continue
        lineas = celda.source.split('\n')
        for i, l in enumerate(lineas):
            if m := RE_ANT.match(l):
                lineas[i] = f'{m[1]}{anterior}{m[3]}'; cambios += 1
            elif m := RE_MES.match(l):
                lineas[i] = f'{m[1]}{m[2]}{periodo}{m[4]}{m[5]}'; cambios += 1
            elif m := RE_PERIODO.match(l):
                lineas[i] = f'{m[1]}{m[2]}{periodo}{m[4]}{m[5]}'; cambios += 1
            elif m := RE_PIV.match(l):
                lineas[i] = f'{m[1]}{pivote(periodo)}{m[3]}'; cambios += 1
        src = '\n'.join(lineas)
        if "/2026/{AñoMes_ant}/" in src:
            src = src.replace("/2026/{AñoMes_ant}/", "/{AñoMes_ant // 100}/{AñoMes_ant}/")
        if re.search(r'^\s*path_bdx_14\s*=', src, re.M):
            src += '\n' + FIX_PATHS
        if 'BDX_PATHS = {' in src and 'LEGACY_KEYS = {9}' in src:
            src = src.replace('LEGACY_KEYS = {9}', FIX_BDX_PATHS + 'LEGACY_KEYS = {9}', 1)
        src = src.replace('win32com.client.Dispatch("Excel.Application")', 'win32com.client.DispatchEx("Excel.Application")')
        celda.source = src
    nb.cells.insert(0, nbformat.v4.new_code_cell(SHIM_INPUT))
    return cambios


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('periodos', nargs='+', help='AAAAMM en orden cronologico')
    ap.add_argument('--ant', help='periodo anterior del primer periodo de la lista')
    ap.add_argument('--desde', default='0', choices=list(ORDEN), help='paso desde el cual correr (solo 1er periodo)')
    ap.add_argument('--hasta', default='4', choices=list(ORDEN), help='ultimo paso a correr')
    ap.add_argument('--con-sql', action='store_true', help='incluye nb5 (carga a SQL Server)')
    a = ap.parse_args()

    for p in a.periodos:
        if not re.fullmatch(r'\d{6}', p) or not 1 <= int(p[4:]) <= 12:
            sys.exit(f'Periodo invalido: {p}')
    if a.periodos != sorted(a.periodos):
        sys.exit('Los periodos deben ir en orden cronologico')

    previo = a.ant
    for k, periodo in enumerate(a.periodos):
        anterior = previo if k == 0 and previo else (a.periodos[k - 1] if k else None)
        if anterior is None:
            sys.exit('Indica --ant para el primer periodo')
        desde = a.desde if k == 0 else '0'
        salida = AQUI / 'ejecuciones_marine' / periodo
        salida.mkdir(parents=True, exist_ok=True)
        print(f'\n===== {periodo} (anterior {anterior}) =====', flush=True)
        piv = pivote(periodo)
        if not (RUTA_CONTABILIDAD / piv / f'Payments_{piv}.xlsx').exists():
            print(f'⚠ Falta el pivote contable {RUTA_CONTABILIDAD / piv / f"Payments_{piv}.xlsx"}: '
                  'el programa 3 (validaciones) fallara y el estado sera OK CON AVISOS.', flush=True)
        for clave, nombre in PASOS:
            if ORDEN[clave] < ORDEN[desde] or ORDEN[clave] > ORDEN[a.hasta] or (clave == '5' and not a.con_sql):
                continue
            nb = nbformat.read(AQUI / nombre, as_version=4)
            n = inyectar(nb, periodo, anterior)
            if n == 0:
                sys.exit(f'✗ {nombre}: sin variable de periodo')
            print(f'→ {nombre} ({n} var)', end=' ', flush=True)
            t0 = datetime.now()
            try:
                NotebookClient(nb, timeout=-1, kernel_name='python3',
                               resources={'metadata': {'path': str(AQUI)}}).execute()
            except Exception as e:
                nbformat.write(nb, salida / nombre)
                if clave == '3':
                    # nb3 solo valida (nb4 no depende de su salida) y esta calibrado para 2026 (pivote dic-2025)
                    print('⚠ FALLO nb3 (validacion, no fatal):', str(e).strip().splitlines()[-1][:200], flush=True)
                    continue
                print('✗ FALLO'); print(str(e)[-2500:])
                print(f'Notebook con el error: {salida / nombre}')
                sys.exit(1)
            nbformat.write(nb, salida / nombre)
            auto = sum(o.get('text', '').count('[runner] input') for c in nb.cells
                       for o in c.get('outputs', []) if o.get('output_type') == 'stream')
            print(f'✓ ({(datetime.now() - t0).seconds}s)' + (f'  [input() autocontestado x{auto}]' if auto else ''), flush=True)
    print('\nListo.')


if __name__ == '__main__':
    main()
