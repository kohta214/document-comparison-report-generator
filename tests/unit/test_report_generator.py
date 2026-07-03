"""
ReportGenerator ユニットテスト
"""
import re

import pytest

from src.models import ReportGenerationError
from src.report_generator import ReportGenerator


@pytest.fixture
def generator():
    return ReportGenerator()


SAMPLE_ANALYSIS = "## 共通点\nA\n## 相違点\nB\n## 要点\nC"


class TestGenerateReport:
    def test_report_starts_with_metadata_block(self, generator):
        report = generator.generate_report(SAMPLE_ANALYSIS, 3)
        assert report.startswith("```\n")

    def test_metadata_contains_generated_at(self, generator):
        report = generator.generate_report(SAMPLE_ANALYSIS, 3)
        assert "generated_at:" in report

    def test_metadata_contains_document_count(self, generator):
        report = generator.generate_report(SAMPLE_ANALYSIS, 3)
        assert "document_count: 3" in report

    def test_generated_at_is_iso8601(self, generator):
        report = generator.generate_report(SAMPLE_ANALYSIS, 2)
        # ISO 8601 形式: YYYY-MM-DDTHH:MM:SSZ
        assert re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", report)

    def test_analysis_content_preserved(self, generator):
        report = generator.generate_report(SAMPLE_ANALYSIS, 2)
        assert SAMPLE_ANALYSIS in report


class TestGenerateReportErrors:
    def test_empty_analysis_raises(self, generator):
        with pytest.raises(ReportGenerationError):
            generator.generate_report("", 2)

    def test_none_analysis_raises(self, generator):
        with pytest.raises(ReportGenerationError):
            generator.generate_report(None, 2)

    def test_whitespace_only_analysis_raises(self, generator):
        with pytest.raises(ReportGenerationError):
            generator.generate_report("   \n", 2)


class TestSectionNormalizationAndFallback:
    """Requirements 3.1 / 3.4: 見出し正規化と全文保持フォールバック"""

    def test_level3_headings_normalized_to_level2(self, generator):
        analysis = "### 共通点\nA\n### 相違点\nB\n### 要点\nC"
        report = generator.generate_report(analysis, 2)
        assert "## 共通点" in report
        assert "### 共通点" not in report
        # 本文は失われない
        assert "A" in report and "B" in report and "C" in report

    def test_english_headings_detected(self, generator):
        analysis = "## Common Points\nA\n## Differences\nB\n## Key Takeaways\nC"
        report = generator.generate_report(analysis, 2)
        # 3見出しが揃っているためフォールバックは発動しない
        assert "## 分析結果（原文）" not in report
        assert analysis in report

    def test_fallback_when_headings_missing(self, generator):
        analysis = "見出しのない自由形式の分析テキストです。\n複数行あります。"
        report = generator.generate_report(analysis, 2)
        # Property 8: 3見出しは常に存在する
        assert "## 共通点" in report
        assert "## 相違点" in report
        assert "## 要点" in report
        # Requirements 3.4: 原文が無加工で含まれる
        assert analysis in report

    def test_fallback_when_only_partial_headings(self, generator):
        analysis = "## 共通点\nAのみで相違点と要点の見出しがない"
        report = generator.generate_report(analysis, 2)
        assert "## 相違点" in report
        assert "## 要点" in report
        assert analysis in report
