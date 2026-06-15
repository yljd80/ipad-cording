import os
from cryptography.fernet import Fernet
from config.settings import ENCRYPTION_SECRET

# 암호화 키 생성해요
def _get_cipher():
    """암호화 키를 기반으로 Fernet 암호화 객체를 생성해요"""
    # ENCRYPTION_SECRET를 32바이트의 base64 인코딩된 키로 변환해요
    import hashlib
    import base64

    # ENCRYPTION_SECRET를 기반으로 암호화 키 유도해요 (SHA256 사용)
    # 고정 소금으로 일관된 키 생성
    key_material = hashlib.pbkdf2_hmac(
        'sha256',
        ENCRYPTION_SECRET.encode(),
        b'threat-intel-salt',  # 고정 소금
        100000  # 반복 횟수
    )
    key = base64.urlsafe_b64encode(key_material)
    return Fernet(key)


def encrypt_api_key(api_key: str) -> str:
    """API Key를 암호화해요

    Args:
        api_key: 평문 API Key

    Returns:
        암호화된 API Key (문자열)
    """
    if not api_key:
        return ""

    cipher = _get_cipher()
    encrypted = cipher.encrypt(api_key.encode())
    return encrypted.decode()


def decrypt_api_key(encrypted_key: str) -> str:
    """암호화된 API Key를 복호화해요

    Args:
        encrypted_key: 암호화된 API Key

    Returns:
        평문 API Key

    주의: 이 함수는 수집기에서만 필요시 호출해요!
    프롬프트나 로그에는 절대 API Key를 포함하지 마세요!
    """
    if not encrypted_key:
        return ""

    try:
        cipher = _get_cipher()
        decrypted = cipher.decrypt(encrypted_key.encode())
        return decrypted.decode()
    except Exception as e:
        raise ValueError(f"API Key 복호화 실패: {str(e)}")


def mask_api_key(encrypted_key: str, visible_chars: int = 4) -> str:
    """API Key를 마스킹 처리해요 (웹UI용)

    Args:
        encrypted_key: 암호화된 API Key
        visible_chars: 앞/뒤에 보여줄 문자 수

    Returns:
        마스킹된 표현 (예: "sk-****...****")
    """
    if not encrypted_key:
        return "-"

    if len(encrypted_key) <= visible_chars * 2:
        return "****"

    return f"{encrypted_key[:visible_chars]}****...{encrypted_key[-visible_chars:]}"


def should_log_value(key: str) -> bool:
    """민감정보는 로그에 남기지 않도록 확인해요

    Args:
        key: 데이터 키

    Returns:
        로그에 남겨도 되면 True, 민감정보면 False
    """
    sensitive_keywords = [
        'key', 'secret', 'password', 'token', 'credential',
        'api_key', 'openai', 'auth', 'bearer', 'apikey'
    ]
    return not any(keyword in key.lower() for keyword in sensitive_keywords)
