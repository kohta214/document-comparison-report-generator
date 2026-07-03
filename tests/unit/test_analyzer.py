"""
Analyzer ユニットテスト（Claude API はモック化）
"""
import os
from unittest.mock import MagicMock, patch

import pytest

from src.models import (
    ClaudeAPIError,
    ClaudeEmptyResponseError,
    ClaudeTimeoutError,
    Document,
)


def make_document(i: int) -> Document:
    return Document(filename=f"doc{i}.txt", text=f"ドキュメント{i}の内容です。", char_count=12)


@pytest.fixture
def analyzer(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-dummy")
    monkeypatch.setenv("CLAUDE_MODEL_NAME", "claude-3-5-sonnet-20241022")
    with patch("anthropic.Anthropic"):
        from src.analyzer import Analyzer
        return Analyzer()


class TestAnalyzeSuccess:
    def test_returns_text_on_success(self, analyzer):
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="## 共通点\nA\n## 相違点\nB\n## 要点\nC")]
        analyzer._client.messages.create.return_value = mock_response

        docs = [make_document(i) for i in range(2)]
        result = analyzer.analyze(docs)
        assert "共通点" in result

    def test_default_model_used_when_env_not_set(self, monkeypatch):
        monkeypatch.delenv("CLAUDE_MODEL_NAME", raising=False)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-dummy")
        with patch("anthropic.Anthropic"):
            from src.analyzer import Analyzer, DEFAULT_MODEL
            a = Analyzer()
            assert a._model == DEFAULT_MODEL


class TestAnalyzeErrors:
    def test_timeout_raises(self, analyzer):
        import anthropic as _anthropic
        analyzer._client.messages.create.side_effect = _anthropic.APITimeoutError(request=MagicMock())
        with pytest.raises(ClaudeTimeoutError):
            analyzer.analyze([make_document(i) for i in range(2)])

    def test_empty_response_raises(self, analyzer):
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="")]
        analyzer._client.messages.create.return_value = mock_response
        with pytest.raises(ClaudeEmptyResponseError):
            analyzer.analyze([make_document(i) for i in range(2)])


class TestPromptBuilding:
    def test_prompt_contains_all_document_texts(self, analyzer):
        docs = [make_document(i) for i in range(3)]
        prompt = analyzer._build_prompt(docs)
        for doc in docs:
            assert doc.text in prompt

    def test_prompt_contains_three_section_instructions(self, analyzer):
        docs = [make_document(i) for i in range(2)]
        prompt = analyzer._build_prompt(docs)
        assert "共通点" in prompt
        assert "相違点" in prompt
        assert "要点" in prompt

    def test_documents_wrapped_in_tags(self, analyzer):
        # ADR-4: プロンプトインジェクション緩和のため document タグで区切る
        docs = [make_document(i) for i in range(2)]
        prompt = analyzer._build_prompt(docs)
        assert '<document index="1"' in prompt
        assert '<document index="2"' in prompt
        assert prompt.count("</document>") == 2


def make_status_error(status_code: int):
    """指定ステータスコードの anthropic.APIStatusError を生成する"""
    import anthropic as _anthropic
    err = _anthropic.APIStatusError.__new__(_anthropic.APIStatusError)
    Exception.__init__(err, f"status {status_code}")
    err.status_code = status_code
    return err


def make_ok_response(text: str = "## 共通点\nA\n## 相違点\nB\n## 要点\nC"):
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text=text)]
    return mock_response


class TestRetry:
    """ADR-3 / Requirements 2.10: 一時的エラーに対する限定リトライ"""

    def test_retries_once_on_429_then_succeeds(self, analyzer, monkeypatch):
        monkeypatch.setattr("src.analyzer.time.sleep", lambda s: None)
        analyzer._client.messages.create.side_effect = [
            make_status_error(429),
            make_ok_response(),
        ]
        docs = [make_document(i) for i in range(2)]
        result = analyzer.analyze(docs)
        assert "共通点" in result
        assert analyzer._client.messages.create.call_count == 2

    def test_no_retry_on_non_retryable_4xx(self, analyzer, monkeypatch):
        monkeypatch.setattr("src.analyzer.time.sleep", lambda s: None)
        analyzer._client.messages.create.side_effect = make_status_error(400)
        with pytest.raises(ClaudeAPIError):
            analyzer.analyze([make_document(i) for i in range(2)])
        assert analyzer._client.messages.create.call_count == 1

    def test_no_retry_when_remaining_time_insufficient(self, analyzer, monkeypatch):
        monkeypatch.setattr("src.analyzer.time.sleep", lambda s: None)
        analyzer._client.messages.create.side_effect = make_status_error(429)
        # 残り3秒 < リトライマージン5秒 → リトライせず即座に失敗する
        with pytest.raises(ClaudeAPIError):
            analyzer.analyze(
                [make_document(i) for i in range(2)], remaining_time_ms=3000
            )
        assert analyzer._client.messages.create.call_count == 1

    def test_fails_after_exhausting_retries(self, analyzer, monkeypatch):
        monkeypatch.setattr("src.analyzer.time.sleep", lambda s: None)
        analyzer._client.messages.create.side_effect = make_status_error(503)
        with pytest.raises(ClaudeAPIError):
            analyzer.analyze([make_document(i) for i in range(2)])
        assert analyzer._client.messages.create.call_count == 2  # 初回 + リトライ1回
