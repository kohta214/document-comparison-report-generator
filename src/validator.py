"""
InputValidator: リクエストのバリデーションと Document への変換
"""
import logging

from .models import (
    Document,
    FileTooLargeError,
    RawFile,
    UnprocessableFileError,
    UnsupportedMediaTypeError,
    ValidationError,
)

logger = logging.getLogger(__name__)

# 定数
MIN_DOCUMENTS = 2
MAX_DOCUMENTS = 10
MAX_SINGLE_FILE_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_TOTAL_BYTES = 10 * 1024 * 1024         # 10 MB
ALLOWED_MIME_TYPES = {"text/plain", "application/pdf"}


class InputValidator:
    """
    受け取った RawFile リストを検証し、Document リストに変換する。
    """

    def validate(self, raw_files: list[RawFile]) -> list[Document]:
        """
        バリデーションを実行して Document リストを返す。

        Args:
            raw_files: クライアントから受け取った生ファイルリスト

        Returns:
            list[Document]: 検証・変換済みのドキュメントリスト

        Raises:
            ValidationError: 件数・エンコーディング・空ファイル違反
            FileTooLargeError: サイズ制限超過
            UnsupportedMediaTypeError: 非対応MIMEタイプ
            UnprocessableFileError: PDFテキスト抽出不可
        """
        self._check_count(raw_files)
        self._check_total_size(raw_files)

        documents: list[Document] = []
        for raw in raw_files:
            self._check_single_size(raw)
            self._check_mime_type(raw)
            text = self._extract_text(raw)
            self._check_not_empty(raw.filename, text)
            documents.append(Document(
                filename=raw.filename,
                text=text,
                char_count=len(text),
            ))

        return documents

    # ------------------------------------------------------------------
    # private helpers
    # ------------------------------------------------------------------

    def _check_count(self, raw_files: list[RawFile]) -> None:
        n = len(raw_files)
        if n < MIN_DOCUMENTS:
            raise ValidationError(
                f"ドキュメントは {MIN_DOCUMENTS} 件以上必要です（送信件数: {n}）。"
            )
        if n > MAX_DOCUMENTS:
            raise ValidationError(
                f"ドキュメントは {MAX_DOCUMENTS} 件以下にしてください（送信件数: {n}）。"
            )

    def _check_total_size(self, raw_files: list[RawFile]) -> None:
        total = sum(f.size_bytes for f in raw_files)
        if total > MAX_TOTAL_BYTES:
            raise FileTooLargeError(
                f"リクエスト合計サイズが上限（{MAX_TOTAL_BYTES // 1024 // 1024} MB）を超えています。"
            )

    def _check_single_size(self, raw: RawFile) -> None:
        if raw.size_bytes > MAX_SINGLE_FILE_BYTES:
            raise FileTooLargeError(
                f"ファイル '{raw.filename}' のサイズが上限（{MAX_SINGLE_FILE_BYTES // 1024 // 1024} MB）を超えています。"
            )

    def _check_mime_type(self, raw: RawFile) -> None:
        if raw.mime_type not in ALLOWED_MIME_TYPES:
            raise UnsupportedMediaTypeError(
                f"ファイル '{raw.filename}' の形式（{raw.mime_type}）はサポートされていません。"
                f" 対応形式: {', '.join(sorted(ALLOWED_MIME_TYPES))}"
            )

    def _extract_text(self, raw: RawFile) -> str:
        if raw.mime_type == "application/pdf":
            return self._extract_pdf_text(raw)
        # text/plain: UTF-8 デコード
        try:
            return raw.content.decode("utf-8")
        except UnicodeDecodeError:
            raise ValidationError(
                f"ファイル '{raw.filename}' は UTF-8 でエンコードされている必要があります。"
            )

    def _extract_pdf_text(self, raw: RawFile) -> str:
        try:
            import io
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw.content))
            text = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
            return text
        except Exception as e:
            logger.warning("PDF テキスト抽出に失敗しました: %s", raw.filename)
            raise UnprocessableFileError(
                f"ファイル '{raw.filename}' からテキストを抽出できませんでした。"
            ) from e

    def _check_not_empty(self, filename: str, text: str) -> None:
        if not text.strip():
            raise ValidationError(
                f"ファイル '{filename}' にテキストが含まれていません（空ファイルまたは空白文字のみ）。"
            )
