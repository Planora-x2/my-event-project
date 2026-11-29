"""Pure-Python security helpers: RFC 6238 TOTP MFA, OTP verification, and brute-force lockout."""

import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from datetime import timedelta
from django.utils import timezone
from .models import LoginAttempt


MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode('ascii').rstrip('=')


def _totp_at(secret: str, counter: int) -> str:
    padded = secret.upper() + '=' * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded, casefold=True)
    msg = struct.pack('>Q', counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{code_int % 1000000:06d}"


def verify_totp_code(secret: str, code: str, window: int = 1) -> bool:
    if not secret or not code:
        return False
    clean = str(code).strip()
    if not clean.isdigit() or len(clean) != 6:
        return False
    now_step = int(time.time() // 30)
    for delta in range(-window, window + 1):
        if hmac.compare_digest(_totp_at(secret, now_step + delta), clean):
            return True
    return False


def get_totp_uri(username: str, secret: str, issuer: str = 'EternallyYours') -> str:
    return f"otpauth://totp/{issuer}:{username}?secret={secret}&issuer={issuer}&digits=6&period=30"


def generate_otp_code() -> str:
    return f"{secrets.randbelow(900000) + 100000:06d}"


def hash_otp(code: str) -> str:
    return hashlib.sha256(code.encode('utf-8')).hexdigest()


def verify_otp(user, code: str) -> bool:
    if not user.otp_code_hash or not user.otp_expires_at:
        return False
    if timezone.now() > user.otp_expires_at:
        return False
    return hmac.compare_digest(user.otp_code_hash, hash_otp(str(code).strip()))


def get_client_ip(request) -> str:
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '') or 'unknown'


def check_login_lockout(username: str, ip_address: str):
    attempt = LoginAttempt.objects.filter(username=username.lower(), ip_address=ip_address).first()
    if attempt and attempt.locked_until and attempt.locked_until > timezone.now():
        mins = max(1, int((attempt.locked_until - timezone.now()).total_seconds() // 60) + 1)
        return True, mins
    return False, 0


def record_failed_login(username: str, ip_address: str):
    attempt, _ = LoginAttempt.objects.get_or_create(username=username.lower(), ip_address=ip_address)
    if attempt.locked_until and attempt.locked_until <= timezone.now():
        attempt.failed_count = 0
        attempt.locked_until = None
    attempt.failed_count += 1
    if attempt.failed_count >= MAX_FAILED_ATTEMPTS:
        attempt.locked_until = timezone.now() + timedelta(minutes=LOCKOUT_MINUTES)
    attempt.save()
    return attempt


def clear_failed_logins(username: str, ip_address: str):
    LoginAttempt.objects.filter(username=username.lower(), ip_address=ip_address).delete()
