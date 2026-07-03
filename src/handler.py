"""
Lambda エントリポイント
"""
import base64
import email
import json
import logging
import time
import uuid
from typing import Any

from .analyzer import Analyzer
from .constants import HANDLER_DEADLINE_SECONDS
from .credentials import get_credential_manager
from .models import (
    AppError,
    ClaudeAPIError,
    ClaudeEmptyResponseError,
    ClaudeTimeoutError,
    CredentialError,
    DeadlineExceededError,
    ErrorCode,
    FileTooLargeError,
    RawFile,
    ReportGenerationError,
    UnprocessableFileError,
    UnsupportedMediaTypeError,
    ValidationError,
)
from .report_generator import ReportGenerator
from .validator import InputValidator

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# コールドスタート時初期化
# 認証情報が欠落している場合はリクエスト処理前に失敗させる（Requirements 4.3, 4.4）
# ---------------------------------------------------------------------------
get_credential_manager().get_api_key()
get_credential_manager().validate_aws_credentials()

_validator = InputValidator()
_analyzer = Analyzer()
_report_generator = ReportGenerator()

# エラー種別 → 失敗コンポーネント名（Requirements 6.4 / Property 13）
_COMPONENT_BY_ERROR: dict[type, str] = {
    ValidationError: "InputValidator",
    FileTooLargeError: "InputValidator",
    UnsupportedMediaTypeError: "InputValidator",
    UnprocessableFileError: "InputValidator",
    ClaudeAPIError: "Analyzer",
    ClaudeTimeoutError: "Analyzer",
    ClaudeEmptyResponseError: "Analyzer",
    ReportGenerationError: "ReportGenerator",
    CredentialError: "CredentialManager",
    DeadlineExceededError: "LambdaHandler",
}


def lambda_handler(event: dict, context: Any) -> dict:
    """
    AWS Lambda エントリポイント。
    request_id を生成し、各コンポーネントをオーケストレートする。
    context.get_remaining_time_in_millis() から内部デッドライン（ADR-1）を算出し、
    プラットフォーム強制終了より先に request_id 付き 504 を自ら返す。

    Args:
        event: API Gateway HTTP API (payload v2) Proxy 統合イベント
        context: Lambda コンテキストオブジェクト

    Returns:
        dict: API Gateway Proxy レスポンス形式
    """
    request_id = str(uuid.uuid4())
    start_time = time.monotonic()
    deadline = _compute_deadline(context)

    try:
        raw_files = _parse_multipart(event)
        documents = _validator.validate(raw_files)

        _check_deadline(deadline)
        remaining_ms = int((deadline - time.monotonic()) * 1000)
        analysis = _analyzer.analyze(documents, remaining_time_ms=remaining_ms)

        _check_deadline(deadline)
        report = _report_generator.generate_report(analysis, len(documents))

        _log_summary(
            logging.INFO, request_id,
            outcome="success",
            document_count=len(documents),
            processing_time_ms=_elapsed_ms(start_time),
        )
        return _ok(request_id, report)

    except AppError as e:
        _log_summary(
            logging.ERROR, request_id,
            outcome="failure",
            error_code=e.error_code.value,
            component=_COMPONENT_BY_ERROR.get(type(e), "LambdaHandler"),
            processing_time_ms=_elapsed_ms(start_time),
        )
        return _error(request_id, e.http_status, e.error_code.value, e.message)

    except Exception:
        # スタックトレースは CloudWatch のみに出力し、レスポンスには含めない（Requirements 6.1）
        _log_summary(
            logging.ERROR, request_id,
            outcome="failure",
            error_code=ErrorCode.INTERNAL_ERROR.value,
            component="LambdaHandler",
            processing_time_ms=_elapsed_ms(start_time),
            exc_info=True,
        )
        return _error(
            request_id, 500, ErrorCode.INTERNAL_ERROR.value,
            "内部エラーが発生しました。"
        )


# ---------------------------------------------------------------------------
# タイムバジェット（ADR-1）
# ---------------------------------------------------------------------------

def _compute_deadline(context: Any) -> float:
    """内部デッドライン（monotonic 時刻）を算出する"""
    budget_ms = HANDLER_DEADLINE_SECONDS * 1000
    get_remaining = getattr(context, "get_remaining_time_in_millis", None)
    if callable(get_remaining):
        try:
            # プラットフォーム強制終了に対して 1 秒のマージンを残す
            budget_ms = min(budget_ms, int(get_remaining()) - 1000)
        except Exception:
            pass
    return time.monotonic() + max(budget_ms, 0) / 1000.0


def _check_deadline(deadline: float) -> None:
    if time.monotonic() >= deadline:
        raise DeadlineExceededError(
            "処理時間が上限に達したため、リクエストを中断しました。"
        )


# ---------------------------------------------------------------------------
# リクエストパース
# ---------------------------------------------------------------------------

def _parse_multipart(event: dict) -> list[RawFile]:
    """
    API Gateway HTTP API イベントから multipart/form-data をパースして
    RawFile リストを返す。パースには標準ライブラリ email を使用する。
    """
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    content_type = headers.get("content-type", "")
    if "multipart/form-data" not in content_type:
        raise ValidationError(
            "Content-Type は multipart/form-data である必要があります。"
        )

    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body_bytes = base64.b64decode(body)
    else:
        body_bytes = body.encode("utf-8")

    mime_source = (
        b"Content-Type: " + content_type.encode("utf-8")
        + b"\r\nMIME-Version: 1.0\r\n\r\n" + body_bytes
    )
    msg = email.message_from_bytes(mime_source)
    if not msg.is_multipart():
        raise ValidationError("multipart ボディを解析できませんでした。")

    files: list[RawFile] = []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        filename = part.get_filename() or f"document_{len(files) + 1}"
        files.append(RawFile(
            filename=filename,
            content=payload,
            mime_type=part.get_content_type(),
            size_bytes=len(payload),
        ))

    if not files:
        raise ValidationError("リクエストにファイルが含まれていません。")
    return files


# ---------------------------------------------------------------------------
# ログ・レスポンス整形
# ---------------------------------------------------------------------------

def _elapsed_ms(start_time: float) -> int:
    return int((time.monotonic() - start_time) * 1000)


def _log_summary(
    level: int,
    request_id: str,
    *,
    outcome: str,
    error_code: str | None = None,
    component: str | None = None,
    document_count: int | None = None,
    processing_time_ms: int | None = None,
    exc_info: bool = False,
) -> None:
    """
    リクエストライフサイクルにつき正確に1件出力するサマリーログ（Requirements 6.5）。
    構造化 1 行 JSON で出力する（ADR-5）。
    """
    entry: dict[str, Any] = {
        "summary": True,
        "request_id": request_id,
        "outcome": outcome,
    }
    if error_code is not None:
        entry["error_code"] = error_code
    if component is not None:
        entry["component"] = component
    if document_count is not None:
        entry["document_count"] = document_count
    if processing_time_ms is not None:
        entry["processing_time_ms"] = processing_time_ms
    logger.log(level, json.dumps(entry, ensure_ascii=False), exc_info=exc_info)


def _ok(request_id: str, report: str) -> dict:
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(
            {"request_id": request_id, "report": report}, ensure_ascii=False
        ),
    }


def _error(request_id: str, status: int, error_code: str, message: str) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(
            {"request_id": request_id, "error_code": error_code, "message": message},
            ensure_ascii=False,
        ),
    }
