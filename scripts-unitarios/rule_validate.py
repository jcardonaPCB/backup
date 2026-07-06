"""
Standalone rule-expression validator. Reads a small sample of each real tenant_data
table into Spark (via a JDBC-pushdown LIMIT, just for cheap data retrieval), then
evaluates each rule's _FIELD_-substituted expression as genuine Spark SQL against
that in-memory sample — faithfully replicating app/remediation.py's
_build_predicate() + spark.sql(...) execution path, not Postgres's own SQL dialect.

Usage: spark-submit validate_rules.py > results.tsv
"""
import csv
import json
import re
import sys
from collections import defaultdict

from pyspark.sql import SparkSession

RULE_FIELD_MAP = "/tmp/claude-1000/-home-jcardonaPCB-Documents-blooquality-remediation/ab4d3259-8bd5-4444-b129-a7bb96c4c4c4/scratchpad/rule_audit/rule_field_map.json"
OUT_TSV = "/tmp/claude-1000/-home-jcardonaPCB-Documents-blooquality-remediation/ab4d3259-8bd5-4444-b129-a7bb96c4c4c4/scratchpad/rule_audit/validation_results.tsv"

JDBC_URL = "jdbc:postgresql://127.0.0.1:5433/demo_bq2"
JDBC_PROPS = {
    "user": "demo",
    "password": "UkcodIJSKHvAhgc3dYhFMmIh5xj3PuvV3jeO6uV0IDw=",
    "driver": "org.postgresql.Driver",
    "ssl": "false",
    "sslmode": "disable",
}


def build_predicate(expression: str, field_name: str) -> str:
    """Mirrors DataRemediator._build_predicate (app/remediation.py:277)."""
    expr = expression.replace("_FIELD_", field_name)
    expr = re.sub(r'\s+~\s+', ' RLIKE ', expr)
    expr = re.sub(r'\s+!~\s+', ' NOT RLIKE ', expr)
    expr = re.sub(r'\s+~\*\s+', ' RLIKE ', expr)
    return expr


def main():
    with open(RULE_FIELD_MAP) as f:
        raw_rows = json.load(f)
    rows = [
        {
            "id": str(r["id"]), "name": r["name"], "type": r["type"],
            "dimension": r["dimension"], "table": r["table"], "field": r["field"],
            "internal_type": r["internal_type"], "expression": r["expression"],
        }
        for r in raw_rows
    ]

    by_table = defaultdict(list)
    for r in rows:
        by_table[r["table"]].append(r)

    spark = (SparkSession.builder
             .appName("rule-validator")
             .config("spark.jars.packages", "org.postgresql:postgresql:42.7.7")
             .config("spark.driver.memory", "3g")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    results = []
    for table, table_rows in sorted(by_table.items()):
        sample_query = f"(SELECT * FROM tenant_data.{table} LIMIT 20) AS sample"
        try:
            df = spark.read.jdbc(url=JDBC_URL, table=sample_query, properties=JDBC_PROPS)
            df.createOrReplaceTempView("sample_view")
        except Exception as e:
            for r in table_rows:
                results.append({**r, "predicate": "", "status": "READ_ERROR", "error": str(e)[:300]})
            continue

        # Fast path: batch all predicates for this table into one SELECT.
        select_parts = []
        for i, r in enumerate(table_rows):
            predicate = build_predicate(r["expression"], r["field"])
            r["predicate"] = predicate
            select_parts.append(f"({predicate}) AS col_{i}")

        batch_ok = False
        try:
            spark.sql(f"SELECT {', '.join(select_parts)} FROM sample_view").limit(1).collect()
            batch_ok = True
        except Exception:
            batch_ok = False

        if batch_ok:
            for r in table_rows:
                results.append({**r, "status": "PASS", "error": ""})
            print(f"[{table}] batch PASS ({len(table_rows)} rules)", file=sys.stderr)
            continue

        # Slow path: isolate which individual rule(s) failed.
        print(f"[{table}] batch FAILED — testing {len(table_rows)} rules individually", file=sys.stderr)
        for r in table_rows:
            try:
                spark.sql(f"SELECT ({r['predicate']}) AS x FROM sample_view").limit(1).collect()
                results.append({**r, "status": "PASS", "error": ""})
            except Exception as e:
                msg = str(e)
                results.append({**r, "status": "FAIL", "error": msg[:500].replace("\n", " | ")})

    with open(OUT_TSV, "w", newline='') as f:
        writer = csv.writer(f, delimiter='\t')
        writer.writerow(["id", "name", "type", "dimension", "table", "field",
                          "internal_type", "expression", "predicate", "status", "error"])
        for r in results:
            writer.writerow([r["id"], r["name"], r["type"], r["dimension"], r["table"],
                              r["field"], r["internal_type"], r["expression"],
                              r.get("predicate", ""), r["status"], r.get("error", "")])

    n_pass = sum(1 for r in results if r["status"] == "PASS")
    n_fail = sum(1 for r in results if r["status"] != "PASS")
    print(f"TOTAL: {len(results)}  PASS: {n_pass}  FAIL: {n_fail}", file=sys.stderr)
    spark.stop()


if __name__ == "__main__":
    main()
