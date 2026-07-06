# Auditoría y Reestructuración — Dashboard "Ospinas Saldos"

**Fecha:** 2026-07-01 · **Alcance:** export `dashboard_export_20260701T223422` (11 gráficos, 6 datasets, 8 filtros nativos) + validación en BigQuery de `dev_saldos_mov.vw_saldos_test`.

---

## 0. Resumen ejecutivo de la auditoría

El dashboard actual **no puede contar una historia confiable** por cuatro razones estructurales:

1. **Seis datasets distintos para un mismo concepto** (saldo diario por cuenta), tres de ellos funciones-tabla de BigQuery parametrizadas con un truco Jinja frágil, y uno (`ospinas_kpi_saldos_mes`) con **fechas quemadas en el SQL que congelan los KPIs mensuales al 30-ene-2026** — hoy muestran datos 5 meses viejos.
2. **La cobertura de reporte es intermitente**: hay días en que solo 4–8 de ~71 cuentas reportan extracto (p. ej. 26–27 jun: el "total" cae de $27.000 MM a $2.170 MM). Todo `SUM(Saldo_cuenta)` por día — la base de la tendencia, los deltas y los big numbers actuales — **oscila por cobertura, no por plata**.
3. **Duplicados reales**: 118 combinaciones cuenta+fecha+origen con 2 archivos (236 filas). Reenvíos SFTP del mismo extracto con saldos levemente distintos → doble conteo en cualquier suma.
4. **Filtros con alcances inconsistentes**: el filtro *Proyecto* está excluido de toda la pestaña General (el ejecutivo no puede filtrar la vista general por proyecto), *Etapa* sí aplica a unos KPIs y a otros no, y las "fechas" son `filter_select` de un solo valor sobre columnas auxiliares (`fecha_inicio`/`fecha_fin` son copias exactas de `Fecha_saldo`).

**Validación de la vista `dev_saldos_mov.vw_saldos_test`** (4.041 filas, 71 cuentas, 12 proyectos, 2025-11-13 → 2026-06-30):

| Verificación | Resultado |
|---|---|
| Campo Fecha | ✅ `Fecha_saldo` |
| Campo Proyecto | ✅ `proyecto_nombre` / `Nombre_Proyecto` — ⚠️ **NULL en 492 filas (12%)**; al último corte son **$6.731 MM de $26.852 MM (25%) sin proyecto** |
| Campo Etapa | ✅ `etapa_proyecto` (NULL en las mismas 492 filas) |
| Campo Cuenta | ✅ `encargo_cuenta` / `Numero_cuenta`, sin NULLs |
| Campo Origen | ✅ `origen` (BLOO / SFTP), sin NULLs |
| Campo **Saldo inicial** | ❌ **No existe** — la vista solo trae la foto diaria `Saldo_cuenta` |
| Campo **Saldo final** | ❌ No existe como tal (se toma `Saldo_cuenta` como saldo de cierre del día) |
| Campo **Movimientos** | ❌ **No existe** (la fuente SFTP lo tiene aguas arriba, pero la vista no lo expone) |
| Duplicados | ❌ 118 grupos cuenta+fecha+origen duplicados (reenvíos SFTP) |
| NULLs críticos | ✅ `Saldo_cuenta` y `Fecha_saldo` sin NULLs · ⚠️ `Es_preventa` es NULL en el 100% de SFTP (2.955 filas) |
| Relación con dimensión fecha | ⚠️ `fecha_inicio` y `fecha_fin` son **copias de `Fecha_saldo`** (columnas auxiliares del truco de filtros); no son un rango real |

**Solución aplicada:** un único dataset virtual en Superset sobre `vw_saldos_test` que (a) deduplica quedándose con el archivo más reciente, (b) densifica cuenta×día con **arrastre de saldo** (el último saldo conocido se mantiene hasta el siguiente reporte) y (c) **deriva** `Saldo_inicial`, `Saldo_final` y `Movimiento` con funciones ventana. Con esto la serie diaria queda estable (~$27.000 MM todos los días, 71/71 cuentas) y los deltas cuadran contablemente: `SUM(Movimiento)` del período = saldo final − saldo inicial, exacto.

