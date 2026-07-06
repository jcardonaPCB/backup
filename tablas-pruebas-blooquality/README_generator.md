# Blooquality Data Generator — README

Genera datasets a **tamaños exactos** (1M, 2M, 5M, 10M, 20M, 50M, 100M, 500M filas)
usando los CSVs reales del pipeline como semilla estadística.

## Prerequisito

Haber corrido primero `blooquality_dataset_pipeline.py` para tener datos reales en `./output/`.

## Instalación adicional (Fedora 43)

```bash
source ~/.venv/blooquality/bin/activate
pip install numpy scipy
```

> `pandas`, `numpy` y `requests` ya se instalaron con el pipeline.

## Uso

### Generar todo (todas las tablas × 8 tamaños)
```bash
python3 blooquality_data_generator.py
```
⚠️ Esto genera ~26 tablas × 8 tamaños = **208 tareas**. Puede tardar varias horas.
Usa `--workers` para paralelizar.

### Con múltiples workers (recomendado)
```bash
python3 blooquality_data_generator.py --workers 4
```

### Solo algunas fuentes
```bash
python3 blooquality_data_generator.py --sources contoso fdic
```

### Solo algunos tamaños
```bash
python3 blooquality_data_generator.py --sizes 1M 10M 100M 500M
```

### Solo tablas de hechos específicas
```bash
python3 blooquality_data_generator.py \
  --tables factsales factinventory financials contracts num orders
```

### Combinado
```bash
python3 blooquality_data_generator.py \
  --sources contoso fdic edgar \
  --sizes 1M 5M 10M 50M 100M 500M \
  --workers 4
```

### Dry-run (ver plan sin ejecutar)
```bash
python3 blooquality_data_generator.py --dry-run
```

## Estructura de salida

```
generated/
├── generation_manifest.json
│
├── edgar/
│   ├── sub/
│   │   ├── 1M/
│   │   │   └── sub_1M_part_0000.csv          ← exactamente 1,000,000 filas
│   │   ├── 2M/
│   │   │   └── sub_2M_part_0000.csv
│   │   ├── 5M/
│   │   │   └── sub_5M_part_0000.csv
│   │   ├── 10M/
│   │   │   └── sub_10M_part_0000.csv
│   │   ├── 20M/
│   │   │   └── sub_20M_part_0000.csv
│   │   ├── 50M/
│   │   │   └── sub_50M_part_0000.csv
│   │   ├── 100M/
│   │   │   ├── sub_100M_part_0000.csv        ← 10M filas c/u
│   │   │   └── sub_100M_part_0009.csv
│   │   └── 500M/
│   │       ├── sub_500M_part_0000.csv
│   │       └── ...sub_500M_part_0049.csv     ← 50 archivos × 10M
│   ├── num/
│   └── tag/
│
├── contoso/
│   ├── factsales/
│   │   ├── 1M/
│   │   └── ...
│   ├── factinventory/
│   ├── dimcustomer/
│   └── ...
│
├── usaspending/
│   ├── contracts/
│   └── assistance/
│
├── fdic/
│   ├── institutions/
│   ├── financials/
│   └── ...
│
└── instacart/
    ├── orders/
    ├── order_products/
    └── ...
```

## Estrategia estadística por tipo de columna

| Tipo detectado | Estrategia |
|---|---|
| `pk_int` | Secuencia autoincremental única |
| `pk_str` | Prefijo real + sufijo numérico único |
| `fk` | Muestreo ponderado por frecuencia real (top 10K valores) |
| `numeric_continuous` | Interpolación de percentiles reales (0,1,5,10,25,50,75,90,95,99,100) |
| `numeric_discrete` | Distribución empírica de frecuencias real |
| `categorical` | Muestreo ponderado por frecuencia real (top 5K valores) |
| `date` | Distribución uniforme entre min/max real |
| `timestamp` | Idem + hora/minuto/segundo aleatorio |
| `boolean` | Bernoulli con tasa real de `true` |
| `text_free` | Muestreo de valores reales + mutación con sufijo numérico (30%) |

## Estimación de RAM necesaria

El generador procesa en batches de 10M filas. La RAM pico por worker depende
del número de columnas de la tabla:

| Columnas | RAM aprox. por worker |
|---|---|
| 10 cols | ~800 MB |
| 20 cols | ~1.5 GB |
| 40 cols | ~3 GB |
| 60 cols | ~4.5 GB |

Para 4 workers, necesitas ~12–16 GB de RAM disponible.

## Estimación de tiempo

En una máquina moderna (8 cores, SSD):

| Tamaño | Tiempo aprox. por tabla |
|---|---|
| 1M   | ~5 seg |
| 10M  | ~45 seg |
| 100M | ~7 min |
| 500M | ~35 min |

Con 26 tablas × 8 tamaños = 208 tareas. Con 4 workers → ~25–30 horas total
para el conjunto completo. Se recomienda correr por fuentes:

```bash
# Día 1
python3 blooquality_data_generator.py --sources contoso instacart --workers 4

# Día 2
python3 blooquality_data_generator.py --sources fdic usaspending --workers 4

# Día 3
python3 blooquality_data_generator.py --sources edgar --workers 2
```

## Espacio en disco estimado

| Tamaño | ~MB por tabla (20 cols) |
|---|---|
| 1M   | 100 MB |
| 2M   | 200 MB |
| 5M   | 500 MB |
| 10M  | 1 GB |
| 20M  | 2 GB |
| 50M  | 5 GB |
| 100M | 10 GB |
| 500M | 50 GB |

Con 26 tablas × 8 tamaños → **~1.8 TB** en total.
Planifica el almacenamiento antes de correr el conjunto completo.

## Carga a Cloud SQL

El flujo es idéntico al del pipeline real:

```bash
# 1. Subir a GCS
gsutil -m cp -r generated/ gs://tu-bucket/blooquality-generated/

# 2. Importar a Cloud SQL por tamaño y tabla
for size in 1M 2M 5M 10M 20M 50M 100M 500M; do
  for f in $(gsutil ls "gs://tu-bucket/blooquality-generated/contoso/factsales/${size}/"); do
    gcloud sql import csv INSTANCE "$f" \
      --database=blooquality_qa \
      --table=contoso_factsales_${size} \
      --quiet
  done
done
```

> Tip: crea una tabla por tamaño (ej. `contoso_factsales_1M`, `contoso_factsales_10M`)
> para poder comparar métricas de calidad en cada escala sin mezclar datos.
