"""
設計定数（design.md「設計定数」および ADR-1/2/3 参照）
"""

# ドキュメント件数（Requirements 1.2, 1.3）
MIN_DOC_COUNT = 2
MAX_DOC_COUNT = 10

# サイズ上限（Requirements 1.6, 1.9, 1.10）
MAX_FILE_BYTES = 5 * 1024 * 1024        # 5MB / ファイル
MAX_TOTAL_BYTES = 10 * 1024 * 1024      # 10MB / リクエスト
MAX_TOTAL_CHARS = 400_000               # 抽出後テキスト合計文字数（ADR-2）

# タイムバジェット（ADR-1）
# API Gateway 30秒(固定) > Lambda 29秒 > 内部デッドライン 28秒 > Claude 25秒
CLAUDE_TIMEOUT_SECONDS = 25
HANDLER_DEADLINE_SECONDS = 28

# リトライ（ADR-3, Requirements 2.10）
MAX_RETRIES = 1
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 529})
RETRY_BACKOFF_BASE_SECONDS = 0.5
RETRY_TIME_MARGIN_SECONDS = 5.0         # リトライに踏み切るための最低残り秒数

# モデル（Requirements 2.2, 2.3）
DEFAULT_MODEL_NAME = "claude-3-5-sonnet-20241022"

# 受け付ける MIME タイプ（Requirements 1.7）
ALLOWED_MIME_TYPES = frozenset({"text/plain", "application/pdf"})
