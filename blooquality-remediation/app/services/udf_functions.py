import re
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, count as spark_count
import logging
from typing import Dict, Any, List
from pyspark.sql import functions as F
from pyspark.sql.types import BooleanType, StringType, DoubleType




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

# Únicamente estas vías principales activan el salto de posición en indice_inicio.
# Son vías urbanas/autopistas con número de placa. Vías rurales/geográficas (VRD, FCA, VDA, HC)
# y complementos (OF, AP, BRR, MZ, LT, etc.) NO deben disparar el salto para no perder
# calificadores geográficos como MCP, DPTO, MZ, LT que preceden la vereda o finca.
VIAS_INICIO = {
    "CL", "CR", "DG", "TV", "KM", "AUT", "AV", "AC", "AK",
    "CRT", "VIA", "VTE", "CN",
}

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
    "KL": "KM", "CALL": "CL", "CLLE": "CL", "CARERA": "CR", "VIAL": ""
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
        direccion_normalizada = direccion  # snapshot para fallback si el resultado no tiene componentes DIAN

        # 2. Limpieza de símbolos prohibidos por la DIAN
        direccion = re.sub(r'[#°\-.–—·/()!&;:+,]', ' ', direccion)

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
        
        # Saltar tokens que sean nombres de empresa/edificio al inicio buscando la primera vía principal.
        # Ej: "CARBOQUIMICA BOGOTA CL 10..." -> "CL 10..."
        # Solo salta si encuentra una VIA_INICIO (CL, CR, AV, KM, etc.).
        # Complementos (OF, AP, TO, BRR, MZ, LT) NO disparan el salto → indice_inicio queda en 0.
        indice_inicio = 0
        for i, t in enumerate(tokens):
            mapped = PALABRAS_PROHIBIDAS.get(t, '')
            effective = mapped if mapped else t
            if effective in VIAS_INICIO:
                indice_inicio = i
                break

        # No aplicar el salto si algún token descartado es componente DIAN (BRR, VRD, DPTO, FCA…).
        # Descartar información de dirección conocida no está permitido.
        if indice_inicio > 0:
            for skipped in tokens[:indice_inicio]:
                sk_mapped = PALABRAS_PROHIBIDAS.get(skipped, '')
                sk_effective = sk_mapped if sk_mapped else skipped
                if sk_effective in ABREVIATURAS_DIAN:
                    indice_inicio = 0
                    break

        tokens = tokens[indice_inicio:]

        for token in tokens:
            if token in PALABRAS_PROHIBIDAS:
                reemplazo = PALABRAS_PROHIBIDAS[token]
                if reemplazo: tokens_remediados.append(reemplazo)
            else:
                tokens_remediados.append(token)

        # Si ningún token del resultado es una abreviatura DIAN, es texto libre → preservar original normalizado
        if not any(tk in ABREVIATURAS_DIAN for tk in tokens_remediados):
            return direccion_normalizada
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

        return correo
