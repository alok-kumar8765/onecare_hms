import os
from typing import Any, Dict, Optional
from .base import BaseIntegrationProvider


class NotificationProvider(BaseIntegrationProvider):
    def __init__(self, channel: str = "whatsapp", mode: Optional[str] = None):
        self.channel = channel
        env_key = {
            "sms": "SMS_PROVIDER",
            "email": "EMAIL_PROVIDER",
            "whatsapp": "WHATSAPP_PROVIDER",
        }.get(channel, "WHATSAPP_PROVIDER")
        self.provider_name = (mode or os.environ.get(env_key, "mock")).strip().lower() or "mock"

    def health(self) -> Dict[str, Any]:
        return {"channel": self.channel, "provider": self.provider_name, "status": "ok"}

    def send_message(self, *, recipient: str, message: str, tenant_id=None) -> Dict[str, Any]:
        clean_recipient = (recipient or "").strip()
        clean_message = (message or "").strip()
        if not clean_recipient or not clean_message:
            raise ValueError("Recipient and message body are required.")
        return {
            "channel": self.channel,
            "provider": self.provider_name,
            "tenant_id": str(tenant_id) if tenant_id else None,
            "recipient": clean_recipient,
            "status": "QUEUED_MOCK",
        }