# Evaluación crítica: flujo de remediación de 18 pasos (optimización de memoria)

**Fecha:** 2026-07-02
**Alcance:** `run_complete_remediation()` ([app/remediation.py](../app/remediation.py)) + `_build_corrected_df()` / `upsert_remediated_table()` ([app/versioning.py](../app/versioning.py))
**Base empírica:** corridas reales del 2026-07-01 contra `tenant_data.tabla_inventarios_1m` en `demo_bq2` (blooprod): 1.000.000 filas, 51 columnas, 356 B/fila en disco (340 MB total, medido con `pg_total_relation_size`), **f/N = 100%** — el peor caso posible del caveat amarillo→rojo. Logs: `iter1_final7.log`, `iter5_final.log`, `iter5_staging_fix.log`.

---

## 1. Executive Summary

**Veredicto: VIABLE-WITH-CAVEATS.** La dirección del flujo propuesto (checkpoint eager → unpersist temprano) es correcta y el checkpoint es *condición necesaria* — no opcional — para que el unpersist del Paso 13 sea seguro. Sin embargo, el análisis propuesto identifica mal el rojo dominante: el pico de memoria no está en la "coexistencia de DataFrames" sino en el **join de C vías de `_build_corrected_df`** (38 LEFT JOINs medidos en la corrida real) y el pico de *tiempo* está en la **escritura JDBC de la auditoría** (38M filas = 42 de 58 minutos de wall-clock). El flujo propuesto reduce un pico real pero secundario; los dos cuellos dominantes requieren cambios que no están en los 18 pasos.

---

## 2. Flow Annotation

Colores según la leyenda. "Medido" = evidencia de los logs del 2026-07-01; lo demás es estimación trazable (filas × ancho).

| Paso | Operación | Código | Color | Memoria est. | Veredicto |
|---|---|---|---|---|---|
| 1 | `count_rows()` (COUNT en DB) | remediation.py:965 | 🟢 | ~0 (escalar) | ✓ SOUND |
| 2 | `_get_primary_key()` (lookup schema) | remediation.py:987 | 🟢 | ~0 | ✓ SOUND |
| 3 | `_load_existing_diagnosis()` (GCS cache) | remediation.py:990 | 🟢 | 0 si no hay cache | ✓ SOUND |
| 4 | `load_source_data()` — JDBC particionado, lazy | remediation.py:185 | 🟡 | 0 (plan lógico) | ✓ SOUND — 100 particiones por hash del PK (fix 2026-07-01); **conflicto con constraint "4 particiones max"**, ver §7 |
| 5 | `apply_diagnostic_rules()` — filtro lazy | remediation.py:976 | 🟡 | 0 | ✓ SOUND |
| 6 | `df_bad.persist()` + `count()` — único scan N | remediation.py:1006-1012 | 🔴 INEVITABLE | df_bad cacheado ≈ **0,7–1 GB** (1M × 356 B en disco × 2-3× overhead UnsafeRow). Medido: scan+count = **74 s** | ✓ SOUND — el scan es barato; el costo es la *retención* del cache, no el scan |
| 7 | Write parquet diagnosis → GCS + `del df_source` | remediation.py:981-1004 | 🟡 | O(f) streaming | ✓ SOUND |
| 8 | `apply_remediation_rules(df_bad)` → `df_audit_raw` (lazy) | — | 🟡 | 0 (plan) | ✓ SOUND como plan; ⚠ al materializar: **df_audit_raw = f×C filas, no f**. Medido: 38M filas para f=1M, C=38 |
| 9 | Window dedup → `df_audit` | remediation.py:1155-1163 | 🔴 **con f/N alto** (propuesto como 🟡) | Shuffle de f×C filas ≈ 150-200 B c/u → **~6-7 GB**. Medido: spill de **6,2 GB** en `/tmp` que agotó la cuota tmpfs | ⚠ CAUTION — la leyenda dice "bounded to f rows"; es **f×C**, y con f=N es O(N·C) |
| 10 | multi_rule_records: groupBy + collect_list | remediation.py:1095-1146 | 🟡 (post-fix) | count + `limit(500).collect()`. **Antes del fix: collect >1 GB → crash de driver** (medido). Ahora acotado | ✓ SOUND (ya corregido) |
| 11 | `_build_corrected_df()` — plan lazy | versioning.py:452 | 🟡 como plan | 0 al construir | ⚠ CAUTION — el plan encierra un join de C vías (§4) |
| 12 | **checkpoint(eager=True) de df_corr** (propuesto, no existe hoy) | — | 🔴 al materializar | Materializa el join de 38 vías: **OOM medido con 6 GB de heap local**; ejecutor GKE tiene 3,5 GB | ⚠ CAUTION — necesario pero insuficiente sin arreglar el join (§4, P1) |
| 13 | `df_bad.unpersist()` temprano (propuesto; hoy en :1334 post-upsert) | — | 🟢 | Libera 0,7–1 GB | ✓ SOUND **solo si** el Paso 12 se materializó (§5) |
| 14 | `df_audit.persist()` + UPSERT staging→canonical | remediation.py:1334, versioning.py:533 | 🔴 | df_audit cacheado = f×C filas ≈ 6-7 GB + escritura JDBC | ✗ RETHINK — el persist de df_audit es *más grande* que el df_bad que se acaba de liberar; el ahorro neto del Paso 13 es negativo con f/N alto |
| 15 | `total_transformed` count sobre df_audit | remediation.py:1319 | 🟡 | O(f×C) sobre cache | ✓ SOUND |
| 16 | `df_audit_raw.count() > 0` | remediation.py:1328 | 🔴 evitable | **Recomputa el linaje completo** desde df_bad (o desde el source si df_bad ya se liberó en el Paso 13 propuesto) solo para saber si hay reglas FIELD | ✗ RETHINK — reemplazable por un booleano derivado de la config (P3). **Con el flujo propuesto este paso es una bomba: dispara el recompute-spiral que el Paso 13 quería evitar** |
| 17 | Métricas + r_control | metrics.py | 🟢 | Agregados sobre df_audit cacheado. Medido: ~90 s | ✓ SOUND |
| 18 | Write `bq_results.remediation` (df_audit) + enrichment | remediation.py:1394+ | 🔴 en tiempo, 🟡 en memoria | **Medido: 38M filas en 42 min ≈ 15K filas/s** — dominante absoluto del wall-clock | ✗ RETHINK para el budget de 15 min (§6) |

