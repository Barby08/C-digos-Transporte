"""Trae los archivos finales de Contabilidad (AP AE / AP CL / AP VA 'vf') desde la nube (OneDrive)
a Insumos\\Contabilidad\\<periodo>, que es donde los lee el programa 0 de Marine.

Origen (sincronizado por OneDrive):
    04-ACC - 01-CH\\07-AP\\<MM>\\{1-AE | 3-CL | 6-VA}\\02-Final\\02-Working documents\\yymmdd AAAA MM AP XX vf.xls[x]

Solo COPIA (no mueve ni modifica nada en la nube). Si hay varias versiones 'vf' toma la mas reciente
(el nombre empieza con la fecha yymmdd). Si el archivo ya esta en destino con el mismo tamano, lo omite.

Uso:
    python traer_contabilidad.py 202611
    python traer_contabilidad.py            # mes anterior al actual
Devuelve codigo 0 si estan los tres archivos, 1 si falta alguno.
"""
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ORIGEN = Path(r"C:\Users\IKAL14\OneDrive - Kot Insurance Company AG\04-ACC - 01-CH\07-AP")
DESTINO = Path(r"C:\Users\IKAL14\Documents\Integral\Insumos\Contabilidad")
CONCEPTOS = {"AE": "1-AE", "CL": "3-CL", "VA": "6-VA"}  # sufijo del archivo -> carpeta en 07-AP


def periodo_por_defecto() -> str:
    hoy = datetime.now()
    y, m = (hoy.year - 1, 12) if hoy.month == 1 else (hoy.year, hoy.month - 1)
    return f"{y}{m:02d}"


def buscar_vf(periodo: str, concepto: str) -> Path | None:
    anio, mes = periodo[:4], periodo[4:]
    carpeta = ORIGEN / mes / CONCEPTOS[concepto] / "02-Final" / "02-Working documents"
    if not carpeta.is_dir():
        return None
    rx = re.compile(rf"^\d{{6}} {anio} {mes} AP {concepto} vf\.xlsx?$", re.I)
    candidatos = sorted(f for f in carpeta.iterdir() if rx.match(f.name) and not f.name.startswith("~$"))
    return candidatos[-1] if candidatos else None


def traer(periodo: str) -> tuple[bool, list[str]]:
    """Copia los vf del periodo. Devuelve (completo, lineas_de_estado)."""
    destino = DESTINO / periodo
    destino.mkdir(parents=True, exist_ok=True)
    completo, log = True, []
    for concepto in CONCEPTOS:
        origen = buscar_vf(periodo, concepto)
        if origen is None:
            completo = False
            log.append(f"  [FALTA] AP {concepto} vf del periodo {periodo} (aun no esta en la nube)")
            continue
        final = destino / origen.name
        if final.exists() and final.stat().st_size == origen.stat().st_size:
            log.append(f"  [YA ESTA] {origen.name}")
            continue
        shutil.copy2(origen, final)
        log.append(f"  [COPIADO] {origen.name}")
    return completo, log


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    periodo = sys.argv[1] if len(sys.argv) > 1 else periodo_por_defecto()
    if not re.fullmatch(r"\d{6}", periodo) or not 1 <= int(periodo[4:]) <= 12:
        print("Indica el periodo como AAAAMM")
        return 2
    print(f"Contabilidad {periodo}: {ORIGEN} -> {DESTINO / periodo}")
    completo, log = traer(periodo)
    print("\n".join(log))
    print("Contabilidad completa." if completo else "Contabilidad INCOMPLETA: falta algun archivo.")
    return 0 if completo else 1


if __name__ == "__main__":
    sys.exit(main())
