from __future__ import annotations

import base64
import hashlib
import hmac
import os
import struct
import time
from typing import Dict, List, Tuple

from notifications.services import create_and_push

from .models import LoginEvent, User


# Summary: Функция `generate_twofa_secret` создает base32 secret для TOTP.
def generate_twofa_secret(length: int = 20) -> str:
    raw = os.urandom(max(10, int(length)))
    return base64.b32encode(raw).decode('ascii').rstrip('=')


# Summary: Служебная функция `_normalize_base32` нормализует secret для декодирования.
def _normalize_base32(secret: str) -> bytes:
    clean = ''.join(str(secret or '').strip().upper().split())
    if not clean:
        return b''
    # add missing padding
    pad = '=' * ((8 - (len(clean) % 8)) % 8)
    try:
        return base64.b32decode(clean + pad, casefold=True)
    except Exception:
        return b''


# Summary: Функция `totp_at` вычисляет одноразовый TOTP-код для времени.
def totp_at(secret: str, at_ts: int, step: int = 30, digits: int = 6) -> str:
    key = _normalize_base32(secret)
    if not key:
        return ''
    counter = int(at_ts // step)
    counter_bytes = struct.pack('>Q', counter)
    digest = hmac.new(key, counter_bytes, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = ((digest[offset] & 0x7F) << 24) | (digest[offset + 1] << 16) | (digest[offset + 2] << 8) | digest[offset + 3]
    code = binary % (10 ** digits)
    return str(code).zfill(digits)


# Summary: Функция `verify_totp_code` проверяет TOTP-код с временным окном.
def verify_totp_code(secret: str, code: str, window: int = 1, step: int = 30) -> bool:
    raw_code = ''.join(ch for ch in str(code or '') if ch.isdigit())
    if len(raw_code) != 6:
        return False
    now = int(time.time())
    for delta in range(-abs(int(window)), abs(int(window)) + 1):
        if raw_code == totp_at(secret, now + delta * step, step=step):
            return True
    return False


# Summary: Функция `hash_backup_code` вычисляет безопасный хеш backup-кода.
def hash_backup_code(code: str) -> str:
    return hashlib.sha256(str(code or '').strip().encode('utf-8')).hexdigest()


# Summary: Функция `generate_backup_codes` генерирует backup-коды (plain + hashed).
def generate_backup_codes(count: int = 8) -> Tuple[List[str], List[str]]:
    plain: List[str] = []
    hashed: List[str] = []
    for _ in range(max(1, int(count))):
        code = f'{os.urandom(4).hex()[:4]}-{os.urandom(4).hex()[:4]}'.upper()
        plain.append(code)
        hashed.append(hash_backup_code(code))
    return plain, hashed


# Summary: Функция `consume_backup_code` пытается использовать backup-код пользователя.
def consume_backup_code(user: User, code: str) -> bool:
    hashed = hash_backup_code(code)
    cur = [str(x) for x in (getattr(user, 'twofa_backup_codes', None) or [])]
    if hashed not in cur:
        return False
    cur.remove(hashed)
    user.twofa_backup_codes = cur
    user.save(update_fields=['twofa_backup_codes'])
    return True


# Summary: Служебная функция `_request_ip` извлекает IP-адрес из request.
def _request_ip(request) -> str:
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return str(xff.split(',')[0]).strip()
    return str(request.META.get('REMOTE_ADDR', '') or '')


# Summary: Служебная функция `_request_ua` извлекает User-Agent из request.
def _request_ua(request) -> str:
    return str(request.META.get('HTTP_USER_AGENT', '') or '')[:500]


# Summary: Функция `record_login_event` сохраняет вход и отправляет alert при новом устройстве.
def record_login_event(user: User, request):
    ip = _request_ip(request)
    ua = _request_ua(request)
    known = LoginEvent.objects.filter(user=user, ip_address=ip, user_agent=ua).exists()
    ev = LoginEvent.objects.create(
        user=user,
        ip_address=ip,
        user_agent=ua,
        is_new_device=not known,
    )
    if ev.is_new_device:
        try:
            create_and_push(
                user_id=int(user.id),
                type_code='login_alert',
                title='Новый вход в аккаунт',
                payload={'ip': ip, 'user_agent': ua, 'at': ev.created_at.isoformat()},
            )
        except Exception:
            pass
    return ev


# Summary: Функция `build_otpauth_uri` формирует URI для подключения приложения-аутентификатора.
def build_otpauth_uri(user: User, secret: str, issuer: str = 'Tusk') -> str:
    username = getattr(user, 'username', '') or f'user{user.id}'
    label = f'{issuer}:{username}'
    return f'otpauth://totp/{label}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30'


# Summary: Функция `twofa_status_payload` возвращает публичный статус 2FA пользователя.
def twofa_status_payload(user: User) -> Dict[str, object]:
    backup_cnt = len(getattr(user, 'twofa_backup_codes', None) or [])
    return {
        'enabled': bool(getattr(user, 'twofa_enabled', False)),
        'has_secret': bool(getattr(user, 'twofa_secret', None)),
        'backup_codes_left': int(backup_cnt),
    }
