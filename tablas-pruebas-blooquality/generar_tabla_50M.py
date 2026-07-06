#!/usr/bin/env python3
"""
Genera tabla unificada de 50 millones de registros y 30 columnas
combinando 5 fuentes de datos reales mediante muestreo aleatorio con reemplazo.

Fuentes:
  - users_data.csv          (2,000 filas,   14 cols) - perfiles financieros US
  - cards_data.csv          (6,146 filas,   13 cols) - tarjetas de crédito/débito
  - transactions_data.csv   (13.3M filas,   12 cols) - transacciones financieras
  - gastos.csv              (14.5M filas,   32 cols) - gasto público Colombia
  - OVCF_*.csv              (3.1M filas,    30 cols) - ingresos públicos Colombia

Salida: tabla_unificada_50M.csv
"""

import pandas as pd
import numpy as np
import os
import sys
import time

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
WORKDIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(WORKDIR, 'tabla_unificada_50M.csv')
TARGET_ROWS = 50_000_000
RANDOM_SEED = 42

FILES = {
    'users':        os.path.join(WORKDIR, 'users_data.csv'),
    'cards':        os.path.join(WORKDIR, 'cards_data.csv'),
    'transactions': os.path.join(WORKDIR, 'transactions_data.csv'),
    'gastos':       os.path.join(WORKDIR, 'gastos.csv'),
    'ingresos':     os.path.join(WORKDIR, 'OVCF_-_CUIPO_-_Ejecución_de_Ingresos_30x3M.csv'),
}

CHUNK_SMALL  = 500_000   # transactions, ingresos
CHUNK_LARGE  = 100_000   # gastos (columnas anchas, ~7 GB)

UNIFIED_COLUMNS = [
    'id',                       # 01: identificador del registro origen
    'fuente_tabla',             # 02: nombre de la tabla de origen
    'periodo',                  # 03: período (año, YYYYMM, YYYYMMDD según fuente)
    'fecha_detalle',            # 04: fecha/timestamp detallado
    'codigo_entidad',           # 05: código de entidad / cliente / comercio
    'nombre_entidad',           # 06: nombre de entidad / dirección / comercio
    'region',                   # 07: estado, departamento o ámbito territorial
    'codigo_cuenta',            # 08: código de cuenta / MCC / tipo de tarjeta
    'nombre_cuenta',            # 09: descripción de cuenta / marca / modalidad
    'tipo_transaccion',         # 10: tipo de operación / género / ámbito
    'subtipo_transaccion',      # 11: subtipo / error / chip / destinación
    'monto_1',                  # 12: monto principal (pagos / monto / recaudo_vac_cs)
    'monto_2',                  # 13: monto secundario (obligaciones / ingreso anual / recaudo_van_cs)
    'monto_3',                  # 14: monto terciario (compromisos / deuda / recaudo_vac_ss)
    'monto_4',                  # 15: monto cuaternario (recaudo_van_ss)
    'codigo_sector',            # 16: código sectorial / merchant_id
    'nombre_sector',            # 17: nombre sectorial / clasificación
    'codigo_programa',          # 18: código programático / tipo norma
    'nombre_programa',          # 19: nombre programático / descripción norma
    'cod_fuentes_financiacion', # 20: código fuente de financiación
    'nom_fuentes_financiacion', # 21: nombre fuente de financiación
    'ciudad',                   # 22: ciudad del comercio / municipio
    'codigo_postal',            # 23: código postal / ZIP
    'latitud',                  # 24: coordenada latitud (usuarios)
    'longitud',                 # 25: coordenada longitud (usuarios)
    'indicador_1',              # 26: indicador booleano (dark_web / destinación especial)
    'atributo_1',               # 27: número de tarjeta / bpin / número norma
    'atributo_2',               # 28: credit_score / cvv / cod_cpc
    'atributo_3',               # 29: edad / num_cards / nom_cpc
    'atributo_4',               # 30: num_credit_cards / año_pin / cod_sector / política
]

# ---------------------------------------------------------------------------
# Funciones de mapeo por tabla
# ---------------------------------------------------------------------------

