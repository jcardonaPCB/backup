"""
Módulo de cálculo de métricas para remediación de datos
Estructura simplificada: usa r_control extendida + r_metrics_detail
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from decimal import Decimal
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, LongType,
    DoubleType, DecimalType, TimestampType
)

from app.service.spark import SparkService
from app.utils.app_logger import logger


class MetricsCalculator:
    """Clase para calcular métricas de remediación de datos"""
    
    # Esquema EXACTO de r_control según la definición de la BD
    CONTROL_SCHEMA = StructType([
        StructField("run_id", StringType(), False),
        StructField("timestamp", TimestampType(), True),
        StructField("source_table", StringType(), True),
        StructField("versioned_table", StringType(), True),
        StructField("enriched_table", StringType(), True),
        StructField("total_records", IntegerType(), True),
        StructField("records_needing_remediation", IntegerType(), True),
        StructField("total_transformed", IntegerType(), True),
        StructField("total_failed", IntegerType(), True),
        StructField("success_rate", DecimalType(5, 2), True),
        StructField("missing_values_count", IntegerType(), True),
        StructField("missing_values_percent", DecimalType(5, 2), True),
        StructField("duplicate_count", IntegerType(), True),
        StructField("duplicate_percent", DecimalType(5, 2), True),
        StructField("numeric_stats", StringType(), True),  # JSONB en BD, String en Spark
        StructField("sample_fraction", DecimalType(3, 2), True),
        StructField("execution_time_seconds", IntegerType(), True)
    ])
    
    # Esquema para r_metrics_detail
    METRICS_DETAIL_SCHEMA = StructType([
        StructField("run_id", StringType(), False),
        StructField("metric_type", StringType(), False),
        StructField("dimension_value", StringType(), True),
        StructField("total_records", IntegerType(), True),
        StructField("total_success", IntegerType(), True),
        StructField("total_failed", IntegerType(), True),
        StructField("success_rate", DecimalType(5, 2), True),
        StructField("additional_metrics", StringType(), True)  # JSONB en BD, String en Spark
    ])
    
    def __init__(self, spark_service: SparkService, run_id: str):
        self.spark_service = spark_service
        self.spark = spark_service.get_spark_session()
        self.run_id = run_id
        self.logger = logger
        self.start_time = datetime.now()
    
    # ==================== UTILIDADES DE VALIDACIÓN ====================
    
    def _to_int_safe(self, value: Any) -> int:
        """Convierte a int de forma segura"""
        if value is None:
            return 0
        if isinstance(value, int):
            return value
        if isinstance(value, (float, Decimal)):
            return int(value)
        if isinstance(value, str):
            if value.strip() == "":
                return 0
            return int(float(value))
        return 0
    
    def _to_decimal_safe(self, value: Any, default: str = "0.00") -> Decimal:
        """Convierte a Decimal de forma segura"""
        if value is None:
            return Decimal(default)
        if isinstance(value, Decimal):
            return value
        if isinstance(value, (int, float)):
            return Decimal(str(value))
        if isinstance(value, str):
            if value.strip() == "":
                return Decimal(default)
            return Decimal(value)
        return Decimal(default)
    
    def _to_string_safe(self, value: Any) -> Optional[str]:
        """Convierte a string de forma segura"""
        if value is None:
            return None
        if isinstance(value, dict):
            return json.dumps(value)
        return str(value)
    
    def _to_timestamp_safe(self, value: Any) -> datetime:
        """Convierte a timestamp de forma segura"""
        if value is None:
            return datetime.now()
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            value_clean = value.replace('Z', '+00:00')
            return datetime.fromisoformat(value_clean)
        return datetime.now()
    
    def _normalizar_control_data(self, control_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normaliza y valida control_data para que coincida con el esquema REAL.
        Mapea campos antiguos a nuevos y convierte tipos.
        """
        # Valores por defecto para todos los campos del esquema
        field_defaults = {
            "run_id": self.run_id,
            "timestamp": datetime.now(),
            "source_table": None,
            "versioned_table": None,
            "total_records": 0,
            "records_needing_remediation": 0,
            "total_transformed": 0,
            "total_failed": 0,
            "success_rate": Decimal("0.00"),
            "missing_values_count": 0,
            "missing_values_percent": Decimal("0.00"),
            "duplicate_count": 0,
            "duplicate_percent": Decimal("0.00"),
            "numeric_stats": None,
            "sample_fraction": Decimal("1.00"),
            "execution_time_seconds": 0
        }
        
        # Mapeo de nombres antiguos a nuevos
        field_mapping = {
            "records_with_issues": "records_needing_remediation",
            "records_remediated": "total_transformed",
            "quality_score": None  # Este campo ya no existe
        }
        
        normalized = {}
        
        # Aplicar valores del control_data o usar defaults
        for field in self.CONTROL_SCHEMA.fields:
            field_name = field.name
            
            # Buscar el valor en control_data (considerando aliases)
            value = None
            if field_name in control_data:
                value = control_data[field_name]
            else:
                # Buscar en el mapeo inverso
                for old_name, new_name in field_mapping.items():
                    if new_name == field_name and old_name in control_data:
                        value = control_data[old_name]
                        break
            
            # Si no hay valor, usar default
            if value is None:
                value = field_defaults.get(field_name)
            
            # Conversión de tipos según el esquema
            if isinstance(field.dataType, IntegerType):
                normalized[field_name] = self._to_int_safe(value)
                    
            elif isinstance(field.dataType, DecimalType):
                normalized[field_name] = self._to_decimal_safe(value)
                    
            elif isinstance(field.dataType, StringType):
                normalized[field_name] = self._to_string_safe(value)
                    
            elif isinstance(field.dataType, TimestampType):
                normalized[field_name] = self._to_timestamp_safe(value)
            else:
                normalized[field_name] = value
        
        return normalized
    
    def _crear_dataframe_con_schema(
        self, 
        data: List[Dict[str, Any]], 
        schema: StructType
    ) -> DataFrame:
        """
        Crea un DataFrame asegurando que coincida con el esquema proporcionado.
        """
        if not data:
            return self.spark.createDataFrame([], schema)
        
        # Normalizar cada registro
        normalized_data = []
        for record in data:
            normalized_record = {}
            for field in schema.fields:
                field_name = field.name
                value = record.get(field_name)
                
                # Conversión de tipos
                if isinstance(field.dataType, IntegerType):
                    normalized_record[field_name] = self._to_int_safe(value) if value is not None else None
                        
                elif isinstance(field.dataType, DecimalType):
                    normalized_record[field_name] = self._to_decimal_safe(value) if value is not None else None
                        
                elif isinstance(field.dataType, StringType):
                    normalized_record[field_name] = self._to_string_safe(value)
                        
                elif isinstance(field.dataType, TimestampType):
                    normalized_record[field_name] = self._to_timestamp_safe(value) if value is not None else None
                else:
                    normalized_record[field_name] = value
            
            normalized_data.append(normalized_record)
        
        return self.spark.createDataFrame(normalized_data, schema)
    
    # ==================== MÉTRICAS PARA r_control ====================
    
    def calcular_metricas_control(
        self, 
        df_rem: DataFrame, 
        df_source: DataFrame = None
    ) -> Dict[str, Any]:
        """
        Calcula métricas que se agregarán a r_control.
        Incluye: success_rate, missing_values, duplicates, numeric_stats
        """
        self.logger.info("Calculando métricas para r_control...")

        # Usar registros únicos (PKs distintas) para evitar inflación por múltiples columnas
        total_pks = df_rem.select("original_pk").distinct().count()
        total_transformaciones = df_rem.count()

        if total_pks == 0:
            return {
                "success_rate": Decimal("100.00"),
                "missing_values_count": 0,
                "missing_values_percent": Decimal("0.00"),
                "duplicate_count": 0,
                "duplicate_percent": Decimal("0.00"),
                "numeric_stats": None,
                "execution_time_seconds": 0
            }

        # 1. Success rate basado en registros únicos con cambio real (old != new).
        pks_exitosas = (
            df_rem.filter(
                "new_value IS NOT NULL AND (old_value IS NULL OR new_value != old_value)"
            )
            .select("original_pk").distinct().count()
        )
        success_rate = Decimal(str(round((pks_exitosas / total_pks) * 100, 2)))

        # 2. Missing values (PKs donde old_value es NULL en alguna columna)
        pks_missing = (
            df_rem.filter("old_value IS NULL")
            .select("original_pk").distinct().count()
        )
        missing_percent = Decimal(str(round((pks_missing / total_pks) * 100, 2)))

        # 3. Columnas remediadas por registro (para entender la amplitud de remediación)
        duplicate_count = total_transformaciones - total_pks  # Transformaciones adicionales por múltiples columnas
        duplicate_percent = Decimal(str(round((duplicate_count / total_transformaciones) * 100, 2))) if total_transformaciones > 0 else Decimal("0.00")
        
        # 4. Estadísticas numéricas básicas
        numeric_stats = self._calcular_numeric_stats(df_rem)
        
        # 5. Tiempo de ejecución
        execution_time = int((datetime.now() - self.start_time).total_seconds())
        
        return {
            "success_rate": success_rate,
            "missing_values_count": int(pks_missing),
            "missing_values_percent": missing_percent,
            "duplicate_count": int(duplicate_count),
            "duplicate_percent": duplicate_percent,
            "numeric_stats": json.dumps(numeric_stats) if numeric_stats else None,
            "execution_time_seconds": int(execution_time)
        }
    
    def _calcular_numeric_stats(self, df_rem: DataFrame) -> Optional[Dict[str, Any]]:
        """Calcula estadísticas sobre valores transformados"""
        # Intentar convertir old_value y new_value a numérico usando try_cast para evitar errores
        df_numeric = df_rem.withColumn(
            "old_numeric",
            F.expr("try_cast(old_value as double)")
        ).withColumn(
            "new_numeric",
            F.expr("try_cast(new_value as double)")
        )
        
        stats = df_numeric.select(
            F.count("old_numeric").alias("old_count"),
            F.avg("old_numeric").alias("old_avg"),
            F.stddev("old_numeric").alias("old_stddev"),
            F.count("new_numeric").alias("new_count"),
            F.avg("new_numeric").alias("new_avg"),
            F.stddev("new_numeric").alias("new_stddev")
        ).collect()[0].asDict()
        
        # Solo retornar si hay valores numéricos significativos
        if stats.get("old_count", 0) > 0 or stats.get("new_count", 0) > 0:
            import math
            return {k: (None if (v is None or (isinstance(v, float) and math.isnan(v))) else float(v)) for k, v in stats.items()}
        
        return None
    
    # ==================== MÉTRICAS DETALLADAS (r_metrics_detail) ====================
    
    def calcular_metricas_por_regla(self, df_rem: DataFrame) -> List[Dict[str, Any]]:
        """Calcula métricas agrupadas por rule_id"""
        self.logger.info("Calculando métricas por regla...")
        
        df_metrics = (
            df_rem.groupBy("rule_id")
            .agg(
                F.count("*").alias("total_records"),
                F.sum(F.when(F.col("new_value").isNotNull(), 1).otherwise(0)).alias("total_success"),
                F.sum(F.when(F.col("new_value").isNull(), 1).otherwise(0)).alias("total_failed")
            )
            .withColumn("success_rate", F.round(F.col("total_success") / F.col("total_records") * 100, 2))
        )
        
        results = []
        for row in df_metrics.collect():
            results.append({
                "run_id": self.run_id,
                "metric_type": "by_rule",
                "dimension_value": str(row["rule_id"]),
                "total_records": int(row["total_records"]),
                "total_success": int(row["total_success"]),
                "total_failed": int(row["total_failed"]),
                "success_rate": Decimal(str(row["success_rate"])),
                "additional_metrics": None
            })
        
        return results
    
    def calcular_metricas_por_columna(self, df_rem: DataFrame) -> List[Dict[str, Any]]:
        """Calcula métricas agrupadas por column_name"""
        self.logger.info("Calculando métricas por columna...")
        
        df_metrics = (
            df_rem.groupBy("column_name")
            .agg(
                F.count("*").alias("total_records"),
                F.sum(F.when(F.col("new_value").isNotNull(), 1).otherwise(0)).alias("total_success"),
                F.sum(F.when(F.col("new_value").isNull(), 1).otherwise(0)).alias("total_failed"),
                F.countDistinct("rule_id").alias("rules_applied")
            )
            .withColumn("success_rate", F.round(F.col("total_success") / F.col("total_records") * 100, 2))
        )
        
        results = []
        for row in df_metrics.collect():
            results.append({
                "run_id": self.run_id,
                "metric_type": "by_column",
                "dimension_value": row["column_name"],
                "total_records": int(row["total_records"]),
                "total_success": int(row["total_success"]),
                "total_failed": int(row["total_failed"]),
                "success_rate": Decimal(str(row["success_rate"])),
                "additional_metrics": json.dumps({"rules_applied": int(row["rules_applied"])})
            })
        
        return results
    
    def calcular_metricas_por_fuente(self, df_rem: DataFrame) -> List[Dict[str, Any]]:
        """Calcula métricas agrupadas por source, basadas en registros únicos (PKs)"""
        self.logger.info("Calculando métricas por fuente...")

        # Total de PKs únicas por fuente
        df_pks_total = (
            df_rem.groupBy("source")
            .agg(F.countDistinct("original_pk").alias("total_records"))
        )

        # PKs con al menos una transformación exitosa por fuente
        df_pks_success = (
            df_rem.filter("new_value IS NOT NULL")
            .groupBy("source")
            .agg(F.countDistinct("original_pk").alias("total_success"))
        )

        df_metrics = (
            df_pks_total.join(df_pks_success, "source", "left")
            .fillna(0, subset=["total_success"])
            .withColumn("total_failed", F.col("total_records") - F.col("total_success"))
            .withColumn("success_rate", F.round(F.col("total_success") / F.col("total_records") * 100, 2))
        )

        results = []
        for row in df_metrics.collect():
            results.append({
                "run_id": self.run_id,
                "metric_type": "by_source",
                "dimension_value": row["source"],
                "total_records": int(row["total_records"]),
                "total_success": int(row["total_success"]),
                "total_failed": int(row["total_failed"]),
                "success_rate": Decimal(str(row["success_rate"])),
                "additional_metrics": None
            })

        return results
    
    def calcular_metricas_distribucion(self, df_rem: DataFrame) -> List[Dict[str, Any]]:
        """Calcula métricas de distribución por columna"""
        self.logger.info("Calculando métricas de distribución...")
        
        results = []
        columns = df_rem.select("column_name").distinct().collect()
        
        for col_row in columns:
            column_name = col_row["column_name"]
            
            # Top 10 valores más frecuentes
            top_values = (
                df_rem.filter(F.col("column_name") == column_name)
                .groupBy("old_value")
                .count()
                .orderBy(F.desc("count"))
                .limit(10)
                .collect()
            )
            
            # Estadísticas de longitud
            length_stats = (
                df_rem.filter(F.col("column_name") == column_name)
                .select(
                    F.avg(F.length(F.col("old_value"))).alias("avg_length"),
                    F.min(F.length(F.col("old_value"))).alias("min_length"),
                    F.max(F.length(F.col("old_value"))).alias("max_length")
                )
                .collect()[0]
            )
            
            additional = {
                "top_values": [{"value": str(r["old_value"]), "count": int(r["count"])} for r in top_values],
                "avg_length": float(length_stats["avg_length"]) if length_stats["avg_length"] else None,
                "min_length": int(length_stats["min_length"]) if length_stats["min_length"] else None,
                "max_length": int(length_stats["max_length"]) if length_stats["max_length"] else None
            }
            
            results.append({
                "run_id": self.run_id,
                "metric_type": "distribution",
                "dimension_value": column_name,
                "total_records": None,
                "total_success": None,
                "total_failed": None,
                "success_rate": None,
                "additional_metrics": json.dumps(additional)
            })
        
        return results
    
    # ==================== PROCESO COMPLETO ====================
    
    def actualizar_control_con_metricas(
        self, 
        control_data: Dict[str, Any],
        df_rem: DataFrame,
        target_schema: str = "bq_results"
    ) -> Dict[str, Any]:
        """
        Actualiza r_control con métricas adicionales.
        """
        self.logger.info("Actualizando r_control con métricas...")
        
        # Calcular métricas adicionales
        metricas = self.calcular_metricas_control(df_rem)
        
        # Combinar con datos de control existentes
        control_data.update(metricas)
        
        # Normalizar datos según el esquema
        control_normalizado = self._normalizar_control_data(control_data)
        
        # Crear DataFrame con esquema explícito
        df_control = self._crear_dataframe_con_schema([control_normalizado], self.CONTROL_SCHEMA)
        
        # Guardar en r_control
        self.spark_service.write_table(
            df_control,
            f"{target_schema}.r_control",
            mode="append"
        )
        
        self.logger.info("✓ r_control actualizada con métricas")
        return control_normalizado
    
    def guardar_metricas_detalladas(
        self,
        df_rem: DataFrame,
        target_schema: str = "bq_results",
        include_distribution: bool = False
    ) -> int:
        """
        Calcula y guarda todas las métricas detalladas en r_metrics_detail.
        """
        self.logger.info("Calculando métricas detalladas...")
        
        all_metrics = []
        
        # 1. Métricas por regla
        all_metrics.extend(self.calcular_metricas_por_regla(df_rem))
        
        # 2. Métricas por columna
        all_metrics.extend(self.calcular_metricas_por_columna(df_rem))
        
        # 3. Métricas por fuente
        all_metrics.extend(self.calcular_metricas_por_fuente(df_rem))
        
        # 4. Métricas de distribución (opcional)
        if include_distribution:
            all_metrics.extend(self.calcular_metricas_distribucion(df_rem))
        
        if not all_metrics:
            self.logger.warning("No hay métricas detalladas para guardar")
            return 0
        
        # Crear DataFrame con esquema explícito
        df_metrics = self._crear_dataframe_con_schema(all_metrics, self.METRICS_DETAIL_SCHEMA)
        
        # Guardar
        self.spark_service.write_table(
            df_metrics,
            f"{target_schema}.r_metrics_detail",
            mode="append"
        )
        
        total = len(all_metrics)
        self.logger.info(f"✓ Guardadas {total} métricas detalladas")
        
        return total
    
    def calcular_y_guardar_todas_metricas(
        self,
        control_data: Dict[str, Any],
        df_rem: DataFrame,
        target_schema: str = "bq_results",
        include_distribution: bool = False
    ) -> Dict[str, Any]:
        """
        Proceso completo: actualiza r_control y guarda métricas detalladas.
        """
        self.logger.debug(f"Calculando métricas completas - run_id: {self.run_id}")

        # 1. Actualizar r_control
        control_updated = self.actualizar_control_con_metricas(
            control_data,
            df_rem,
            target_schema
        )

        # 2. Guardar métricas detalladas
        total_metrics = self.guardar_metricas_detalladas(
            df_rem,
            target_schema,
            include_distribution
        )

        # 3. Resumen de métricas en una línea
        self.logger.info(
            f"Métricas | success_rate={control_updated.get('success_rate', 0):.2f}% "
            f"missing={control_updated.get('missing_values_count', 0):,}"
            f"({control_updated.get('missing_values_percent', 0):.2f}%) "
            f"duplicates={control_updated.get('duplicate_count', 0):,}"
            f"({control_updated.get('duplicate_percent', 0):.2f}%) "
            f"exec_time={control_updated.get('execution_time_seconds', 0)}s "
            f"detail_rows={total_metrics}"
        )

        return {
            "status": "success",
            "control": control_updated,
            "detailed_metrics_count": total_metrics
        }


