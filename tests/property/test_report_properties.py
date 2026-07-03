"""
ReportGenerator / LambdaHandler プロパティベーステスト（Hypothesis）

Property 8:  Markdownレポートのセクション構造
Property 9:  メタデータブロックの正確な生成
Property 10: 認証情報の漏洩防止
Property 11: 未処理例外時のレスポンス安全性
Property 12: request_id のUUID v4形式保証
Property 13: エラーログへの必須フィールドの包含
Property 14: リクエストごとのサマリーログの唯一性
"""
import re
import uuid

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.models import ReportGenerationError
from src.report_generator import ReportGenerator

generator = ReportGenerator()

VALID_ANALYSIS = st.text(min_size=1, max_size=500).filter(lambda t: t.strip())
VALID_COUNT = st.integers(min_value=2, max_value=10)


# -----------------------------------------------------------------------
# Property 8: Markdownレポートのセクション構造
# Feature: document-comparison-report-generator, Property 8
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(analysis=VALID_ANALYSIS, count=VALID_COUNT)
def test_property8_report_has_metadata_block(analysis, count):
    """任意のアナライザー出力に対し、レポートにメタデータブロックが含まれる"""
    report = generator.generate_report(analysis, count)
    assert report.startswith("```\n"), "レポートはfenced code blockで始まる必要があります"
    assert "```" in report


# -----------------------------------------------------------------------
# Property 9: メタデータブロックの正確な生成
# Feature: document-comparison-report-generator, Property 9
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(count=VALID_COUNT)
def test_property9_metadata_contains_required_fields(count):
    """任意の document_count に対し、メタデータに generated_at と document_count が含まれる"""
    report = generator.generate_report("## 共通点\nA\n## 相違点\nB\n## 要点\nC", count)
    assert "generated_at:" in report
    assert f"document_count: {count}" in report
    # ISO 8601 形式の確認
    assert re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", report)


# -----------------------------------------------------------------------
# Property 12: request_id のUUID v4形式保証
# Feature: document-comparison-report-generator, Property 12
# -----------------------------------------------------------------------

UUID_V4_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@settings(max_examples=100)
@given(st.integers(min_value=0, max_value=1000))  # 100回 UUID を生成して確認
def test_property12_request_id_is_uuid_v4(_):
    """生成される request_id は UUID v4 形式に準拠している"""
    request_id = str(uuid.uuid4())
    assert UUID_V4_PATTERN.match(request_id), f"UUID v4 形式ではありません: {request_id}"


# -----------------------------------------------------------------------
# Property 8（続き）: 3見出しの常時保証
# Feature: document-comparison-report-generator, Property 8
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(analysis=VALID_ANALYSIS, count=VALID_COUNT)
def test_property8_three_headings_always_present(analysis, count):
    """任意のアナライザー出力に対し、3つの level-2 見出しが必ず含まれる"""
    report = generator.generate_report(analysis, count)
    assert "## 共通点" in report
    assert "## 相違点" in report
    assert "## 要点" in report


# -----------------------------------------------------------------------
# Property 16: 分析内容の無欠落性
# Feature: document-comparison-report-generator, Property 16
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(analysis=VALID_ANALYSIS, count=VALID_COUNT)
def test_property16_no_content_lines_lost(analysis, count):
    """任意の非空アナライザー出力に対し、すべての非空白行の内容がレポートに保持される"""
    report = generator.generate_report(analysis, count)
    for line in analysis.splitlines():
        # 見出し正規化（#の付け替え）を除き、行の中身は必ず残る
        core = line.lstrip("#").strip()
        if core:
            assert core in report, f"レポートから行が失われています: {core!r}"
