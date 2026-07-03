"""
ReportGenerator: 分析結果を Markdown レポートに整形する
"""
import logging
from datetime import datetime, timezone

from .models import ReportGenerationError

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Analyzer の出力を受け取り、Markdown 形式のレポートを生成する。
    """

    def generate_report(self, analysis: str, document_count: int) -> str:
        """
        分析テキストを Markdown レポートに整形して返す。

        Args:
            analysis: Analyzer から受け取ったテキスト
            document_count: 分析したドキュメント数

        Returns:
            str: Markdown 形式のレポート文字列

        Raises:
            ReportGenerationError: analysis が空または None の場合
        """
        if not analysis or not analysis.strip():
            raise ReportGenerationError(
                "分析結果が空のためレポートを生成できませんでした。"
            )

        metadata_block = self._build_metadata_block(document_count)
        return f"{metadata_block}\n\n{analysis}"

    # ------------------------------------------------------------------
    # private helpers
    # ------------------------------------------------------------------

    def _build_metadata_block(self, document_count: int) -> str:
        """レポート先頭のメタデータ fenced code block を生成する"""
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return (
            "```\n"
            f"generated_at: {generated_at}\n"
            f"document_count: {document_count}\n"
            "```"
        )
