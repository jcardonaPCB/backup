# SodaCL Checks — Reglas de Negocio por Tabla

Este directorio contiene archivos YAML con reglas SodaCL por tabla. El profiler los carga
automáticamente si existe un archivo que coincida con el nombre de la tabla.

## Convención de nombres

El archivo debe llamarse `{schema}_{tabla}.yml`, donde los puntos del nombre de la tabla
se reemplazan por guiones bajos.

Ejemplos:
- `public.orders`     → `checks/public_orders.yml`
- `public.customers`  → `checks/public_customers.yml`
- `sales.invoices`    → `checks/sales_invoices.yml`

## Si no existe un archivo para una tabla

El profiler genera automáticamente un check mínimo `row_count > 0` para que SodaCore
siempre produzca métricas de baseline.

## Dimensiones DAMA cubiertas por SodaCL

| Dimensión DAMA    | Ejemplo SodaCL                                              |
|-------------------|-------------------------------------------------------------|
| Completeness      | `missing_count(email) = 0`                                  |
| Uniqueness        | `duplicate_count(order_id) = 0`                             |
| Validity (rango)  | `invalid_count(age) = 0` + `valid format`                   |
| Timeliness        | `freshness(created_at) < 24h`                               |
| Integrity (FK)    | `values in (customer_id) must exist in customers (id)`      |
| Reasonability     | `anomaly score for row_count < default`                     |

## Plantilla base

Ver `checks/_template.yml` para la plantilla completa con ejemplos comentados.
