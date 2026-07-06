"""
Custom Python functions for diagnosis validation.

These functions are called when rules have applicationType="PYTHON_FUN" in the configuration.
They operate on entire DataFrames and cannot be used as Spark SQL UDFs.

"""

import logging
from typing import Dict, Any, List
from pyspark.sql import DataFrame
import pyspark.sql.functions as F
from pyspark.sql.functions import col, count, lit, trim, countDistinct
from pyspark.sql.window import Window

logger = logging.getLogger(__name__)

def count_duplicated_values(df: DataFrame, field_name: str) -> int:
    """
    Count how many unique values have duplicates in the specified field.

    Args:
        df: DataFrame to check
        field_name: Name of the field to check for duplicates
    Returns:
        int: Number of unique values that appear more than once
    """
    if field_name not in df.columns:
        logger.warning(f"Field '{field_name}' not found in DataFrame")
        return 0

    duplicate_count = (
        df.groupBy(col(field_name))
        .count()
        .filter(col("count") > 1)
        .count()
    )
    return duplicate_count


class CustomFunctions:
    """
    Collection of custom Python validation functions.

    These functions are designed to be called from the diagnosis configuration
    using applicationType="PYTHON_FUN".
    """

    @staticmethod
    def check_field_duplicates(
        df: DataFrame,
        field_name: str
    ) -> Dict[str, Any]:
        """
        Check for duplicate values in a single field.

        Args:
            df: DataFrame to check
            field_name: Name of the field to check for duplicates

        Returns:
            Dictionary with duplicate detection results for the field:
            {
                "has_duplicates": bool,
                "unique_duplicated_values": int,
                "sample_duplicate_values": list
            }
        """
        result = {
            "has_duplicates": False,
            "unique_duplicated_values": 0,
            "sample_duplicate_values": []
        }

        if field_name not in df.columns:
            logger.warning(f"Field '{field_name}' not found in DataFrame")
            return result

        # Count how many unique values are duplicated
        dup_count = count_duplicated_values(df, field_name)

        if dup_count > 0:
            result["has_duplicates"] = True
            result["unique_duplicated_values"] = dup_count

            # Get sample duplicate values using window function
            duplicate_rows = (
                df.withColumn("_dup_count", count("*").over(Window.partitionBy(field_name)))
                .filter(col("_dup_count") > 1)
                .select(field_name)
                .distinct()
                .limit(10)
                .collect()
            )

            sample_values = [row[field_name] for row in duplicate_rows]
            result["sample_duplicate_values"] = sample_values

            logger.warning(
                f"Duplicate values detected in '{field_name}': "
                f"{dup_count} unique values have duplicates"
            )

        return result

    @staticmethod
    def check_composite_key_duplicates(
        df: DataFrame,
        field_name: str  # Ahora recibe un solo string con los campos separados por comas
    ) -> Dict[str, Any]:
        """
        Check for duplicate records based on composite key variations.
        
        Detects when the same value in one field appears with different values in other fields.
        For example, if field_name = "nombre,numero_de_identificacion,fiscal_numero_de_registro":
        - Same 'nombre' with different 'numero_de_identificacion' or 'fiscal_numero_de_registro'
        - Same 'numero_de_identificacion' with different 'nombre' or 'fiscal_numero_de_registro'
        - Same 'fiscal_numero_de_registro' with different 'nombre' or 'numero_de_identificacion'
        
        Args:
            df: DataFrame to check
            field_name: Comma-separated string of field names (e.g., "field1,field2,field3")
                    Must contain exactly 3 fields
        
        Returns:
            Dictionary with duplicate detection results:
            {
                "has_duplicates": bool,
                "total_duplicate_combinations": int,
                "duplicates_by_type": {
                    "field_0": int,  # Duplicates based on first field
                    "field_1": int,  # Duplicates based on second field
                    "field_2": int   # Duplicates based on third field
                },
                "duplicate_records": DataFrame,
                "sample_duplicates": list  # Sample of duplicate records
            }
        """
        result = {
            "has_duplicates": False,
            # Claves compatibles con el flujo de diagnosis.py
            "unique_duplicated_values": 0,
            "sample_duplicate_values": [],
            # Claves específicas de composite key
            "total_duplicate_combinations": 0,
            "duplicates_by_type": {
                "field_0": 0,
                "field_1": 0,
                "field_2": 0
            },
            "duplicate_records": None,
            "sample_duplicates": []
        }
        
        # ========================================================================
        # PASO 1: Parsear field_name y validar
        # ========================================================================
        
        # Separar por comas y limpiar espacios
        key_fields = [f.strip() for f in field_name.split(',')]
        
        # Validar que sean exactamente 3 campos
        if len(key_fields) != 3:
            logger.error(
                f"field_name must contain exactly 3 comma-separated fields. "
                f"Got {len(key_fields)}: {key_fields}"
            )
            return result
        
        # Validar que los campos existan en el DataFrame
        missing_fields = [f for f in key_fields if f not in df.columns]
        if missing_fields:
            logger.warning(f"Key fields not found in DataFrame: {missing_fields}")
            return result
        
        logger.info(f"Checking composite key duplicates for fields: {key_fields}")
        
        # ========================================================================
        # PASO 2: Filtrar datos válidos (sin nulos ni vacíos)
        # ========================================================================
        
        datos_validos = df.filter(
            (col(key_fields[0]).isNotNull()) & (trim(col(key_fields[0])) != "") &
            (col(key_fields[1]).isNotNull()) & (trim(col(key_fields[1])) != "") &
            (col(key_fields[2]).isNotNull()) & (trim(col(key_fields[2])) != "")
        )
        
        valid_count = datos_validos.count()
        if valid_count == 0:
            logger.info("No valid records found with all three fields populated")
            return result
        
        logger.info(f"Found {valid_count} valid records with all three fields populated")
        
        # ========================================================================
        # PASO 3: Identificar duplicados por PRIMER CAMPO (key_fields[0])
        # ========================================================================
        
        duplicados_campo_0 = (
            datos_validos
            .groupBy(key_fields[0])
            .agg(
                countDistinct(key_fields[1]).alias("distinct_field_1"),
                countDistinct(key_fields[2]).alias("distinct_field_2")
            )
            .filter((col("distinct_field_1") > 1) | (col("distinct_field_2") > 1))
            .select(key_fields[0])
        )
        
        caso_1 = (
            datos_validos
            .join(duplicados_campo_0, on=key_fields[0], how="inner")
            .groupBy(key_fields[0], key_fields[1], key_fields[2])
            .agg(count("*").alias("total_registros"))
            .withColumn("tipo_duplicado", lit(f"SAME_{key_fields[0].upper()}"))
            .select("tipo_duplicado", key_fields[0], key_fields[1], key_fields[2], "total_registros")
        )
        
        # ========================================================================
        # PASO 4: Identificar duplicados por SEGUNDO CAMPO (key_fields[1])
        # ========================================================================
        
        duplicados_campo_1 = (
            datos_validos
            .groupBy(key_fields[1])
            .agg(
                countDistinct(key_fields[0]).alias("distinct_field_0"),
                countDistinct(key_fields[2]).alias("distinct_field_2")
            )
            .filter((col("distinct_field_0") > 1) | (col("distinct_field_2") > 1))
            .select(key_fields[1])
        )
        
        caso_2 = (
            datos_validos
            .join(duplicados_campo_1, on=key_fields[1], how="inner")
            .groupBy(key_fields[0], key_fields[1], key_fields[2])
            .agg(count("*").alias("total_registros"))
            .withColumn("tipo_duplicado", lit(f"SAME_{key_fields[1].upper()}"))
            .select("tipo_duplicado", key_fields[0], key_fields[1], key_fields[2], "total_registros")
        )
        
        # ========================================================================
        # PASO 5: Identificar duplicados por TERCER CAMPO (key_fields[2])
        # ========================================================================
        
        duplicados_campo_2 = (
            datos_validos
            .groupBy(key_fields[2])
            .agg(
                countDistinct(key_fields[0]).alias("distinct_field_0"),
                countDistinct(key_fields[1]).alias("distinct_field_1")
            )
            .filter((col("distinct_field_0") > 1) | (col("distinct_field_1") > 1))
            .select(key_fields[2])
        )
        
        caso_3 = (
            datos_validos
            .join(duplicados_campo_2, on=key_fields[2], how="inner")
            .groupBy(key_fields[0], key_fields[1], key_fields[2])
            .agg(count("*").alias("total_registros"))
            .withColumn("tipo_duplicado", lit(f"SAME_{key_fields[2].upper()}"))
            .select("tipo_duplicado", key_fields[0], key_fields[1], key_fields[2], "total_registros")
        )
        
        # ========================================================================
        # PASO 6: Consolidar todos los duplicados
        # ========================================================================
        
        todos_duplicados = caso_1.union(caso_2).union(caso_3)
        
        # Ordenar por tipo y total
        todos_duplicados = todos_duplicados.orderBy(
            col("tipo_duplicado"),
            col("total_registros").desc()
        )
        
        # ========================================================================
        # PASO 7: Calcular métricas
        # ========================================================================
        
        total_duplicados = todos_duplicados.count()
        
        if total_duplicados > 0:
            result["has_duplicates"] = True
            result["total_duplicate_combinations"] = total_duplicados
            result["unique_duplicated_values"] = total_duplicados  # Compatibilidad con diagnosis.py
            result["duplicate_records"] = todos_duplicados

            # Contar por tipo
            conteos_por_tipo = todos_duplicados.groupBy("tipo_duplicado").count().collect()

            for row in conteos_por_tipo:
                tipo = row["tipo_duplicado"]
                cantidad = row["count"]

                if f"SAME_{key_fields[0].upper()}" in tipo:
                    result["duplicates_by_type"]["field_0"] = cantidad
                elif f"SAME_{key_fields[1].upper()}" in tipo:
                    result["duplicates_by_type"]["field_1"] = cantidad
                elif f"SAME_{key_fields[2].upper()}" in tipo:
                    result["duplicates_by_type"]["field_2"] = cantidad

            # Obtener muestra de duplicados (primeros 10)
            sample = todos_duplicados.limit(10).collect()
            result["sample_duplicates"] = [
                {
                    "tipo": row["tipo_duplicado"],
                    key_fields[0]: row[key_fields[0]],
                    key_fields[1]: row[key_fields[1]],
                    key_fields[2]: row[key_fields[2]],
                    "total_registros": row["total_registros"]
                }
                for row in sample
            ]

            # Compatibilidad con diagnosis.py: lista simple de strings para non_compliant_samples
            result["sample_duplicate_values"] = [
                f"{row[key_fields[0]]}|{row[key_fields[1]]}|{row[key_fields[2]]}"
                for row in sample
            ]

            logger.warning(
                f"Duplicate records detected in composite key {key_fields}: "
                f"{result['duplicates_by_type']['field_0']} with same {key_fields[0]}, "
                f"{result['duplicates_by_type']['field_1']} with same {key_fields[1]}, "
                f"{result['duplicates_by_type']['field_2']} with same {key_fields[2]}"
            )
        else:
            logger.info(f"No duplicate variations found for composite key {key_fields}")
        
        return result

