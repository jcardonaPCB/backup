"""
fase1/sdk/spark_launcher.py
────────────────────────────
SDK de lanzamiento de SparkApplication.

Inyecta automáticamente los labels de la plataforma de tokens en el
manifest y valida que todos los campos requeridos estén presentes
antes de hacer kubectl apply.

Uso:
    from fase1.sdk.spark_launcher import SparkLauncher

    launcher = SparkLauncher(namespace="bloo-spark")
    result = launcher.submit(
        manifest_path="jobs/etl_ventas.yaml",
        tenant_id="acme-corp",
        job_type="etl",
        job_name="ventas-diarias-mx",   # opcional
    )
    print(result.app_name, result.selector)

También funciona como CLI:
    python -m fase1.sdk.spark_launcher \\
        --manifest jobs/etl_ventas.yaml \\
        --tenant-id acme-corp \\
        --job-type etl \\
        --job-name ventas-diarias-mx
"""

import argparse
import json
import logging
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from shared.config import cfg

log = logging.getLogger(__name__)

# Tipos de job permitidos (extender según necesidad)
VALID_JOB_TYPES = {"etl", "training", "inference", "report", "backfill", "other"}


@dataclass
class LaunchResult:
    app_name:  str
    namespace: str
    tenant_id: str
    job_type:  str
    job_name:  str
    manifest_applied: str  # YAML final aplicado (con labels inyectados)


class SparkLauncherError(Exception):
    pass


class SparkLauncher:
    def __init__(self, namespace: str | None = None):
        self.namespace = namespace or cfg.k8s_namespace

    def submit(
        self,
        manifest_path: str | Path,
        tenant_id: str,
        job_type: str,
        job_name: str = "",
        dry_run: bool = False,
    ) -> LaunchResult:
        """
        Carga el manifest YAML, inyecta los labels de la plataforma
        y ejecuta kubectl apply.

        Args:
            manifest_path: Ruta al SparkApplication YAML.
            tenant_id:     Identificador del tenant (requerido).
            job_type:      Categoría del job (etl, training, etc).
            job_name:      Nombre descriptivo opcional.
            dry_run:       Si True, imprime el YAML resultante sin aplicarlo.

        Returns:
            LaunchResult con los metadatos del job lanzado.

        Raises:
            SparkLauncherError si la validación falla o kubectl retorna error.
        """
        manifest_path = Path(manifest_path)
        if not manifest_path.exists():
            raise SparkLauncherError(f"Manifest no encontrado: {manifest_path}")

        # Validaciones previas
        tenant_id = tenant_id.strip()
        job_type  = job_type.strip().lower()
        job_name  = job_name.strip()

        if not tenant_id:
            raise SparkLauncherError(
                "tenant_id es requerido. Sin él el job no puede ser cobrado."
            )
        if job_type not in VALID_JOB_TYPES:
            raise SparkLauncherError(
                f"job_type '{job_type}' no es válido. "
                f"Opciones: {sorted(VALID_JOB_TYPES)}"
            )

        # Cargar y mutar el manifest
        with open(manifest_path) as f:
            manifest = yaml.safe_load(f)

        manifest = self._inject_labels(manifest, tenant_id, job_type, job_name)
        manifest = self._ensure_namespace(manifest)

        enriched_yaml = yaml.dump(manifest, default_flow_style=False, allow_unicode=True)
        app_name = manifest["metadata"]["name"]

        log.info(
            "Lanzando SparkApplication: name=%s tenant=%s type=%s",
            app_name, tenant_id, job_type
        )

        if dry_run:
            log.info("DRY RUN — manifest resultante:\n%s", enriched_yaml)
        else:
            self._kubectl_apply(enriched_yaml)
            log.info("SparkApplication '%s' aplicada exitosamente.", app_name)

        return LaunchResult(
            app_name=app_name,
            namespace=self.namespace,
            tenant_id=tenant_id,
            job_type=job_type,
            job_name=job_name or app_name,
            manifest_applied=enriched_yaml,
        )

    def submit_from_dict(
        self,
        manifest: dict,
        tenant_id: str,
        job_type: str,
        job_name: str = "",
        dry_run: bool = False,
    ) -> LaunchResult:
        """
        Variante que acepta el manifest como dict en vez de archivo.
        Útil cuando el manifest se genera programáticamente.
        """
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as tmp:
            yaml.dump(manifest, tmp, default_flow_style=False, allow_unicode=True)
            tmp_path = tmp.name

        try:
            return self.submit(tmp_path, tenant_id, job_type, job_name, dry_run)
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def _inject_labels(
        self,
        manifest: dict,
        tenant_id: str,
        job_type: str,
        job_name: str,
    ) -> dict:
        """
        Inyecta los labels de la plataforma en metadata.labels del manifest.
        Si el manifest ya tiene esos labels, los sobreescribe con los valores
        pasados como parámetros (la fuente de verdad es siempre el SDK).
        """
        meta = manifest.setdefault("metadata", {})
        labels = meta.setdefault("labels", {})

        labels[cfg.LABEL_TENANT_ID] = tenant_id
        labels[cfg.LABEL_JOB_TYPE]  = job_type
        if job_name:
            labels[cfg.LABEL_JOB_NAME] = job_name

        manifest["metadata"]["labels"] = labels
        return manifest

    def _ensure_namespace(self, manifest: dict) -> dict:
        """Fuerza el namespace al valor configurado."""
        manifest.setdefault("metadata", {})["namespace"] = self.namespace
        return manifest

    def _kubectl_apply(self, yaml_content: str) -> None:
        result = subprocess.run(
            ["kubectl", "apply", "-f", "-"],
            input=yaml_content,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise SparkLauncherError(
                f"kubectl apply falló (código {result.returncode}):\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )
        log.debug("kubectl output: %s", result.stdout.strip())


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────

def _cli():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    parser = argparse.ArgumentParser(
        description="Lanza un SparkApplication con labels de tenant inyectados."
    )
    parser.add_argument("--manifest",   required=True, help="Ruta al YAML de SparkApplication")
    parser.add_argument("--tenant-id",  required=True, help="ID del tenant")
    parser.add_argument("--job-type",   required=True, choices=sorted(VALID_JOB_TYPES))
    parser.add_argument("--job-name",   default="",    help="Nombre descriptivo del job")
    parser.add_argument("--namespace",  default=None,  help="Namespace de Kubernetes")
    parser.add_argument("--dry-run",    action="store_true", help="Solo muestra el YAML sin aplicar")
    args = parser.parse_args()

    launcher = SparkLauncher(namespace=args.namespace)
    try:
        result = launcher.submit(
            manifest_path=args.manifest,
            tenant_id=args.tenant_id,
            job_type=args.job_type,
            job_name=args.job_name,
            dry_run=args.dry_run,
        )
        print(json.dumps({
            "app_name":  result.app_name,
            "namespace": result.namespace,
            "tenant_id": result.tenant_id,
            "job_type":  result.job_type,
            "job_name":  result.job_name,
        }, indent=2))
    except SparkLauncherError as e:
        log.error("Error al lanzar el job: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    _cli()
