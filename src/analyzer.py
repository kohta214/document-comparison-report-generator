"""
Analyzer: Claude API を呼び出してドキュメントを比較分析する
"""
import logging
import os

import anthropic

from .credentials import get_credential_manager
from .models import (
    ClaudeAPIError,
    ClaudeEmptyResponseError,
    ClaudeTimeoutError,
    Document,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-3-5-sonnet-20241022"
CLAUDE_TIMEOUT_SECONDS = 60


class Analyzer:
    """
    Claude API を使ってドキュメントの共通点・相違点・要点を分析する。
    """

    def __init__(self) -> None:
        api_key = get_credential_manager().get_api_key()
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = os.environ.get("CLAUDE_MODEL_NAME", DEFAULT_MODEL)

    def analyze(self, documents: list[Document]) -> str:
        """
        ドキュメントリストを Claude API に送り、分析結果テキストを返す。

        Args:
            documents: 検証済みドキュメントリスト（2〜10件）

        Returns:
            str: Claude API からの分析結果テキスト

        Raises:
            ClaudeAPIError: non-2xx レスポンス
            ClaudeTimeoutError: 60 秒タイムアウト
            ClaudeEmptyResponseError: 空・パース不可レスポンス
        """
        prompt = self._build_prompt(documents)
        logger.info("Claude API に分析リクエストを送信します（モデル: %s, ドキュメント数: %d）",
                    self._model, len(documents))

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                timeout=CLAUDE_TIMEOUT_SECONDS,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APITimeoutError as e:
            raise ClaudeTimeoutError(
                f"Claude API がタイムアウトしました（{CLAUDE_TIMEOUT_SECONDS} 秒）。"
            ) from e
        except anthropic.APIStatusError as e:
            raise ClaudeAPIError(
                f"Claude API がエラーを返しました（ステータスコード: {e.status_code}）。"
            ) from e
        except anthropic.APIError as e:
            raise ClaudeAPIError(
                f"Claude API との通信でエラーが発生しました: {type(e).__name__}"
            ) from e

        # レスポンスの検証
        try:
            text = response.content[0].text
        except (IndexError, AttributeError):
            text = ""

        if not text or not text.strip():
            raise ClaudeEmptyResponseError(
                "Claude API からのレスポンスが空またはパースできませんでした。"
            )

        return text

    # ------------------------------------------------------------------
    # private helpers
    # ------------------------------------------------------------------

    def _build_prompt(self, documents: list[Document]) -> str:
        """分析プロンプトを構築する"""
        docs_section = "\n\n".join(
            f"--- ドキュメント {i + 1}: {doc.filename} ---\n{doc.text}"
            for i, doc in enumerate(documents)
        )
        return f"""以下の {len(documents)} 件のドキュメントを読み込み、次の3つのセクションで比較分析してください。

{docs_section}

---

以下の構造で分析結果を出力してください。

## 共通点
各ドキュメントに共通するテーマ・主張・情報を箇条書きで記述してください。

## 相違点
ドキュメント間で異なる視点・主張・情報を比較しながら記述してください。

## 要点
全体を通じた重要なポイントや示唆をまとめてください。
"""
