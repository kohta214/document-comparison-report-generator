"""
Lambda エントリポイント
"""
import json
import logging
import time
import uuid
from typing import Any

from .analyzer import Analyzer
from .models import AppError, ErrorCode
from .report_generator import ReportGenerator
from .validator import InputValidator, RawFile

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# コンポーネントはコールドスタート時に初期化
_validator = InputValidator()
_analyzer = Analyzer()
_report_generator = ReportGenerator()


def lambda_handler(event: dict, context: Any) -> dict:
    """
    AWS Lambda エントリポイント。

    Args:
        event: API Gateway Proxy 統合イベント
        context: Lambda コンテキストオブジェクト

    Returns:
        dict: API Gateway Proxy レスポンス形式
    """
    request_id = str(uuid.uuid4())
    start_time = time.monotonic()

    logger.info(json.dumps({"request_id": request_id, "message": "リクエスト受信"}))

    try:
        raw_files = _parse_multipart(event, request_id)
        documents = _validator.validate(raw_files)
        analysis = _analyzer.analyze(documents)
        report = _report_generator.generate_report(analysis, len(documents))

        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        logger.info(json.dumps({
            "request_id": request_id,
            "message": "リクエスト完了",
            "document_count": len(documents),
            "processing_time_ms": elapsed_ms,
        }))

        return _ok(request_id, report)

    except AppError as e:
        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        logger.error(json.dumps({
            "request_id": request_id,
            "message": "リクエスト失敗",
            "error_code": e.error_code.value,
            "component": type(e).__module__,
            "processing_time_ms": elapsed_ms,
        }))
        return _error(request_id, e.http_status, e.error_code.value, e.message)

    except Exception as e:
        elapsed_ms = int((time.monotonic() - start_time) * 1000)
        logger.exception(json.dumps({
            "request_id": request_id,
            "message": "予期しないエラー",
            "error_code": ErrorCode.INTERNAL_ERROR.value,
            "processing_time_ms": elapsed_ms,
        }))
        return _error(
            request_id, 500, ErrorCode.INTERNAL_ERROR.value,
            "内部エラーが発生しました。"
        )


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _parse_multipart(event: dict, request_id: str) -> list[RawFile]:
    """
    API Gateway イベントから multipart/form-data をパースして RawFile リストを返す。
    TODO: 実際の multipart パース実装（例: python-multipart ライブラリを使用）
    """
    # スケルトン: 実装はタスク9で行う
    raise NotImplementedError("multipart パースは未実装です。")


def _ok(request_id: str, report: str) -> dict:
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"request_id": request_id, "report": report}, ensure_ascii=False),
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
