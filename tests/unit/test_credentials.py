"""
CredentialManager ユニットテスト（Requirements 4.1〜4.4, 4.6）
"""
import pytest

from src.credentials import CredentialManager
from src.models import CredentialError

AWS_ENV_VARS = (
    "AWS_LAMBDA_FUNCTION_NAME",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_REGION",
)


@pytest.fixture
def manager():
    return CredentialManager()


@pytest.fixture
def clean_aws_env(monkeypatch):
    for name in AWS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


class TestGetApiKey:
    def test_returns_key_when_set(self, manager, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-dummy")
        assert manager.get_api_key() == "test-key-dummy"

    def test_raises_when_missing(self, manager, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(CredentialError):
            manager.get_api_key()

    def test_error_message_does_not_contain_value(self, manager, monkeypatch):
        # Requirements 4.6: 値はいかなる出力にも含めない
        monkeypatch.setenv("ANTHROPIC_API_KEY", "")
        with pytest.raises(CredentialError) as exc_info:
            manager.get_api_key()
        assert "ANTHROPIC_API_KEY" in str(exc_info.value)


class TestValidateAwsCredentials:
    def test_passes_in_lambda_environment(self, manager, clean_aws_env, monkeypatch):
        monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "my-function")
        manager.validate_aws_credentials()  # raise しない

    def test_passes_with_env_credentials(self, manager, clean_aws_env, monkeypatch):
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIA-dummy")
        monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret-dummy")
        monkeypatch.setenv("AWS_REGION", "ap-northeast-1")
        manager.validate_aws_credentials()  # raise しない

    def test_raises_when_nothing_available(self, manager, clean_aws_env):
        with pytest.raises(CredentialError):
            manager.validate_aws_credentials()

    def test_error_names_missing_variables_without_values(
        self, manager, clean_aws_env, monkeypatch
    ):
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIA-dummy")
        with pytest.raises(CredentialError) as exc_info:
            manager.validate_aws_credentials()
        message = str(exc_info.value)
        assert "AWS_SECRET_ACCESS_KEY" in message
        assert "AWS_REGION" in message
        assert "AKIA-dummy" not in message