El dashboard reestructurado está listo para importar: **`dashboard_propuesto_20260701.zip`**.

---

## 1. Entregable 1 — Tabla de Auditoría

| Gráfico actual | Métrica calculada | Problema identificado | Severidad | Acción | Gráfico propuesto |
|---|---|---|---|---|---|
| **Tendencia del saldo** (396, línea) | `SUM(saldo_final_cuenta)` diario sobre `Ospinas_saldos_proyectos_id` | (a) `row_limit: 100` **trunca la serie a 100 días** de 227; (b) los días de baja cobertura producen caídas falsas de −90%; (c) el dataset es una consulta pesada con detección de anomalías (z-score, volatilidad) que el gráfico ni usa; (d) excluye `origen='xlsx'` con reglas distintas al resto; (e) excluido de los filtros Proyecto/Etapa/Cuenta | **Crítica** | Restructurar | *Evolución del saldo total* sobre el dataset unificado con arrastre de saldo |
| **Saldo mas reciente** (408, big number) | `SUM(Saldo_cuenta)` con rango temporal "Last day" | (a) "Last day" es relativo a *hoy*: si hoy no ha llegado extracto, muestra vacío; (b) doble conteo por duplicados; (c) en un día de baja cobertura suma solo las cuentas que reportaron; (d) excluido de los filtros de fecha | **Crítica** | Restructurar | *Saldo total* (último día del período, con arrastre: siempre 71/71 cuentas) |
| **Saldo mas antiguo** (462, big number) | `SUM(Saldo_cuenta)` donde `Fecha_saldo = Fecha_min` | Mezcla saldos de fechas distintas (el primer reporte de cada cuenta no es simultáneo); no responde ninguna pregunta ejecutiva; filtrable por Etapa pero no por Proyecto (incoherente) | Mayor | **Eliminar** | Cubierto por el rango del filtro *Período* + KPI *Movimiento neto del período* |
| **Delta de saldos $** (409, big number) | `SUM(Delta_saldo)` de la función-tabla `delta_saldos(fecha_inicio, fecha_fin)` | (a) Depende de que el usuario seleccione exactamente 1 valor en dos `filter_select` de fecha; si los limpia, la función recibe `'0'` y el gráfico queda vacío/en error; (b) el delta compara dos días de cobertura potencialmente distinta → mide cobertura, no movimiento; (c) no filtrable por proyecto/cuenta | **Crítica** | Restructurar | *Movimiento neto del período* (respeta el filtro de tiempo estándar y cuadra con la tabla de detalle) |
| **Delta de saldos %** (405, big number) | `SUM(Delta_porcentual)` | Igual que 409; además **sumar porcentajes** es incorrecto si la función devuelve más de una fila | **Crítica** | Restructurar | *Variación diaria (%)* = `SAFE_DIVIDE(SUM(Movimiento), SUM(Saldo_inicial))` |
| **Total saldo fecha corte** (859, big number) | `SUM(Saldo_cuenta)` filtrado por `fecha_inicio = <valor>` | Funciona solo por la coincidencia oculta `fecha_inicio == Fecha_saldo`; duplicados y cobertura parcial inflan/desinflan el corte | Mayor | Restructurar | Absorbido por *Saldo total* (el "corte" es el fin del rango del filtro Período) |
| **Total saldo** (858, big number, tab Detalle) | `SUM(Saldo_cuenta)` P1D, último bucket | No está en el alcance del filtro de fecha inicial (a diferencia de 859); mismo problema de cobertura/duplicados; redundante con 859 | Mayor | **Eliminar** (fusionar) | *Saldo total* único en la portada |
| **KPIs mensuales** (751, tabla) | `SUM(Saldo_inicio_mes/Saldo_fin_mes/Delta_mes)` por Mes | (a) **Fechas hardcodeadas** `1703980800000`–`1769731200000`: no hay datos después del 30-ene-2026, hoy es julio; (b) los filtros de fecha del dashboard le inyectan `WHERE fecha_inicio IN (...)` y esa columna **no existe** en el dataset → error de consulta al usar el filtro; (c) `SUM` sobre métricas ya agregadas por mes duplica si hay >1 fila por mes | **Crítica** | **Eliminar** y reemplazar | *Evolución del saldo* + *Movimiento neto diario* con granularidad ajustable; comparativo mensual se obtiene cambiando el time grain a P1M |
| **KPIs semanales** (463, tabla) | `MAX(Saldo_inicio/fin/Delta_semana)` por Semana×cuenta | (a) La función solo recibe **la primera** cuenta seleccionada (`filter_values('encargo_cuenta')[0]`) aunque el filtro es multiselección → resultados silenciosamente parciales; (b) `MAX` como agregado de conveniencia oculta errores de grano; (c) defaults hardcodeados a ene-2026 | **Crítica** | **Eliminar** y reemplazar | Igual que el anterior (time grain P1W) + *Contribución a la variación* |
| **Delta de saldos agrupado** (817, tabla) | `SUM(Saldo_final/inicial/Delta)` por Fecha_fin×Fecha_inicio | La función devuelve un único par de fechas → la tabla "agrupada" no agrupa nada; redundante con 405/409 | Menor | **Eliminar** | *Contribución a la variación por proyecto y etapa* (el desglose que sí falta) |
| **Tabla saldos** (816, tabla raw) | 12 columnas crudas, 100.000 filas | (a) Muestra los duplicados; (b) `groupby` configurado pero ignorado en modo raw (config sucia); (c) sin `Saldo_inicial`/`Movimiento` no permite validar los deltas de los KPIs | Mayor | Restructurar | *Detalle de saldos y movimientos* (dedup, con Saldo_inicial/Movimiento/Es_reportado, paginada en servidor, exportable) |
| **Filtros nativos** (8) | — | Alcances contradictorios (Proyecto no aplica a la vista General; Etapa aplica a 462 pero no a 396); fechas como select de un valor con etiquetas epoch; `Es_preventa` descarta silenciosamente todo SFTP; cascadas de filtros dimensionales dependiendo de la fecha inicial; referencias a charts eliminados (403, 404, 410–413) en la config de cross-filters | **Crítica** | Restructurar | 1 filtro de **rango de tiempo** estándar + 6 selects (Proyecto, Etapa, Cuenta, Entidad, Origen, Preventa) aplicados a **todos** los gráficos sin exclusiones |

