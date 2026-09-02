import pytest
from my_notebook.utils.privacy_scan import scan_text_for_privacy, redact_text_for_privacy
from my_notebook.config import Settings
from my_notebook.ai.models import model_manager, Model
from my_notebook.exceptions import ConfigurationError

def test_scan_text_for_privacy():
    # Test safe text
    safe_text = "Chào bạn, đây là một ghi chú bình thường không có thông tin nhạy cảm."
    report = scan_text_for_privacy(safe_text)
    assert report["safe"] is True
    assert len(report["matches"]) == 0

    # Test text containing OpenAI API Key
    unsafe_openai = "Đây là key của tôi: sk-123456789012345678901234567890123456789012345678"
    report = scan_text_for_privacy(unsafe_openai)
    assert report["safe"] is False
    assert any(m["type"] == "OpenAI API Key" for m in report["matches"])

    # Test text containing Google API Key
    unsafe_google = "Google Key: AIzaSy123456789012345678901234567890123"
    report = scan_text_for_privacy(unsafe_google)
    assert report["safe"] is False
    assert any(m["type"] == "Google API Key" for m in report["matches"])

    # Test credential assignment
    unsafe_assignment = "db_password = 'mySuperSecretPassword123'"
    report = scan_text_for_privacy(unsafe_assignment)
    assert report["safe"] is False
    assert any(m["type"] == "Credential Assignment" for m in report["matches"])

    # Test GitHub PAT
    unsafe_github = "My GitHub PAT: ghp_123456789012345678901234567890123456"
    report = scan_text_for_privacy(unsafe_github)
    assert report["safe"] is False
    assert any(m["type"] == "GitHub Personal Access Token" for m in report["matches"])

    # Test AWS Access Key
    unsafe_aws_id = "AWS ID: AKIAIOSFODNN7EXAMPLE"
    report = scan_text_for_privacy(unsafe_aws_id)
    assert report["safe"] is False
    assert any(m["type"] == "AWS Access Key ID" for m in report["matches"])

    # Test AWS Secret Access Key
    unsafe_aws_secret = "AWS Secret: wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    report = scan_text_for_privacy(unsafe_aws_secret)
    assert report["safe"] is False
    assert any(m["type"] == "AWS Secret Access Key" for m in report["matches"])

    # Test JWT Token
    unsafe_jwt = "JWT Token: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    report = scan_text_for_privacy(unsafe_jwt)
    assert report["safe"] is False
    assert any(m["type"] == "JWT Token" for m in report["matches"])

    # Test PEM Private Key
    unsafe_pem = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA0Y...
-----END RSA PRIVATE KEY-----"""
    report = scan_text_for_privacy(unsafe_pem)
    assert report["safe"] is False
    assert any(m["type"] == "PEM Private Key" for m in report["matches"])


def test_redact_text_for_privacy():
    # Test safe text
    safe_text = "Chào bạn, đây là một ghi chú bình thường không có thông tin nhạy cảm."
    assert redact_text_for_privacy(safe_text) == safe_text

    # Test redact OpenAI Key
    unsafe_openai = "Đây là key của tôi: sk-123456789012345678901234567890123456789012345678 và nó rất bí mật."
    redacted = redact_text_for_privacy(unsafe_openai)
    assert "sk-12345678" not in redacted
    assert "[REDACTED_OPENAI_API_KEY]" in redacted

    # Test redact Google Key
    unsafe_google = "Google API Key: AIzaSy123456789012345678901234567890123."
    redacted = redact_text_for_privacy(unsafe_google)
    assert "AIzaSy" not in redacted
    assert "[REDACTED_GOOGLE_API_KEY]" in redacted

    # Test redact assignment
    unsafe_assignment = "Hãy sử dụng password = \"mySecretPassword\" để kết nối."
    redacted = redact_text_for_privacy(unsafe_assignment)
    assert "mySecretPassword" not in redacted
    assert 'password = "[REDACTED_CREDENTIAL]"' in redacted

    # Test redact GitHub PAT
    unsafe_github = "My GitHub PAT: ghp_123456789012345678901234567890123456"
    redacted = redact_text_for_privacy(unsafe_github)
    assert "ghp_" not in redacted
    assert "[REDACTED_GITHUB_PERSONAL_ACCESS_TOKEN]" in redacted

    # Test redact AWS Access Key
    unsafe_aws_id = "AWS ID: AKIAIOSFODNN7EXAMPLE"
    redacted = redact_text_for_privacy(unsafe_aws_id)
    assert "AKIA" not in redacted
    assert "[REDACTED_AWS_ACCESS_KEY_ID]" in redacted

    # Test redact AWS Secret Access Key
    unsafe_aws_secret = "AWS Secret: wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
    redacted = redact_text_for_privacy(unsafe_aws_secret)
    assert "wJalr" not in redacted
    assert "[REDACTED_AWS_SECRET_ACCESS_KEY]" in redacted

    # Test redact JWT Token
    unsafe_jwt = "JWT Token: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    redacted = redact_text_for_privacy(unsafe_jwt)
    assert "eyJhbGci" not in redacted
    assert "[REDACTED_JWT_TOKEN]" in redacted

    # Test redact PEM Private Key
    unsafe_pem = """-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA0Y...
-----END RSA PRIVATE KEY-----"""
    redacted = redact_text_for_privacy(unsafe_pem)
    assert "BEGIN RSA" not in redacted
    assert "[REDACTED_PEM_PRIVATE_KEY]" in redacted


@pytest.mark.asyncio
async def test_allow_external_providers_flag(monkeypatch):
    # Mock Model.get to return a mock cloud model
    class MockModel:
        def __init__(self):
            self.id = "model:mock_openai_model_id"
            self.name = "gpt-4o"
            self.provider = "openai"
            self.type = "language"
            self.credential = None

        async def get_credential_obj(self):
            return None

    async def mock_get(model_id):
        return MockModel()

    monkeypatch.setattr(Model, "get", mock_get)

    # Cloud provider remains blocked while external providers are not opted in.
    with pytest.raises(ConfigurationError) as exc_info:
        await model_manager.get_model("model:mock_openai_model_id")
    assert "disabled by local privacy policy" in str(exc_info.value)
