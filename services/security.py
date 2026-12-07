"""Пароли и токены сессий. Только стандартная библиотека.

Пароль хранится как scrypt-хэш с солью: по хэшу пароль не восстановить,
а подбор стоит дорого. Токен сессии лежит у пользователя в HttpOnly-cookie,
в базе хранится только его SHA-256.
"""

import base64
import hashlib
import hmac
import re
import secrets

SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_LEN = 32

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
PASSWORD_MIN = 8
PASSWORD_MAX = 128


class ValidationError(ValueError):
    """Неверный логин или пароль при регистрации; текст показывается пользователю."""


def _b64(data):
    return base64.b64encode(data).decode("ascii")


def _scrypt(password, salt, n, r, p, length):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p,
                          dklen=length, maxmem=128 * r * (n + p + 2) + 1024 * 1024)


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, SCRYPT_LEN)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password, stored):
    """Проверка пароля за постоянное время. Испорченный хэш просто не совпадает."""

    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p), len(expected))
    except (ValueError, TypeError, AttributeError):
        return False
    return hmac.compare_digest(actual, expected)


# Хэш для несуществующего пользователя: проверка занимает столько же времени,
# и по скорости ответа нельзя понять, есть ли такой логин.
DUMMY_HASH = hash_password(secrets.token_hex(16))


def new_token():
    return secrets.token_urlsafe(32)


def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_report_id():
    return secrets.token_urlsafe(12)


def validate_username(username):
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise ValidationError("Логин: от 3 до 32 символов, латинские буквы, цифры, точка, _ или -")
    return username


def validate_password(password, username=None):
    password = password or ""
    if len(password) < PASSWORD_MIN:
        raise ValidationError(f"Пароль должен быть не короче {PASSWORD_MIN} символов")
    if len(password) > PASSWORD_MAX:
        raise ValidationError(f"Пароль должен быть не длиннее {PASSWORD_MAX} символов")
    if password.strip() != password or not password.strip():
        raise ValidationError("Пароль не должен начинаться или заканчиваться пробелом")
    if username and password.lower() == username.lower():
        raise ValidationError("Пароль не должен совпадать с логином")
    if len(set(password)) < 4:
        raise ValidationError("Пароль слишком простой")
    return password
