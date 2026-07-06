#!/usr/bin/env bash
# Shortcut para correr el job de profiling en local.
# Uso:
#   ./run_local.sh --source_table tenant_data.clientes_cuentas --tenant dev4
#   ./run_local.sh --source_table tenant_data.clientes_cuentas --tenant dev4 --sample_fraction 0.1

export JAVA_HOME=/home/jcardonaPCB/.local/jdk21

export JAVA_TOOL_OPTIONS="\
--add-opens=java.base/java.lang=ALL-UNNAMED \
--add-opens=java.base/java.lang.invoke=ALL-UNNAMED \
--add-opens=java.base/java.lang.reflect=ALL-UNNAMED \
--add-opens=java.base/java.io=ALL-UNNAMED \
--add-opens=java.base/java.net=ALL-UNNAMED \
--add-opens=java.base/java.nio=ALL-UNNAMED \
--add-opens=java.base/java.util=ALL-UNNAMED \
--add-opens=java.base/java.util.concurrent=ALL-UNNAMED \
--add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED \
--add-opens=java.base/sun.nio.ch=ALL-UNNAMED \
--add-opens=java.base/sun.nio.cs=ALL-UNNAMED \
--add-opens=java.base/sun.security.action=ALL-UNNAMED \
--add-opens=java.base/sun.util.calendar=ALL-UNNAMED \
--add-exports=java.security.jgss/sun.security.krb5=ALL-UNNAMED \
-Djdk.security.auth.subject.useTL=true"

export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python

# etcd local (docker run -d --name etcd-local -p 2379:2379 quay.io/coreos/etcd:v3.5.0 ...)
export ETCD_HOST=localhost
export ETCD_PORT=2379

# API local en puerto 8080 — sin GCP token
export API_HOST=localhost
export API_PORT=8080
export API_SKIP_AUTH=true
export REPORTING_ENABLED=true

exec .venv/bin/python main.py "$@"
