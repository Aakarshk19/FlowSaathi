from cryptography.fernet import Fernet

from app.infrastructure import crypto


class FakeSettings:
    field_encryption_key = None


def test_encrypted_text_round_trip(monkeypatch):
    column = crypto.EncryptedText()
    fake = FakeSettings()
    monkeypatch.setattr(crypto, "get_settings", lambda: fake)

    assert column.process_bind_param("plain", None) == "plain"  # no key: stored as-is (dev only)

    fake.field_encryption_key = Fernet.generate_key().decode()
    stored = column.process_bind_param("my private note", None)
    assert stored.startswith("enc1:") and "private" not in stored
    assert column.process_result_value(stored, None) == "my private note"
    assert column.process_result_value("legacy plaintext", None) == "legacy plaintext"
    assert column.process_bind_param(None, None) is None
