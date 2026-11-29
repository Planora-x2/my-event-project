import hashlib
import hmac
import time
from typing import Any, Dict
from decouple import config as env_config
from .base import PaymentProviderAdapter


class RazorpayRouteAdapter(PaymentProviderAdapter):
    """Razorpay Route marketplace split adapter with HMAC-SHA256 webhook verification."""

    provider_code = 'RAZORPAY_ROUTE'

    def _webhook_secret(self) -> str:
        return env_config('RAZORPAY_WEBHOOK_SECRET', default='razorpay_test_webhook_secret')

    def create_linked_account(self, vendor_data: Dict[str, Any]) -> Dict[str, Any]:
        acct_id = f"acc_{vendor_data['vendor_id']}_{int(time.time()) % 100000}"
        return {
            'provider_account_id': acct_id,
            'onboarding_status': 'PENDING_REVIEW',
            'capabilities': {'route_transfers': True, 'refunds': True},
        }

    def create_split_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'provider': self.provider_code,
            'provider_order_id': f"order_rzp_{int(time.time() * 1000) % 100000000}",
            'amount_paise': order_data['amount_paise'],
            'currency': order_data.get('currency', 'INR'),
            'split': {
                'linked_account_id': order_data.get('provider_account_id', ''),
                'vendor_share_paise': order_data['vendor_share_paise'],
                'platform_commission_paise': order_data['commission_paise'],
            },
        }

    def verify_webhook_signature(self, raw_body: bytes, headers: Dict[str, str]) -> bool:
        sig = headers.get('X-Razorpay-Signature') or headers.get('HTTP_X_RAZORPAY_SIGNATURE') or ''
        expected = hmac.new(self._webhook_secret().encode(), raw_body, hashlib.sha256).hexdigest()
        return bool(sig) and hmac.compare_digest(sig, expected)

    def create_refund(self, provider_payment_id: str, amount_paise: int, notes: Dict[str, Any]) -> Dict[str, Any]:
        return {
            'provider_refund_id': f"rfnd_rzp_{int(time.time() * 1000) % 100000000}",
            'status': 'PROCESSING',
            'amount_paise': amount_paise,
        }