def map_users(df):
    return pd.DataFrame({
        'id':                       df['id'].astype(str),
        'fuente_tabla':             'users',
        'periodo':                  df['birth_year'].astype(str),
        'fecha_detalle':            None,
        'codigo_entidad':           df['id'].astype(str),
        'nombre_entidad':           df['address'].astype(str),
        'region':                   None,
        'codigo_cuenta':            None,
        'nombre_cuenta':            None,
        'tipo_transaccion':         df['gender'].astype(str),
        'subtipo_transaccion':      None,
        'monto_1':                  df['per_capita_income'].astype(str),
        'monto_2':                  df['yearly_income'].astype(str),
        'monto_3':                  df['total_debt'].astype(str),
        'monto_4':                  None,
        'codigo_sector':            None,
        'nombre_sector':            None,
        'codigo_programa':          None,
        'nombre_programa':          None,
        'cod_fuentes_financiacion': None,
        'nom_fuentes_financiacion': None,
        'ciudad':                   None,
        'codigo_postal':            None,
        'latitud':                  df['latitude'].astype(str),
        'longitud':                 df['longitude'].astype(str),
        'indicador_1':              None,
        'atributo_1':               None,
        'atributo_2':               df['credit_score'].astype(str),
        'atributo_3':               df['current_age'].astype(str),
        'atributo_4':               df['num_credit_cards'].astype(str),
    }, columns=UNIFIED_COLUMNS)


def map_cards(df):
    return pd.DataFrame({
        'id':                       df['id'].astype(str),
        'fuente_tabla':             'cards',
        'periodo':                  df['acct_open_date'].astype(str),
        'fecha_detalle':            df['expires'].astype(str),
        'codigo_entidad':           df['client_id'].astype(str),
        'nombre_entidad':           None,
        'region':                   None,
        'codigo_cuenta':            df['card_type'].astype(str),
        'nombre_cuenta':            df['card_brand'].astype(str),
        'tipo_transaccion':         df['card_type'].astype(str),
        'subtipo_transaccion':      df['has_chip'].astype(str),
        'monto_1':                  df['credit_limit'].astype(str),
        'monto_2':                  None,
        'monto_3':                  None,
        'monto_4':                  None,
        'codigo_sector':            None,
        'nombre_sector':            None,
        'codigo_programa':          None,
        'nombre_programa':          None,
        'cod_fuentes_financiacion': None,
        'nom_fuentes_financiacion': None,
        'ciudad':                   None,
        'codigo_postal':            None,
        'latitud':                  None,
        'longitud':                 None,
        'indicador_1':              df['card_on_dark_web'].astype(str),
        'atributo_1':               df['card_number'].astype(str),
        'atributo_2':               df['cvv'].astype(str),
        'atributo_3':               df['num_cards_issued'].astype(str),
        'atributo_4':               df['year_pin_last_changed'].astype(str),
    }, columns=UNIFIED_COLUMNS)


def map_transactions(df):
    date_str = df['date'].astype(str)
    return pd.DataFrame({
        'id':                       df['id'].astype(str),
        'fuente_tabla':             'transactions',
        'periodo':                  date_str.str[:7],       # YYYY-MM
        'fecha_detalle':            date_str,
        'codigo_entidad':           df['client_id'].astype(str),
        'nombre_entidad':           df['merchant_city'].astype(str),
        'region':                   df['merchant_state'].astype(str),
        'codigo_cuenta':            df['mcc'].astype(str),
        'nombre_cuenta':            df['use_chip'].astype(str),
        'tipo_transaccion':         df['use_chip'].astype(str),
        'subtipo_transaccion':      df['errors'].astype(str),
        'monto_1':                  df['amount'].astype(str),
        'monto_2':                  None,
        'monto_3':                  None,
        'monto_4':                  None,
        'codigo_sector':            df['merchant_id'].astype(str),
        'nombre_sector':            None,
        'codigo_programa':          None,
        'nombre_programa':          None,
        'cod_fuentes_financiacion': None,
        'nom_fuentes_financiacion': None,
        'ciudad':                   df['merchant_city'].astype(str),
        'codigo_postal':            df['zip'].astype(str),
        'latitud':                  None,
        'longitud':                 None,
        'indicador_1':              None,
        'atributo_1':               df['card_id'].astype(str),
        'atributo_2':               None,
        'atributo_3':               None,
        'atributo_4':               None,
    }, columns=UNIFIED_COLUMNS)


