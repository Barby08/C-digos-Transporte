Documentacion del Proceso Marine

Transporte, Carga y Embarcaciones · Cierre mensual de siniestros · Area Actuarial, Kot Insurance Company AG

# 1. Para qué sirve este proceso

Cada mes, las aseguradoras cedentes (Inbursa, Atlas, Banorte, Mapfre) envían a Kot un reporte de siniestros llamado **BDX** (bordereaux). Ese reporte dice, siniestro por siniestro, cuánto esperan pagar y cuánto ya pagaron.

Por otro lado, Contabilidad lleva su propio registro de los pagos que efectivamente salieron de caja.

El proceso Marine hace tres cosas:

1. **Unifica** los BDX de todas las cedentes en una sola base con el mismo formato.
2. **Actualiza** la base del mes anterior con la información nueva y calcula la **reserva pendiente (OSLR)** de cada siniestro.
3. **Valida** que lo que dice el BDX, lo que dice Contabilidad y lo que calculó el sistema coincidan; deja evidencia en Excel de cada diferencia.

El resultado final es la base de siniestros del mes, que se publica en Excel y se carga a la base de datos SQL que alimenta los reportes y dashboards.

> **Regla de oro del proceso:** nunca se sobrescribe información sin dejar rastro. Cada ajuste automático genera un archivo de auditoría en la carpeta `Incidencias`.

---

# 2. Glosario (leer antes que nada)

| Término | Qué significa en palabras simples |
|---|---|
| **BDX / Bordereaux** | Reporte mensual en Excel que manda la aseguradora cedente con el detalle de sus siniestros. Es el insumo principal. |
| **Cedente** | La aseguradora que le cede el riesgo a Kot (Inbursa, Atlas, Banorte, Mapfre). |
| **CLAIM NUMBER** | Número de siniestro. Es el identificador principal de cada caso. |
| **GROSS RESERVE** | Reserva bruta: lo que la cedente estima que costará el siniestro completo. |
| **DEDUCTIBLE** | Deducible: la parte que absorbe el asegurado y que no se le paga. |
| **OSLR** | *Outstanding Loss Reserve* — la reserva que **todavía está pendiente de pagar**. Es el número más importante del proceso. Se calcula como: reserva bruta − deducible − lo ya pagado (y nunca es negativo). |
| **Net Reserve (USD)** | Reserva neta que viene ya calculada en el BDX. Sirve para verificar el OSLR calculado. |
| **LoB-Inward** | Línea de negocio del siniestro, ya estandarizada (CASCO Y MAQ., P&I, CARGA, etc.). |
| **COVER / COVERAGE** | Cobertura tal como viene escrita en el BDX, antes de estandarizar. Suele venir con erratas y variantes. |
| **KEY LOB** | Llave de cruce = `CLAIM NUMBER` + `LoB-Inward`. Se usa para casar la base con la información contable. |
| **KEY DED** | Llave de cruce que incluye el deducible. Se usa cuando un mismo siniestro tiene varias capas de deducible. |
| **Legacy** | Pólizas antiguas que ya no reciben BDX. Su información se **congela**: no se recalcula, solo se arrastra. |
| **Monthly** | Bandera: `1` = siniestro reportado por primera vez este mes; `0` = viene de meses anteriores. |
| **STATUS** | Estado del siniestro: `P` (pagado/cerrado por pago), `C` (cancelado), `T` (abierto con reserva). |
| **Incurred** | Costo total del siniestro = lo pagado + lo que queda reservado. |
| **Zereo (zerear)** | Poner el OSLR en cero de forma deliberada, porque ya no hay nada pendiente por pagar. |
| **Payments (AE / CL / VA)** | Archivo contable con tres hojas: **AE** = gastos pagados, **CL** = siniestros pagados, **VA** = gastos de valuación. |

---

# 3. Cómo se corre el proceso cada mes

El proceso son **seis programas** (notebooks de Jupyter, numerados del 0 al 5) que se corren en orden, una sola vez al mes. Cada uno depende del archivo que produjo el anterior. Hay una forma automática (recomendada) y una manual.

| # | Programa | Qué hace en una frase | Produce |
|---|---|---|---|
| 0 | **Previo Marine** | Convierte los `.xls` a `.xlsx`, arma `Payments` con lo de Contabilidad y genera el `OSLR` a partir de los BDX. | `Payments_{AñoMes}.xlsx` y `OSLR {AñoMes}.xlsx` |
| 1 | **Carga de Bases Marine** | Lee todos los BDX y los cruza con la base del mes pasado. | `bd_update.xlsx` / `.pkl` |
| 2 | **Actualización Contable Marine** | Suma la información de Contabilidad y calcula el OSLR. | `{AñoMes}_Siniestros_Marine.xlsx` |
| 3 | **Validaciones Contables Marine** | Compara la base contra Contabilidad y reporta diferencias. | `{AñoMes}_Validaciones_Contables_Marine.xlsx` |
| 4 | **Limpieza Datos Marine** | Estandariza textos, resuelve duplicados y clasifica ubicaciones. | `{AñoMes}_Siniestros_Marine_PROCESADO.xlsx` |
| 5 | **Actualización de Tablas Marine** | Sube el resultado a SQL Server (local). | Tablas `transporte` y `transportehist` |

## Forma automática (recomendada)

Un solo comando corre todo, avisa por correo cómo salió y no hace falta editar ningún notebook:

```
python run_actualizacion_marine.py 202611
```

Qué hace, en orden:

1. **Trae Contabilidad desde la nube** (`traer_contabilidad.py`): copia los archivos finales `AP AE vf`, `AP CL vf` y `AP VA vf` desde OneDrive (`04-ACC - 01-CH\07-AP\<MM>\{1-AE, 3-CL, 6-VA}\02-Final\02-Working documents`) a `Insumos\Contabilidad\<periodo>`. Solo copia, no modifica nada en la nube; si hay varias versiones `vf` toma la más reciente. Si falta alguno de los tres, el proceso no arranca.
2. **Corre los programas 0 al 5** (`correr_marine.py`). El periodo se inyecta en memoria: los `.ipynb` originales **no se modifican**. Los notebooks ejecutados, con sus salidas, quedan en `ejecuciones_marine/<periodo>/`.
3. **Manda un correo de estado** por Outlook con el resultado de cada programa. El estado general es `OK`, `OK CON AVISOS` o `ERROR`. El resumen también se guarda siempre en `ejecuciones_marine/<periodo>/resumen_*.txt` y `.html`; si el correo falla, el proceso no se aborta.

Opciones del comando:

