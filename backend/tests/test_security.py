"""密码哈希测试。"""

from app.core.security import hash_password, verify_password


def test_password_hash_roundtrip() -> None:
    encoded = hash_password("teacher123")
    assert encoded.startswith("pbkdf2_sha256$")
    assert encoded != hash_password("teacher123")
    assert verify_password("teacher123", encoded)
    assert not verify_password("wrong-password", encoded)
    assert not verify_password("teacher123", "broken-hash")