def map_gastos(df):
    return pd.DataFrame({
        'id':                       df['id'].astype(str),
        'fuente_tabla':             'gastos',
        'periodo':                  df['periodo'].astype(str),
        'fecha_detalle':            None,
        'codigo_entidad':           df['codigo_entidad'].astype(str),
        'nombre_entidad':           df['nombre_entidad'].astype(str),
        'region':                   df['ambito_nombre'].astype(str),
        'codigo_cuenta':            df['cuenta'].astype(str),
        'nombre_cuenta':            df['nombre_cuenta'].astype(str),
        'tipo_transaccion':         df['ambito_codigo'].astype(str),
        'subtipo_transaccion':      df['nom_vigencia_del_gasto'].astype(str),
        'monto_1':                  df['pagos'].astype(str),
        'monto_2':                  df['obligaciones'].astype(str),
        'monto_3':                  df['compromisos'].astype(str),
        'monto_4':                  None,
        'codigo_sector':            df['cod_sectorial'].astype(str),
        'nombre_sector':            df['nom_sectorial'].astype(str),
        'codigo_programa':          df['cod_programatico_mga'].astype(str),
        'nombre_programa':          df['nom_programatico_mga'].astype(str),
        'cod_fuentes_financiacion': df['cod_fuentes_financiacion'].astype(str),
        'nom_fuentes_financiacion': df['nom_fuentes_financiacion'].astype(str),
        'ciudad':                   None,
        'codigo_postal':            None,
        'latitud':                  None,
        'longitud':                 None,
        'indicador_1':              None,
        'atributo_1':               df['bpin'].astype(str),
        'atributo_2':               df['cod_cpc'].astype(str),
        'atributo_3':               df['nom_cpc'].astype(str),
        'atributo_4':               df['cod_sector'].astype(str),
    }, columns=UNIFIED_COLUMNS)


def map_ovcf(df, id_offset=0):
    n = len(df)
    return pd.DataFrame({
        'id':                       (np.arange(n) + id_offset).astype(str),
        'fuente_tabla':             'ingresos',
        'periodo':                  df['PERIODO'].astype(str),
        'fecha_detalle':            df['FECHA_NORMA'].astype(str),
        'codigo_entidad':           df['CODIGO_ENTIDAD'].astype(str),
        'nombre_entidad':           df['NOMBRE_ENTIDAD'].astype(str),
        'region':                   df['AMBITO_NOMBRE'].astype(str),
        'codigo_cuenta':            df['CUENTA'].astype(str),
        'nombre_cuenta':            df['NOMBRE_CUENTA'].astype(str),
        'tipo_transaccion':         df['AMBITO_CODIGO'].astype(str),
        'subtipo_transaccion':      df['APLICA_DESTINACION_ESPECIFICA'].astype(str),
        'monto_1':                  df['RECAUDO_VAC_CS'].astype(str),
        'monto_2':                  df['RECAUDO_VAN_CS'].astype(str),
        'monto_3':                  df['RECAUDO_VAC_SS'].astype(str),
        'monto_4':                  df['RECAUDO_VAN_SS'].astype(str),
        'codigo_sector':            df['COD_DETALLE_SECTORIAL'].astype(str),
        'nombre_sector':            df['NOM_DETALLE_SECTORIAL'].astype(str),
        'codigo_programa':          df['COD_TIPO_NORMA'].astype(str),
        'nombre_programa':          df['NOM_TIPO_NORMA'].astype(str),
        'cod_fuentes_financiacion': df['COD_FUENTES_FINANCIACION'].astype(str),
        'nom_fuentes_financiacion': df['NOM_FUENTES_FINANCIACION'].astype(str),
        'ciudad':                   df['NOMBRE_ENTIDAD'].astype(str),
        'codigo_postal':            None,
        'latitud':                  None,
        'longitud':                 None,
        'indicador_1':              df['APLICA_DESTINACION_ESPECIFICA'].astype(str),
        'atributo_1':               df['NUMERO_NORMA'].astype(str),
        'atributo_2':               df['COD_CPC'].astype(str),
        'atributo_3':               df['NOM_CPC'].astype(str),
        'atributo_4':               df['COD_POLITICA_PUBLICA'].astype(str),
    }, columns=UNIFIED_COLUMNS)


# ---------------------------------------------------------------------------
# Utilidades de escritura
# ---------------------------------------------------------------------------

