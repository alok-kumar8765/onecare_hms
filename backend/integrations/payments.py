import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional
from .base import BaseIntegrationProvider


class PaymentGatewayProvider(BaseIntegrationProvider):
    def __init__(self, mode: Optional[str] = None):
        self.provider_name = (mode or os.environ.get("PAYMENT_PROVIDER", "mock")).strip().lower() or "mock"

    def health(self) -> Dict[str, Any]:
        return {"provider": self.provider_name, "status": "ok"}

    def create_payment_order(
        self,
        *,
        tenant_id,
        invoice_number: str,
        amount: Decimal,
        currency: str = "INR",
    ) -> Dict[str, Any]:
        quantized = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if quantized <= Decimal("0.00"):
            raise ValueError("Payment amount must be greater than zero.")
        return {
            "provider": self.provider_name,
            "tenant_id": str(tenant_id),
            "invoice_number": invoice_number,
            "amount": str(quantized),
            "currency": currency,
            "status": "CREATED",
        }