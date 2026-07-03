"""
ReportGenerator: 分析結果を Markdown レポートに整形する
"""
import logging
import re
from datetime import datetime, timezone

from .models import ReportGenerationError

logger = logging.getLogger(__name__)

# (日本語見出し, 英語見出しの小文字表記) — Requirements 3.1
SECTION_KEYWORDS = (
    ("共通点", "common points"),
    ("相違点", "differences"),
    ("要点", "key takeaways"),
)

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


class ReportGenerator:
    """
    Analyzer の出力を受け取り、Markdown 形式のレポートを生成する。

    内容欠落防止（Requirements 3.4）:
    - 3つの期待見出しが検出できた場合は見出しレベルを ## に正規化して全文を採用
    - 検出できない場合は ## 見出しを補い、分析テキスト全文を無加工で掲載
    - いかなる分岐でも分析テキストの行を破棄しない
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
        body = self._build_body(analysis)
        return f"{metadata_block}\n\n{body}"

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

    def _build_body(self, analysis: str) -> str:
        """3セクション構造を保証しつつ、分析テキストを欠落なく本文化する"""
        normalized_lines: list[str] = []
        found: set[str] = set()

        for line in analysis.splitlines():
            m = _HEADING_RE.match(line)
            if m:
                title = m.group(2).strip()
                for jp, en in SECTION_KEYWORDS:
                    if jp in title or en in title.lower():
                        found.add(jp)
                        line = f"## {title}"
                        break
            normalized_lines.append(line)

        if len(found) == len(SECTION_KEYWORDS):
            return "\n".join(normalized_lines)

        # フォールバック: 見出しを検出できない場合も Property 8（3見出し）と
        # Requirements 3.4（無欠落）の両方を満たす
        logger.warning(
            "分析出力から期待見出しを検出できませんでした（検出済み: %s）。"
            "フォールバック構造で出力します。", sorted(found) or "なし",
        )
        note = "（分析出力から見出しを検出できなかったため、末尾の原文をご参照ください）"
        return (
            f"## 共通点\n\n{note}\n\n"
            f"## 相違点\n\n{note}\n\n"
            f"## 要点\n\n{note}\n\n"
            f"## 分析結果（原文）\n\n{analysis}"
        )
