import re
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, count as spark_count
import logging
from typing import Dict, Any, List
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, StringType, DoubleType
import pandas as pd



logger = logging.getLogger("data_quality_framework")


# Constantes DIAN para validación de direcciones|
ABREVIATURAS_DIAN = [
    "AC", "AD", "ADL", "AER", "AG", "AGP", "AK", "AL", "ALD", "ALM", "AP", "APTDO", "ATR",
    "AUT", "AV", "AVIAL", "BG", "BL", "BLV", "BRR", "C", "CA", "CAS", "CC", "CD", "CEL", "CEN",
    "CIR", "CL", "CLJ", "CN", "CON", "CONJ", "CR", "CRT", "CRV", "CS", "DG", "DP", "DPTO", "DS",
    "ED", "EN", "ES", "ESQ", "ESTE", "ET", "EX", "FCA", "GJ", "GS", "GT", "HC", "HG", "IN", "IP",
    "IPD", "IPM", "KM", "LC", "LM", "LO", "LT", "MD", "MJ", "MLL", "MN", "MZ", "NOMBRE VIA", "NORTE", "O",
    "OCC", "OESTE", "OF", "P", "PA", "PAR", "PD", "PH", "PJ", "PL", "PN", "POR", "POS", "PQ", 
    "PRJ", "PS", "PT", "PW", "RP", "SA", "SC", "SD", "SEC", "SL", "SM", "SS", "ST", "SUITE",
    "SUR", "TER", "TERPLN", "TO", "TR", "TV", "TZ", "UN", "UR", "URB", "VI", "VIA", "VRD", "VTE", "ZF", "ZN", "MT"
]

ABREVIATURAS_CON_NOMBRE = [
    "AC", "AG", "AGP", "AK", "ALM", "AUT", "AV", "BLV", "BRR", "CA", "CC", "CD", "CEL",
    "CIR", "CL", "CN", "CON", "CONJ", "CORR", "CR", "CARR", "CRT", "DG", "DPTO", "DP",
    "ED", "EN", "ET", "FCA", "HC", "LT", "MD", "MCP", "PA", "PAR", "PD", "PJ", "PN",
    "PQ", "PS", "PT", "SA", "SC", "SEC", "SU", "TER", "TO", "TR", "TV", "TZ",
    "UN", "UR", "URB", "VDA", "VI", "VIA", "VTE", "ZF", "ZN"
]

# Vías que pueden tener nombre propio en lugar de número (zonas rurales y municipios pequeños)
VIAS_CON_NOMBRE = {
    "AC", "AK", "AER", "AUT", "AV", "CIR", "CRT", "DG", "FCA", "HC",
    "TR", "TV", "VI", "VIA", "VRD", "VTE", "BRR"
}

# Tokens que nunca deben aparecer en una dirección válida (falsos positivos comunes)
PALABRAS_PROHIBIDAS_VALIDACION = {
    'NO', 'OE', 'OC', 'Y', 'KIM', 'KL', 'PI', 'FRENTE', 'ENTRE', 'CON_CONJUNCION'
}

# Tokens que indican complemento y nunca deben encabezar una dirección
TOKENS_COMPLEMENTO_INICIO = {'PAR', 'BG', 'ZN', 'CEN', 'C C', 'MZ', 'LT'}