---

## 2. Entregable 2 — Arquitectura del Dashboard Propuesto

**Archivo:** `dashboard_propuesto/` (carpeta) y `dashboard_ejecutivos_desarrollo_20260701.zip` (importar en Superset: *Dashboards → Import*). Entra como dashboard independiente **"Ospinas Saldos — Ejecutivos de Desarrollo"** (UUID propio; no toca el dashboard original).
**Fuente única:** dataset virtual **`saldos_diarios_unificados`** sobre `dev_saldos_mov.vw_saldos_test` (SQL completo en `dashboard_propuesto/datasets/Google_BigQuery_Ospinas/saldos_diarios_unificados.yaml`). Grano: **cuenta × día**, ~16.000 filas, consulta liviana.

Métricas guardadas en el dataset (reutilizadas por todos los gráficos):

| Métrica | Expresión | Formato |
|---|---|---|
| `saldo_final_total` | `SUM(Saldo_final)` | `,d` |
| `saldo_inicial_total` | `SUM(Saldo_inicial)` | `,d` |
| `movimiento_neto` | `SUM(Movimiento)` | `+,d` |
| `variacion_pct` | `SAFE_DIVIDE(SUM(Movimiento), NULLIF(ABS(SUM(Saldo_inicial)),0))` | `+.2%` |
| `cuentas_reportando` | `SUM(Es_reportado)` | `,d` |
| `cuentas_total` | `COUNT(DISTINCT Numero_cuenta)` | `,d` |