| Opción | Para qué sirve |
|---|---|
| `--ant AAAAMM` | Periodo anterior. Por defecto, el último periodo ya ejecutado hasta el programa 4. |
| `--desde N` | Reanuda desde el programa N (0 a 5), por ejemplo tras corregir un error. |
| `--sin-sql` | Corre solo hasta el programa 4, sin cargar a SQL Server. |
| `--sin-conta` | No trae Contabilidad desde la nube (si los archivos ya se pusieron a mano). |
| `--modo pantalla` | No envía correo; solo muestra el resumen en pantalla y lo guarda. |
| `--para correo1 correo2` | Cambia los destinatarios del correo. |
| `--prueba-correo` | Envía un correo de prueba sin correr el proceso. |

Detalles que conviene saber:

- El **programa 3** (validaciones) puede fallar sin detener el proceso: el programa 4 no depende de su salida. En ese caso el estado final es `OK CON AVISOS`.
- Las preguntas interactivas del programa 4 (incoherencias de STATUS en la póliza NCGL-070) se contestan solas con la opción “continuar y agregar la nota automática”, y queda registrado en el log.
- `run_actualizacion_marine.bat` es el mismo comando empaquetado para el Programador de Tareas de Windows; guarda un log en `logs/`.
- Cada corrida del programa 5 también deja un log `etl_transporte_{AñoMes}_<fecha>.log`.

## Qué hay que preparar antes de correr

| Insumo | Cómo llega | Dónde debe quedar |
|---|---|---|
| **BDX** de cada cedente | Por correo (Outlook) o descarga en un `.zip`. `descargar_adjuntos_outlook.py` baja los adjuntos que coinciden con los nombres esperados, y `procesar_bordereaux_descargas.py` descomprime los `.zip` de la carpeta Descargas, detecta el mes y los acomoda. | `Marine\Insumos\<AñoMes>` (y los que usa Integral, en `Integral\Insumos\<AñoMes>`). |
| **Contabilidad** (`AP AE / CL / VA vf`) | La deja Contabilidad en OneDrive. | `traer_contabilidad.py` la copia sola a `Insumos\Contabilidad\<AñoMes>`. |
| **Base procesada del mes anterior** | Salida del programa 4 del mes pasado. | Ya está en sus carpetas de `Procesados`. |

El `OSLR {AñoMes}.xlsx` y el `Payments_{AñoMes}.xlsx` **no se preparan a mano**: los genera el programa 0.

> **Nota:** el script de descarga de Outlook busca los BDX en la cuenta que tenga configurada en su sección de configuración (`CUENTA_OBJETIVO`). Si cambia la cuenta de correo de la persona que corre el proceso, hay que actualizarla ahí.

## Forma manual

Si se corre notebook por notebook, hay que editar el periodo al inicio de cada uno:

- Programas 0, 1, 2 y 3: `AñoMes` (periodo que se cierra) y `AñoMes_ant` (último periodo con información procesada); en el programa 3 además `AñoMes_piv` (diciembre del año anterior).
- Programa 4: `PERIODO = "AAAAMM"`.
- Programa 5: `AñoMes = "AAAAMM"`.

Todos los programas leen sus catálogos y diccionarios de un archivo central, `config_marine.py`, ubicado en `.../Marine/Diccionarios` (el repositorio guarda una copia versionada en `Diccionarios/`). Ahí viven las listas de pólizas legacy, el mapa de coberturas (`COVER_MAP`), el mapa de líneas de negocio (`MAP_LOB_INWARD`), las excepciones manuales y las correcciones por póliza o siniestro. **Si cambia una regla de negocio, se cambia ahí y aplica a todos los programas a la vez.**

---

# 4. Programa 0 — Previo Marine

**Objetivo:** dejar listos, sin intervención manual, los dos archivos que Contabilidad y los BDX necesitan para el resto del proceso: `Payments_{AñoMes}.xlsx` y `OSLR {AñoMes}.xlsx`.

**Insumos:** los BDX del mes en `Marine\Insumos\{AñoMes}` (y `Insumos\Legacy`) y los archivos `AP AE / CL / VA vf` en `Insumos\Contabilidad\{AñoMes}`.

**Salidas:** `Insumos\Contabilidad\{AñoMes}\Payments_{AñoMes}.xlsx` y `Insumos\Contabilidad\{AñoMes}\OSLR {AñoMes}.xlsx`.

## Bloque 1 — Variables y paqueterías

Fija `AñoMes` (periodo), `AñoMes_Output` (nombre del archivo de salida; si es `None` es igual al periodo) y `AñoMes_ant`. Si `AñoMes` es `None` toma la carpeta de Contabilidad más reciente. Valida que el periodo anterior sea menor al actual. Las dos rutas base del proceso se definen **solo aquí**.

## Bloque 2 — Conversión de archivos

Recorre las carpetas del mes (BDX, Legacy y Contabilidad) y convierte con Excel cada archivo `.xls` a `.xlsx`, porque las librerías de Python leen mejor el formato nuevo. Requiere Excel instalado en el equipo.

## Bloque 3 — Generar Payments

Toma cada archivo `AP AE vf`, `AP CL vf` y `AP VA vf` y los junta en un solo libro, `Payments_{AñoMes}.xlsx`, con una pestaña por concepto (**AE**, **CL**, **VA**):

- Busca la hoja correcta dentro de cada archivo (la del año, o `KOTS-V`) y detecta sola la fila de encabezados.
- Copia valores y formato, y limpia los encabezados (espacios raros, saltos de línea).
- Renombra la **última** columna `Amount USD` como `Amount USD (CORRECT)`; es la que usan los programas 2 y 3.
- Omite los `.xls` que ya tienen su versión `.xlsx`.

## Bloque 4 — OSLR de los BDX

Lee la reserva neta que trae cada BDX y arma `OSLR {AñoMes}.xlsx`, que el programa 2 usa para verificar el OSLR que calcula.

- Primero valida que existan **todos** los archivos BDX esperados; si falta alguno, se detiene y los lista.
- Por cada hoja de póliza (omite “A Cobro” e “Instrucciones”) obtiene el número de póliza, la cedente y el último valor de la columna `NET RESERVE (USD)` de la sección KOT. Si hay una fila “TOTAL” que no coincide con ese valor, avisa.
- Las hojas sin encabezado de póliza o cedente (por ejemplo `D Y V` o `FERREO` de Atlas) las **heredan de las hojas vecinas** del mismo archivo cuando es posible deducirlo.
- Normaliza la cobertura a `TRANSPORTE`, `FERREO`, `FLETADORES RC`, `CASCO`, `CARGA` o `PANDI`.
- Aguas Profundas (legacy) se incluye con reserva neta en cero.
- Compara contra el OSLR del mes anterior y avisa de pólizas que desaparecen o son nuevas.

---