**Errores de clasificación del flujo propuesto:** los pasos 8-9 y 14-18 se anotan como O(f) pero son **O(f×C)** — con C = columnas remediadas (38 en la corrida real). Toda la aritmética de memoria del flujo propuesto subestima por un factor de ~40×.

---

## 3. Memory Footprint Analysis

Timeline de retención simultánea (f=1M, C=38, medido/estimado):

```
GB retenidos (ejecutores, aprox)
 8 |                                  ┌─ join 38 vías (OOM aquí) ─┐
 7 |                          ╔═══════╪═══ df_audit shuffle 6-7GB ═╪══════════╗
 6 |                          ║       │  (spill 6.2GB medido)     │          ║
 5 |                          ║       │                           │          ║
 4 |                          ║       │                           │          ║
 3 |                          ║       │                           │          ║
 2 |                          ║       │                           │          ║
 1 | ┌── df_bad cache ~1GB ───╫───────┼──────────┐(baseline: vive hasta :1334)
 0 |─┴─┬──┬──┬──┬──┬──┬──┬──┬─╨┬──┬──┬┴─┬──┬──┬──┴──┬──┬──┬──────────────────
     1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16 17 18   (paso)
```

- **Baseline (hoy):** pico = df_bad (1 GB) + shuffle df_audit (6-7 GB) + estado del join multivía, coexistiendo en pasos 12-14 → **~8+ GB**, confirmado por OOM local con 6 GB de heap.
- **Propuesto (unpersist en 13):** libera 1 GB del cache de df_bad **después** del punto donde ocurre el OOM (el join del paso 12 se materializa *antes* del unpersist, con df_bad aún cacheado — y lo necesita). Ahorro real sobre el pico: **0 GB en el momento crítico**; ahorro de ~1 GB solo en los pasos 14-18, donde el pico ya lo domina df_audit (6-7 GB).
- **Conclusión cuantificada:** la mejora del flujo propuesto es ≈ **12% del pico** (1 GB de 8), y solo en la cola del job. El 88% del pico lo gobiernan el join multivía y el shuffle f×C, que el flujo no toca. Con f/N bajo (el caso típico declarado), el ahorro absoluto es proporcionalmente menor porque df_bad es más chico.

---

## 4. Checkpoint & Unpersist Deep Dive (Pasos 12-13, el crux)

