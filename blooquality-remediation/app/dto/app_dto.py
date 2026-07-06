from typing import Optional
from pydantic import BaseModel

class Rule(BaseModel):
    id: int
    expression: str
    type: str  # "DIAGNOSTIC" o "REMEDIATION"
    applicationType: str  # "FIELD", "SOURCE", "PYTHON_FUN", "AI_FUN", "AI_ENRICHMENT"
    model: str | None = None  # Solo para AI_FUN: "gemini-2.0-flash", etc.
    diagnosisRuleId: int | None = None  # AI_FUN REMEDIATION: companion diagnosis rule id
    targetColumn: str | None = None  # AI_FUN ENRICHMENT: column to write enrichment result into (can be same as source field for in-place enrichment)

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
    primaryKey: Optional[str] = None  # Column name to use as identifier (falls back to DB primary key or first NOT NULL column)
    fields: list["Field"]
    rules: list[int] = []  # Source-level rules

class AppConfig(BaseModel):
    """
    Validates all input configuration for BlooQuality remediation
    """
    rules: list[Rule]
    sources: list[Source]
    imported: list[ImportedRule] = []
