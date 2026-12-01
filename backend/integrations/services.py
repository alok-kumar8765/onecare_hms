# backend/integrations/services.py
from .ai import ClinicalAssistantProvider
from .notifications import NotificationProvider
from .payments import PaymentGatewayProvider
from .storage_backup import StorageBackupProvider


def get_integrations_status(*, tenant_id=None) -> dict:
    payments = PaymentGatewayProvider().health()
    whatsapp = NotificationProvider("whatsapp").health()
    sms = NotificationProvider("sms").health()
    email = NotificationProvider("email").health()
    ai = ClinicalAssistantProvider().health()
    storage = StorageBackupProvider().health()
    return {
        "tenant_id": str(tenant_id) if tenant_id else None,
        "payments": payments,
        "whatsapp": whatsapp,
        "sms": sms,
        "email": email,
        "ai": ai,
        "storage_backup": storage,
    }