def write_chunk(mapped_df, output_file, header=False):
    mapped_df.to_csv(output_file, mode='a', index=False, header=header)


def log(msg):
    ts = time.strftime('%H:%M:%S')
    print(f'[{ts}] {msg}', flush=True)


# ---------------------------------------------------------------------------
# Fase 1: Escribir todas las filas originales
# ---------------------------------------------------------------------------

def fase1_escribir_originales(output_file):
    log('=== FASE 1: Escribiendo filas originales ===')
    total_written = 0

    # Escribir header vacío + datos de users (pequeño, sin chunks)
    log('Procesando users_data.csv ...')
    df_users = pd.read_csv(FILES['users'])
    mapped = map_users(df_users)
    write_chunk(mapped, output_file, header=True)    # header solo aquí
    total_written += len(mapped)
    log(f'  users: {len(mapped):,} filas escritas. Acumulado: {total_written:,}')

    # cards
    log('Procesando cards_data.csv ...')
    df_cards = pd.read_csv(FILES['cards'])
    mapped = map_cards(df_cards)
    write_chunk(mapped, output_file)
    total_written += len(mapped)
    log(f'  cards: {len(mapped):,} filas escritas. Acumulado: {total_written:,}')

    # transactions (13.3M, chunks de 500K)
    log('Procesando transactions_data.csv ...')
    chunk_count = 0
    for chunk in pd.read_csv(FILES['transactions'], chunksize=CHUNK_SMALL,
                              low_memory=False):
        mapped = map_transactions(chunk)
        write_chunk(mapped, output_file)
        total_written += len(mapped)
        chunk_count += 1
        if chunk_count % 5 == 0:
            log(f'  transactions chunk {chunk_count}: Acumulado {total_written:,}')
    log(f'  transactions completo. Acumulado: {total_written:,}')

    # gastos (14.5M, 32 cols anchas → chunks de 100K)
    log('Procesando gastos.csv ...')
    chunk_count = 0
    for chunk in pd.read_csv(FILES['gastos'], chunksize=CHUNK_LARGE,
                              low_memory=False):
        mapped = map_gastos(chunk)
        write_chunk(mapped, output_file)
        total_written += len(mapped)
        chunk_count += 1
        if chunk_count % 20 == 0:
            log(f'  gastos chunk {chunk_count}: Acumulado {total_written:,}')
    log(f'  gastos completo. Acumulado: {total_written:,}')

    # ingresos / OVCF (3.1M, chunks de 500K)
    log('Procesando OVCF ingresos ...')
    chunk_count = 0
    id_offset = 900_000_000    # offset para IDs únicos del archivo OVCF
    for chunk in pd.read_csv(FILES['ingresos'], chunksize=CHUNK_SMALL,
                              low_memory=False):
        mapped = map_ovcf(chunk, id_offset=id_offset + chunk_count * CHUNK_SMALL)
        write_chunk(mapped, output_file)
        total_written += len(mapped)
        chunk_count += 1
        if chunk_count % 5 == 0:
            log(f'  ingresos chunk {chunk_count}: Acumulado {total_written:,}')
    log(f'  ingresos completo. Acumulado: {total_written:,}')

    log(f'FASE 1 completa. Total filas originales: {total_written:,}')
    return total_written


# ---------------------------------------------------------------------------
# Fase 2: Muestreo aleatorio para completar 50M
# ---------------------------------------------------------------------------