# 5. Programa 1 — Carga de Bases Marine

**Objetivo:** juntar todos los BDX del mes en una sola tabla estandarizada y cruzarla contra la base del mes anterior, para saber qué registros hay que actualizar.

**Insumos:** los archivos BDX de cada cedente en `Insumos/{AñoMes}/`, más la base procesada del mes anterior (`{AñoMes_ant}_Siniestros_Marine_PROCESADO.xlsx`).

**Salida:** `Procesados/{AñoMes}/bd_update.xlsx` y `bd_update.pkl` — la base “en proceso”, todavía sin información contable.

## Bloque 1 — Librerías y configuración (secciones 1 y 1.5)

Limpia la memoria de ejecuciones previas, carga las librerías de Python y trae todos los catálogos desde `config_marine.py`. No hay nada que revisar aquí.

## Bloque 2 — Periodo y carpetas (sección 2)

Se fija el mes que se va a procesar y se calculan a partir de él las fechas de corte y el nombre del mes en español (los BDX vienen nombrados “JUNIO 2026”, por ejemplo).

También **crea automáticamente** la estructura de carpetas del mes si no existe: `Bases`, `Incidencias`, `Insumos`, `Procesados`, `Validaciones`, cada una con su subcarpeta del periodo.

## Bloque 3 — Rutas de los BDX (sección 3)

Define en qué ruta exacta está el archivo de cada cedente. Los dos BDX de Banorte/Pemex (NCGL-070-1000773 y NCGL-070-1002258) se localizan por patrón de nombre cuando el nombre exacto no existe, porque la cedente los cambia seguido. Los nombres de archivo se arman con el mes en texto, así que **si la cedente cambia el nombre del archivo, aquí es donde truena** y hay que ajustar la ruta.

Actualmente se leen, entre otros: Inbursa (casco, P&I y transporte, en tres rangos de años), Aguas Profundas, Banorte (póliza NCGL-070-1000773), Atlas (E01-2-60-3 y E01-2-60-10), Pemex REAS (NCGL-070-1002258) y Mapfre.

## Bloque 4 — Funciones de lectura y estandarización (secciones 4, 4B, 4C)

Este es el corazón técnico del programa. Cada BDX viene con un formato distinto, así que la función `import_format()` hace lo siguiente en cada hoja de cada archivo:

- **Corta la hoja donde dice “FIN”**, para no arrastrar notas al pie ni firmas.
- **Detecta si la hoja trae dos bloques en paralelo (KOT y CEDANT)** y se queda exclusivamente con las cifras de KOT. Nunca mezcla ambos: sería un error financiero.
- **Descarta filas de totales.** Una fila de totales de Excel se parece mucho a la continuación de un siniestro; si se cuela, infla la reserva. El programa la detecta por dos señales (la palabra “TOTAL” en la primera columna, o que su monto sea igual a la suma de todas las demás filas) y **detiene la ejecución** si la encuentra, en vez de dejar pasar un dato corrupto.
- **Une siniestros partidos en varias filas** (celdas combinadas, o numeración tipo `458` y `458.1`): suma los montos y conserva los datos de identidad del primer renglón. Una fila con la columna `#` vacía **solo** se considera continuación si no trae un número de reclamo propio; si trae uno distinto al del grupo vigente es un reclamo nuevo sin numerar y no se fusiona (antes se sumaban su reserva y su deducible al reclamo anterior).

Adicionalmente, el bloque 4B estandariza las coberturas: limpia el texto (quita paréntesis, truncados, acentos), lo busca en el catálogo `COVER_MAP` y lo convierte al `LoB-Inward` canónico. Las coberturas que **no** hacen match se llaman *huérfanas* y se exportan a `Huerfanos_COVER_{AñoMes}.xlsx` para que alguien las clasifique.

## Bloque 5 — Lectura por cedente (sección 5)

Un bloque por cada BDX. Cada uno selecciona las columnas que interesan de ese archivo en particular, las renombra al estándar y aplica `import_format()`. En los BDX de Mapfre, algunas hojas traen `GROSS RESERVE` con “(USD)” y otras sin él; la función `seleccionar_columnas()` lo unifica para que el resto del proceso siempre vea `GROSS RESERVE`. Son bloques repetitivos por necesidad: cada cedente nombra sus columnas distinto.

## Bloque 6 — Base BDX consolidada (sección 6)

Junta todos los BDX en una sola tabla (`df_bdx_consolidated`), conservando de qué archivo y hoja salió cada fila (útil para rastrear un dato hasta su origen).

Aquí también:

- Convierte reserva y deducible a números. Los ceros se tratan como “sin dato”, **excepto en `Net Reserve (USD)`**, donde un cero sí es un valor válido y se conserva.
- Elimina registros sin número de siniestro (después de mostrarlos en pantalla por si traían montos).
- Aplica el mapeo de coberturas y genera el reporte de huérfanas.
- Exporta la consolidada a `{AñoMes}_BDX_Marine.xlsx` como respaldo.

## Bloque 7 — Base de registros nuevos del mes (sección 7)

Separa los siniestros **reportados por primera vez en el mes** (fecha de reporte dentro del periodo) y los marca con `Monthly = 1`. Si alguno tiene fecha de siniestro posterior al cierre del mes, lo señala como incidencia para revisar.

## Bloque 8 — Base del mes anterior y separación de legacy (secciones 8 y 8b)

Carga la base procesada del mes pasado, que es el punto de partida (“pivote”) porque su información ya fue validada.

Enseguida hace el **split legacy/activos**: las pólizas legacy se apartan en una tabla separada y no vuelven a tocarse hasta el final del programa. Así se garantiza —por diseño, no por disciplina— que ningún cálculo posterior las modifique. Si al separar se pierde o duplica un solo registro, **el proceso se detiene**.

Dos protecciones adicionales sobre el histórico:

- **Correcciones de vigencia:** las filas legacy se congelan tal como vienen, así que una vigencia mal cargada se arrastraría para siempre. Las correcciones por póliza (`CORRECCIONES_VIGENCIA_POLIZA` en `config_marine.py`) se aplican aquí al cargar la base.
- **Guardia contra la referencia fija:** la base de partida de las pólizas legacy se compara fila por fila contra una foto fija, `Diccionarios/REF_LEGACY_202509.xlsx` (la base manual de septiembre 2025), y no contra el mes anterior; así una base ya alterada no se propaga. Si algo difiere, el proceso se detiene (`GUARDIA_REF_ESTRICTA = True`) o solo advierte (`False`).

Cierra con una validación de integridad: verifica que se hayan cargado al menos 3,500 registros, que ningún número de siniestro venga vacío, e imprime los totales financieros del mes anterior para comparación visual.

