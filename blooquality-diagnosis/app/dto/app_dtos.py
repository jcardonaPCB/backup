from pydantic import BaseModel
from typing import Optional

class Rule(BaseModel):
    id: int
    expression: str
    type: str = "DIAGNOSIS"  # "DIAGNOSIS" o "REMEDIATION"
    applicationType: str = "FIELD"  # "FIELD", "SOURCE", "PYTHON_FUN", "AI_FUN"
    model: str | None = None  # Solo para AI_FUN: "gemini-2.0-flash", etc.
    contextColumns: list[str] = []  # AI_FUN: columnas adicionales enviadas como contexto al modelo

class ImportedRule(BaseModel):
    id: str  # UUID como string
    expression: str
    type: str  # "DIAGNOSTIC" o "REMEDIATION"

class Field(BaseModel):
    name: str
    internalType: str
    rules: list[int] = []
    importedRules: list[str] = []

class Source(BaseModel):
    id: int
    sourceTable: str
    fields: list["Field"]
    rules: list[int] = []  # Source-level rules

class AppConfig(BaseModel):
    """
    Validates all input configuration for BlooQuality diagnosis
    """
    rules: list[Rule]
    sources: list[Source]
    imported: list[ImportedRule] = []
    dry_run: bool = False  # When True, AI rules return the prompt/sample without calling Vertex AI