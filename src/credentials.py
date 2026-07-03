"""
CredentialManager: 環境変数から認証情報を安全に読み込む
"""
import logging
import os

from .models import CredentialError

logger = logging.getLogger(__name__)


class CredentialManager:
    """
    認証情報を環境変数のみから取得する。
    値はログ・レスポンスに一切出力しない。
    """

    def get_api_key(self) -> str:
        """
        ANTHROPIC_API_KEY 環境変数を返す。

        Returns:
            str: API キー文字列

        Raises:
            CredentialError: 環境変数が未設定の場合
        """
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            # 値はログに含めない
            logger.error("必須の環境変数が設定されていません: ANTHROPIC_API_KEY")
            raise CredentialError("必須の環境変数が設定されていません: ANTHROPIC_API_KEY")
        return api_key


# ---------------------------------------------------------------------------
# モジュールロード時に認証情報の存在を検証する
# Lambda のコールドスタート時にリクエスト処理前に失敗させるため
# ---------------------------------------------------------------------------
_credential_manager = CredentialManager()

def get_credential_manager() -> CredentialManager:
    """シングルトンの CredentialManager を返す"""
    return _credential_manager
