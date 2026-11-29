import base64
import hashlib
import hmac
import time
from typing import Any, Dict
from decouple import config as env_config
from .base import PaymentProviderAdapter


class CashfreeEasySplitAdapter(PaymentProviderAdapter):
    """Cashfree Easy Split marketplace adapter supporting automatic commission deduction."""

    provider_code = 'CASHFREE_EASY_SPLIT'

    def _webhook_secret(self) -> str:
        return env_config('CASHFREE_WEBHOOK_SECRET', default='cashfree_test_webhook_secret')

    def create_linked_account(self, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        vendor_ref = f"cfv_{vendor_data['vendor_id']}_{int(time.time()) % 100000}"
        return {
            'provider_account_id': vendor_ref,
            'onboarding_status': 'PENDING_REVIEW',
            'capabilities': {'easy_split': True, 'refund_adjustments': True},
        }

    def create_split_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'provider': self.provider_code,
            'provider_order_id': f"cf_order_{int(time.time() * 1000) % 100000000}",
            'amount_paise': order_data['amount_paise'],
            'currency': order_data.get('currency', 'INR'),
            'split': {
                'vendor_id': order_data.get('provider_account_id', ''),
                'vendor_share_paise': order_data['vendor_share_paise'],
                'commission_paise': order_data['commission_paise'],
            },
        }

    def verify_webhook_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        sig = headers.get('x-webhook-signature') or headers.get('HTTP_X_WEBHOOK_SIGNATURE') or ''
        ts = headers.get('x-webhook-timestamp') or headers.get('HTTP_X_WEBHOOK_TIMESTAMP') or ''
        signed_payload = ts.encode() + raw_body if ts else raw_body
        digest = hmac.new(self._webhook_secret().encode(), signed_payload, hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode()
        return bool(sig) and hmac.compare_digest(sig, expected)

    def create_refund(self, provider_payment_id: str, amount_paise: int, notes: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'provider_refund_id': f"cf_rfnd_{int(time.time() * 1000) % 100000000}",
            'status': 'PROCESSING',
            'amount_paise': amount_paise,
        }
