"""
Test script to validate BlooQuality configuration
Validates rule types, applications and cross-references
"""
import json
import sys
from pathlib import Path
from typing import List, Dict, Set

from injector import Injector

from app.config.settings import CLIArgs
from app.di.container import AppModule
from app.interfaces.config_provider import ConfigProvider
from app.services.spark import SparkService
from app.utils.app_logger import logger


# Colors for output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'


def print_success(msg: str):
    print(f"{Colors.GREEN}✓{Colors.END} {msg}")


def print_error(msg: str):
    print(f"{Colors.RED}✗{Colors.END} {msg}")


def print_warning(msg: str):
    print(f"{Colors.YELLOW}⚠{Colors.END} {msg}")


def print_info(msg: str):
    print(f"{Colors.BLUE}ℹ{Colors.END} {msg}")


def load_config(filepath: str) -> Dict:
    """Load configuration JSON using DI system"""
    injector = Injector([AppModule])
    config_provider = injector.get(ConfigProvider)

    try:
        config = config_provider.get_config(filepath)
        print_success(f"Configuration loaded successfully: {filepath}")
        return config
    except Exception as e:
        print_error(f"Failed to load config: {e}")
        sys.exit(1)


def validate_rule_types(rules: List[Dict]) -> bool:
    valid_types = {"DIAGNOSTIC", "REMEDIATION"}
    valid_applications = {"FIELD", "SOURCE"}
    errors = []

    for rule in rules:
        rule_id = rule.get('id')
        rule_type = rule.get('type')
        app_type = rule.get('applicationType')
        expression = rule.get('expression', '')

        if rule_type not in valid_types:
            errors.append(f"Rule {rule_id}: type '{rule_type}' invalid")

        if app_type not in valid_applications:
            errors.append(f"Rule {rule_id}: applicationType '{app_type}' invalid")

        if app_type == "FIELD" and "FIELD" not in expression:
            errors.append(f"Rule {rule_id}: FIELD-level must contain 'FIELD'")

    for err in errors:
        print_error(err)

    if errors:
        return False

    print_success(f"Type validation OK ({len(rules)} rules)")
    return True


def validate_imported_rules(imported: List[Dict]) -> bool:
    errors = []

    for rule in imported:
        rule_id = rule.get('id')
        if not isinstance(rule_id, str) or len(rule_id) < 36:
            errors.append(f"Imported {rule_id}: ID must be UUID string")

    for err in errors:
        print_error(err)

    if errors:
        return False

    print_success("Imported rules validation OK")
    return True


def validate_references(config: Dict) -> bool:
    rules = config.get('rules', [])
    imported = config.get('imported', [])
    sources = config.get('sources', [])
    errors = []

    rule_ids = {r["id"] for r in rules}
    imported_ids = {r["id"] for r in imported}

    for src in sources:
        src_id = src["id"]
        src_rules = src.get("rules", [])

        for r in src_rules:
            if r not in rule_ids:
                errors.append(f"Source {src_id}: unknown rule {r}")

        for field in src.get("fields", []):
            f_name = field["name"]

            for r in field.get("rules", []):
                if r not in rule_ids:
                    errors.append(f"Field {f_name}: unknown rule {r}")

            for ir in field.get("importedRules", []):
                if ir not in imported_ids:
                    errors.append(f"Field {f_name}: unknown imported rule {ir}")

    for err in errors:
        print_error(err)

    if errors:
        return False

    print_success("Rule reference validation OK")
    return True


def validate_field_types(sources: List[Dict]) -> bool:
    valid_types = {
        "string", "integer", "long", "double", "float",
        "boolean", "date", "timestamp", "decimal"
    }

    warnings = []

    for src in sources:
        for field in src["fields"]:
            t = field["internalType"].lower()
            if t not in valid_types:
                warnings.append(f"Field {field['name']}: internalType '{t}' may not be valid")

    for w in warnings:
        print_warning(w)

    print_success("Field type validation OK")
    return True


def print_summary(config: Dict):
    print("\n====== CONFIG SUMMARY ======")
    print(json.dumps(config, indent=2))
    print("============================\n")


def main():
    filepath = sys.argv[1] if len(sys.argv) > 1 else "config.json"

    print_info(f"Validating configuration → {filepath}")

    config = load_config(filepath)

    all_valid = True

    all_valid &= validate_rule_types(config.get("rules", []))
    all_valid &= validate_imported_rules(config.get("imported", []))
    all_valid &= validate_references(config)
    all_valid &= validate_field_types(config.get("sources", []))

    print_summary(config)

    if all_valid:
        print_success("CONFIGURATION VALID ✅")
        sys.exit(0)
    else:
        print_error("CONFIGURATION INVALID ❌")
        sys.exit(1)


if __name__ == "__main__":
    main()