PALABRAS_PROHIBIDAS = {
    "CASA": "CS", "CASAS": "CS", "APTO": "AP", "APARTAMENTO": "AP",
    "LOCAL": "LO", "LOCL": "LO", "LOCALES": "LO", "LOC": "LO",
    "TRANS": "TV", "TRANSVERSAL": "TV", "CALLE": "CL", "CARRERA": "CR",
    "DIAGONAL": "DG", "DIAG": "DG", "AVENIDA": "AV", "AVE": "AV", "AVDA": "AV",
    "CONJUNTO": "CONJ", "EDIFICIO": "ED", "TORRE": "TO", "BLOQUE": "BL", "BODEGA": "BG",
    "PISO": "P", "BARRIO": "BRR", "NO": "", "NO.": "", "No.": "", "no.": "", "NÂº": "",
    "NUMERO": "", "NUM": "", "NUM.": "", "CENTRO": "CEN", "NRO": "", "OFICINA": "OF",
    "OFI": "OF", "OFC": "OF", "OFIC": "OF", "EDIF": "ED", "VEREDA": "VRD", "CONSULTORIO": "CS",
    "OE": "", "OC": "", "Y": "", "FRENTE": "", "ENTRE": "", "KIM": "", "KL": "", "PI": "",
    "CLL": "CL", "ZONA": "ZN", "SECTOR": "SEC", "TRR": "TO", "AEROPUERTO": "AER",
    "CIRCUNVALAR": "CRV", "INTERIOR": "IN", "HACIENDA": "HC", "BOD": "BG",
    "TRV": "TV", "TRANSV": "TV", "CORR": "C",
    "LOTE": "LT", "APARTADO": "APTDO", "BLOQ": "BL", "FINCA": "FCA",
    "ANILLO": "AVIAL", "ANILLO VIAL": "AVIAL", "CORREGIMIENTO": "C", "EDF": "ED", "MZA": "MZ",
    "PARCELA": "PA", "AUTOPISTA": "AUT", "AUTOP": "AUT", "AU": "AUT", "AUTP": "AUT",
    "N°": "", "AUTO": "AUT", "CRA": "CR", "KR": "CR", "KRA": "CR", "CRR": "CR",
    "CAL": "CL", "CENT": "CEN", "CARRET": "CRT", "PARQ": "PAR", "VDA": "VRD", "CARR": "CR", "CARRETERA": "CRT", "K M": "KM", "MTS": "MT", 
    "METROS": "MT", "KILOMETRO": "KM", "VILLA": "VI","CLE": "CL", "TVERSAL": "TV", "CRA": "CR", "C L": "CL", "M/LLIN": "MEDELLIN", "NTE": "NORTE",
    "KL": "KM"
}

TLDS_COMPUESTOS = [

    # colombia
    'com.co',
    'net.co',
    'org.co',
    'edu.co',
    'gov.co',
    'mil.co',

    # mexico
    'com.mx',
    'net.mx',
    'org.mx',
    'edu.mx',
    'gob.mx',

    # argentina
    'com.ar',
    'net.ar',
    'org.ar',
    'edu.ar',
    'gov.ar',

    # chile
    'com.cl',
    'gob.cl',
    'gov.cl',

    # peru
    'com.pe',
    'net.pe',
    'org.pe',
    'edu.pe',
    'gob.pe',

    # ecuador
    'com.ec',
    'net.ec',
    'org.ec',
    'edu.ec',
    'gob.ec',

    # venezuela
    'com.ve',
    'net.ve',
    'org.ve',
    'edu.ve',
    'gob.ve',

    # uruguay
    'com.uy',
    'net.uy',
    'org.uy',
    'edu.uy',
    'gub.uy',

    # paraguay
    'com.py',
    'net.py',
    'org.py',
    'edu.py',
    'gov.py',

    # bolivia
    'com.bo',
    'net.bo',
    'org.bo',
    'edu.bo',
    'gob.bo',

    # costa rica
    'co.cr',
    'or.cr',
    'ed.cr',
    'go.cr',

    # republica dominicana
    'com.do',
    'net.do',
    'org.do',
    'edu.do',
    'gob.do',

    # guatemala
    'com.gt',
    'net.gt',
    'org.gt',
    'edu.gt',
    'gob.gt',

    # honduras
    'com.hn',
    'net.hn',
    'org.hn',
    'edu.hn',
    'gob.hn',

    # el salvador
    'com.sv',
    'org.sv',
    'edu.sv',
    'gob.sv',

    # nicaragua
    'com.ni',
    'net.ni',
    'org.ni',
    'edu.ni',
    'gob.ni',

    # panama
    'com.pa',
    'net.pa',
    'org.pa',
    'edu.pa',
    'gob.pa',

    # brasil
    'com.br',
    'net.br',
    'org.br',
    'gov.br',
    'edu.br'
]

# =========================================================
# TLDS SIMPLES
# =========================================================

