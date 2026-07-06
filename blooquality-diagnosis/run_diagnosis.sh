#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/.venv/bin/python"
SPARK_SUBMIT="$SCRIPT_DIR/.venv/bin/spark-submit"
TENANT="sandford"
PACKAGES="com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4"

# ── Validate environment ────────────────────────────────────────────────────
if [[ ! -f "$VENV_PYTHON" ]]; then
    echo -e "\033[0;31mERROR: venv python not found at $VENV_PYTHON\033[0m"
    echo -e "\033[0;33mRun: uv sync\033[0m"
    exit 1
fi
if [[ ! -f "$SPARK_SUBMIT" ]]; then
    echo -e "\033[0;31mERROR: spark-submit not found at $SPARK_SUBMIT\033[0m"
    echo -e "\033[0;33mRun: uv sync\033[0m"
    exit 1
fi

# ── Pick params file ────────────────────────────────────────────────────────
mapfile -t PARAMS_FILES < <(find "$SCRIPT_DIR/params" -maxdepth 1 -name "params_test_*.json" 2>/dev/null | sort)

if [[ ${#PARAMS_FILES[@]} -eq 0 ]]; then
    mapfile -t PARAMS_FILES < <(find "$SCRIPT_DIR" -maxdepth 1 -name "params_test_*.json" | sort)
fi

if [[ ${#PARAMS_FILES[@]} -eq 0 ]]; then
    echo -e "\033[0;31mERROR: No params_test_*.json files found in $SCRIPT_DIR\033[0m"
    exit 1
fi

echo ""
echo -e "  \033[0;36mBlooQuality Diagnosis Runner\033[0m"
echo -e "  \033[0;36m============================\033[0m"
echo ""
echo "  Select params file:"
echo ""
for i in "${!PARAMS_FILES[@]}"; do
    echo "    [$((i + 1))] $(basename "${PARAMS_FILES[$i]}")"
done
echo ""

read -rp "  Enter number (1-${#PARAMS_FILES[@]}): " RAW

if ! [[ "$RAW" =~ ^[0-9]+$ ]] || (( RAW < 1 )) || (( RAW > ${#PARAMS_FILES[@]} )); then
    echo -e "\033[0;31mERROR: Invalid selection.\033[0m"
    exit 1
fi

PARAMS_PATH="${PARAMS_FILES[$((RAW - 1))]}"
echo ""
echo -e "  -> \033[0;32m$(basename "$PARAMS_PATH")\033[0m"
echo ""

# ── Resolve SPARK_HOME directly (evita find-spark-home que falla con espacios) ──
SPARK_HOME="$("$VENV_PYTHON" -c "import pyspark, os; print(os.path.dirname(pyspark.__file__))")"
if [[ -z "$SPARK_HOME" ]]; then
    echo -e "\033[0;31mERROR: Could not resolve SPARK_HOME from pyspark package.\033[0m"
    exit 1
fi

export SPARK_HOME
export PYSPARK_PYTHON="$VENV_PYTHON"
export PYSPARK_DRIVER_PYTHON="$VENV_PYTHON"

# ── Run ─────────────────────────────────────────────────────────────────────
"$SPARK_SUBMIT" \
    --packages "$PACKAGES" \
    "$SCRIPT_DIR/main.py" \
    --path "$PARAMS_PATH" \
    --tenant "$TENANT"