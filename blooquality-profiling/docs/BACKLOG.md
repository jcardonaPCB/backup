# Profiling — Backlog de métricas

Enriquecimientos identificados pero no implementados. Cada ítem incluye la justificación técnica, el costo estimado en acciones Spark, y el criterio de aceptación.

---

## [BACKLOG-01] Correlaciones entre columnas numéricas

**Dimensión DAMA:** Consistency (inter-columna)
**Costo:** 1 acción Spark adicional (1 `select().first()` con todos los pares)
**Estado:** Implementado

### Qué hace

Calcula el coeficiente de correlación de Pearson `r` entre todos los pares de columnas numéricas de la tabla. Internamente usa `F.corr(col_a, col_b)` — todos los pares en un solo `select`, lo que reduce el costo a una sola acción independientemente del número de columnas.

```python
# Ejemplo de implementación
pairs = [(a, b) for i, a in enumerate(numeric_cols) for b in numeric_cols[i+1:]]
corr_exprs = [
    F.corr(F.col(a).cast("double"), F.col(b).cast("double")).alias(f"{a}__{b}__corr")
    for a, b in pairs
]
corr_row = df.select(corr_exprs).collect()[0].asDict() if corr_exprs else {}
```

### Por qué importa

- Correlación alta entre columnas que no deberían estar relacionadas → posibles columnas redundantes o errores de cálculo (ej: `monto_final` vs `monto_bruto` con `r = 0.9999`)
- Correlación negativa fuerte inesperada → posible inversión lógica en el proceso de carga
- Actualmente el profiling tiene **cero cobertura de Consistency entre columnas** — toda la Consistency es intra-columna (patrón estructural de strings)

### Diseño propuesto

Nueva tabla `bq_results.profiling_correlation_results`:

```sql
CREATE TABLE {schema}.profiling_correlation_results (
    run_id          VARCHAR NOT NULL,
    column_a        VARCHAR NOT NULL,
    column_b        VARCHAR NOT NULL,
    pearson_r       DOUBLE PRECISION,
    abs_r           DOUBLE PRECISION,  -- ABS(pearson_r) para ordenar por intensidad
    CONSTRAINT pk_correlation PRIMARY KEY (run_id, column_a, column_b),
    CONSTRAINT fk_correlation FOREIGN KEY (run_id)
        REFERENCES {schema}.p_control(run_id) ON DELETE CASCADE
);
```

Solo persistir pares con `|r| >= 0.5` para evitar ruido. Los pares más correlacionados (top N por `abs_r`) son los más relevantes para el LLM de autodiagnosis.

### Criterio de aceptación

- Calculado en 1 acción Spark adicional para tablas con hasta 50 columnas numéricas
- Guardado en `profiling_correlation_results` con solo pares `|r| >= 0.5`
- Pasado al LLM como contexto adicional en `build_prompt()`

---

## [BACKLOG-02] Entropía de Shannon por columna

**Dimensión DAMA:** Uniqueness (refinada)
**Costo:** 1 acción Spark adicional (usando `stack()` para leer la tabla una sola vez)
**Estado:** Implementado

### Qué hace

Calcula la entropía de Shannon normalizada `H` para cada columna:

```
H = -Σ p(v) * log2(p(v)) / log2(n_valores_distintos)
```

- `H = 0.0` → todos los valores son iguales (distribución completamente concentrada)
- `H = 1.0` → distribución perfectamente uniforme (máxima diversidad)

### Por qué importa

`distinct_count / total` (nuestra `dama_uniqueness` actual) no distingue entre:
- 10 valores distintos donde el 99% de las filas tienen el mismo valor → `H ≈ 0.07`
- 10 valores distintos distribuidos uniformemente → `H = 1.0`

Ambos casos dan el mismo `dama_uniqueness`, pero son distribuciones radicalmente distintas. La entropía detecta columnas con **concentración artificial** (ej: campos de estado donde el 98% es `"ACTIVO"`, campos de código donde dominan valores default).

### Implementación propuesta

Usar el mismo patrón `stack()` de la Pasada 7 para leer la tabla una sola vez para **todas** las columnas, evitando el problema de Cuallee (que hace 1 `groupBy` por columna = N acciones):

```python
# Una sola acción para todas las columnas
stack_sql = f"stack({len(all_cols)}, {stack_parts}) as (col_name, val)"
entropy_df = (
    df.selectExpr(stack_sql)
      .filter(F.col("val").isNotNull())
      .groupBy("col_name", "val").agg(F.count("*").alias("freq"))
      .groupBy("col_name").agg(
          F.sum("freq").alias("total"),
          F.collect_list("freq").alias("freqs")
      )
      # calcular H con aggregate() sobre el array de frecuencias
)
```

### Nueva columna en `profiling_results`

```sql
ALTER TABLE {schema}.profiling_results
    ADD COLUMN IF NOT EXISTS entropy_score DOUBLE PRECISION;
-- 0.0 = máxima concentración, 1.0 = distribución uniforme. NULL para tipos no aplicables.
```

### Criterio de aceptación

- Calculado en 1 acción Spark adicional (stack sobre todas las columnas juntas)
- Guardado como `entropy_score` en `profiling_results`
- Limitado a columnas con `distinct_count <= 10_000` para evitar OOM en tablas de alta cardinalidad
- Documentado en `ARCHITECTURE.md` como métrica de Uniqueness refinada

---

## Priorización sugerida

| # | Ítem | Valor | Costo | Prioridad |
|---|---|---|---|---|
| 1 | Correlaciones (BACKLOG-01) | Alto — dimensión completamente nueva | 1 acción Spark + tabla nueva | Alta |
| 2 | Entropía (BACKLOG-02) | Medio — mejora dama_uniqueness existente | 1 acción Spark | Media |
