"""Actualizacion mensual de Marine con aviso por correo (equivalente a run_actualizacion_vida.py).

Corre correr_marine.py (programas 0 a 5, incluida la carga a SQL Server) para un periodo y, al final,
manda un correo con el estado: OK / OK CON AVISOS / ERROR.

Uso:
    python run_actualizacion_marine.py 202610                 # periodo anterior = ultimo ya ejecutado
    python run_actualizacion_marine.py 202610 --ant 202609
    python run_actualizacion_marine.py 202610 --desde 2       # reanuda desde el programa 2
    python run_actualizacion_marine.py 202610 --sin-sql       # solo programas 0 a 4
    python run_actualizacion_marine.py 202610 --modo pantalla # no envia correo, solo resumen en pantalla
    python run_actualizacion_marine.py --prueba-correo        # prueba el correo sin correr el proceso

Un fallo del correo nunca aborta la corrida: el resumen siempre queda en pantalla y en
ejecuciones_marine/<periodo>/resumen_*.txt|html.
"""
import argparse
import html
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EJECUCIONES = AQUI / 'ejecuciones_marine'
RUTA_MARINE = Path(r"C:\Users\IKAL14\Documents\Integral\Marine")  # misma ruta base que los notebooks
DESTINATARIOS = ["barbara.gomez@ikalre.ch"]
PREFIJO_ASUNTO = "[Marine - Actualizacion Mensual]"

RE_PASO_OK = re.compile(r'^→ (?P<nombre>.+?) \(\d+ var\) .*?✓ \((?P<seg>\d+)s\)')
RE_PASO_INICIO = re.compile(r'^→ (?P<nombre>.+?) \(\d+ var\)')


def periodo_anterior_por_defecto(periodo: str) -> str:
    """Ultimo periodo ya corrido hasta el programa 4 (carpeta en ejecuciones_marine) menor al pedido."""
    previos = sorted(
        p.name for p in EJECUCIONES.glob('[0-9][0-9][0-9][0-9][0-9][0-9]')
        if p.name < periodo and (p / '4.-Limpieza Datos Marine.ipynb').exists()
    )
    if previos:
        return previos[-1]
    y, m = divmod(int(periodo), 100)
    return str((y - 1) * 100 + 12 if m == 1 else int(periodo) - 1)


def correr(periodo: str, ant: str, desde: str, con_sql: bool) -> tuple[int, list[str]]:
    cmd = [sys.executable, str(AQUI / 'correr_marine.py'), periodo, '--ant', ant, '--desde', desde]
    if con_sql:
        cmd += ['--con-sql', '--hasta', '5']
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'}
    lineas: list[str] = []
    proc = subprocess.Popen(cmd, cwd=AQUI, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding='utf-8', errors='replace')
    for linea in proc.stdout:
        linea = linea.rstrip('\n')
        lineas.append(linea)
        print(linea, flush=True)
    return proc.wait(), lineas


def interpretar(codigo: int, lineas: list[str]) -> tuple[str, list[dict], str]:
    """Devuelve (estado, pasos, detalle_error). pasos = [{nombre, estado, seg}]."""
    pasos: list[dict] = []
    for i, l in enumerate(lineas):
        if (m := RE_PASO_OK.match(l)):
            pasos.append({'nombre': m['nombre'], 'estado': 'OK', 'seg': int(m['seg'])})
        elif '⚠ FALLO nb3' in l:
            pasos.append({'nombre': '3.-Validaciones Contables Marine.ipynb', 'estado': 'AVISO',
                          'detalle': l.split('⚠ FALLO nb3', 1)[1].strip(' :(),')})
        elif '✗ FALLO' in l and (m := RE_PASO_INICIO.match(l)):
            pasos.append({'nombre': m['nombre'], 'estado': 'ERROR'})
    error = ''
    if codigo != 0:
        if not any(p['estado'] == 'ERROR' for p in pasos):
            # fallo antes de iniciar un paso (periodo invalido, sin variable de periodo, etc.)
            pasos.append({'nombre': 'corredor', 'estado': 'ERROR'})
        error = '\n'.join(lineas[-40:])
        estado = 'ERROR'
    elif any(p['estado'] == 'AVISO' for p in pasos):
        estado = 'OK CON AVISOS'
    else:
        estado = 'OK'
    return estado, pasos, error


