import subprocess
import time
import requests
import pandas as pd
from datetime import datetime
import os
import re
import json

# =========================
# CONFIGURACIÓN
# =========================

# --- Contexto GKE ---
GKE_PROJECT = "blooprod"
GKE_ZONE    = "us-east1-b"
GKE_CLUSTER = "bloo-prod"

# --- App ---
NAMESPACE = "bloo-spark"
INTERVAL  = 10  # segundos

PRICE_CPU_PER_SEC    = 0.000011
PRICE_RAM_PER_GB_SEC = 0.0000025

OUTPUT_FILE = "resource_use_history_realtime.csv"

# --- Prometheus ---
PROMETHEUS_URL = "http://localhost:9090"

# Queries de resumen por hora (tenant / job_type)
QUERY_CPU_HOURLY = """sum by (tenant, job_type) (
  increase(blooquality_job_cpu_millicore_seconds_total[1h])
)"""

QUERY_MEM_HOURLY = """sum by (tenant, job_type) (
  increase(blooquality_job_memory_mebibyte_seconds_total[1h])
)"""

# Umbral de divergencia para la validación (%)
VALIDATION_THRESHOLD_PCT = 15.0

# =========================


def run_cmd(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def set_gke_context():
    context_name = f"gke_{GKE_PROJECT}_{GKE_ZONE}_{GKE_CLUSTER}"
    result = run_cmd(f"kubectl config use-context {context_name}")
    if result.returncode != 0:
        print(f"[warn] No se pudo activar el contexto '{context_name}'.")
        print(f"       Ejecuta: gcloud container clusters get-credentials {GKE_CLUSTER} --zone {GKE_ZONE} --project {GKE_PROJECT}")
    else:
        print(f"Contexto activado: {context_name}")


# ---- Prometheus ----

def query_prometheus(promql):
    try:
        resp = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": promql},
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()["data"]["result"]
    except Exception as e:
        print(f"  [warn] Prometheus no disponible: {e}")
        return []


def get_prometheus_costs_for_job(duration_sec):
    """
    Consulta Prometheus usando la duración real del job.
    Devuelve (cpu_core_seconds, mem_gb_seconds) o (None, None) si falla.
    Nota: increase() sobre la ventana de duración incluye otros jobs concurrentes.
    """
    dur = f"{max(1, int(duration_sec))}s"

    cpu_results = query_prometheus(
        f"sum(increase(blooquality_job_cpu_millicore_seconds_total[{dur}]))"
    )
    mem_results = query_prometheus(
        f"sum(increase(blooquality_job_memory_mebibyte_seconds_total[{dur}]))"
    )

    cpu_core_s = float(cpu_results[0]["value"][1]) / 1000 if cpu_results else None
    mem_gb_s   = float(mem_results[0]["value"][1]) / 1024 if mem_results else None

    return cpu_core_s, mem_gb_s


def get_prometheus_costs_hourly():
    """Resumen de la última hora por tenant/job_type."""
    costs = {}
    for r in query_prometheus(QUERY_CPU_HOURLY):
        key = (r["metric"].get("tenant", "?"), r["metric"].get("job_type", "?"))
        costs.setdefault(key, {})["cpu_core_seconds"] = float(r["value"][1]) / 1000
    for r in query_prometheus(QUERY_MEM_HOURLY):
        key = (r["metric"].get("tenant", "?"), r["metric"].get("job_type", "?"))
        costs.setdefault(key, {})["mem_gb_seconds"] = float(r["value"][1]) / 1024
    return costs


def validate_sources(kubectl_cpu_s, kubectl_mem_s, prom_cpu_s, prom_mem_s):
    """
    Compara kubectl-top vs Prometheus. Devuelve (cpu_diff_pct, mem_diff_pct).
    Imprime advertencia si alguna diferencia supera VALIDATION_THRESHOLD_PCT.
    """
    if prom_cpu_s is None or prom_mem_s is None:
        print("\n--- Validación: Prometheus no disponible, se omite ---")
        return None, None

    cpu_diff_pct = abs(kubectl_cpu_s - prom_cpu_s) / max(kubectl_cpu_s, 0.001) * 100
    mem_diff_pct = abs(kubectl_mem_s - prom_mem_s) / max(kubectl_mem_s, 0.001) * 100

    cpu_flag = "DIVERGENCIA" if cpu_diff_pct > VALIDATION_THRESHOLD_PCT else "ok"
    mem_flag = "DIVERGENCIA" if mem_diff_pct > VALIDATION_THRESHOLD_PCT else "ok"

    print("\n--- Validación kubectl-top vs Prometheus ---")
    print(f"  CPU: kubectl={kubectl_cpu_s:.2f} core-s | prom={prom_cpu_s:.2f} core-s | diff={cpu_diff_pct:.1f}%  [{cpu_flag}]")
    print(f"  MEM: kubectl={kubectl_mem_s:.2f} GB-s   | prom={prom_mem_s:.2f} GB-s   | diff={mem_diff_pct:.1f}%  [{mem_flag}]")

    if cpu_flag == "DIVERGENCIA" or mem_flag == "DIVERGENCIA":
        print(f"  [warn] Diferencia > {VALIDATION_THRESHOLD_PCT}% — revisar scrape lag o jobs concurrentes")

    return cpu_diff_pct, mem_diff_pct


def print_prometheus_hourly_summary():
    costs = get_prometheus_costs_hourly()
    if not costs:
        return
    print("\n--- Prometheus (última hora, por tenant/job_type) ---")
    for (tenant, job_type), vals in sorted(costs.items()):
        cpu_s = vals.get("cpu_core_seconds", 0)
        mem_s = vals.get("mem_gb_seconds", 0)
        cost  = (cpu_s * PRICE_CPU_PER_SEC) + (mem_s * PRICE_RAM_PER_GB_SEC)
        print(f"  {tenant} / {job_type}:  CPU {cpu_s:.1f} core-s | MEM {mem_s:.1f} GB-s | ${cost:.6f}")


# ---- kubectl ----

def get_running_spark_pods():
    cmd = f"kubectl get pods -n {NAMESPACE} -o json"
    result = run_cmd(cmd)
    pods = json.loads(result.stdout)
    return [
        p for p in pods["items"]
        if p["status"]["phase"] == "Running"
        and "spark-app-selector" in p["metadata"]["labels"]
    ]


def wait_for_job_start():
    print("Esperando job de Spark...")
    while True:
        pods = get_running_spark_pods()
        if pods:
            latest = sorted(pods, key=lambda x: x["metadata"]["creationTimestamp"])[-1]
            selector = latest["metadata"]["labels"]["spark-app-selector"]
            driver_pod = latest["metadata"]["name"]
            print(f"Job detectado: {driver_pod}")
            print(f"  selector: {selector}")
            return selector, driver_pod
        time.sleep(5)


def job_still_running(selector):
    cmd = f"kubectl get pods -n {NAMESPACE} -l spark-app-selector={selector} -o json"
    result = run_cmd(cmd)
    pods = json.loads(result.stdout)
    for p in pods["items"]:
        if p["status"]["phase"] == "Running":
            return True
    return False


def parse_cpu(cpu_str):
    if cpu_str.endswith("m"):
        return float(cpu_str[:-1]) / 1000
    return float(cpu_str)


def parse_memory(mem_str):
    if mem_str.endswith("Mi"):
        return float(mem_str[:-2]) / 1024
    elif mem_str.endswith("Gi"):
        return float(mem_str[:-2])
    elif mem_str.endswith("Ki"):
        return float(mem_str[:-2]) / (1024 ** 2)
    return 0.0


def get_kubectl_top(selector):
    cmd = f"kubectl top pod -n {NAMESPACE} -l spark-app-selector={selector} --no-headers"
    result = run_cmd(cmd)

    if result.returncode != 0 or not result.stdout.strip():
        return 0.0, 0.0, 0.0, 0.0, {}

    total_cpu, total_mem = 0.0, 0.0
    exec_cpu, exec_mem   = 0.0, 0.0
    pod_breakdown = {}

    for line in result.stdout.strip().split("\n"):
        parts = line.split()
        if len(parts) < 3:
            continue
        pod_name = parts[0]
        cpu = parse_cpu(parts[1])
        mem = parse_memory(parts[2])
        total_cpu += cpu
        total_mem += mem
        pod_breakdown[pod_name] = {"cpu": cpu, "mem_gb": mem}
        if "exec" in pod_name.lower():
            exec_cpu += cpu
            exec_mem += mem

    return total_cpu, total_mem, exec_cpu, exec_mem, pod_breakdown


def get_driver_node(driver_pod):
    cmd = f"kubectl get pod {driver_pod} -n {NAMESPACE} -o jsonpath='{{.spec.nodeName}}'"
    result = run_cmd(cmd)
    return result.stdout.strip() or "unknown"


def get_record_count(selector):
    cmd = f"kubectl logs -n {NAMESPACE} -l spark-app-selector={selector} --tail=-1 --prefix"
    result = run_cmd(cmd)
    if result.returncode != 0:
        print(f"  [warn] kubectl logs falló: {result.stderr.strip()}")
        return 0
    record_count = 0
    for line in result.stdout.split("\n"):
        match = re.search(r"[Rr]ow\s+[Cc]ount[:\s]+(\d+)", line)
        if match:
            record_count += int(match.group(1))
    return record_count


def save_results(start_time, driver_pod, selector,
                 cpu_s, mem_s, exec_cpu_s, exec_mem_s, records,
                 prom_cpu_s=None, prom_mem_s=None,
                 cpu_diff_pct=None, mem_diff_pct=None,
                 driver_node=None):

    duration_sec    = (datetime.now() - start_time).total_seconds()
    total_cost      = (cpu_s * PRICE_CPU_PER_SEC) + (mem_s * PRICE_RAM_PER_GB_SEC)
    exec_cost       = (exec_cpu_s * PRICE_CPU_PER_SEC) + (exec_mem_s * PRICE_RAM_PER_GB_SEC)
    cost_per_record = total_cost / records if records > 0 else 0

    prom_cost = (
        (prom_cpu_s * PRICE_CPU_PER_SEC) + (prom_mem_s * PRICE_RAM_PER_GB_SEC)
        if prom_cpu_s is not None and prom_mem_s is not None
        else None
    )

    end_time = datetime.now()

    df = pd.DataFrame([{
        # contexto GKE
        "gke_project":             GKE_PROJECT,
        "gke_zone":                GKE_ZONE,
        "gke_cluster":             GKE_CLUSTER,
        "driver_node":             driver_node,
        # job
        "start_time":              start_time,
        "end_time":                end_time,
        "driver_pod":              driver_pod,
        "selector":                selector,
        "job_duration_sec":        duration_sec,
        "records":                 records,
        # kubectl-top
        "ktop_cpu_seconds":        cpu_s,
        "ktop_mem_gb_seconds":     mem_s,
        "ktop_executor_cpu_sec":   exec_cpu_s,
        "ktop_executor_mem_sec":   exec_mem_s,
        "ktop_total_cost_usd":     total_cost,
        "ktop_executor_cost_usd":  exec_cost,
        "ktop_cost_per_record":    cost_per_record,
        # prometheus
        "prom_cpu_core_seconds":   prom_cpu_s,
        "prom_mem_gb_seconds":     prom_mem_s,
        "prom_total_cost_usd":     prom_cost,
        # validación
        "cpu_diff_pct":            cpu_diff_pct,
        "mem_diff_pct":            mem_diff_pct,
    }])

    if os.path.exists(OUTPUT_FILE):
        df_old = pd.read_csv(OUTPUT_FILE)
        df = pd.concat([df_old, df], ignore_index=True)

    df.to_csv(OUTPUT_FILE, index=False)

    print("\n--- Resultado (kubectl-top) ---")
    print(f"  Duración:        {duration_sec:.0f}s")
    print(f"  CPU total:       {cpu_s:.2f} core-seconds")
    print(f"  MEM total:       {mem_s:.2f} GB-seconds")
    print(f"  CPU executor:    {exec_cpu_s:.2f} core-seconds")
    print(f"  Costo total:     ${total_cost:.6f}")
    print(f"  Costo executor:  ${exec_cost:.6f}")
    print(f"  Records:         {records}")
    print(f"  Costo/record:    ${cost_per_record:.8f}")
    print(f"  Guardado en:     {OUTPUT_FILE}")


def main():
    set_gke_context()
    print(f"Contexto GKE → proyecto: {GKE_PROJECT} | zona: {GKE_ZONE} | clúster: {GKE_CLUSTER}\n")

    while True:
        selector, driver_pod = wait_for_job_start()
        start_time = datetime.now()

        cpu_seconds      = 0.0
        mem_seconds      = 0.0
        exec_cpu_seconds = 0.0
        exec_mem_seconds = 0.0
        samples          = 0
        top_errors       = 0

        print("Monitoreando consumo en tiempo real...")

        while job_still_running(selector):
            total_cpu, total_mem, exec_cpu, exec_mem, breakdown = get_kubectl_top(selector)

            if total_cpu == 0.0 and not breakdown:
                top_errors += 1
                if top_errors <= 3:
                    print(f"  [warn] kubectl top sin datos aún ({top_errors}/3), reintentando...")
                time.sleep(INTERVAL)
                continue

            top_errors        = 0
            cpu_seconds      += total_cpu * INTERVAL
            mem_seconds      += total_mem * INTERVAL
            exec_cpu_seconds += exec_cpu  * INTERVAL
            exec_mem_seconds += exec_mem  * INTERVAL
            samples          += 1

            elapsed  = (datetime.now() - start_time).total_seconds()
            pod_info = " | ".join(
                f"{name}: {v['cpu']:.2f}c {v['mem_gb']:.2f}GB"
                for name, v in breakdown.items()
            )
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] "
                f"elapsed: {elapsed:.0f}s | "
                f"CPU: {total_cpu:.3f} | MEM: {total_mem:.3f} GB"
                f"\n  pods → {pod_info}"
                f"\n  proyecto: {GKE_PROJECT} | zona: {GKE_ZONE} | clúster: {GKE_CLUSTER}"
            )

            time.sleep(INTERVAL)

        print(f"\nJob terminado. Samples recolectados: {samples}")

        duration_sec = (datetime.now() - start_time).total_seconds()
        records      = get_record_count(selector)
        driver_node  = get_driver_node(driver_pod)

        prom_cpu_s, prom_mem_s = get_prometheus_costs_for_job(duration_sec)
        cpu_diff_pct, mem_diff_pct = validate_sources(
            cpu_seconds, mem_seconds, prom_cpu_s, prom_mem_s
        )

        save_results(
            start_time, driver_pod, selector,
            cpu_seconds, mem_seconds,
            exec_cpu_seconds, exec_mem_seconds,
            records,
            prom_cpu_s=prom_cpu_s,
            prom_mem_s=prom_mem_s,
            cpu_diff_pct=cpu_diff_pct,
            mem_diff_pct=mem_diff_pct,
            driver_node=driver_node,
        )

        print_prometheus_hourly_summary()
        print("\nEsperando siguiente job...\n")


if __name__ == "__main__":
    main()
