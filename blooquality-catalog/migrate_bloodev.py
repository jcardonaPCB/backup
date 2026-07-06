"""Aplica migración de schema a bloo-dev via proxy en 127.0.0.1:5434."""
import pg8000

c = pg8000.connect(host="127.0.0.1", port=5434, user="bc-back",
                   password="hB3omSjrCd3yBTRJLl0Et7Zewqx3hgWViVOTJnnC54I=",
                   database="blooquality-dev4")
c.autocommit = True

stmts = [
    "ALTER TABLE bq_catalog.field_snapshots ADD COLUMN IF NOT EXISTS snapshot_version INT NOT NULL DEFAULT 1",
    "ALTER TABLE bq_catalog.catalog_changes  ADD COLUMN IF NOT EXISTS tracking_run_id UUID",
    "DROP INDEX IF EXISTS bq_catalog.idx_unique_field_snapshot",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_field_snapshot ON bq_catalog.field_snapshots (schema_name, table_name, column_name, snapshot_version)",
]

for s in stmts:
    print(f"  {s[:70]}...")
    c.run(s)

print("Migration aplicada en bloo-dev OK")
c.close()
