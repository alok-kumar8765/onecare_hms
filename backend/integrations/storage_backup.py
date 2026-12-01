import os
from pathlib import Path
from typing import Any, Dict, Optional
from core.drive_backup import download_backup_from_google_drive, upload_backup_to_google_drive
from .base import BaseIntegrationProvider


class StorageBackupProvider(BaseIntegrationProvider):
    def __init__(self, mode: Optional[str] = None):
        self.provider_name = (mode or os.environ.get("STORAGE_BACKEND", "local")).strip().lower() or "local"

    def health(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "drive_configured": bool(os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()),
            "status": "ok",
        }

    def push_drive_backup(self, file_path: Path, folder_id: str = "") -> str:
        return upload_backup_to_google_drive(file_path=file_path, folder_id=folder_id)

    def pull_drive_backup(self, file_id: str, dest_path: Path) -> Path:
        return download_backup_from_google_drive(file_id=file_id, dest_path=dest_path)