## Bloque 9 — Primera validación: reserva y deducible (sección 9)

Compara, siniestro por siniestro, la reserva y el deducible de la base actuarial contra los del BDX del mes. Produce tres reportes:

- `no_cruzan.xlsx` — siniestros que están en una base y no en la otra, sin justificación conocida.
- `Validacion_deducible.xlsx` — casos donde el deducible cambió de un mes a otro.
- `Validacion_GR.xlsx` — casos donde la reserva bruta cambió teniendo pagos y reserva abierta.

Existe una lista de excepciones conocidas (`list_nocross`) para los casos que ya se revisaron y están en espera de respuesta de la cedente; esos no se reportan de nuevo cada mes.

## Bloque 10 — Cruce de la base actualizable con el BDX (sección 10)

El cruce principal. Se hace primero por `KEY DED` (siniestro + deducible), que es la llave más específica.

Antes del cruce se apartan tres grupos:

- **No actualizables:** siniestros con justificación documentada para conservar la cifra actuarial (cancelados, ajustes ya acordados).
- **Ajustes manuales:** siniestros con erratas conocidas o duplicados que se corrigen a mano.
- **Claims nuevos del BDX:** siniestros que aparecen en el BDX y no existían en la base anterior; se incorporan, evitando duplicarlos con los que ya entraron como `Monthly = 1`.

Después del cruce se verifica que el número de registros antes y después coincida. Cualquier llave duplicada que no esté en la lista de duplicados conocidos se imprime en pantalla para revisión.

## Bloque 11 — Unión de base actualizable y base mensual (sección 11)

Pega los registros nuevos del mes debajo de los que vienen de meses anteriores, con la bandera `Monthly` para distinguirlos.

## Bloque 12 — Segunda validación: fechas y deducible (secciones 12 y 12b)

Sobre los registros de meses anteriores, revisa que las fechas de siniestro y de reporte no hayan cambiado respecto al BDX. Un cambio de fecha (sobre todo de mes) suele indicar un error de captura en el BDX, así que se levanta advertencia. Hay dos formas documentadas de resolver un cambio que ya se revisó:

- **Cambios de fecha aceptados** (`CAMBIOS_FECHA_ACEPTADOS`, dentro del notebook): casos en que la cedente ajustó fechas por la carta del siniestro. Se conserva la fecha del BDX, se informa en pantalla y no se detiene el proceso. La llave es (`CLAIM NUMBER`, póliza) y cada una lleva su motivo.
- **Correcciones de fecha por siniestro** (`CORRECCIONES_FECHA_CLAIM` en `config_marine.py`): el BDX trae una fecha errada de forma persistente y Mesa de Control confirmó la correcta. Se excluye el siniestro de la validación y la fecha corregida sustituye a la del BDX.

## Bloque 13 — Reintegro de legacy y formato final (sección 13)

Vuelve a unir las pólizas legacy —intactas, sin haber pasado por ningún cálculo— con el resto de la base, elimina las columnas auxiliares del cruce y ordena las columnas.

## Bloque 14 — Exportación (sección 14)

Redondea a dos decimales, limpia caracteres que Excel no acepta y exporta `bd_update.xlsx` y `bd_update.pkl`. Imprime el conteo final: cuántos registros vienen de meses pasados, cuántos son nuevos y cuántos son ajustes manuales.

---

# 6. Programa 2 — Actualización Contable Marine

**Objetivo:** incorporar los pagos reales de Contabilidad y calcular el OSLR de cada siniestro. Este programa produce **la base final del mes**.

**Insumos:** `bd_update.pkl` (del programa 1) y `Payments_{AñoMes}.xlsx` (Contabilidad, con hojas AE, CL y VA).

**Salidas:** `Procesados/{AñoMes}/Final/{AñoMes}_Siniestros_Marine.xlsx` y `.pkl`, más varios archivos de auditoría en `Incidencias`.

## Bloque 1 — Configuración y carga (secciones 1 a 3)

Fija el periodo, arma las rutas y carga la base del programa anterior. Al cargarla:

- **Normaliza el número de siniestro** (quita todos los espacios) y la línea de negocio, para que la llave de cruce sea idéntica entre periodos. Sin esto, un siniestro con un espacio de más se vería como un siniestro distinto cada mes.
- **Construye `KEY LOB`** = siniestro + línea de negocio.
- **Renombra las columnas del mes anterior** agregándoles el periodo (`GROSS RESERVE 202604`), para poder comparar mes contra mes en la misma tabla.

Luego lee el archivo de Contabilidad y lo separa en tres tablas: gastos (AE), siniestros pagados (CL) y gastos de valuación (VA).

## Bloque 2 — Formato de la información contable (sección 4)

El bloque más largo del programa. Sobre las tres tablas contables:

1. Convierte fechas y limpia textos.
2. Estandariza la línea de negocio con el mismo catálogo que usa el programa 1, y construye `KEY LOB`.
3. **Filtra por fecha:** solo se consideran movimientos del periodo en curso.
4. **Filtra por línea de negocio:** solo lo que corresponde a Marine.
5. **Filtra por póliza vigente:** solo generan movimiento los siniestros que están declarados en el BDX del mes. Los pagos sobre pólizas no vigentes se **excluyen pero se reportan** en `CLAIMS_SIN_POLIZA_VIGENTE_{AñoMes}.xlsx`, para no perder trazabilidad del monto.
6. **Excluye pólizas de empresas subsidiarias.**
7. Agrupa por `KEY LOB` y consolida en una sola tabla contable.

Al final corre una **reconciliación**: compara lo que sí llegó a la base final contra el archivo crudo de Contabilidad, por cada concepto. Si al reagrupar por póliza el monto total cambia aunque sea un centavo, el proceso se detiene.

## Bloque 3 — Cruce de la base con Contabilidad (sección 5)

Une la base de siniestros con la información contable por `KEY LOB`, en siete pasos:

1. Limpia columnas duplicadas de ejecuciones anteriores (`_x`, `_y`).
2. Hace el cruce.
3. Consolida columnas duplicadas y rellena nulos.
4. **Evita doble conteo** cuando un mismo `KEY LOB` tiene varias filas (caso multi-deducible). La regla: si el monto es idéntico en todas las filas, es el mismo pago duplicado por el cruce y se cuenta una sola vez; si difiere entre filas, son pagos de capas distintas y sí se suman.
5. Incorpora siniestros que solo existen en Contabilidad.
6. Consolida los campos de identidad remanentes.
7. Validación final de consistencia.

## Bloque 4 — Cálculo del OSLR (sección 6)

