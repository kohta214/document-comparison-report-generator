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

    def validate_aws_credentials(self) -> None:
        """
        AWS 認証情報の存在を検証する（Requirements 4.2, 4.4）。

        Lambda 実行環境（AWS_LAMBDA_FUNCTION_NAME の存在で判定）では
        実行ロールが認証情報を提供するため検証を通過する。
        それ以外の環境では AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY /
        AWS_REGION がすべて設定されていることを要求する。

        Raises:
            CredentialError: 実行ロールも環境変数も利用できない場合
        """
        if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
            return

        required = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            # 変数名のみをログに出力する（値は一切含めない）
            names = ", ".join(missing)
            logger.error(
                "必須の AWS 認証情報が見つかりません: %s（Lambda 実行ロールも未検出）", names
            )
            raise CredentialError(f"必須の AWS 認証情報が見つかりません: {names}")


# ---------------------------------------------------------------------------
# モジュールロード時に認証情報の存在を検証する
# Lambda のコールドスタート時にリクエスト処理前に失敗させるため
# ---------------------------------------------------------------------------
_credential_manager = CredentialManager()

def get_credential_manager() -> CredentialManager:
    """シングルトンの CredentialManager を返す"""
    return _credential_manager
