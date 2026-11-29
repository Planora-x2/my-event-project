from abc import ABC, abstractmethod
from typing import Any, Dict


class PaymentProviderAdapter(ABC):
    """Abstract adapter isolating marketplace split payment providers (Razorpay Route / Cashfree Easy Split)."""

    provider_code: str = ''

    @abstractmethod
    def create_linked_account(self, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create or submit a vendor merchant sub-account for marketplace split eligibility."""

    @abstractmethod
    def create_split_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a provider checkout order with split allocation instructions."""

    @abstractmethod
    def verify_webhook_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        """Cryptographically verify signed webhook payloads from the raw body."""

    @abstractmethod
    def create_refund(self, provider_payment_id: str, amount_paise: int, notes: Dict[str, Any]) -> Dict[str, Any]:
        """Initiate a full or partial refund through the provider API."""