**Deducible histórico (solo pólizas legacy).** Si el BDX ya no trae un siniestro, o lo trae sin deducible (típico de siniestros cerrados), el deducible del mes quedaría en cero y se perdería el dato histórico. La regla: si el BDX no aporta deducible, la reserva bruta del mes es cero, el mes anterior tenía deducible y ninguna otra fila del mismo `CLAIM NUMBER` trae deducible, se conserva el del mes anterior. Con reserva cero el OSLR no cambia; solo se evita perder el dato. En las pólizas que sí reciben BDX, el deducible del BDX siempre manda. Cada caso queda en `Log_Deducible_Historico.xlsx`. La misma regla se aplica cuando la fila del BDX reemplaza a la fila previa de un mismo `KEY LOB`.

El cálculo central del proceso, en tres pasos.

### Paso 1 — Cálculo base

```
Cumulative CLAIMS PAID = gastos + valuación + siniestros pagados (mes anterior + mes actual)

OSLR = máximo( máximo(GROSS RESERVE − DEDUCTIBLE, 0) − Cumulative CLAIMS PAID , 0 )
```

En palabras: lo que queda por pagar es la reserva menos el deducible, menos lo que ya se pagó. Nunca puede ser negativo. **Las pólizas legacy quedan fuera de este cálculo.**

### Paso 2 — Verificación contra el BDX

Se compara el OSLR calculado contra el `Net Reserve (USD)` que trae el BDX, pero **solo** en siniestros no legacy, abiertos (`STATUS = P`) y cuando el BDX reporta reserva neta en cero:

- Si el BDX dice cero y el cálculo dice otra cosa → gana el BDX, se fuerza a cero.
- Si el BDX trae cualquier otro valor (incluidos negativos) → se conserva el cálculo, para no introducir reservas negativas.

Cada ajuste queda registrado en `Ajustes_OSLR_vs_NetReserve.xlsx`.

### Paso 3 — Las seis reglas de “zereo”

Se aplican en orden. Cada una reporta en pantalla cuántas filas afecta y cuánto dinero elimina, y **cada siniestro tocado queda registrado en `Log_Zereo_OSLR.xlsx`** con la regla que lo movió y el OSLR antes y después. Eso permite buscar un siniestro en Excel y entender por qué su reserva quedó en cero, sin leer código.

| # | Regla | Cuándo aplica |
|---|---|---|
| 1 | **Ruido / redondeo** | El OSLR remanente es insignificante (menor al umbral mínimo configurado). |
| 2 | **Ajuste manual** | El siniestro está en la lista `OSLR_ZERO_MANUAL` y la vigencia del ajuste no ha expirado. |
| 3 | **Previo y esperado en cero** | El OSLR del mes pasado fue cero y el recálculo también da cero. Evita “resurrecciones” artificiales de reserva. |
| 4 | **Legacy nulo** | Póliza legacy abierta cuyo OSLR quedó vacío. Se fuerza a cero. |
| 5 | **Sin cambios en el mes** | Siniestro sin movimiento contable, no nuevo, y con reserva y deducible idénticos al mes pasado. Se conserva el OSLR anterior. |
| 6 | **KEY LOB duplicado** | El mismo `KEY LOB` aparece varias veces. Si reserva y deducible son iguales en todas las filas, es duplicado del cruce y se conserva el OSLR en una sola. Si difieren, son capas de deducible distintas y se suma el OSLR en la fila principal. |

### Blindaje legacy

Al terminar el cálculo, un candado estructural fuerza a que las pólizas legacy terminen con reserva y deducible congelados en el valor del mes anterior y OSLR en cero — pase lo que pase en el código anterior. Sus pagos contables **sí** siguen fluyendo normal, porque son movimientos de dinero reales. Se guarda una “foto” de estos valores para volver a verificarlos al final del programa.

## Bloque 5 — Validación de OSLR y fechas (sección 7)

Si una póliza está en `EXCEPCIONES_VIGENCIA_POLIZA` (`config_marine.py`) —por ejemplo, un endoso que extendió la cobertura— el error “fecha de siniestro posterior al fin de la vigencia” **no se reporta** para esa póliza. La vigencia del catálogo no se modifica.

Reporta:

- Siniestros donde el OSLR calculado difiere del esperado por más de un dólar → `Incidencias_OSLR.xlsx`.
- Siniestros con fechas incoherentes (siniestro posterior al reporte, fechas fuera de la vigencia de la póliza) → `Incidencias_fechas.xlsx`, con una columna que indica el tipo de error.

Los siniestros que solo vienen de Contabilidad se excluyen de estas validaciones, porque no tienen fechas.

## Bloque 6 — Validación empírica del OSLR (sección 7.5)

Una verificación estadística basada en el comportamiento histórico:

- Cuando el OSLR es mayor a cero, en el 98% de los casos el siniestro **no se ha pagado** y fue reportado hace menos de dos años.
- Cuando el OSLR es cero, normalmente el siniestro ya se pagó o es antiguo.

Los registros que no siguen este patrón se marcan como **atípicos** en `Incidencias_OSLR_Patron_Empirico.xlsx`. No significa que estén mal — significa que vale la pena mirarlos.

## Bloque 7 — Ajustes finales (sección 8)

Rellena nulos remanentes, estandariza los nombres de pólizas y de subsidiarias (quita “PEMEX”, espacios extra, variantes de escritura), elimina columnas auxiliares y ordena la base.

Cierra volviendo a comparar las pólizas legacy contra la foto tomada en el bloque 4. Si algo las movió, el proceso se detiene. Además se repite la **guardia contra la referencia fija** (`REF_LEGACY_202509.xlsx`) del programa 1, fila por fila, que detecta también filas legacy perdidas o con reserva o deducible distintos.

## Bloque 8 — Validación de pagos y exportación (secciones 8 y 9)

Antes de exportar, valida que los pagos cuadren por `KEY LOB`. Si pasa, exporta la base final a Excel y pickle.

## Bloque 9 — Validación OSLR contra BDX (sección 10)

Un reporte de cierre que compara, a nivel póliza, el OSLR calculado contra el del BDX. Lee el archivo `OSLR {AñoMes}.xlsx` (único insumo externo de este bloque) y genera `Validacion_OSLR_{AñoMes}.xlsx` con cuatro hojas: **Validación**, **Detalle BDX**, **Log Zereo OSLR** y **Zereos por Póliza**.

Si falta el archivo de BDX, avisa por consola pero no afecta la base ya exportada.

---

# 7. Programa 3 — Validaciones Contables Marine

**Objetivo:** confirmar que la base final coincide con lo que dice Contabilidad, tanto en reservas como en pagos. Es un programa de **control**: no modifica nada, solo compara y reporta.

**Insumos:** la base final del programa 2, el archivo `OSLR {AñoMes}.xlsx` y `Payments_{AñoMes}.xlsx`.