TLDS_SIMPLES = [

    'com',
    'net',
    'org',
    'edu',
    'gov',
    'mil',

    # paises
    'co',
    'mx',
    'ar',
    'cl',
    'pe',
    'ec',
    've',
    'uy',
    'py',
    'bo',
    'cr',
    'do',
    'gt',
    'hn',
    'sv',
    'ni',
    'pa',
    'br',

    # internacionales comunes
    'us',
    'uk',
    'es',
    'fr',
    'it',
    'de'
]

"""Clase para validación y aplicacion de reglas como UDFs en Spark."""
class UdfValidator:
        
    @staticmethod
    def es_direccion_valida(direccion, country=None) -> bool:
        """
        Valida si una dirección cumple con las normas DIAN (solo para Colombia).
        
        Args:
            direccion: String con la dirección a validar
            country: Código o nombre del país (ej: 'CO', 'Colombia', 'COLOMBIA')
            direcciones_country: Nombre del país (ej: 'Colombia')
            
        Returns:
            bool: True si la dirección es válida, False en caso contrario
        """
        # Validación de None
        if direccion is None:
            return False
        
        # Validación de tipo
        if not isinstance(direccion, str):
            return False
        
        # Validación de string vacío
        if not direccion.strip():
            return False
        
        # ==========================================
        # VALIDACIÓN DE PAÍS - SOLO APLICA PARA CO
        # ==========================================
        # Si no es Colombia, consideramos válida cualquier dirección no vacía
        es_colombia = False
        
        # Validar parámetro country (acepta: 'CO', 'Colombia', 'COLOMBIA')
        if country is not None and isinstance(country, str):
            country_upper = country.strip().upper()
            if country_upper in ('CO', 'COLOMBIA'):
                es_colombia = True
        
        # Si no es Colombia, solo validamos que no esté vacía (ya validado arriba)
        if not es_colombia:
            return True
        
        # ==========================================
        # VALIDACIÓN FORMATO DIAN (SOLO COLOMBIA)
        # ==========================================

        # Verificar caracteres prohibidos por DIAN: #, °, guiones (corto y largo), puntos y punto medio
        if any(c in direccion for c in ('#', '°', '-', '.', '–', '—', '·')):
            return False

        # Normalizar y tokenizar
        d = direccion.upper().strip()

        # Corrección 2: colapsar "C C" → "CC" antes de tokenizar
        d = re.sub(r'\bC\s+C\b', 'CC', d)

        # Separa tokens tipo LT11 → LT 11 (2–4 letras, igual que remediación)
        d = re.sub(r'\b([A-Z]{2,4})([0-9]+)\b', r'\1 \2', d)
        tokens = d.split()

        if not tokens:
            return False

        # Explota abreviaturas que admiten nombre
        filt = []
        i = 0
        while i < len(tokens):
            t = tokens[i]
            if t in ABREVIATURAS_CON_NOMBRE:
                filt.append(t)
                i += 1
                while i < len(tokens) and not (
                    tokens[i] in ABREVIATURAS_DIAN or re.match(r'^[0-9]+[A-Z]?$', tokens[i])
                ):
                    filt.append(tokens[i])
                    i += 1
            else:
                filt.append(t)
                i += 1

        # Debe iniciar con abreviatura válida
        vias_principales = {
            "CL", "CR", "DG", "TV", "KM", "AUT", "AV", "AC", "AK", 
            "CRT", "VIA", "VRD", "VDA", "AU", "C", "CN"
        }

        # 2. Buscamos si alguna de esas vías aparece al principio de la dirección
        encontro_via = False
        # Miramos máximo los primeros 5 tokens (ej: "PARQUE INDUSTRIAL EL DORADO KM...")
        limite_busqueda = min(5, len(filt)) 
        
        for i in range(limite_busqueda):
            if filt[i] in vias_principales:
                encontro_via = True
                break
        
        # Si después de revisar los primeros 5 tokens no hay una vía, es inválida
        if not encontro_via:
            return False
        
        tiene_numero = any(re.match(r'^[0-9]+[A-Z]?$', tk) for tk in filt)
        
        # Definimos qué consideramos una vía "flexible" o rural
        # Se incluyen las que suelen llevar nombres en lugar de números de placa
        vias_flexibles = {"KM", "VIA", "VDA", "VRD", "CRT", "AUT", "AV", "AK", "AC"}
        es_via_flexible = filt[0] in vias_flexibles

        if not tiene_numero:
            # Si no hay números (ej: "KM 22 VDA CANAVITA"), 
            # validamos que sea una vía flexible y tenga suficiente descripción (min 3 tokens)
            if not es_via_flexible or len(filt) < 3:
                return False

        # Corrección 3: vías con nombre necesitan ≥3 tokens O al menos un número
        tiene_numero_v2 = any(re.match(r'^[0-9]+[A-Z]?$', tk) for tk in filt)
        es_via_con_nombre_v2 = filt[0] in VIAS_CON_NOMBRE
        if not tiene_numero_v2:
            if not es_via_con_nombre_v2 or len(filt) <= 2:
                return False

        # Corrección 5: CON seguido de abreviatura de vía = conjunción (inválido)
        for i, tk in enumerate(filt):
            if tk == 'CON' and i + 1 < len(filt) and filt[i + 1] in ABREVIATURAS_DIAN:
                return False


        # Verificar tokens: rechazar explícitos y validar formato
        for tk in filt:
            # Corrección 1: tokens siempre inválidos (NO, OE, OC, Y, PI, FRENTE, etc.)
            if tk in PALABRAS_PROHIBIDAS_VALIDACION:
                return False
            if tk in PALABRAS_PROHIBIDAS:
                return False
            if not (
                tk in ABREVIATURAS_DIAN or
                re.match(r'^[0-9]+[A-Z]?$', tk) or
                re.match(r'^[A-ZÁÉÍÓÚÑ]+$', tk)
            ):
                return False
            

        return True


    @staticmethod
    def remediar_direccion(direccion) -> str:
        if direccion is None or not isinstance(direccion, str):
            return direccion

        # 1. Normalización básica
        direccion = direccion.upper().strip()
        # Eliminar acentos y eñes
        direccion = re.sub(r'[ÁÉÍÓÚÜ]', lambda m: {'Á':'A','É':'E','Í':'I','Ó':'O','Ú':'U','Ü':'U'}[m.group()], direccion)
        direccion = direccion.replace('Ñ', 'N')

        # 2. Limpieza de símbolos prohibidos por la DIAN
        direccion = re.sub(r'[#°\-.–—·/()!&;:+]', ' ', direccion)

        # 3. Colapsar espacios en tokens clave antes de tokenizar
        direccion = re.sub(r'\bC\s+C\b', 'CC', direccion)
        direccion = re.sub(r'\bK\s+M\b', 'KM', direccion)
        direccion = re.sub(r'\bV\s+D\s+A\b', 'VDA', direccion)

        # 4. Separar números de orientaciones (Ej: 44SUR -> 44 SUR)
        direccion = re.sub(r'([0-9]+)(SUR|NORTE|ESTE|OCC|OESTE|BIS)\b', r'\1 \2', direccion)

        # 5. Separar letras de números (Ej: LT11 -> LT 11 o CL10 -> CL 10)
        # Evitamos separar cosas como '4A' o '10B' usando lookbehind/lookahead
        direccion = re.sub(r'\b([A-Z]{2,4})([0-9]+)\b', r'\1 \2', direccion)
        direccion = re.sub(r'\b([0-9]+)([A-Z]{2,4})\b', r'\1 \2', direccion)

        direccion = re.sub(r'([0-9]+)([A-Z]+)', r'\1 \2', direccion)
        direccion = direccion.replace('/', ' ')
        direccion = re.sub(r'([A-Z]+)([0-9]+)', r'\1 \2', direccion)
        direccion = re.sub(r'([0-9]+)([A-Z]+)', r'\1 \2', direccion)

        conectores = [
            r'\bEN\b', r'\bAL\b', r'\bDEL\b', r'\bLA\b', r'\bLOS\b', 
            r'\bCON\b', r'\bY\b', r'\bPARA\b', r'\bDE\b'
        ]
        for conector in conectores:
            direccion = re.sub(conector, ' ', direccion)

        # 2. Quitar frases descriptivas comunes que son "ruido"
        frases_ruido = [
            r'\bFRENTE\s+A\b', r'\bAL\s+LADO\s+DE\b', r'\bESQUINA\b', 
            r'\bENTRE\b', r'\bDETRAS\s+DE\b'
        ]
        for frase in frases_ruido:
            direccion = re.sub(frase, ' ', direccion)
            
        # 3. Muy importante: Limpiar los espacios dobles que quedaron al borrar palabras
        direccion = re.sub(r'\s+', ' ', direccion).strip()

        # 6. TOKENIZACIÓN Y REMEDIACIÓN DE PALABRAS
        tokens = direccion.split()
        tokens_remediados = []
        
        # Encontrar el primer token que sea una VIA VALIDA para descartar nombres de empresas al inicio
        # Ej: "CARBOQUIMICA BOGOTA CL 10..." -> "CL 10..."
        indice_inicio = 0
        for i, t in enumerate(tokens):
            if t in ABREVIATURAS_DIAN and t not in TOKENS_COMPLEMENTO_INICIO:
                indice_inicio = i
                break
        
        tokens = tokens[indice_inicio:]

        for token in tokens:
            if token in PALABRAS_PROHIBIDAS:
                reemplazo = PALABRAS_PROHIBIDAS[token]
                if reemplazo: tokens_remediados.append(reemplazo)
            else:
                tokens_remediados.append(token)

        return " ".join(tokens_remediados)
    
    
    # =========================================================
    # TLDS COMPUESTOS LATAM + INTERNACIONALES COMUNES
    # =========================================================




    def remediar_correo(correo) -> str:

        if correo is None or not isinstance(correo, str):
            return correo

        # =========================================================
        # 1. NORMALIZACION BASICA
        # =========================================================

        correo = correo.strip().lower()

        correo = re.sub(r'\s+', '', correo)

        correo = correo.replace('＠', '@')
        correo = correo.replace('。', '.')

        # =========================================================
        # 2. VALIDACIONES MINIMAS
        # =========================================================

        if '@' not in correo:
            return correo

        partes = correo.split('@')

        if len(partes) != 2:
            return correo

        usuario, dominio = partes

        if not usuario or not dominio:
            return correo

        # =========================================================
        # 3. REGEX VALIDO
        # =========================================================

        regex_valido = r'^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$'

        if re.match(regex_valido, correo):
            return correo

        # =========================================================
        # 4. REMEDIACION TLD COMPUESTOS
        # =========================================================

        for tld in sorted(TLDS_COMPUESTOS, key=len, reverse=True):

            tld_sin_puntos = tld.replace('.', '')

            if dominio.endswith(tld_sin_puntos):

                base = dominio[:-len(tld_sin_puntos)]

                if base:

                    dominio_corregido = f"{base}.{tld}"

                    correo_corregido = f"{usuario}@{dominio_corregido}"

                    if re.match(regex_valido, correo_corregido):
                        return correo_corregido

        # =========================================================
        # 5. REMEDIACION TLD SIMPLE
        # =========================================================

        for tld in TLDS_SIMPLES:

            if dominio.endswith(tld) and not dominio.endswith(f".{tld}"):

                base = dominio[:-len(tld)]

                if base:

                    dominio_corregido = f"{base}.{tld}"

                    correo_corregido = f"{usuario}@{dominio_corregido}"

                    if re.match(regex_valido, correo_corregido):
                        return correo_corregido

        # =========================================================
        # 6. LIMPIEZAS EXTRA
        # =========================================================

        correo = re.sub(r'\.{2,}', '.', correo)
        correo = re.sub(r'@{2,}', '@', correo)
        correo = re.sub(r'\.@', '@', correo)

        # =========================================================
        # 7. VALIDACION FINAL
        # =========================================================

        if re.match(regex_valido, correo):
            return correo

        # =========================================================
        # 8. SI NO PUEDE CORREGIRSE
        # =========================================================

        return None


