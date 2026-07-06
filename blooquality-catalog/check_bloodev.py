import pg8000
c = pg8000.connect(host="127.0.0.1", port=5434, user="bc-back",
                   password="hB3omSjrCd3yBTRJLl0Et7Zewqx3hgWViVOTJnnC54I=",
                   database="blooquality-dev4")
rows = c.run("SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('bq_catalog','tenant_data')")
print("Schemas found:", [r[0] for r in rows])
tables = c.run("SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema='bq_catalog' ORDER BY table_name")
print("Tables:", [(r[0], r[1]) for r in tables])
c.close()