**Salida:** `Validaciones/{AñoMes}/{AñoMes}_Validaciones_Contables_Marine.xlsx`, con dos hojas.

## Bloque 1 — Configuración (secciones 1 a 3)

**Cambio importante:** los acumulados del pivote (diciembre del año anterior) ya **no están escritos a mano** en el notebook. Ahora se leen del archivo `Payments_{AñoMes_piv}.xlsx` de la carpeta de Contabilidad de ese periodo (hojas AE, CL y VA), igual que se hace con el mes corriente. Con el corredor, `AñoMes_piv` se calcula solo (diciembre del año anterior al periodo: para 202611 es 202512 y para 202701 será 202612). En la corrida manual hay que cambiarlo a mano cada enero. En cualquier caso **debe existir** la carpeta `Contabilidad/{AñoMes_piv}` con su `Payments`; si falta, el corredor lo avisa antes de empezar y esta validación se rompe (el programa 3 queda como aviso y el proceso sigue).

Además del periodo actual y el anterior, aquí se define `AñoMes_piv` — diciembre del año pasado, que sirve como punto de partida para los acumulados del ejercicio.

Carga la base final, el archivo de OSLR contable y las tres hojas de pagos.

## Bloque 2 — Preparación de datos (sección 4)

Estandariza fechas, textos y nombres de pólizas y coberturas entre las dos fuentes. Aquí se resuelven diferencias históricas de nomenclatura: `P&I` vs `PANDI`, `E01-2-60-10` vs su forma larga, `CascoyMaquinaria` vs `CASCO Y MAQUINARIA`.

También separa las pólizas que Contabilidad tiene registradas pero **no** pertenecen a Marine, para excluirlas de la comparación.

Los registros con OSLR en cero se descartan: no aportan nada a una validación de reservas.

## Bloque 3 — Validación de OSLR (sección 5)

Cruza la reserva pendiente de la base actuarial contra la de Contabilidad, por póliza y cobertura. Marca las llaves que no encuentran par en la otra fuente y calcula la diferencia en pesos. Resultado: hoja **Validacion OSLR**.

## Bloque 4 — Validación de pagos (sección 6)

Compara los pagos en tres momentos:

- **Acumulado al cierre del año anterior** (base pivote).
- **Acumulado de la base actuarial** al mes en curso.
- **Movimientos del mes** según los archivos de Contabilidad.

La suma del pivote más los movimientos debe dar el acumulado. Resultado: hoja **Validacion PAGOS**.

## Bloque 5 — Exportación (sección 7)

Redondea a dos decimales y escribe el archivo con las dos hojas.

---

# 8. Programa 4 — Limpieza de Datos Marine

**Objetivo:** dejar la base lista para consumo humano y para el tablero: textos estandarizados, sin duplicados, con ubicación geográfica identificada.

**Insumo:** `{AñoMes}_Siniestros_Marine.xlsx` (salida del programa 2).

**Salidas:** `{AñoMes}_Siniestros_Marine_PROCESADO.xlsx`, guardado en **dos ubicaciones** de OneDrive:

- La carpeta de base actuarial (`06. DATABASE / 03 Transporte, Carga & Embarcaciones / 02 Bases Actuarial`).
- La carpeta de trabajo del área (`Transporte, Carga y Embarcaciones / {año} / {periodo}`).

## Bloque 1 — Carga y preparación (secciones 1 a 2)

Carga el archivo del periodo, deduce año y mes del propio nombre del archivo, crea las carpetas de salida, elimina filas completamente vacías y agrega la columna `MES CARGA`.

## Bloque 2 — Tratamiento de nulos y herencia (sección 3)

Cuando un campo viene vacío, el programa intenta deducirlo antes de rendirse:

1. **Mapeo:** si `LoB-Inward` está vacío pero `COVER` tiene un valor válido, lo deduce del catálogo.
2. **Herencia por siniestro:** si un siniestro tiene varias filas y solo una trae la línea de negocio, la cobertura o las fechas de póliza, ese valor se propaga a las demás filas del mismo siniestro.
3. **Reconstrucción de llaves:** `CLAIMS-ID` y `KEY LOB` se vuelven a armar cuando quedaron dañadas.
4. Solo si después de todo eso el campo sigue vacío, se marca como `NO ESPECIFICADO`.

## Bloque 3 — Limpieza por columna (sección 3, continuación)

- **Número de póliza y de siniestro:** quita el `.0` que Excel agrega a los números, las comillas simples y los espacios.
- **Descripción y cobertura:** mayúsculas, sin acentos, sin puntuación ruidosa.
- **Columnas de relleno fijo:** lo que quede vacío se marca como `NO ESPECIFICADO`.

## Bloque 4 — Validación de STATUS (sección 3, continuación)

El estado del siniestro es crítico, así que tiene tratamiento especial:

1. Normaliza la escritura y detecta los que vienen vacíos o inválidos.
2. **Rescate:** busca el estado faltante primero en el BDX crudo del periodo, y si no lo encuentra, en las bases procesadas de hasta 12 meses atrás.
3. Si aun así queda algún siniestro sin estado, genera un reporte y **detiene la ejecución**. No se publica una base con estados desconocidos.
  - `C` (cancelado) → pagos en cero y OSLR en cero.
  - `T` (abierto) → sin montos negativos (ni pagos ni OSLR menores a cero).
  - `P` (pagado) → pagos mayores a cero y OSLR en cero.
4. Si hay violaciones, se reportan y el programa ofrece releer el archivo tras corregir el BDX.
5. Regla adicional: si el estado es `P` y el OSLR es mayor a cero sin justificación documentada, el OSLR se pone en cero y se deja la nota.

## Bloque 5 — Clasificador de ubicaciones (sección 3.2)

La columna `LOCATION` viene como texto libre (“KM 45 AUTOPISTA MEXICO-QUERETARO”, “TAD SALINA CRUZ”, “GOLFO DE MEXICO”). Este bloque deduce **estado** y **país** en una cascada de ocho etapas, deteniéndose en la primera que acierte:

1. Ubicaciones internacionales por palabra clave.
2. Nombre de estado escrito explícitamente.
3. Abreviaturas de estado.
4. Autopistas y rutas conocidas.
5. Ciudades y municipios (catálogo extenso, estado por estado).
6. Terminales PEMEX: TAD, TAR, TASP, ASA y terminales marítimas.
7. Instalaciones PEMEX: refinerías, plataformas, complejos.
8. Coincidencia aproximada (*fuzzy*) como último recurso, para tolerar erratas.

Incluye salvaguardas contra falsos positivos: palabras cortas ambiguas no disparan una clasificación internacional si el texto tiene otras señales de México. Los resultados se cachean, así que ubicaciones repetidas se resuelven una sola vez.