class XyzSchemaValidator:
    """Lógica de negocio adaptada al esquema de catálogo pre-calculado."""
    
    @staticmethod
    def mapear_clase_por_variabilidad(variability: float) -> str:
        """
        Determina la clase teórica según la variabilidad pre-calculada del producto.
        Umbrales estándar de la industria:
        - X (Estable): Variabilidad baja (0.0 a 0.2)
        - Y (Fluctuante): Variabilidad media (0.2 a 0.5)
        - Z (Impredecible): Variabilidad alta (> 0.5)
        """
        if variability is None or variability < 0:
            return "UNKNOWN"
        elif variability <= 0.20:
            return "X"
        elif variability <= 0.50:
            return "Y"
        else:
            return "Z"

    @staticmethod
    def es_clasificacion_valida(clase_actual: str, variability: float) -> bool:
        """Valida si la etiqueta asignada coincide con su variabilidad real."""
        if not clase_actual or variability is None:
            return False
        
        clase_teorica = XyzSchemaValidator.mapear_clase_por_variabilidad(variability)
        return clase_actual.strip().upper() == clase_teorica

    @staticmethod
    def remediar_clasificacion(variability: float) -> str:
        """Asigna la clasificación correcta basada en la variabilidad real."""
        return XyzSchemaValidator.mapear_clase_por_variabilidad(variability)