### Sección 1 · Resumen ejecutivo — *"¿Cómo estamos y cuánto cambió?"*
| Gráfico | Tipo | Métrica | Pregunta que responde |
|---|---|---|---|
| Saldo total | Big number + tendencia | `saldo_final_total` (último día del rango) | ¿Cuánta plata hay hoy? |
| Variación diaria ($) | Big number + tendencia | `movimiento_neto` (último día) | ¿Cuánto entró/salió el último día? |
| Variación diaria (%) | Big number + tendencia | `variacion_pct` | ¿Qué tan grande fue ese cambio? (semáforo: verde +, rojo −) |
| Movimiento neto del período | Big number total | `movimiento_neto` en el rango | ¿El período fue neto positivo o negativo? |

### Sección 2 · Tendencia temporal — *"¿Hacia dónde va?"*
| Gráfico | Tipo | Detalle |
|---|---|---|
| Evolución del saldo total | Línea diaria, zoom habilitado | Serie continua (sin huecos por cobertura) |
| Movimiento neto diario | Barras ± | Los picos son los puntos de inflexión; barra positiva = entrada neta |
| Resumen semanal | Tabla | Saldo inicio/fin de semana + movimiento neto + variación % (reemplaza *KPIs semanales*; el cierre se toma del último día con datos de cada semana, no de una suma de 7 días) |
| Resumen mensual | Tabla | Igual por mes (reemplaza *KPIs mensuales*, que estaba congelado a ene-2026 por fechas fijas) |

### Sección 3 · Desglose por dimensión — *"¿Quién explica el cambio?"*
| Gráfico | Tipo | Detalle |
|---|---|---|
| Composición del saldo por proyecto | Área apilada | Incluye la categoría explícita **"Sin proyecto asignado"** (hoy 25% del saldo — visible, no escondido). El desglose por origen se obtiene con el filtro *Origen* |
| Contribución a la variación por proyecto y etapa | Tabla con barras y color ± | Ordenada por `movimiento_neto`; identifica qué proyecto explica la variación total |

### Sección 4 · Anomalías y puntos de atención — *"¿Qué debo revisar?"*
| Gráfico | Tipo | Detalle |
|---|---|---|
| Cobertura de reporte diario | Línea (2 series) | `cuentas_reportando` vs `cuentas_total`: hace visible el problema operativo de extractos faltantes que hoy contamina los números |
| Movimientos atípicos (Top 50) | Tabla raw | Ordenada por `Movimiento_abs` desc; los movimientos más grandes del período con cuenta, proyecto y archivo de origen |

### Sección 5 · Detalle transaccional — *"¿De dónde salen los números?"*
| Gráfico | Tipo | Detalle |
|---|---|---|
| Detalle de saldos y movimientos | Tabla raw, paginación en servidor, búsqueda, export CSV | Grano cuenta×día con `Saldo_inicial`, `Movimiento`, `Saldo_final`, `Es_reportado` (0 = saldo arrastrado). La suma de `Movimiento` filtrada cuadra 1:1 con los KPIs |

### Filtros e interacción
- **Período** (rango de tiempo estándar) + **Proyecto, Etapa, Cuenta de encargo, Entidad financiera, Origen, ¿Es preventa?** (multiselección).
- Todos aplican a **los 12 gráficos sin exclusiones** — un solo dataset elimina el problema de columnas que no existen.
- Cross-filters habilitados: clic en un proyecto del área apilada filtra todo el tablero (drill-down desde KPI hasta detalle).

---

## 3. Entregable 3 — Cambios Técnicos Específicos

