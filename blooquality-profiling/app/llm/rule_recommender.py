"""
Carga un modelo GGUF via llama-cpp-python y ejecuta la inferencia para generar
sugerencias de reglas SodaCL y hallazgos de calidad de datos.

Entrada: (system_prompt, user_message) desde prompt_builder.build_prompt()
Salida:  dict con rule_suggestions, findings, suggested_sodacl, overall_summary
         + metadata: model_used, prompt_tokens, completion_tokens, analysis_duration
"""

import difflib
import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

from app.utils.logger import logger

try:
    from google.cloud import storage
except ImportError:
    storage = None  # type: ignore[assignment]

LLM_TIMEOUT     = int(os.getenv("LLM_TIMEOUT",     "180"))   # segundos máximo de inferencia
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1")) # bajo para JSON determinístico


def _call_llm_server(
    system_prompt: str,
    user_message: str,
    server_url: str,
) -> dict:
    """
    Llama al endpoint OpenAI-compatible de llama-server via HTTP.

    Returns el mismo dict que model.create_chat_completion() para que
    run_inference() no necesite cambios en su lógica de parseo.
    """
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", "8192"))
    model_id   = os.getenv("LLM_MODEL_NAME", "gemma4:e2b")
    url_chat_completions = os.getenv("URL_CHAT_COMPLETIONS", "/api/chat")

    payload = json.dumps({
        "model":   model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ],
        "max_tokens": max_tokens,
        "temperature": LLM_TEMPERATURE,
        "format": "json",
        "stream": False,
        "options": {
            "num_ctx": int(os.getenv("LLM_CTX_SIZE", "32768")),
        },
    }).encode()

    req = urllib.request.Request(
        url=f"{server_url.rstrip('/')}{url_chat_completions}",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    # Leído en tiempo de llamada — load_dotenv() ya fue ejecutado por el caller
    timeout = LLM_TIMEOUT
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().strip())

    # Ollama /api/chat returns {"message": {...}} — normalize to OpenAI format
    if "message" in raw and "choices" not in raw:
        msg = raw["message"]
        # Preserve thinking field for gemma4 and other thinking models
        if "thinking" not in msg and raw.get("thinking"):
            msg = {**msg, "thinking": raw["thinking"]}
        raw = {
            "choices": [{"message": msg}],
            "usage": {
                "prompt_tokens":     raw.get("prompt_eval_count", 0),
                "completion_tokens": raw.get("eval_count", 0),
            },
        }
    return raw