def validate_xyz_classification(
    df: DataFrame, 
    field_name: str,             # Será 'product_xyz_class'
    context_cols: List[str]      # Debe recibir ['product_demand_variability']
) -> Dict[str, Any]:
    """
    Wrapper DQ para evaluar y remediar la consistencia de la clasificación XYZ
    utilizando las columnas nativas del dataset del cliente.
    """
    if not context_cols or len(context_cols) < 1:
        raise ValueError("Se requiere la columna de contexto: ['product_demand_variability']")
        
    variability_col = context_cols[0]
    col_is_valid = "is_valid_xyz"
    col_remediated = f"remediated_{field_name}"
    
    # 1. Registro de UDFs en PySpark
    udf_valida_xyz = F.udf(XyzSchemaValidator.es_clasificacion_valida, BooleanType())
    udf_remedia_xyz = F.udf(XyzSchemaValidator.remediar_clasificacion, StringType())
    
    # 2. Flag de validación
    df_evaluated = df.withColumn(
        col_is_valid, 
        udf_valida_xyz(F.col(field_name), F.col(variability_col))
    )
    
    # 3. Remediación condicional optimizada (Lazy Evaluation)
    df_evaluated = df_evaluated.withColumn(
        col_remediated,
        F.when(F.col(col_is_valid) == False, udf_remedia_xyz(F.col(variability_col)))
         .otherwise(F.col(field_name))
    )
    
    # 4. Aislamiento y persistencia del subset de anomalías
    df_anomalies = df_evaluated.filter(F.col(col_is_valid) == False).cache()
    
    try:
        total_records = df.count()
        invalid_records = df_anomalies.count()
        has_violations = invalid_records > 0
        
        # 5. Logging corporativo usando la metadata de tu regla
        if has_violations:
            logger.warning(
                f"[DQ_ALERT] Rule 'validate_xyz_classification' failed. Severity: MEDIUM. "
                f"Records non-compliant: {invalid_records}/{total_records}. "
                f"Business Impact: Impacta en la precisión del control financiero del inventario; "
                f"riesgos de desbasto o sobrecostos si hay discrepancias."
            )
            
        # 6. Muestreo formateado con tus columnas reales
        sample_values: List[str] = []
        if has_violations:
            samples = df_anomalies.select("product_id", "product_name", field_name, variability_col, col_remediated).limit(3).collect()
            for r in samples:
                sample_values.append(
                    f"Prod ID: {r['product_id']} ({r['product_name']}) | "
                    f"Original XYZ: {r[field_name]} (Variabilidad: {r[variability_col]:.2f}) -> "
                    f"Remediada: {r[col_remediated]}"
                )
        
        # 7. Contrato de salida idéntico para diagnosis.py
        return {
            "has_violations": has_violations,
            "total_records_evaluated": total_records,
            "invalid_records_count": invalid_records,
            "non_compliant_records": df_anomalies, 
            "sample_values": sample_values
        }
        
    except Exception as e:
        df_anomalies.unpersist()
        raise e
    