**Seguridad del unpersist:** el linaje es `df_corr → tempview("_corr_source") = df_bad → JDBC scan completo` ([versioning.py:497](../app/versioning.py#L497)). Hoy el comentario en remediation.py:1332 lo dice explícitamente: *"df_bad stays alive until df_corr is written"*. Unpersist en el Paso 13 **sin** checkpoint previo ⇒ cualquier acción posterior sobre df_corr (la escritura a staging del Paso 14) recomputa desde el scan JDBC de N filas + re-aplica diagnóstico + re-ejecuta el join — un recompute-spiral que por sí solo consume el budget de 15 min (el scan+diagnóstico medido tomó 74 s, pero el join multivía tomó ~7 min antes de fallar). Además el paso 16 actual (`df_audit_raw.count()`, línea 1328) también cuelga del linaje de df_bad: **hay dos consumidores tardíos, no uno**. El flujo propuesto solo contempla df_corr.

**Latencia del checkpoint:** df_corr materializado ≈ 1M × 51 col ≈ 340 MB crudos → parquet/snappy ≈ 120-200 MB → a 100-200 MB/s de GCS, **2-5 s de I/O**. Cabe holgado en el budget. Pero el costo real del checkpoint no es el I/O: es **materializar el join de 38 vías**, que es exactamente la operación que hoy revienta con 6 GB de heap en local y dispone de 3,5 GB por ejecutor en GKE. El checkpoint no ahorra ese cómputo, solo lo adelanta. Nota operativa: `DataFrame.checkpoint()` exige `spark.sparkContext.setCheckpointDir()` — hoy **no está configurado en ninguna parte** (verificado con grep); el path debe namespacearse `gs://.../checkpoints/{tenant}/{run_id}/` y limpiarse post-job (Spark no borra checkpoints automáticamente salvo `spark.cleaner.referenceTracking.cleanCheckpoints=true`, que es best-effort).

**Riesgo si las suposiciones fallan:** si el checkpoint falla a mitad (GCS transitorio), df_corr queda sin materializar y df_bad ya liberado ⇒ el job no puede recuperarse sin re-scan. Mitigación: mantener el unpersist condicionado al éxito del checkpoint (try/except, unpersist solo en el happy path).

**Recomendación concreta:** checkpoint eager sí, pero **subordinado a P1** (arreglar el join multivía primero, §8). Checkpoint de un plan que no cabe en memoria = OOM con extra pasos.

---

## 5. UPSERT Risk Analysis (Paso 14 + escritura de auditoría)

El riesgo declarado ("si f > 500K") ya no es hipotético: se midió. La escritura dominante no es el upsert del staging sino **`bq_results.remediation`**: 38.000.000 filas de auditoría en 42 min ≈ **15K filas/s**, dentro del rango típico JDBC (10-50K/s) y sin margen de mejora fácil del lado Spark porque el techo es la DB (el `ON CONFLICT` del upsert serializa en el índice único; la instancia destino es Cloud SQL con recursos limitados). Matriz de factibilidad contra el budget de 15 min a 15K filas/s (≈13,5M filas máx):

| f | C (cols remediadas) | Filas audit (f×C) | Tiempo escritura | ¿Cabe en 15 min? |
|---|---|---|---|---|
| 100K | 5 | 500K | ~33 s | ✓ |
| 500K | 10 | 5M | ~5,5 min | ✓ justo |
| 500K | 30 | 15M | ~17 min | ✗ |
| 1M | 38 | 38M | **42 min (medido)** | ✗✗ |

**Fallback si excede:** (a) filtrar `old_value = new_value` **antes** de escribir la auditoría — en la corrida medida, `transformed=0`, es decir, una fracción enorme de las 38M filas eran no-ops que igual se escribieron; (b) `batchsize` ya está en 5000, subirlo a 10-20K da mejora marginal; (c) COPY vía staging GCS→Cloud SQL import para volúmenes >10M (cambio mayor).

---

## 6. Edge Cases & Failure Modes

- **f/N → 1 (medido, no teórico):** todo lo etiquetado 🟡 "O(f)" se vuelve O(N·C). El breakpoint práctico con la infraestructura declarada (3,5 GB/task, 15 min): **f×C ≳ 13M filas de auditoría** rompe el budget de tiempo, y **C ≳ 15-20 columnas remediadas con f ≳ 500K** rompe la memoria del join multivía. El dataset demo (f=N=1M, C=38) está 3× más allá de ambos límites.
- **Esquemas anchos:** el join de `_build_corrected_df` escala linealmente en C en número de joins (cada uno con su shuffle del lado derecho). Con 100+ columnas el plan de Catalyst mismo se vuelve un problema (analysis time, code-gen >64KB por método). Breakpoint estimado: C > ~50 incluso con f moderado.
- **N > 500M:** el scan del Paso 6 con 100 predicates por hash implica 100 queries con `abs(hashtextextended(...)) % 100 = k` — **cada una es un full scan del lado Postgres** (el hash no es indexable). Con N=1M es tolerable; con N=500M son 100 full scans de una tabla de ~170 GB. Se necesita partición por rangos de PK indexables o el CDC del backlog (`docs/BACKLOG_CDC_UPGRADE.md`).
- **Constraint declarado "JDBC read parallelism: 4 partitions max":** el código actual usa ~100. O el constraint está obsoleto o el fix del 2026-07-01 lo viola — hay que resolverlo explícitamente (con la DB de 2 vCPU actual, 100 queries concurrentes también compiten entre sí; el paralelismo efectivo lo fija la DB, no Spark).
- **Multi-tenant:** sin `setCheckpointDir` namespaceado, dos jobs simultáneos colisionan. El staging del upsert (`{base_table}_fixed_staging`) ya tiene este riesgo hoy: dos runs concurrentes del mismo source se pisan el staging (mode="overwrite").

---

## 7. Recommended Changes (ranked)

| P | Cambio | Racional | Impacto est. |
|---|---|---|---|
| **P1** | Reescribir `_build_corrected_df` como **un solo join**: agregar df_rem_pivot a un mapa `pk → map(column_name, new_value)` (`map_from_entries(collect_list(struct(...)))` con groupBy en original_pk) y aplicar las correcciones con un único LEFT JOIN + `coalesce(corr_map[col], col)` por columna en el SELECT | Elimina los C-1 joins/shuffles extra; el estado por task pasa de C joins a 1 | Elimina el OOM del paso 12-14 (el rojo dominante). C deja de ser factor en memoria |
| **P2** | Checkpoint eager de df_corr + unpersist temprano de df_bad (el flujo propuesto), **después** de P1, con `setCheckpointDir` namespaceado por tenant/run y unpersist condicionado al éxito | Sin P1, materializa el mismo OOM antes. Con P1, libera ~1 GB de forma segura | −1 GB en pasos 14-18; habilita ejecutores de 3,5 GB |
| **P3** | Reemplazar `df_audit_raw.count() > 0` (remediation.py:1328) por un booleano derivado de la config (`any(field tiene reglas FIELD REMEDIATION)`) calculado antes del Paso 6 | Evita recomputar el linaje completo por un booleano; es el segundo consumidor tardío de df_bad que el flujo propuesto no contempla | Elimina un job Spark completo de f×C filas; imprescindible si se adopta P2 |
| **P4** | Filtrar filas no-op (`old_value = new_value` o new_value nulo) **antes** de escribir `bq_results.remediation` | 38M filas escritas con transformed=0 en la corrida medida; la escritura fue el 72% del wall-clock | Hasta −42 min en el caso medido; el ahorro real depende de la tasa de no-ops por regla |
| **P5** | Resolver el conflicto 4-vs-100 particiones JDBC y documentar la política (el techo real es la DB) | Constraint declarado vs código divergen | Previsibilidad de costo/carga sobre Cloud SQL |

---

## 8. Production Readiness Checklist

- [ ] **Checkpoint latency < 30 s** — estimado 2-5 s de I/O ✓ en papel, pero el cómputo previo (join) hoy no cabe en 3,5 GB: **bloqueado por P1**
- [ ] **Load test con f > 500K sin OOM** — ✗ FALLA HOY: f=1M OOM en local con 6 GB (evidencia: `iter5_staging_fix.log` stage 165); GKE tiene menos memoria por task
- [x] **Métricas del job vs memoria predicha** — instrumentación existente (`TokenManager`, reporter) + los números de este informe
- [ ] **Estrategia de versionado/limpieza de checkpoint paths** — no existe (`setCheckpointDir` no está configurado); definir en P2
- [ ] **Monitoring + alerting (peak RAM, shuffle spill, GC)** — no verificado en GKE en esta sesión
- [ ] **Budget de 15 min con f×C > 13M** — ✗ FALLA HOY: 42 min medidos para 38M filas de auditoría; **bloqueado por P4**

**Decisión: NO-GO al flujo propuesto tal cual.** GO condicionado a: P1 + P3 implementados y load test f≥500K/C≥20 verde en GKE; P4 para cualquier tenant con f×C proyectado > 10M.

---

## 9. Final Verdict

El flujo de 18 pasos optimiza el componente equivocado: libera el cache más barato (df_bad, ~1 GB) mientras deja intactos el join de C vías que causa el OOM real y la escritura de auditoría f×C que consume el 72% del tiempo — ambos medidos, no estimados. **No recomendado para producción sin P1 y P3; con P1+P2+P3+P4 aplicados, el diseño resultante sí es sólido y el checkpoint/unpersist propuesto pasa de cosmético a útil.**