## Bloque 6 — Duplicados (sección 3.3)

El caso más delicado del programa: un mismo siniestro puede aparecer en varias filas, y hay que decidir cuál conservar sin perder dinero. La lógica, en orden:

1. **Mismo `KEY LOB` → siempre se fusionan** en una sola fila. La reserva bruta y el deducible se tratan igual que los pagos: se suman los valores **únicos distintos de cero** (redondeados a centavos). Si la reserva viene repetida igual en las filas, cuenta una vez; si las filas traen montos distintos (capas reales del mismo `KEY LOB`), se suman. Antes solo se tomaba la de la fila base y se perdía en silencio la reserva de las demás. Son el mismo registro partido por el cruce contable. Los pagos se suman contando **solo los valores únicos distintos de cero**, para no duplicar un monto que ya venía repetido. La fila base se elige por completitud, pero si alguna trae reserva real, la base sale forzosamente de esas.
2. **`KEY LOB` distinto (multi-deducible legítimo) → gana la fila con pagos reales**, en cualquiera de los tres conceptos (siniestros, gastos o valuación).
3. Si hay conflicto entre estado `P` y `C`, prevalece `C`.
4. Después se desempata sucesivamente por deducible, definición financiera, pagos, presencia de reserva, estado, valores numéricos, completitud de campos y, al final, un criterio de desempate fijo.

Al terminar corre dos **auditorías de colapso**: una compara los pagos antes y después de la deduplicación, y otra (`auditar_reservas_colapso`) verifica que no se haya perdido `GROSS RESERVE` ni `DEDUCTIBLE`; si algún siniestro pierde más de un dólar, **detiene la ejecución**.

**Las pólizas legacy no entran a este proceso.** Se apartan antes del colapso y se reincorporan intactas al final, porque no reciben BDX nuevo y ni la fusión, ni la eliminación de filas en ceros, ni el borrado de duplicados deben tocarlas.

Finalmente elimina las filas que quedaron con todos los importes en cero, siempre que otra fila del mismo siniestro tenga la misma cobertura (es decir, que no se pierda información).

## Bloque 7 — Exportación (sección 4)

Antes de exportar:

- **Elimina columnas de trabajo:** todas las que terminan en un periodo (`GROSS RESERVE 202504`) y las auxiliares del proceso (`Monthly`, `KEY DED`, `FLAG CONTA`, columnas `BDX`, observaciones internas).
- **Valida:** imprime total de registros, siniestros únicos y la distribución de estado, cobertura y línea de negocio; alerta si quedan nulos en campos clave.
- Redondea a dos decimales y escribe el archivo en las dos rutas de OneDrive.

---

# 9. Programa 5 — Actualización de Tablas Marine

**Objetivo:** publicar la base del mes en SQL Server, para que la consuman los reportes y dashboards.

**Insumo:** `{AñoMes}_Siniestros_Marine_PROCESADO.xlsx` (salida del programa 4).

**Destino:** la base de datos **local** (`SQLEXPRESS`). La carga a Azure está **desactivada**: el código queda comentado en el notebook por si algún día se reactiva.

## Las dos tablas

| Tabla | Comportamiento |
|---|---|
| `transporte` | Se **reemplaza** cada mes. Siempre contiene únicamente el mes más reciente. |
| `transportehist` | Se **acumula**. Cada mes se insertan las filas nuevas; la columna `activo` vale `1` para el mes más reciente y `0` para los anteriores. |

## Bloque 1 — Conexiones (sección 2)

Establece la conexión local vía ODBC Driver 17 con autenticación de Windows.

> **Nota de seguridad:** las versiones anteriores del notebook traían escrita la credencial de Azure. Ya no está en el archivo actual, pero sigue en el historial de git; conviene cambiar esa contraseña en Azure.

## Bloque 2 — Carga y limpieza opcional (sección 3)

Lee el Excel del periodo. Incluye una función `limpiar_tablas_transporte()` que vacía las tablas por completo — está **desactivada por defecto** (`ejecutar=False`) y solo debe activarse para una recarga total.

## Bloque 3 — Carga de `transporte` (sección 4)

Valida que el periodo tenga formato correcto y que el DataFrame no venga vacío, luego reemplaza la tabla con el mes actual.

Detalle técnico relevante: los nombres de columna con caracteres especiales (`INWARD POLICY N°`, `CLAIMS-ID`, `ATTRITIONAL/LARGE`, `LoB-Inward`) rompen la inserción estándar de SQL Server. Por eso se renombran temporalmente durante el `INSERT` y la tabla conserva los nombres originales mediante una cláusula de columnas explícita.

## Bloque 4 — Carga de `transportehist` (sección 5)

La carga histórica, en cinco pasos:

1. **Lee la estructura** de la tabla en SQL (tipos y largos de columna).
2. **Prepara los datos:** convierte fechas y trunca textos que excedan el largo de la columna, dejando registro de cada valor ajustado.
3. **Carga a una tabla temporal.**
4. **Carga atómica en `transportehist`**, en una sola transacción:
  - Cuenta las filas actuales.
  - Borra el mes si ya existía — así el programa se puede volver a correr sin duplicar.
  - Marca los meses anteriores con `activo = 0`.
  - Inserta el mes nuevo desde la temporal.
  - Valida la integridad dentro de la misma transacción (filas antes + insertadas = filas esperadas después); si algo no cuadra, revierte todo.
5. **Resumen y limpieza** de las tablas temporales. El resumen muestra cuántos registros hay con `activo = 1` (mes más reciente) y con `activo = 0` (histórico).

---

# 10. Checklist mensual

**Antes de empezar**

- Los BDX del mes están en `Insumos/{AñoMes}/` con los nombres que esperan los programas 0 y 1.
- Contabilidad ya dejó los `AP AE / CL / VA vf` del mes en la nube (el proceso los copia solo).
- La base procesada del mes anterior existe y es la versión final.
- Si es enero, existe `Contabilidad/{AñoMes_piv}` (diciembre del año anterior) con su `Payments`.

**Correr**

- `python run_actualizacion_marine.py AAAAMM`, o con `--modo pantalla` si no se quiere enviar correo.

**Durante la ejecución (qué revisar en cada programa)**

- Programa 0: que no falten archivos BDX y que no haya avisos de pólizas sin número o duplicadas en el OSLR.
- Programa 1: reporte de coberturas huérfanas y los tres archivos de validación.
- Programa 2: revisar `Log_Zereo_OSLR.xlsx` — es la explicación de por qué cada reserva quedó donde quedó — y `Log_Deducible_Historico.xlsx`.
- Programa 3: revisar las dos hojas del archivo de validaciones contables; las diferencias deben tener explicación.
- Programa 4: si se detiene por STATUS faltante, corregir el BDX y volver a correr con `--desde 4`.
- Programa 5: confirmar en el resumen que `activo = 1` tiene los registros del mes y que la transacción cerró bien.

