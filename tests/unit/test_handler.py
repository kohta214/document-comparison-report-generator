"""
LambdaHandler ユニットテスト（multipart パース・デッドライン・エラーレスポンス安全性）
"""
import base64
import importlib
import json
import re
import uuid
from unittest.mock import MagicMock

import pytest

UUID_V4_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)

SAMPLE_ANALYSIS = "## 共通点\nA\n## 相違点\nB\n## 要点\nC"
BOUNDARY = "testboundary1234"


@pytest.fixture()
def handler_module(monkeypatch):
    """認証情報を設定したうえで src.handler をロードする"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-dummy")
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "test-function")
    import src.handler as handler
    importlib.reload(handler)
    return handler


def make_part(filename: str, content: bytes, ctype: str) -> bytes:
    return (
        f'--{BOUNDARY}\r\n'
        f'Content-Disposition: form-data; name="files[]"; filename="{filename}"\r\n'
        f'Content-Type: {ctype}\r\n\r\n'
    ).encode("utf-8") + content + b"\r\n"


def make_event(files: list[tuple[str, bytes, str]]) -> dict:
    body = b"".join(make_part(*f) for f in files) + f"--{BOUNDARY}--\r\n".encode()
    return {
        "headers": {"content-type": f"multipart/form-data; boundary={BOUNDARY}"},
        "body": base64.b64encode(body).decode("ascii"),
        "isBase64Encoded": True,
    }


def make_context(remaining_ms: int = 60_000) -> MagicMock:
    context = MagicMock()
    context.get_remaining_time_in_millis.return_value = remaining_ms
    return context


TWO_FILES = [
    ("a.txt", "ドキュメントAの内容".encode("utf-8"), "text/plain"),
    ("b.txt", "ドキュメントBの内容".encode("utf-8"), "text/plain"),
]


class TestSuccessFlow:
    def test_returns_200_with_report(self, handler_module, monkeypatch):
        monkeypatch.setattr(
            handler_module._analyzer, "analyze",
            lambda docs, remaining_time_ms=None: SAMPLE_ANALYSIS,
        )
        result = handler_module.lambda_handler(make_event(TWO_FILES), make_context())
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert "共通点" in body["report"]
        assert UUID_V4_PATTERN.match(body["request_id"])

    def test_analyzer_receives_remaining_time(self, handler_module, monkeypatch):
        captured = {}

        def fake_analyze(docs, remaining_time_ms=None):
            captured["remaining_time_ms"] = remaining_time_ms
            return SAMPLE_ANALYSIS

        monkeypatch.setattr(handler_module._analyzer, "analyze", fake_analyze)
        handler_module.lambda_handler(make_event(TWO_FILES), make_context())
        # ADR-1: 内部デッドライン(28秒)以下の残り時間が渡される
        assert 0 < captured["remaining_time_ms"] <= 28_000


class TestMultipartParsing:
    def test_non_multipart_content_type_returns_400(self, handler_module):
        event = {
            "headers": {"content-type": "application/json"},
            "body": "{}",
            "isBase64Encoded": False,
        }
        result = handler_module.lambda_handler(event, make_context())
        assert result["statusCode"] == 400
        body = json.loads(result["body"])
        assert body["error_code"] == "VALIDATION_ERROR"

    def test_single_file_returns_400(self, handler_module):
        result = handler_module.lambda_handler(
            make_event(TWO_FILES[:1]), make_context()
        )
        assert result["statusCode"] == 400


class TestDeadline:
    def test_deadline_exceeded_returns_504_with_request_id(self, handler_module, monkeypatch):
        monkeypatch.setattr(
            handler_module._analyzer, "analyze",
            lambda docs, remaining_time_ms=None: SAMPLE_ANALYSIS,
        )
        # 残り500ms → 1秒マージンを引くとバジェット0 → バリデーション後に即504
        result = handler_module.lambda_handler(
            make_event(TWO_FILES), make_context(remaining_ms=500)
        )
        assert result["statusCode"] == 504
        body = json.loads(result["body"])
        assert body["error_code"] == "TIMEOUT_ERROR"
        assert UUID_V4_PATTERN.match(body["request_id"])


class TestUnhandledException:
    def test_500_response_is_sanitized(self, handler_module, monkeypatch):
        secret_detail = "/var/task/internal_module.py で秘密の変数 _secret_var が壊れた"

        def boom(docs, remaining_time_ms=None):
            raise RuntimeError(secret_detail)

        monkeypatch.setattr(handler_module._analyzer, "analyze", boom)
        result = handler_module.lambda_handler(make_event(TWO_FILES), make_context())
        assert result["statusCode"] == 500
        body = json.loads(result["body"])
        # Requirements 6.1: request_id は含むが内部情報は含まない
        assert UUID_V4_PATTERN.match(body["request_id"])
        assert secret_detail not in result["body"]
        assert "RuntimeError" not in result["body"]
        assert body["error_code"] == "INTERNAL_ERROR"