def detect_anomalous_demand_velocity(
    df: DataFrame, 
    field_name: str = "product_demand_velocity", 
    context_cols: List[str] = None
) -> Dict[str, Any]:
    """
    Wrapper DQ que invoca una Pandas UDF Vectorizada para detectar outliers 
    en la velocidad de demanda usando Z-Score Robusto.
    
    Rule Metadata Context:
    - rule_name: detect_anomalous_demand_velocity
    - rule_type: UDF PYTHON (Vectorized via Pandas/Arrow)
    - severity: MEDIUM
    """
    col_is_valid = "is_valid_velocity"
    col_remediated = f"remediated_{field_name}"
    
    # 1. Calcular Mediana y MAD globales necesarios para el cálculo vectorizado de la UDF
    # Esto evita calcular la mediana por cada fila, optimizando el rendimiento.
    stats = df.select(
        F.percentile_approx(field_name, 0.5).alias("mediana")
    ).collect()[0]
    
    mediana_global = stats["mediana"] if stats["mediana"] is not None else 0.0
    
    # Calcular la Desviación Absoluta de la Mediana (MAD)
    df_mad = df.withColumn("abs_deviation", F.abs(F.col(field_name) - mediana_global))
    mad_global = df_mad.select(F.percentile_approx("abs_deviation", 0.5)).collect()[0][0]
    
    # Evitar división por cero si todos los productos tienen la misma velocidad
    if mad_global == 0.0:
        mad_global = 0.001 

    # 2. Definición de la Pandas UDF Vectorizada (Series a Series)
    # Recibe una columna de Pandas (pd.Series) y retorna un booleano (pd.Series)
    @F.pandas_udf(BooleanType())
    def pandas_valida_outliers(velocity_series: pd.Series) -> pd.Series:
        # Operación vectorizada en C (vía pandas/numpy) sin loops en Python
        robust_z_score = 0.6745 * (velocity_series - mediana_global) / mad_global
        # Retorna True si NO es anomalía (Z-Score <= 3.0), False si es un outlier
        return robust_z_score.abs() <= 3.0

    # 3. Aplicar la Pandas UDF sobre el DataFrame
    df_evaluated = df.withColumn(col_is_valid, pandas_valida_outliers(F.col(field_name)))
    
    # 4. Aplicar Remediación (Para auditoría: Se mantiene el valor pero se aísla el registro)
    # Como la recomendación empresarial es contrastar con canales B2B, dejamos el valor intacto 
    # en la columna remedidada pero el flag permitirá su extracción inmediata.
    df_evaluated = df_evaluated.withColumn(col_remediated, F.col(field_name))
    
    # 5. Filtrar y persistir anomalías (Outliers)
    df_anomalies = df_evaluated.filter(F.col(col_is_valid) == False).cache()
    
    try:
        total_records = df.count()
        invalid_records_count = df_anomalies.count()
        has_violations = invalid_records_count > 0
        
        # 6. Logging corporativo integrado con la metadata de negocio
        if has_violations:
            logger.warning(
                f"[DQ_ALERT] Rule 'detect_anomalous_demand_velocity' failed. Severity: MEDIUM. "
                f"Anomalies detected: {invalid_records_count}/{total_records}. "
                f"Business Impact: Evita alertas falsas de desabastecimiento o sobre stock."
            )
            
        # 7. Muestreo para el equipo de Operaciones de Inventario
        sample_values: List[str] = []
        if has_violations:
            samples = df_anomalies.select("product_id", "product_name", field_name).limit(3).collect()
            sample_values = [
                f"Prod ID: {r['product_id']} ({r['product_name']}) | "
                f"Velocidad Anómala: {r[field_name]:.2f} (Mediana Catálogo: {mediana_global:.2f})"
                for r in samples
            ]
            
        # 8. Contrato de salida idéntico para diagnosis.py
        return {
            "has_violations": has_violations,
            "total_records_evaluated": total_records,
            "invalid_records_count": invalid_records_count,
            "non_compliant_records": df_anomalies,
            "sample_values": sample_values
        }
        
    except Exception as e:
        df_anomalies.unpersist()
        raise e


