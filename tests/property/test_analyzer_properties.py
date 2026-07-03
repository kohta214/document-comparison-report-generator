"""
Analyzer プロパティベーステスト（Hypothesis）

Property 5: プロンプトへのドキュメント完全包含
Property 6: プロンプトへの3セクション指示の包含
Property 7: Claude APIエラーコードの網羅的ハンドリング
"""
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.models import ClaudeAPIError, Document


def make_document(text: str, filename: str = "doc.txt") -> Document:
    return Document(filename=filename, text=text, char_count=len(text))


VALID_TEXT = st.text(min_size=1, max_size=200).filter(lambda t: t.strip())


def make_analyzer():
    with patch("anthropic.Anthropic"):
        import os
        os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
        from src.analyzer import Analyzer
        return Analyzer()


# -----------------------------------------------------------------------
# Property 5: プロンプトへのドキュメント完全包含
# Feature: document-comparison-report-generator, Property 5
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(texts=st.lists(VALID_TEXT, min_size=2, max_size=10))
def test_property5_all_documents_in_prompt(texts):
    """任意の有効なドキュメントリストに対し、プロンプトに全テキストが含まれる"""
    analyzer = make_analyzer()
    docs = [make_document(t, f"doc{i}.txt") for i, t in enumerate(texts)]
    prompt = analyzer._build_prompt(docs)
    for doc in docs:
        assert doc.text in prompt, f"プロンプトにドキュメントテキストが含まれていません: {doc.filename}"


# -----------------------------------------------------------------------
# Property 6: プロンプトへの3セクション指示の包含
# Feature: document-comparison-report-generator, Property 6
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(texts=st.lists(VALID_TEXT, min_size=2, max_size=5))
def test_property6_three_sections_in_prompt(texts):
    """任意の有効な入力に対し、プロンプトに3セクションの指示が含まれる"""
    analyzer = make_analyzer()
    docs = [make_document(t, f"doc{i}.txt") for i, t in enumerate(texts)]
    prompt = analyzer._build_prompt(docs)
    assert "共通点" in prompt
    assert "相違点" in prompt
    assert "要点" in prompt


# -----------------------------------------------------------------------
# Property 7: Claude APIエラーコードの網羅的ハンドリング
# Feature: document-comparison-report-generator, Property 7
# -----------------------------------------------------------------------

@settings(max_examples=50)
@given(status_code=st.integers(min_value=400, max_value=599))
def test_property7_non_2xx_raises_claude_api_error(status_code):
    """任意のnon-2xx HTTPステータスコードに対し、ClaudeAPIError がraiseされる"""
    import anthropic as _anthropic

    analyzer = make_analyzer()
    mock_request = MagicMock()
    mock_response = MagicMock()
    mock_response.status_code = status_code

    analyzer._client.messages.create.side_effect = _anthropic.APIStatusError(
        message=f"Error {status_code}",
        response=mock_response,
        body=None,
    )

    docs = [make_document("content A", "a.txt"), make_document("content B", "b.txt")]
    with pytest.raises(ClaudeAPIError):
        analyzer.analyze(docs)