class DataQualityRules:

    @staticmethod
    def detect_excessive_nulls_pyspark(
        df: DataFrame,
        field_name: str,          # Recibe el campo analítico crítico (e.g., "user_avg_days_between_orders")
        threshold: float = 0.95   # Umbral mínimo de densidad (95% por defecto según impacto técnico)
    ) -> Dict[str, Any]:
        """
        Rule Name: detect_excessive_nulls_pyspark
        Severity: HIGH
        
        Invoca una función de backend para cuantificar el porcentaje agregado de valores nulos 
        sobre variables analíticas críticas del comportamiento del usuario. Dispara hallazgos
        si la densidad de la información cae por debajo del umbral establecido.
        
        Args:
            df: DataFrame de PySpark a evaluar.
            field_name: Nombre de la columna analítica crítica a verificar.
            threshold: Porcentaje mínimo aceptable de datos no nulos (0.0 a 1.0).
            
        Returns:
            Dictionary con el resultado del hallazgo compatible con el flujo del sistema:
            {
                "has_violations": bool,             # True si la densidad cae por debajo del threshold
                "total_records": int,               # Total de registros evaluados
                "null_count": int,                  # Cantidad de registros nulos detectados
                "density_percentage": float,        # Porcentaje de completitud real (0-100)
                "null_percentage": float,           # Porcentaje de nulos real (0-100)
                "non_compliant_records": DataFrame, # DataFrame con las filas que contienen los nulos
                "sample_values": list               # Muestra aleatoria o limitada de IDs/Registros afectados
            }
        """
        # Estructura base de retorno compatible con el flujo de hallazgos
        result = {
            "has_violations": False,
            "total_records": 0,
            "null_count": 0,
            "density_percentage": 100.0,
            "null_percentage": 0.0,
            "non_compliant_records": None,
            "sample_values": []
        }

        # ========================================================================
        # PASO 1: Validar existencia del campo
        # ========================================================================
        target_field = field_name.strip()
        
        if target_field not in df.columns:
            logger.error(f"Field '{target_field}' not found in DataFrame columns.")
            return result
            
        logger.info(f"Checking excessive nulls for field: '{target_field}' with threshold: {threshold * 100}%")

        # ========================================================================
        # PASO 2: Calcular Métricas Globales
        # ========================================================================
        total_records = df.count()
        result["total_records"] = total_records

        if total_records == 0:
            logger.warning("DataFrame is empty. Cannot calculate null density.")
            return result

        # Filtrar registros no cumplientes (donde el campo crítico es NULL o vacío si es string)
        # Nota: Adaptado para manejar strings vacíos además de NaNs/Nulls si aplica
        non_compliant_df = df.filter(
            (F.col(target_field).isNull()) | (F.map_values(F.expr(f"typeof({target_field})")) == "string") & (F.trim(F.col(target_field)) == "")
        )
        
        null_count = non_compliant_df.count()
        result["null_count"] = null_count

        # Calcular porcentajes reales
        density_percentage = ((total_records - null_count) / total_records) * 100
        null_percentage = (null_count / total_records) * 100
        
        result["density_percentage"] = round(density_percentage, 2)
        result["null_percentage"] = round(null_percentage, 2)

        # ========================================================================
        # PASO 3: Evaluar Regla de Negocio (Umbral < 95%)
        # ========================================================================
        # Si la densidad real es menor al umbral (ej: 95% -> 0.95), hay un hallazgo crítico
        if (density_percentage / 100.0) < threshold:
            result["has_violations"] = True
            result["non_compliant_records"] = non_compliant_df

            # Obtener muestra de registros afectados para el reporte (Primeros 10)
            # Intentamos capturar una columna identificadora primaria si existe (ej. 'user_id'), 
            # de lo contrario, se extrae el mapa de la fila
            id_column = "user_id" if "user_id" in df.columns else df.columns[0]
            
            sample = non_compliant_df.limit(10).collect()
            
            # Formatear la lista de muestras para visualización en el frontend/logs
            result["sample_values"] = [
                f"Row_ID_{row[id_column]}: {target_field} IS NULL" for row in sample
            ]

            logger.warning(
                f"[ALERT - HIGH SEVERITY] Excessive nulls detected in '{target_field}'. "
                f"Current Density: {result['density_percentage']}% (Required: {threshold * 100}%). "
                f"Null Percentage: {result['null_percentage']}% ({null_count} rows)."
            )
        else:
            logger.info(f"Data quality check passed for '{target_field}'. Current Density: {result['density_percentage']}%")

        return result


    @staticmethod
    def check_file_partition_balance(
        df: DataFrame,
        field_name: str,             # Recibe la columna de partición (e.g., "department_id")
        max_skew_ratio: float = 3.0  # Umbral de desbalance (MÁX: Una partición no debe superar 3 veces el promedio)
    ) -> Dict[str, Any]:
        """
        Rule Name: CHK_FILE_PARTITION_BALANCE
        Severity: HIGH
        Estimated Execution Cost: HIGH
        
        Inspecciona la distribución física/lógica de los registros según la columna de partición 
        en la nube para garantizar tamaños uniformes, mitigando el "Small File Problem" y el Data Skew.
        
        Args:
            df: DataFrame de PySpark a evaluar.
            field_name: Columna de partición a analizar (e.g., "department_id").
            max_skew_ratio: Factor de tolerancia. Si la partición más grande supera 
                             este multiplicador respecto al promedio, se genera un hallazgo.
            
        Returns:
            Dictionary con el resultado del hallazgo compatible con el flujo del sistema:
            {
                "has_violations": bool,              # True si hay un desbalance severo (Data Skew)
                "total_partitions_detected": int,    # Cantidad de particiones/departamentos únicos
                "max_records_in_partition": int,     # Registros en la partición más pesada
                "avg_records_per_partition": float,  # Promedio teórico de registros por partición
                "skew_factor_detected": float,       # Factor real de desbalance encontrado
                "non_compliant_records": DataFrame,  # DataFrame con el desglose del desbalance por ID
                "sample_values": list                # Muestra de los departamentos desbalanceados
            }
        """
        # Estructura base de retorno homogénea
        result = {
            "has_violations": False,
            "total_partitions_detected": 0,
            "max_records_in_partition": 0,
            "avg_records_per_partition": 0.0,
            "skew_factor_detected": 0.0,
            "non_compliant_records": None,
            "sample_values": []
        }

        # ========================================================================
        # PASO 1: Validar existencia del campo de partición
        # ========================================================================
        partition_col = field_name.strip()
        
        if partition_col not in df.columns:
            logger.error(f"Partition field '{partition_col}' not found in DataFrame columns.")
            return result
            
        logger.info(f"Analyzing partition balance on column: '{partition_col}'")

        # ========================================================================
        # PASO 2: Calcular la distribución de datos por partición (Operación HIGH COST)
        # ========================================================================
        # Agrupamos por la columna de partición para contar cuántos registros tiene cada una
        distribution_df = (
            df.groupBy(partition_col)
            .agg(F.count("*").alias("records_count"))
            .filter(F.col(partition_col).isNotNull()) # Ignoramos nulos para evaluar puramente el balance
        )
        
        # Guardar caché temporal ya que haremos múltiples acciones sobre este conteo agregado pequeño
        distribution_df.cache()
        
        total_partitions = distribution_df.count()
        result["total_partitions_detected"] = total_partitions

        if total_partitions == 0:
            logger.warning(f"No partition values found for column '{partition_col}'.")
            distribution_df.unpersist()
            return result

        # Extracción de métricas clave mediante agregación
        stats = distribution_df.select(
            F.max("records_count").alias("max_records"),
            F.avg("records_count").alias("avg_records")
        ).collect()[0]

        max_records = stats["max_records"]
        avg_records = stats["avg_records"]
        
        # Calcular el factor de desbalance (Skew Factor)
        skew_factor = max_records / avg_records if avg_records > 0 else 0.0

        result["max_records_in_partition"] = max_records
        result["avg_records_per_partition"] = round(avg_records, 2)
        result["skew_factor_detected"] = round(skew_factor, 2)

        # ========================================================================
        # PASO 3: Evaluar Regla de Negocio (¿Supera el umbral de desbalance?)
        # ========================================================================
        # Un skew_factor > max_skew_ratio significa que una partición es críticamente más grande que el resto
        if skew_factor > max_skew_ratio:
            result["has_violations"] = True
            
            # Identificar cuáles particiones superan el promedio tolerado
            limit_tolerance = avg_records * max_skew_ratio
            bad_partitions_df = distribution_df.filter(F.col("records_count") > limit_tolerance) \
                                               .orderBy(F.col("records_count").desc())
            
            result["non_compliant_records"] = bad_partitions_df

            # Obtener muestras de las particiones culpables del cuello de botella
            sample = bad_partitions_df.limit(10).collect()
            result["sample_values"] = [
                f"Partition_{row[partition_col]}: {row['records_count']} records (Skew Factor: {round(row['records_count']/avg_records, 1)}x)" 
                for row in sample
            ]

            logger.warning(
                f"[ALERT - HIGH SEVERITY] Partition imbalance detected on '{partition_col}'. "
                f"Max Partition Size: {max_records} records. Average Size: {round(avg_records, 1)}. "
                f"Worst Skew Factor: {result['skew_factor_detected']}x (Max Allowed: {max_skew_ratio}x)."
                f"[TECHNICAL IMPACT] This causes severe I/O bottlenecks and limits Spark parallelism."
            )
        else:
            logger.info(
                f"Partition balance check passed for '{partition_col}'. "
                f"Total partitions: {total_partitions}. Skew Factor: {result['skew_factor_detected']}x"
            )

        # Liberar memoria de Spark
        distribution_df.unpersist()
        return result

    @staticmethod
    def check_anomalous_big_record_size(
        df: DataFrame,
        field_name: str,               # Recibe campos separados por coma (e.g., "product_name,aisle_name,department_name")
        max_row_size_bytes: int = 500  # Umbral máximo permitido por fila para el conjunto de campos
    ) -> Dict[str, Any]:
        """
        Rule Name: CHK_ANOMALOUS_BIG_RECORD_SIZE
        Severity: HIGH
        Estimated Execution Cost: HIGH
        
        Inspecciona el tamaño en bytes de las columnas especificadas para detectar registros 
        sobredimensionados causados por inyecciones de texto o corrupción de datos, previniendo errores OOM.
        
        Args:
            df: DataFrame de PySpark a evaluar.
            field_name: Cadena de texto con las columnas a evaluar separadas por comas.
            max_row_size_bytes: Límite máximo en bytes tolerado para la suma de los campos.
            
        Returns:
            Dictionary con el resultado del hallazgo compatible con el flujo del sistema:
            {
                "has_violations": bool,              # True si se detectan registros que superan el límite
                "total_records_evaluated": int,      # Total de filas analizadas
                "anomalous_records_count": int,      # Cuántas filas rompieron la regla
                "max_detected_size_bytes": int,      # El tamaño del registro más pesado encontrado
                "non_compliant_records": DataFrame,  # DataFrame filtrado con los registros dañados
                "sample_values": list                # Muestra con detalles de los registros pesados
            }
        """
        # Estructura base homogénea para diagnosis.py
        result = {
            "has_violations": False,
            "total_records_evaluated": 0,
            "anomalous_records_count": 0,
            "max_detected_size_bytes": 0,
            "non_compliant_records": None,
            "sample_values": []
        }

        # ========================================================================
        # PASO 1: Parsear y validar columnas
        # ========================================================================
        target_columns = [c.strip() for c in field_name.split(',')]
        
        missing_fields = [c for c in target_columns if c not in df.columns]
        if missing_fields:
            logger.error(f"Fields not found in DataFrame: {missing_fields}")
            return result
            
        logger.info(f"Checking row size anomalies for fields: {target_columns}. Limit: {max_row_size_bytes} bytes")

        # ========================================================================
        # PASO 2: Calcular tamaño en bytes de forma distribuida (HIGH COST)
        # ========================================================================
        total_records = df.count()
        result["total_records_evaluated"] = total_records

        if total_records == 0:
            logger.warning("DataFrame is empty. Skipping size analysis.")
            return result

        # Calculamos la longitud en bytes de cada columna (manejando nulos como 0 bytes)
        # 'length' en funciones de strings de Spark aproxima los bytes/caracteres eficientemente
        size_expression = tuple(F.length(F.coalesce(F.col(c).cast("string"), F.lit(""))).alias(f"size_{c}") for c in target_columns)
        
        # Agregamos una columna temporal con la suma total de bytes de los campos seleccionados
        analyzed_df = df.withColumn(
            "total_row_size_bytes",
            sum(F.length(F.coalesce(F.col(c).cast("string"), F.lit(""))) for c in target_columns)
        )

        # Filtrar registros que violan la regla (Registros sobredimensionados)
        non_compliant_df = analyzed_df.filter(F.col("total_row_size_bytes") > max_row_size_bytes)
        
        # Guardar en caché temporal para evitar re-cómputo en las acciones posteriores
        non_compliant_df.cache()
        anomalous_count = non_compliant_df.count()
        result["anomalous_records_count"] = anomalous_count

        # ========================================================================
        # PASO 3: Evaluar Hallazgos y Extraer Evidencia
        # ========================================================================
        if anomalous_count > 0:
            result["has_violations"] = True
            result["non_compliant_records"] = non_compliant_df

            # Encontrar el tamaño máximo alcanzado por el peor registro
            max_size = non_compliant_df.agg(F.max("total_row_size_bytes")).collect()[0][0]
            result["max_detected_size_bytes"] = max_size

            # Capturar identificador para la muestra (e.g., primer campo o ID si existe)
            id_col = target_columns[0]
            sample = non_compliant_df.orderBy(F.col("total_row_size_bytes").desc()).limit(10).collect()
            
            # Formatear muestras para diagnosis.py
            result["sample_values"] = [
                f"Record_Key_[{row[id_col]}]: Total Size = {row['total_row_size_bytes']} bytes (Exceeds limit by {row['total_row_size_bytes'] - max_row_size_bytes}B)"
                for row in sample
            ]

            logger.warning(
                f"[ALERT - HIGH SEVERITY] Detected {anomalous_count} anomalous oversized records. "
                f"Max record size found: {max_size} bytes (Allowed: {max_row_size_bytes} bytes). "
                f"[TECHNICAL IMPACT] Risk of 'Serialized task exceeds max partition size' or OOM in driver."
            )
        else:
            logger.info("All records are within the safe physical size limit.")

        # Liberar memoria de Spark
        non_compliant_df.unpersist()
        return result
    

    @staticmethod
    def check_spark_data_skew_dept(
        df: DataFrame,
        field_name: str,               # Recibe la columna a analizar (e.g., "department_id")
        max_allowed_ratio: float = 0.40 # Umbral de asimetría: ningún valor debe superar el 40% del total
    ) -> Dict[str, Any]:
        """
        Rule Name: CHK_SPARK_DATA_SKEW_DEPT
        Severity: HIGH
        Estimated Execution Cost: HIGH
        
        Analiza estadísticamente el desbalance de los datos agrupados por la columna especificada
        para identificar riesgos de cuellos de botella (stragglers) y alertar sobre la necesidad
        de aplicar técnicas de Salting.
        
        Args:
            df: DataFrame de PySpark a evaluar.
            field_name: Columna de agrupación a analizar (e.g., "department_id").
            max_allowed_ratio: Porcentaje máximo tolerado para un solo grupo (0.0 a 1.0).
            
        Returns:
            Dictionary con el resultado del hallazgo compatible con el flujo del sistema:
            {
                "has_violations": bool,              # True si un valor supera el porcentaje permitido
                "total_table_records": int,          # Total de registros en la tabla
                "max_skew_percentage": float,        # El porcentaje de la tabla que ocupa el peor valor
                "skewed_value_id": str,              # El ID del valor que causó la violación
                "non_compliant_records": DataFrame,  # DataFrame con el desglose de distribución por ID
                "sample_values": list                # Muestra formateada con los valores más asimétricos
            }
        """
        # Estructura base homogénea para tu ecosistema de diagnosis
        result = {
            "has_violations": False,
            "total_table_records": 0,
            "max_skew_percentage": 0.0,
            "skewed_value_id": None,
            "non_compliant_records": None,
            "sample_values": []
        }

        # ========================================================================
        # PASO 1: Validar existencia de la columna
        # ========================================================================
        skew_column = field_name.strip()
        
        if skew_column not in df.columns:
            logger.error(f"Skew analysis column '{skew_column}' not found in DataFrame.")
            return result
            
        logger.info(f"Executing Data Skew analysis on column: '{skew_column}'")

        # ========================================================================
        # PASO 2: Cómputo Estadístico de Distribución (HIGH COST)
        # ========================================================================
        total_records = df.count()
        result["total_table_records"] = total_records

        if total_records == 0:
            logger.warning("DataFrame is empty. Skew analysis skipped.")
            return result

        # Calcular frecuencias y porcentajes relativos de forma dinámica
        stats_df = (
            df.groupBy(skew_column)
            .agg(F.count("*").alias("record_count"))
            .withColumn("percentage", F.col("record_count") / total_records)
            .orderBy(F.col("record_count").desc())
        )
        
        # Cacheamos el resultado de la agregación por ser pequeño y reutilizable
        stats_df.cache()

        # Extraer el registro más grande (el primer elemento gracias al orderBy)
        top_record = stats_df.first()
        
        if not top_record:
            stats_df.unpersist()
            return result

        max_val_id = top_record[skew_column]
        max_pct = top_record["percentage"]

        result["max_skew_percentage"] = round(max_pct * 100, 2)
        result["skewed_value_id"] = str(max_val_id)

        # ========================================================================
        # PASO 3: Evaluar Umbral Crítico y Estructurar Hallazgo
        # ========================================================================
        if max_pct > max_allowed_ratio:
            result["has_violations"] = True
            
            # Filtramos los IDs que rompen la regla para asignarlos a los registros no cumplientes
            violators_df = stats_df.filter(F.col("percentage") > max_allowed_ratio)
            result["non_compliant_records"] = violators_df

            # Extraer los top de la lista para la muestra de diagnóstico rápido
            sample = stats_df.limit(5).collect()
            result["sample_values"] = [
                f"Value_[{row[skew_column]}]: Concentrates {round(row['percentage']*100, 2)}% of total data ({row['record_count']} rows)"
                for row in sample
            ]

            logger.warning(
                f"[ALERT - HIGH SEVERITY] Critical Data Skew detected on '{skew_column}'. "
                f"Value '{max_val_id}' covers {result['max_skew_percentage']}% of the table. "
                f"[TECHNICAL IMPACT] High risk of straggler tasks and OOM in Join/GroupBy operations. "
                f"[RECOMMENDED REMEDIATION] Implement salting techniques before heavy aggregations."
            )
        else:
            logger.info(
                f"Data Skew check passed for '{skew_column}'. "
                f"Highest concentration is {result['max_skew_percentage']}% (Within safe limit of {max_allowed_ratio * 100}%)."
            )

        # Limpiar caché de Spark
        stats_df.unpersist()
        return result