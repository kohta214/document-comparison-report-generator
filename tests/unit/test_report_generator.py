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