def _preflight_memory_check(model_path: str, ctx_size: int) -> None:
    """
    Log full memory diagnostics before the heavy GGUF allocation.

    Reads /proc/meminfo, the K8s cgroup memory limit, and the current process
    RSS — no external dependencies. On OOM kill these are the last lines
    visible in pod logs, pinpointing whether the pod limit is the cause.
    """
    import sys

    # 1. Model size on disk
    model_mb = Path(model_path).stat().st_size / 1024 / 1024

    # 2. Estimate total needed (rough estimate: ctx × layers × 2 KV × head_dim × fp16)
    kv_mb       = (ctx_size * 28 * 2 * 128 * 2) / 1024 / 1024
    estimate_mb = model_mb + kv_mb + 300   # 300 MB Python + llama.cpp scratch

    # 3. Current process RSS  (/proc/self/status — Linux only)
    rss_mb: float | None = None
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rss_mb = int(line.split()[1]) / 1024
                    break
    except OSError:
        pass

    # 4. System memory (/proc/meminfo)
    mem_total_mb = mem_avail_mb = None
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_total_mb = int(line.split()[1]) / 1024
                elif line.startswith("MemAvailable:"):
                    mem_avail_mb = int(line.split()[1]) / 1024
    except OSError:
        pass

    # 5. K8s cgroup pod memory limit (cgroup v2 then v1 fallback)
    cgroup_limit_mb: float | None = None
    for cpath in ("/sys/fs/cgroup/memory.max",
                  "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            raw = Path(cpath).read_text().strip()
            if raw != "max":
                val = int(raw) / 1024 / 1024
                if val < 1_000_000:   # skip "unlimited" sentinel (2^63-1 bytes)
                    cgroup_limit_mb = val
                    break
        except (OSError, ValueError):
            continue

    # 6. Log + flush before the allocation — last visible lines on OOM kill
    logger.info("=" * 60)
    logger.info("[PRE-FLIGHT] Diagnóstico de memoria antes de cargar GGUF")
    logger.info(f"  Modelo en disco:        {model_mb:>8.0f} MB  ({model_path})")
    logger.info(f"  KV cache estimado:      {kv_mb:>8.0f} MB  (ctx={ctx_size})")
    logger.info(f"  Total estimado:         {estimate_mb:>8.0f} MB")
    logger.info(
        f"  RSS proceso actual:     {rss_mb:>8.0f} MB"
        if rss_mb is not None else "  RSS proceso actual:          n/a"
    )
    logger.info(
        f"  Memoria sistema total:  {mem_total_mb:>8.0f} MB"
        if mem_total_mb is not None else "  Memoria sistema total:       n/a (no Linux)"
    )
    logger.info(
        f"  Memoria disponible:     {mem_avail_mb:>8.0f} MB"
        if mem_avail_mb is not None else "  Memoria disponible:          n/a"
    )
    logger.info(
        f"  Límite cgroup (pod):    {cgroup_limit_mb:>8.0f} MB"
        if cgroup_limit_mb is not None else "  Límite cgroup (pod):         n/a"
    )

    if cgroup_limit_mb is not None and estimate_mb > cgroup_limit_mb:
        logger.warning(
            f"[PRE-FLIGHT] *** OOM PROBABLE *** necesita ~{estimate_mb:.0f} MB "
            f"pero el límite del pod es {cgroup_limit_mb:.0f} MB — "
            f"aumentar memoryOverhead en SparkApplicationSpec"
        )
    elif cgroup_limit_mb is not None:
        logger.info(
            f"[PRE-FLIGHT] Margen disponible: {cgroup_limit_mb - estimate_mb:.0f} MB "
            f"— carga debería funcionar"
        )

    logger.info("=" * 60)
    sys.stderr.flush()


def download_model_from_gcs(gcs_uri: str, cache_dir: str = "/tmp/models") -> str:
    """
    Downloads a GGUF model from GCS to a local cache directory.

    Returns "" immediately when LLM_SERVER_URL is set — the model runs on the
    remote server and no local download is needed.

    Args:
        gcs_uri:   gs://bucket/path/to/model.gguf
        cache_dir: local directory for caching the downloaded file

    Returns:
        local path to the downloaded file, or "" in remote-server mode
    """
    if os.getenv("LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local").strip():
        logger.info("Modo servidor remoto — omitiendo descarga de GCS")
        return ""

    if not gcs_uri.startswith("gs://"):
        raise ValueError(f"URI de GCS inválida: {gcs_uri}")

    bucket_name, blob_path = gcs_uri[5:].split("/", 1)
    local_path = Path(cache_dir) / Path(blob_path).name

    if local_path.exists():
        logger.info(f"Modelo encontrado en caché: {local_path}")
        return str(local_path)

    logger.info(f"Descargando modelo de GCS: {gcs_uri} → {local_path}")
    local_path.parent.mkdir(parents=True, exist_ok=True)

    if storage is None:
        raise ImportError("google-cloud-storage no está instalado")
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)
    blob.download_to_filename(str(local_path))

    logger.info(f"Descarga completada: {local_path}")
    return str(local_path)