def archivos_incidencias(periodo: str) -> list[str]:
    """Archivos de auditoria generados en Incidencias/<periodo> (los que dejan los programas 1 y 2)."""
    carpeta = RUTA_MARINE / 'Incidencias' / periodo
    if not carpeta.is_dir():
        return []
    return sorted(f.name for f in carpeta.glob('*.xlsx') if not f.name.startswith('~$'))


def construir_texto(estado: str, periodo: str, ant: str, pasos: list[dict], incidencias: list[str],
                    error: str, con_sql: bool, duracion: int) -> str:
    L = [f"Actualizacion mensual Marine - {datetime.now():%Y-%m-%d %H:%M}",
         f"Estado general: {estado}",
         f"Periodo procesado: {periodo} (anterior: {ant})",
         f"Carga a SQL Server: {'incluida (programa 5)' if con_sql else 'no incluida'}",
         f"Duracion: {duracion // 60} min {duracion % 60} s", "", "Resultado por programa:"]
    for p in pasos:
        marca = {'OK': 'OK   ', 'AVISO': 'AVISO', 'ERROR': 'ERROR'}[p['estado']]
        extra = f" ({p['seg']}s)" if 'seg' in p else ''
        L.append(f"  [{marca}] {p['nombre']}{extra}")
        if p.get('detalle'):
            L.append(f"          {p['detalle']}")
    if incidencias:
        L += ["", f"Archivos de auditoria en Incidencias/{periodo}:"] + [f"  - {n}" for n in incidencias]
    if estado == 'OK CON AVISOS':
        L += ["", "Aviso: el programa 3 (validaciones) fallo pero no es fatal; el resto de la cadena corrio completa."]
    if error:
        L += ["", "Detalle del error (ultimas lineas):", error,
              "", f"Notebooks ejecutados con sus salidas: {EJECUCIONES / periodo}",
              f"Para reanudar: python run_actualizacion_marine.py {periodo} --ant {ant} --desde <paso>"]
    return '\n'.join(L)


def construir_html(texto: str, estado: str) -> str:
    color = {'OK': '#245c4f', 'OK CON AVISOS': '#b59525', 'ERROR': '#b00020'}.get(estado, '#131312')
    cuerpo = html.escape(texto).replace('\n', '<br>').replace('  ', '&nbsp;&nbsp;')
    return (f"<div style='font-family:Segoe UI,Arial,sans-serif;font-size:13px;color:#131312'>"
            f"<h2 style='color:{color};margin:0 0 8px'>Marine: {html.escape(estado)}</h2>{cuerpo}</div>")


def enviar_outlook(destinatarios: list[str], asunto: str, cuerpo_html: str) -> None:
    import win32com.client  # type: ignore

    def disponible() -> bool:
        try:
            win32com.client.Dispatch("Outlook.Application")
            return True
        except Exception:
            return False

    if not disponible():
        for ruta in (r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
                     r"C:\Program Files (x86)\Microsoft Office\root\Office16\OUTLOOK.EXE"):
            if Path(ruta).exists():
                subprocess.Popen([ruta])
                break
        t0 = time.time()
        while time.time() - t0 < 30 and not disponible():
            time.sleep(2)
    outlook = win32com.client.Dispatch("Outlook.Application")
    mail = outlook.CreateItem(0)
    mail.To = "; ".join(destinatarios)
    mail.Subject = asunto
    mail.HTMLBody = cuerpo_html
    mail.Send()

    # Desde un script, el correo a veces queda atorado en la Bandeja de salida: si despues de unos segundos
    # sigue ahi, se reenvia ese item puntual (no se fuerza un Enviar/Recibir general).
    salida = outlook.GetNamespace("MAPI").GetDefaultFolder(4)  # 4 = olFolderOutbox
    for intento in range(3):
        time.sleep(10)
        pendientes = [m for m in salida.Items if m.Subject == asunto]
        if not pendientes:
            return
        print(f'El correo sigue en la Bandeja de salida; reenviando (intento {intento + 1}/3)...', flush=True)
        for m in pendientes:
            m.Send()
    time.sleep(10)
    if any(m.Subject == asunto for m in salida.Items):
        raise RuntimeError('el correo sigue en la Bandeja de salida de Outlook')