### 3.1 SQL nuevo (ya incluido en el bundle)
Dataset `saldos_diarios_unificados` — tres transformaciones sobre `vw_saldos_test`:
1. **Dedup:** `ROW_NUMBER() OVER (PARTITION BY origen, Numero_cuenta, Fecha_saldo ORDER BY nombre_archivo DESC) = 1` (gana el archivo más reciente; corrige los 118 duplicados SFTP).
2. **Densificación + arrastre:** calendario `GENERATE_DATE_ARRAY` × cuentas (desde el primer reporte de cada una) y `LAST_VALUE(saldo IGNORE NULLS)` — todos los días quedan con 71/71 cuentas; `Es_reportado` marca qué es dato real (1) vs arrastrado (0).
3. **Derivación:** `Saldo_inicial = LAG(Saldo_final)`, `Movimiento = Saldo_final − Saldo_inicial`, `Movimiento_abs` para ordenar anomalías.

Validado en BigQuery: serie estable (26-jun pasa de $2.170 MM falsos a $26.990 MM reales), movimientos netos diarios del orden de ±$3.000 MM máximo.

### 3.2 Objetos que quedan obsoletos tras importar
- Datasets: `ospinas_delta_saldos`, `ospinas_kpi_saldos_mes`, `ospinas_kpis_saldos_semana`, `ospinas_saldo_mas_antiguo`, `Ospinas_saldos_proyectos_id`, `vw_dlo_saldos` (como fuente del dashboard).
- Funciones-tabla BigQuery: `delta_saldos`, `delta_saldos_mes`, `delta_saldos_semanales` (el patrón Jinja `filter_values(...)` desaparece).
- Los 11 charts y el dashboard antiguos (el bundle nuevo no los toca; se pueden archivar tras validar en paralelo).

### 3.3 Deuda de datos a resolver aguas arriba (no bloquea la importación)
| # | Acción | Responsable sugerido | Por qué |
|---|---|---|---|
| 1 | Homologar en `param_Encargos_Cuentas` las cuentas sin proyecto (hoy **25% del saldo** cae en "Sin proyecto asignado"; incluye las 3 cuentas preventa BLOO agregadas por `project_code`) | Datos/Fiducia | El desglose por proyecto es incompleto para decisión ejecutiva |
| 2 | Exponer `Movimientos` reales de la fuente SFTP en `vw_saldos_test` (la columna existe en `dlo_saldos_mov_enca`) | Ingeniería de datos | Hoy el movimiento se deriva del delta de saldos; el dato de la fuente permitiría conciliar |
| 3 | Definir `Es_preventa` para SFTP (hoy NULL en el 100% de esas filas) o documentar que el filtro solo aplica a BLOO | Ingeniería de datos | Evitar exclusiones silenciosas al filtrar |
| 4 | Investigar los reenvíos SFTP con saldos distintos para la misma fecha (ej. cuenta 005139142, archivos MULTICASH ITAU) y confirmar que "archivo más reciente gana" es la regla de negocio correcta | Operaciones | La dedup del dataset asume esa regla |
| 5 | Al pasar a producción, cambiar en el SQL del dataset `dev_saldos_mov.vw_saldos_test` por la vista definitiva (1 línea) | BI | El dataset es el único punto de cambio |

### 3.4 Cómo validar tras importar (criterios de éxito)
1. *Saldo total* al 2026-06-30 debe mostrar ≈ **$27.500 MM** (post-dedup y arrastre; el valor crudo con duplicados era $26.852 MM solo de cuentas que reportaron ese día).
2. Filtrar la tabla de detalle a cualquier rango y sumar `Movimiento` → debe igualar el KPI *Movimiento neto del período*.
3. Seleccionar un proyecto en cualquier filtro → los 12 gráficos reaccionan (antes: la vista General ignoraba Proyecto).
4. *Cobertura de reporte diario* debe mostrar caídas a 4–8 cuentas los días 19–20 y 26–27 de junio (el problema operativo, ahora visible en vez de contaminar los totales).