def fase2_muestreo(output_file, rows_written):
    needed = TARGET_ROWS - rows_written
    if needed <= 0:
        log(f'Ya se tienen {rows_written:,} filas. No se necesita muestreo.')
        return

    sample_frac = needed / rows_written
    log(f'=== FASE 2: Muestreo aleatorio ===')
    log(f'  Filas actuales: {rows_written:,}')
    log(f'  Filas necesarias: {needed:,}')
    log(f'  Fracción de muestreo: {sample_frac:.4f}')

    rng = np.random.default_rng(RANDOM_SEED)
    total_sampled = 0

    def sample_and_append(filepath, map_fn, chunksize, fn_kwargs=None):
        nonlocal total_sampled
        fn_kwargs = fn_kwargs or {}
        for chunk in pd.read_csv(filepath, chunksize=chunksize, low_memory=False):
            n_sample = max(1, int(round(len(chunk) * sample_frac)))
            idx = rng.choice(len(chunk), size=n_sample, replace=True)
            sampled = chunk.iloc[idx].reset_index(drop=True)
            mapped = map_fn(sampled, **fn_kwargs)
            write_chunk(mapped, output_file)
            total_sampled += len(mapped)
            if total_sampled >= needed:
                return

    log('  Muestreando users ...')
    df_users = pd.read_csv(FILES['users'])
    n_u = max(1, int(round(len(df_users) * sample_frac)))
    idx = rng.choice(len(df_users), size=n_u, replace=True)
    write_chunk(map_users(df_users.iloc[idx].reset_index(drop=True)), output_file)
    total_sampled += n_u

    log('  Muestreando cards ...')
    df_cards = pd.read_csv(FILES['cards'])
    n_c = max(1, int(round(len(df_cards) * sample_frac)))
    idx = rng.choice(len(df_cards), size=n_c, replace=True)
    write_chunk(map_cards(df_cards.iloc[idx].reset_index(drop=True)), output_file)
    total_sampled += n_c

    log('  Muestreando transactions ...')
    sample_and_append(FILES['transactions'], map_transactions, CHUNK_SMALL)
    log(f'    Acumulado muestreo: {total_sampled:,}')

    if total_sampled < needed:
        log('  Muestreando gastos ...')
        sample_and_append(FILES['gastos'], map_gastos, CHUNK_LARGE)
        log(f'    Acumulado muestreo: {total_sampled:,}')

    if total_sampled < needed:
        log('  Muestreando ingresos ...')
        id_offset_sample = 950_000_000
        sample_and_append(
            FILES['ingresos'], map_ovcf, CHUNK_SMALL,
            fn_kwargs={'id_offset': id_offset_sample}
        )
        log(f'    Acumulado muestreo: {total_sampled:,}')

    # Si aún faltan filas (improbable), rellenar repitiendo transactions
    if total_sampled < needed:
        still_needed = needed - total_sampled
        log(f'  Completando {still_needed:,} filas restantes desde transactions ...')
        rows_per_pass = 0
        for chunk in pd.read_csv(FILES['transactions'], chunksize=CHUNK_SMALL,
                                  low_memory=False):
            if rows_per_pass >= still_needed:
                break
            n_s = min(len(chunk), still_needed - rows_per_pass)
            idx = rng.choice(len(chunk), size=n_s, replace=True)
            write_chunk(map_transactions(chunk.iloc[idx].reset_index(drop=True)),
                        output_file)
            rows_per_pass += n_s

    log(f'FASE 2 completa. Filas muestreadas: {total_sampled:,}')


# ---------------------------------------------------------------------------
# Verificación rápida
# ---------------------------------------------------------------------------

def verificar(output_file):
    log('=== VERIFICACIÓN ===')
    # Contar líneas con wc -l (incluye header)
    result = os.popen(f'wc -l "{output_file}"').read().strip()
    log(f'  wc -l: {result}')

    # Leer primeras filas
    df_sample = pd.read_csv(output_file, nrows=3)
    log(f'  Columnas: {len(df_sample.columns)} → {list(df_sample.columns)}')
    log('  Muestra (3 filas):')
    print(df_sample.to_string())

    # Distribución por fuente (leyendo solo esa columna)
    log('  Distribución por fuente_tabla:')
    dist = pd.read_csv(output_file, usecols=['fuente_tabla'])
    print(dist['fuente_tabla'].value_counts().to_string())


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    t0 = time.time()
    log(f'Iniciando generación de tabla unificada con objetivo de {TARGET_ROWS:,} filas')
    log(f'Directorio de trabajo: {WORKDIR}')
    log(f'Archivo de salida: {OUTPUT_FILE}')

    # Limpiar archivo de salida previo si existe
    if os.path.exists(OUTPUT_FILE):
        log(f'Eliminando archivo previo: {OUTPUT_FILE}')
        os.remove(OUTPUT_FILE)

    rows_written = fase1_escribir_originales(OUTPUT_FILE)
    fase2_muestreo(OUTPUT_FILE, rows_written)
    verificar(OUTPUT_FILE)

    elapsed = time.time() - t0
    mins, secs = divmod(int(elapsed), 60)
    log(f'Proceso completado en {mins}m {secs}s')
    log(f'Archivo generado: {OUTPUT_FILE}')