def notificar(modo: str, destinatarios: list[str], asunto: str, texto: str, cuerpo_html: str, carpeta: Path) -> None:
    print('=' * 78, asunto, '-' * 78, texto, '=' * 78, sep='\n', flush=True)
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        (carpeta / f'resumen_{ts}.txt').write_text(asunto + '\n\n' + texto, encoding='utf-8')
        (carpeta / f'resumen_{ts}.html').write_text(cuerpo_html, encoding='utf-8')
    except Exception as exc:  # noqa: BLE001
        print(f'No se pudo guardar la copia del resumen: {exc}')
    if modo == 'outlook':
        try:
            enviar_outlook(destinatarios, asunto, cuerpo_html)
            print(f"Correo enviado a: {', '.join(destinatarios)}")
        except Exception as exc:  # noqa: BLE001
            print(f'No se pudo enviar el correo por Outlook ({exc}). El resumen quedo en pantalla y en disco.')


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description='Actualizacion mensual Marine con correo de estado')
    ap.add_argument('periodo', nargs='?', help='AAAAMM a procesar')
    ap.add_argument('--ant', help='periodo anterior (por defecto, el ultimo ya ejecutado)')
    ap.add_argument('--desde', default='0', choices=list('012345'), help='programa desde el cual correr')
    ap.add_argument('--sin-sql', action='store_true', help='no incluye el programa 5 (carga a SQL Server)')
    ap.add_argument('--sin-conta', action='store_true', help='no trae los archivos de Contabilidad desde la nube')
    ap.add_argument('--modo', default='outlook', choices=['outlook', 'pantalla'], help='outlook envia correo; pantalla no')
    ap.add_argument('--para', nargs='+', default=DESTINATARIOS, help='destinatarios del correo')
    ap.add_argument('--prueba-correo', action='store_true', help='envia un correo de prueba sin correr el proceso')
    a = ap.parse_args()

    if a.prueba_correo:
        texto = construir_texto('OK', '000000', '000000',
                                [{'nombre': 'Prueba de correo (no se corrio el proceso)', 'estado': 'OK', 'seg': 0}],
                                [], '', False, 0)
        notificar(a.modo, a.para, f'{PREFIJO_ASUNTO} PRUEBA', texto, construir_html(texto, 'OK'), EJECUCIONES / 'pruebas')
        return 0

    if not a.periodo or not re.fullmatch(r'\d{6}', a.periodo) or not 1 <= int(a.periodo[4:]) <= 12:
        ap.error('indica el periodo como AAAAMM')
    ant = a.ant or periodo_anterior_por_defecto(a.periodo)
    con_sql = not a.sin_sql
    print(f'Marine {a.periodo} (anterior {ant}), desde programa {a.desde}, SQL: {"si" if con_sql else "no"}', flush=True)

    if a.desde == '0' and not a.sin_conta:
        from traer_contabilidad import traer  # copia los AP AE/CL/VA vf desde la nube
        completo, log = traer(a.periodo)
        print('Contabilidad desde la nube:', *log, sep='\n', flush=True)
        if not completo:
            print('Faltan archivos de Contabilidad en la nube; no se corre el proceso '
                  '(usa --sin-conta si ya los pusiste a mano).', flush=True)
            return 1

    t0 = time.time()
    codigo, lineas = correr(a.periodo, ant, a.desde, con_sql)
    estado, pasos, error = interpretar(codigo, lineas)
    texto = construir_texto(estado, a.periodo, ant, pasos, archivos_incidencias(a.periodo), error,
                            con_sql, int(time.time() - t0))
    notificar(a.modo, a.para, f'{PREFIJO_ASUNTO} {a.periodo}: {estado}', texto, construir_html(texto, estado),
              EJECUCIONES / a.periodo)
    return 0 if codigo == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