def load_model(model_path: str):
    """
    Carga el modelo GGUF. Se espera llamar una sola vez y reutilizar la instancia.

    Si LLM_SERVER_URL está definido, el modelo corre en un pod dedicado y esta
    función devuelve None — no se hace ninguna carga en proceso.

    Args:
        model_path: ruta local al archivo .gguf (ignorado en modo servidor)

    Returns:
        instancia de llama_cpp.Llama, o None si se usa llama-server remoto
    """
    server_url = os.getenv("LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local").strip()
    if server_url:
        logger.info(f"Modo servidor remoto — usando llama-server en {server_url}")
        return None


    if not Path(model_path).exists():
        raise FileNotFoundError(f"Modelo GGUF no encontrado: {model_path}")

    ctx_size = int(os.getenv("LLM_CTX_SIZE", "32768"))

    _preflight_memory_check(model_path, ctx_size)

    logger.info(f"Cargando modelo GGUF: {model_path}")
    from llama_cpp import Llama
    model = Llama(
        model_path=model_path,
        n_ctx=ctx_size,
        n_threads=int(os.getenv("LLM_THREADS", "4")),
        verbose=True,   # llama.cpp alloc lines appear in pod logs up to crash point
    )
    logger.info(f"Modelo cargado: {Path(model_path).name}")
    return model


def run_inference(
    model,
    system_prompt: str,
    user_message: str,
    model_name: str,
) -> dict[str, Any]:
    """
    Ejecuta la inferencia y devuelve el resultado parseado + metadata.

    Returns dict con:
      rule_suggestions, findings, suggested_sodacl, overall_summary,
      model_used, prompt_tokens, completion_tokens, analysis_duration
    """
    start = time.time()

    logger.info("Ejecutando inferencia LLM...")
    if model is None:
        # Modo servidor remoto
        server_url = os.getenv("LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local").strip()
        response = _call_llm_server(system_prompt, user_message, server_url)
    else:
        # Modo en proceso (desarrollo / fallback)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_message},
        ]
        max_tokens     = int(os.getenv("LLM_MAX_TOKENS", "8192"))
        repeat_penalty = float(os.getenv("LLM_REPEAT_PENALTY", "1.0"))
        response = model.create_chat_completion(
            messages=messages,
            max_tokens=max_tokens,
            temperature=LLM_TEMPERATURE,
            repeat_penalty=repeat_penalty,
            response_format={"type": "json_object"},  # fuerza JSON si el modelo lo soporta
        )

    duration = time.time() - start
    logger.info(f"Inferencia completada en {duration:.1f}s")

    msg = response["choices"][0]["message"]
    raw_content = msg.get("content", "") or ""
    thinking    = msg.get("thinking", "")

    # Strip <think>...</think> blocks that may bleed into content (gemma4)
    raw_content = re.sub(r"<think>.*?</think>", "", raw_content, flags=re.DOTALL).strip()

    # If content is empty or unparseable, fall back to thinking field
    if not raw_content and thinking:
        raw_content = thinking

    usage = response.get("usage", {})

    parsed = _parse_json_output(raw_content)

    rule_suggestions = parsed.get("rule_suggestions", [])
    if len(rule_suggestions) > 10:
        rule_suggestions = rule_suggestions[:10]

    return {
        "rule_suggestions":          rule_suggestions,
        "findings":                  parsed.get("findings", []),
        "suggested_sodacl":          parsed.get("suggested_sodacl", ""),
        "overall_summary":           parsed.get("overall_summary", ""),
        "rule_name":                 parsed.get("rule_name", "") or parsed.get("nombre_regla", "") or None,
        "rule_description":          parsed.get("rule_description", "") or parsed.get("descripcion_regla", "") or None,
        "nombre_regla":              parsed.get("nombre_regla", ""),
        "descripcion_regla":         parsed.get("descripcion_regla", ""),
        "descripcion_hallazgos":     parsed.get("descripcion_hallazgos", ""),
        "descripcion_recomendaciones": parsed.get("descripcion_recomendaciones", ""),
        "model_used":                model_name,
        "prompt_tokens":             usage.get("prompt_tokens"),
        "completion_tokens":         usage.get("completion_tokens"),
        "analysis_duration":         round(duration, 2),
    }