**Al cerrar**

- El correo de estado dice `OK` (o `OK CON AVISOS` y se entiende el aviso).
- La base publicada está en las dos rutas de OneDrive.
- Las incidencias del mes quedaron archivadas en `Incidencias/{AñoMes}/`.

---

# 11. Archivos que genera el proceso

| Archivo | Programa | Para qué sirve |
|---|---|---|
| `Payments_{AñoMes}.xlsx` | 0 | Pagos de Contabilidad (pestañas AE, CL y VA) en un solo libro. |
| `OSLR {AñoMes}.xlsx` | 0 | Reserva neta por póliza y cobertura según los BDX. |
| `{AñoMes}_BDX_Marine.xlsx` | 1 | Respaldo del BDX consolidado, antes de cualquier cruce. |
| `Huerfanos_COVER_{AñoMes}.xlsx` | 1 | Coberturas que no se pudieron clasificar. |
| `no_cruzan.xlsx` | 1 | Siniestros presentes en una base y ausentes en la otra. |
| `Validacion_deducible.xlsx` | 1 | Deducibles que cambiaron respecto al mes anterior. |
| `Validacion_GR.xlsx` | 1 | Reservas brutas que cambiaron teniendo pagos y reserva abierta. |
| `bd_update.xlsx` / `.pkl` | 1 | Base intermedia, sin información contable. |
| `CLAIMS_SIN_POLIZA_VIGENTE_{AñoMes}.xlsx` | 2 | Pagos sobre pólizas no declaradas en el BDX. |
| `Ajustes_OSLR_vs_NetReserve.xlsx` | 2 | OSLR corregidos usando la reserva neta del BDX. |
| `Log_Deducible_Historico.xlsx` | 2 | Siniestros legacy a los que se conservó el deducible del mes anterior. |
| `Log_Zereo_OSLR.xlsx` | 2 | Qué regla puso en cero la reserva de cada siniestro. |
| `Incidencias_OSLR.xlsx` | 2 | Diferencias de OSLR mayores a un dólar. |
| `Incidencias_fechas.xlsx` | 2 | Fechas incoherentes, con el tipo de error. |
| `Incidencias_OSLR_Patron_Empirico.xlsx` | 2 | Reservas que se salen del patrón histórico. |
| `Validacion_OSLR_{AñoMes}.xlsx` | 2 | Comparación OSLR contra BDX a nivel póliza (4 hojas). |
| `{AñoMes}_Siniestros_Marine.xlsx` / `.pkl` | 2 | **Base final calculada.** |
| `{AñoMes}_Validaciones_Contables_Marine.xlsx` | 3 | Validación de OSLR y de pagos contra Contabilidad. |
| `{AñoMes}_Siniestros_Marine_PROCESADO.xlsx` | 4 | **Base publicable**, limpia y deduplicada. |
| Tablas `transporte` / `transportehist` | 5 | Base en SQL Server para reportes y dashboards. |
| `ejecuciones_marine/<periodo>/*.ipynb` | todos | Cada notebook ejecutado, con sus salidas, para revisar qué pasó. |
| `ejecuciones_marine/<periodo>/resumen_*.txt` / `.html` | corredor | Resumen del estado de la corrida (el mismo que se manda por correo). |
| `etl_transporte_{AñoMes}_<fecha>.log` | 5 | Log de la carga a SQL Server. |

---

# 12. Qué hacer cuando algo falla

| Síntoma | Causa probable | Qué revisar |
|---|---|---|
| No encuentra un archivo BDX | La cedente cambió el nombre del archivo | Sección 3 del programa 1, ajustar la ruta correspondiente. |
| Se detiene por fila de totales | Una hoja del BDX trae totales que no fueron cortados por “FIN” | Agregar “FIN” en el BDX debajo del último siniestro real. |
| Aparecen coberturas huérfanas | El BDX trae una cobertura nueva o mal escrita | Agregar la variante a `COVER_MAP` en `config_marine.py`. |
| Se detiene por el guardia legacy | Algún cambio de código tocó una póliza legacy | Revisar las modificaciones recientes en las secciones 7 y 8 del programa 2. |
| Menos de 3,500 registros cargados | Se apuntó al archivo equivocado del mes anterior | Verificar `AñoMes_ant` y la ruta del procesado anterior. |
| Se detiene por STATUS faltante | El BDX no trae estado y no se encontró en históricos | Completar el estado en el BDX y volver a correr el programa 4. |
| Diferencias grandes en la validación contable | Pólizas con nombre distinto entre fuentes | Revisar el bloque de normalización de pólizas (sección 4 del programa 3). |
| Faltan archivos de Contabilidad | Contabilidad aún no dejó el `vf` de AE, CL o VA en la nube | Revisar `04-ACC - 01-CH\07-AP\<MM>`; cuando estén, correr de nuevo (o `--sin-conta` si se copiaron a mano). |
| El correo no llega o dice que no encuentra la cuenta | Outlook clásico cerrado o cuenta distinta a la configurada | El resumen siempre queda en `ejecuciones_marine/<periodo>`; revisar la cuenta y los destinatarios. |
| El programa 3 falla pero el proceso sigue | La validación depende del pivote de diciembre (`Payments_{AñoMes_piv}`) | Verificar que exista esa carpeta en Contabilidad. El estado queda `OK CON AVISOS`. |
| Se detiene por la guardia de la referencia legacy | Una fila legacy cambió respecto a `REF_LEGACY_202509.xlsx` | Revisar el cambio; si fue a propósito, regenerar la referencia (ver `config_marine.py`). |
| Error al insertar en SQL | Columna con caracteres especiales o texto más largo que la columna | Revisar el log de truncados del programa 5. |

---

# 13. Cómo se mantiene esta documentación

Este documento se genera a partir de un solo archivo fuente, `Documentacion_Proceso_Marine.md`, con el script `generar_documentacion.py`, que produce la versión web (`.html`, con índice y buscador) y la de Word (`.docx`). **Nunca se edita el `.html` ni el `.docx` a mano.**

Una vez al mes, una tarea programada revisa si el código del proceso cambió desde la última vez que se actualizó este documento (`revisar_documentacion.py`). Compara los notebooks, los scripts del proceso y `config_marine.py`, ignorando los cambios de periodo.

- **Si no hay cambios:** no hace nada.
- **Si los hay:** actualiza el `.md`, regenera el `.html` y el `.docx`, y deja constancia en el estado de la documentación para la próxima revisión.
