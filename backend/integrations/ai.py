import os
from typing import Any, Dict, Optional
from .base import BaseIntegrationProvider


class ClinicalAssistantProvider(BaseIntegrationProvider):
    def __init__(self, mode: Optional[str] = None):
        self.provider_name = (mode or os.environ.get("AI_PROVIDER", "mock")).strip().lower() or "mock"

    def health(self) -> Dict[str, Any]:
        return {"provider": self.provider_name, "status": "ok"}

    def summarize_clinical_notes(self, *, chief_complaint: str, clinical_notes: str = "") -> Dict[str, Any]:
        summary = (clinical_notes or chief_complaint or "").strip()
        return {
            "provider": self.provider_name,
            "summary": summary[:500],
            "advisory_only": True,
        }