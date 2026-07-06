# Blooquality Dataset Pipeline — Fedora 43

Pipeline de descarga, parseo y preprocesamiento de datasets públicos reales
para el proyecto Blooquality. Produce CSVs particionados en batches de 10M filas
listos para subir a Cloud Storage e importar a Cloud SQL (PostgreSQL).

## Datasets incluidos

| Fuente | Tablas | Filas estimadas | Línea de negocio |
|---|---|---|---|
| SEC EDGAR XBRL | sub, num, tag | 50M–200M | Fiscal, financiero |
| USASpending.gov | contracts, assistance | 50M–100M | Proveedores |
| ContosoRetailDW | 12 tablas (DimCustomer, FactSales, FactInventory…) | ~34M | Clientes, inventario, ventas |
| FDIC Call Reports | institutions, financials, failures, history | 5M–20M | Banca |
| Instacart | orders, order_products, products… | ~35M | Inventario, retail |

## Instalación en Fedora 43

```bash
# Dependencias del sistema
sudo dnf install -y python3-pip python3-devel gcc git

# Entorno virtual (recomendado)
python3 -m venv ~/.venv/blooquality
source ~/.venv/blooquality/bin/activate

# Dependencias Python
pip install requests pandas pyarrow tqdm datasets kaggle

# (Opcional) Google Cloud SDK para el upload final
# https://cloud.google.com/sdk/docs/install
curl -O https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-linux-x86_64.tar.gz
tar -xf google-cloud-cli-linux-x86_64.tar.gz
./google-cloud-sdk/install.sh
gcloud auth login
gcloud config set project bloodev-proci
```

## Uso

### Todos los datasets (modo completo)
```bash
python3 blooquality_dataset_pipeline.py --sources all
```

### Fuentes individuales
```bash
python3 blooquality_dataset_pipeline.py --sources edgar
python3 blooquality_dataset_pipeline.py --sources usaspending fdic
python3 blooquality_dataset_pipeline.py --sources contoso instacart
```

### Dry-run (ver qué descargaría sin ejecutar)
```bash
python3 blooquality_dataset_pipeline.py --dry-run
```

### Opciones avanzadas
```bash
python3 blooquality_dataset_pipeline.py \
  --sources all \
  --output-dir /data/blooquality/output \
  --download-dir /data/blooquality/raw \
  --batch-size 10000000
```

## Nota sobre Instacart

Instacart requiere aceptar términos en Kaggle. Opciones:

**Opción A — Kaggle CLI (recomendado):**
```bash
# 1. Crear cuenta en kaggle.com
# 2. Ir a Account → API → Create New Token → descarga kaggle.json
mkdir -p ~/.kaggle
mv ~/Downloads/kaggle.json ~/.kaggle/
chmod 600 ~/.kaggle/kaggle.json

# 3. El script lo descarga automáticamente
python3 blooquality_dataset_pipeline.py --sources instacart
```

**Opción B — Descarga manual:**
```bash
# Ir a: https://www.kaggle.com/competitions/instacart-market-basket-analysis/data
# Descargar todos los CSV y colocarlos en:
mkdir -p downloads/instacart/
# Copiar archivos ahí, luego:
python3 blooquality_dataset_pipeline.py --sources instacart
```

## Estructura de salida

```
output/
├── manifest.json                        ← catálogo de todos los archivos
├── cloud_sql_schema.sql                 ← DDL completo para Cloud SQL
├── upload_to_gcs.sh                     ← script de upload a GCS
│
├── edgar/
│   ├── sub/
│   │   ├── sub_part_0000.csv            ← ~10M filas c/u
│   │   ├── sub_part_0001.csv
│   │   └── ...
│   ├── num/
│   │   └── num_part_NNNN.csv
│   └── tag/
│       └── tag_part_NNNN.csv
│
├── usaspending/
│   ├── contracts/
│   │   └── contracts_YYYY_part_NNNN.csv
│   └── assistance/
│       └── assistance_YYYY_part_NNNN.csv
│
├── contoso/
│   ├── dimcustomer/
│   ├── dimproduct/
│   ├── factsales/
│   ├── factinventory/
│   └── ...
│
├── fdic/
│   ├── institutions/
│   ├── financials/
│   ├── failures/
│   └── history/
│
└── instacart/
    ├── orders/
    ├── order_products/
    ├── products/
    ├── aisles/
    └── departments/
```

## Carga a Cloud SQL

### Paso 1 — Crear schema
```bash
psql -h <CLOUD_SQL_IP> -U <USER> -d <DATABASE> -f output/cloud_sql_schema.sql
```

### Paso 2 — Subir CSVs a GCS
```bash
bash output/upload_to_gcs.sh gs://tu-bucket/blooquality-datasets/
```

### Paso 3 — Importar a Cloud SQL (tabla por tabla, part por part)
```bash
# Ejemplo para edgar_num (tabla grande, import por partes)
for f in $(gsutil ls gs://tu-bucket/blooquality-datasets/edgar/num/); do
  echo "Importando $f ..."
  gcloud sql import csv INSTANCE_NAME "$f" \
    --database=DATABASE_NAME \
    --table=edgar_num \
    --quiet
  sleep 2
done
```

> **Tip Blooquality**: Las tablas `edgar_num` y `usaspending_contracts` son las más grandes.
> Para importarlas en paralelo desde múltiples workers Spark puedes usar el connector
> JDBC de Cloud SQL y distribuir los archivos entre particiones.

## Espacio en disco estimado

| Fuente | Raw (comprimido) | CSV final |
|---|---|---|
| SEC EDGAR (2009–2025) | ~15 GB | ~60–80 GB |
| USASpending (2001–2025) | ~30 GB | ~100–150 GB |
| ContosoRetailDW | ~2 GB | ~5 GB |
| FDIC | ~500 MB | ~2 GB |
| Instacart | ~1 GB | ~3 GB |
| **Total** | **~50 GB** | **~170–240 GB** |

Asegúrate de tener suficiente espacio en el directorio de trabajo antes de correr
el pipeline completo. Puedes usar `--download-dir` y `--output-dir` para apuntar
a un disco externo o montaje de red.

## Log

El pipeline escribe un log detallado en `./pipeline.log`. Para monitorear en tiempo real:

```bash
tail -f pipeline.log
```