def _extract_complete_objects(array_str: str) -> list[dict]:
    """Extrae objetos JSON completos de un array potencialmente truncado."""
    objects = []
    depth = 0
    current: list[str] = []
    for ch in array_str:
        if ch == "{":
            depth += 1
        if depth > 0:
            current.append(ch)
        if ch == "}":
            depth -= 1
            if depth == 0 and current:
                try:
                    objects.append(json.loads("".join(current)))
                except json.JSONDecodeError:
                    pass
                current = []
    return objects


def _parse_json_output(raw: str) -> dict[str, Any]:
    """
    Parsea la salida JSON del modelo con tres niveles de fallback:
    1. Parse directo del output completo.
    2. Extracción del bloque JSON más externo con regex.
    3. Extracción parcial de objetos completos dentro de rule_suggestions/findings,
       aunque el JSON esté truncado por max_tokens — salva lo que ya estaba completo.
    """
    raw = raw.strip()

    # Nivel 1: parse directo
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strip markdown code fences (gemma4 wraps JSON in ```json blocks)
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    raw = re.sub(r"^```\s*$", "", raw, flags=re.MULTILINE).strip()

    # Nivel 2: primer bloque JSON completo
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Nivel 3: extracción parcial — el JSON está truncado pero puede haber
    # objetos completos dentro de rule_suggestions y findings
    result: dict[str, Any] = {
        "nombre_regla":              "",
        "descripcion_regla":         "",
        "descripcion_hallazgos":     "",
        "descripcion_recomendaciones": "",
        "rule_suggestions":          [],
        "findings":                  [],
        "suggested_sodacl":          "",
        "overall_summary":           "",
    }

    for key in ("rule_suggestions", "findings"):
        m = re.search(rf'"{key}"\s*:\s*\[', raw, re.DOTALL)
        if m:
            result[key] = _extract_complete_objects(raw[m.end():])

    if result["rule_suggestions"] or result["findings"]:
        logger.warning(
            f"JSON truncado — recuperados {len(result['rule_suggestions'])} sugerencias "
            f"y {len(result['findings'])} hallazgos parciales"
        )
        return result

    # Fallback final
    logger.warning("No se pudo parsear JSON del output del modelo — guardando raw en overall_summary")
    return {
        "nombre_regla":              "",
        "descripcion_regla":         "",
        "descripcion_hallazgos":     "",
        "descripcion_recomendaciones": "",
        "rule_suggestions":          [],
        "findings":                  [],
        "suggested_sodacl":          "",
        "overall_summary":           f"[RAW MODEL OUTPUT — PARSE FAILED]\n{raw[:2000]}",
    }


def correct_column_names(analysis: dict[str, Any], valid_columns: list[str]) -> dict[str, Any]:
    """
    Fuzzy-corrects hallucinated column names in rule_suggestions and findings.

    Uses difflib.get_close_matches (stdlib) to find the closest real column name
    for any "column" field that doesn't exactly match the known column list.
    Leaves "__table__" sentinel values and exact matches untouched.

    Args:
        analysis:       dict returned by run_inference()
        valid_columns:  list of real column names from profiling_rows

    Returns:
        analysis dict with corrected "column" fields (mutates in-place + returns)
    """
    if not valid_columns:
        return analysis

    valid_set = set(valid_columns)
    corrections: list[str] = []

    for section in ("rule_suggestions", "findings"):
        for item in analysis.get(section, []):
            col = item.get("column", "")
            if not col or col in valid_set or col == "__table__":
                continue
            matches = difflib.get_close_matches(col, valid_columns, n=1, cutoff=0.6)
            if matches:
                corrections.append(f"  '{col}' → '{matches[0]}'")
                item["column"] = matches[0]
            else:
                logger.warning(f"[COLUMN CORRECTION] No match found for '{col}' — keeping as-is")

    if corrections:
        logger.info(f"[COLUMN CORRECTION] Corrected {len(corrections)} column name(s):")
        for c in corrections:
            logger.info(c)

    return analysis