# ==================== FUNCIÓN STANDALONE ====================

def calcular_metricas_desde_tabla(
    spark_service: SparkService,
    run_id: str,
    target_schema: str = "bq_results",
    include_distribution: bool = False
):
    """
    Calcula métricas desde una tabla de remediación existente.
    """
    logger.info(f"Recalculando métricas para run_id: {run_id}")
    
    # Leer datos de remediación
    df_rem = spark_service.read_table(f"{target_schema}.remediation")
    df_rem = df_rem.filter(F.col("run_id") == run_id)
    
    count = df_rem.count()
    if count == 0:
        logger.warning(f"No se encontraron registros para run_id: {run_id}")
        return None
    
    logger.info(f"Encontrados {count:,} registros de remediación")
    
    # Leer datos de control existentes
    df_control = spark_service.read_table(f"{target_schema}.r_control")
    control_row = df_control.filter(F.col("run_id") == run_id).collect()
    
    if not control_row:
        logger.error(f"No existe registro en r_control para run_id: {run_id}")
        return None
    
    control_data = control_row[0].asDict()
    
    # Calcular métricas
    calculator = MetricsCalculator(spark_service, run_id)
    result = calculator.calcular_y_guardar_todas_metricas(
        control_data,
        df_rem,
        target_schema,
        include_distribution
    )
    
    logger.info("✓ Métricas recalculadas exitosamente")
    return result