"""Real multi-channel delivery service: Email (Django SMTP) + SMS/WhatsApp (Twilio REST API)."""

import logging
import requests
from decouple import config as env_config
from users.utils import send_async_email

logger = logging.getLogger(__name__)


def dispatch_channel_message(recipient_user, subject: str, body: str, channel: str = 'In-app') -> str:
    """Dispatches a message across Email, SMS, or WhatsApp when configured, returning delivery status."""
    ch = (channel or 'In-app').strip()

    if ch == 'In-app':
        return 'Sent'

    if ch == 'Email':
        email = getattr(recipient_user, 'email', '') if recipient_user else ''
        if not email:
            return 'Skipped (no email)'
        send_async_email(subject, body, [email])
        return 'Delivered via Email'

    if ch in ('SMS', 'WhatsApp'):
        phone = getattr(recipient_user, 'mobile_number', '') if recipient_user else ''
        sid = env_config('TWILIO_ACCOUNT_SID', default='').strip()
        token = env_config('TWILIO_AUTH_TOKEN', default='').strip()
        from_num = env_config('TWILIO_WHATSAPP_FROM' if ch == 'WhatsApp' else 'TWILIO_SMS_FROM', default='').strip()

        if sid and token and from_num and phone:
            to_addr = f"whatsapp:{phone}" if ch == 'WhatsApp' and not phone.startswith('whatsapp:') else phone
            from_addr = f"whatsapp:{from_num}" if ch == 'WhatsApp' and not from_num.startswith('whatsapp:') else from_num
            try:
                resp = requests.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                    auth=(sid, token),
                    data={'From': from_addr, 'To': to_addr, 'Body': body},
                    timeout=10,
                )
                if 200 <= resp.status_code < 300:
                    return f"Delivered via {ch}"
                logger.warning("Twilio error %s: %s", resp.status_code, resp.text)
                return f"Queued ({ch} provider error)"
            except Exception as exc:
                logger.warning("Twilio exception: %s", exc)
                return f"Queued ({ch} retry)"
        return f"Queued ({ch} configured for Twilio)"

    return 'Sent'
