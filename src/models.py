"""
データモデルとカスタム例外クラスの定義
"""
from dataclasses import dataclass
from enum import Enum


# ---------------------------------------------------------------------------
# エラーコード列挙
# ---------------------------------------------------------------------------

class ErrorCode(str, Enum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CLAUDE_API_ERROR = "CLAUDE_API_ERROR"
    TIMEOUT_ERROR = "TIMEOUT_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


# ---------------------------------------------------------------------------
# データクラス
# ---------------------------------------------------------------------------

@dataclass
class RawFile:
    """クライアントから受け取った生ファイルデータ"""
    filename: str
    content: bytes
    mime_type: str
    size_bytes: int


@dataclass
class Document:
    """InputValidator が検証・変換済みのドキュメント"""
    filename: str
    text: str       # プレーンテキスト or PDF から抽出したテキスト
    char_count: int


@dataclass
class AnalysisResult:
    """Analyzer が Claude API から受け取った分析結果"""
    raw_text: str


@dataclass
class ErrorResponse:
    """エラーレスポンスの構造"""
    request_id: str     # UUID v4
    error_code: str     # ErrorCode の値
    message: str        # ユーザー向けメッセージ（スタックトレース等は含まない）


# ---------------------------------------------------------------------------
# カスタム例外
# ---------------------------------------------------------------------------

class AppError(Exception):
    """アプリケーション例外の基底クラス"""
    http_status: int = 500
    error_code: ErrorCode = ErrorCode.INTERNAL_ERROR

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """入力バリデーション違反 (400)"""
    http_status = 400
    error_code = ErrorCode.VALIDATION_ERROR


class FileTooLargeError(AppError):
    """ファイルサイズ超過 (413)"""
    http_status = 413
    error_code = ErrorCode.VALIDATION_ERROR


class UnsupportedMediaTypeError(AppError):
    """非対応MIMEタイプ (415)"""
    http_status = 415
    error_code = ErrorCode.VALIDATION_ERROR


class UnprocessableFileError(AppError):
    """PDF テキスト抽出不可 (422)"""
    http_status = 422
    error_code = ErrorCode.VALIDATION_ERROR


class ClaudeAPIError(AppError):
    """Claude API non-2xx エラー (502)"""
    http_status = 502
    error_code = ErrorCode.CLAUDE_API_ERROR


class ClaudeTimeoutError(AppError):
    """Claude API タイムアウト (504)"""
    http_status = 504
    error_code = ErrorCode.TIMEOUT_ERROR


class DeadlineExceededError(AppError):
    """ハンドラ内部デッドライン超過 (504, ADR-1)"""
    http_status = 504
    error_code = ErrorCode.TIMEOUT_ERROR


class ClaudeEmptyResponseError(AppError):
    """Claude API 空・パース不可レスポンス (502)"""
    http_status = 502
    error_code = ErrorCode.CLAUDE_API_ERROR


class ReportGenerationError(AppError):
    """レポート生成失敗 (500)"""
    http_status = 500
    error_code = ErrorCode.INTERNAL_ERROR


class CredentialError(AppError):
    """認証情報未設定 (500)"""
    http_status = 500
    error_code = ErrorCode.INTERNAL_ERROR