def detect_cross_channel_anomalies(
    df: DataFrame, 
    field_name: str = "product_reorder_rate", # Campo primario bajo auditoría
    context_cols: List[str] = None            # Debe recibir ['product_new_buyer_rate']
) -> Dict[str, Any]:
    """
    Wrapper DQ que implementa una Pandas UDF para validar la consistencia mutua
    entre las tasas de recompra y nuevos compradores.
    
    Metadata Context:
    - rule_name: detect_cross_channel_anomalies
    - rule_type: UDF PYTHON (Vectorized Pandas)
    - severity: MEDIUM
    - estimated_execution_cost: MEDIUM
    """
    if not context_cols or len(context_cols) < 1:
        raise ValueError("Se requiere la columna de contexto: ['product_new_buyer_rate']")
        
    new_buyer_col = context_cols[0]
    col_is_valid = "is_valid_rates"
    col_remediated = f"remediated_{field_name}"
    
    # 1. Definición de la Pandas UDF Vectorizada (Múltiples Series de entrada -> Serie Booleana)
    # Recibe las dos columnas de tasas como pd.Series y opera vectorialmente en C
    @F.pandas_udf(BooleanType())
    def pandas_check_rates_consistency(reorder_series: pd.Series, new_buyer_series: pd.Series) -> pd.Series:
        # Tolerancia del 5% (1.05) para manejar imprecisiones de redondeo float de los sistemas origen
        suma_tasas = reorder_series + new_buyer_series
        return suma_tasas <= 1.05

    # 2. Inyección de la UDF en el flujo de ejecución de Spark
    df_evaluated = df.withColumn(
        col_is_valid, 
        pandas_check_rates_consistency(F.col(field_name), F.col(new_buyer_col))
    )
    
    # 3. Remediación Condicional Optimizada (Lazy Evaluation)
    # Recomendación técnica: Dejar el valor original pero aislar para recalcular en batch posterior
    df_evaluated = df_evaluated.withColumn(col_remediated, F.col(field_name))
    
    # 4. Aislamiento y persistencia en caché de las anomalías detectadas
    df_anomalies = df_evaluated.filter(F.col(col_is_valid) == False).cache()
    
    try:
        # Acciones nativas para recolectar métricas del clúster
        total_records = df.count()
        invalid_records_count = df_anomalies.count()
        has_violations = invalid_records_count > 0
        
        # 5. Logs con impacto de negocio integrado
        if has_violations:
            logger.warning(
                f"[DQ_ALERT] Rule 'detect_cross_channel_anomalies' failed. Severity: MEDIUM. "
                f"Anomalous products: {invalid_records_count}/{total_records}. "
                f"Business Impact: Previene distorsiones en los modelos de atribución de clientes "
                f"y proyecciones erróneas de penetración de mercado."
            )
            
        # 6. Muestreo de registros corruptos formateado para el equipo de Data Analytics
        sample_values: List[str] = []
        if has_violations:
            samples = df_anomalies.select(
                "product_id", "product_name", field_name, new_buyer_col
            ).limit(3).collect()
            
            for r in samples:
                suma_real = r[field_name] + r[new_buyer_col]
                sample_values.append(
                    f"Prod ID: {r['product_id']} ({r['product_name']}) | "
                    f"Reorder Rate: {r[field_name]:.2f} + New Buyer Rate: {r[new_buyer_col]:.2f} "
                    f"= Suma Absurda: {suma_real:.2f} (Excede 1.05)"
                )
                
        # 7. Contrato de salida idéntico para tu orquestador
        return {
            "has_violations": has_violations,
            "total_records_evaluated": total_records,
            "invalid_records_count": invalid_records_count,
            "non_compliant_records": df_anomalies,
            "sample_values": sample_values
        }
        
    except Exception as e:
        df_anomalies.unpersist()
        raise e