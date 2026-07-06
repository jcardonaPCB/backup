import psycopg2
import pandas as pd
import os
import uuid as uuid_module

# DB credentials
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5434,
    "user": "postgres",
    "password": "0NDCLh9vpzeeZBPHRjqwqOsNHu9y0BDLAoNsYecIFCQ*",
    "database": "sandford",
}

CLIENTES_COLUMNS = [
    "nombre", "numero_de_identificacion", "fiscal_pais", "fiscal_numero_de_registro",
    "cuenta_clase_de_cliente", "cuenta_profile_class", "cuenta_limite_de_credtio",
    "cuenta_codigo_de_moneda", "cuenta_check_de_credito", "cuenta_termino_de_pago",
    "country", "address1", "city", "state", "postal_code",
    "enter_party_site_information", "direccion_primaria", "tipo_de_documento",
    "actividad_economica", "naturaleza", "soporte_nof", "distrito", "salesperson",
    "site_customer_category_code", "finalidad", "revenue_account", "receivable_account",
    "person_first_name", "person_last_name", "telefono_completo", "email_address",
    "responsibility_type", "fiscal_class_code", "tax_classification_code",
]

PROVEEDORES_COLUMNS = [
    "cabecera_party_name1", "cabecera_corporate_website", "cabecera_tax_classification_code",
    "cabecera_rep_registration_number", "cabecera_territory_short_name", "cabecera_supplier_tax_payer_id",
    "site_bu_name", "site_supplier_notif_method", "site_email_address",
    "site_invoice_currency_code", "site_payment_currency_code", "site_payment_terms",
    "site_bancos_country", "site_bancos_masked_account_num", "site_bancos_bank_name",
    "site_bancos_currency_code", "site_bancos_bank_account_name", "site_bancos_delivery_method",
    "site_bancos_remit_advice_email", "direcciones_country", "direcciones_address1",
    "direcciones_city", "direcciones_postal_code", "direcciones_phone_number",
    "direcciones_email_address", "direcciones_document_type", "direcciones_soporte_nof",
    "contactos_person_first_name", "contactos_person_middle_name", "contactos_person_last_name",
    "contactos_job_title", "contactos_administrative_contact", "contactos_phone_number",
    "contactos_email_address", "contactos_flag_cert_retenc",
]

RAW_DATA_DIR = r"/home/jcardonaPCB/Documents/clientes/sanford/tablas/data2/"

# (table, csv_filename, columns, subsidiary_id)
FILES = [
    ("tenant_data.caq_datos_clientes",     "CAQ_Data_Clientes_1206.xlsx",     CLIENTES_COLUMNS,    "CAQ"),
    ("tenant_data.lam_datos_clientes",     "LAM_Data_Clientes_1206.xlsx",     CLIENTES_COLUMNS,    "LAM"),
    ("tenant_data.nvt_datos_clientes",     "NVT_Data_Clientes_1206.xlsx",     CLIENTES_COLUMNS,    "NVT"),
    ("tenant_data.pri_datos_clientes",     "PRI_Data_Clientes_1206.xlsx",     CLIENTES_COLUMNS,    "PRI"),
    # ("tenant_data.caq_datos_proveedores",  "CAQ_Data_Proveedores_1606.xlsx",  PROVEEDORES_COLUMNS, "CAQ"),
    # ("tenant_data.lam_datos_proveedores",  "LAM_Data_Proveedores_1606.xlsx",  PROVEEDORES_COLUMNS, "LAM"),
    # ("tenant_data.nvt_datos_proveedores",  "NVT_Data_Proveedores_1606.xlsx",  PROVEEDORES_COLUMNS, "NVT"),
    # ("tenant_data.pri_datos_proveedores",  "PRI_Data_Proveedores_1606.xlsx",  PROVEEDORES_COLUMNS, "PRI"),
]


def create_table(conn, table: str, columns: list):
    col_defs = ",\n    ".join(f"{col} text" for col in columns)
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
        cur.execute(f"""
            CREATE TABLE {table} (
                id            uuid DEFAULT gen_random_uuid() PRIMARY KEY,
                subsidiary_id bigint,
                {col_defs}
            )
        """)
    conn.commit()


BATCH_SIZE = 500

def insert_xlsx(conn, table: str, filepath: str, columns: list, subsidiary_id: str):
    df = pd.read_excel(filepath, header=None, skiprows=1, engine="openpyxl", dtype=str)
    df = df.where(df.notna() & (df != ""), other=None)

    all_cols = ["id", "subsidiary_id"] + columns
    placeholders = ", ".join(["%s"] * len(all_cols))
    sql = f"INSERT INTO {table} ({', '.join(all_cols)}) VALUES ({placeholders})"

    total = 0
    with conn.cursor() as cur:
        batch = []
        for row in df.itertuples(index=False):
            vals = list(row)[:len(columns)]
            batch.append(tuple([str(uuid_module.uuid4()), subsidiary_id] + vals))
            if len(batch) >= BATCH_SIZE:
                cur.executemany(sql, batch)
                conn.commit()
                total += len(batch)
                batch = []
        if batch:
            cur.executemany(sql, batch)
            conn.commit()
            total += len(batch)
    print(f"  {table}: {total} filas insertadas.")


def main():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        for table, csv_file, columns, subsidiary_id in FILES:
            filepath = os.path.join(RAW_DATA_DIR, csv_file)
            print(f"Procesando {table}...")
            create_table(conn, table, columns)
            insert_xlsx(conn, table, filepath, columns, subsidiary_id)
        print("Listo.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
