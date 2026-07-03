"""
InputValidator: リクエストのバリデーションと Document への変換
"""
import logging

from .constants import (
    ALLOWED_MIME_TYPES,
    MAX_DOC_COUNT,
    MAX_FILE_BYTES,
    MAX_TOTAL_BYTES,
    MAX_TOTAL_CHARS,
    MIN_DOC_COUNT,
)
from .models import (
    Document,
    FileTooLargeError,
    RawFile,
    UnprocessableFileError,
    UnsupportedMediaTypeError,
    ValidationError,
)

logger = logging.getLogger(__name__)

# 後方互換エイリアス（テスト・既存コードが参照）
MIN_DOCUMENTS = MIN_DOC_COUNT
MAX_DOCUMENTS = MAX_DOC_COUNT
MAX_SINGLE_FILE_BYTES = MAX_FILE_BYTES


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
            FileTooLargeError: サイズ・合計文字数制限超過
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

        self._check_total_chars(documents)
        return documents

    # ------------------------------------------------------------------
    # private helpers
    # ------------------------------------------------------------------

    def _check_count(self, raw_files: list[RawFile]) -> None:
        n = len(raw_files)
        if n < MIN_DOC_COUNT:
            raise ValidationError(
                f"ドキュメントは {MIN_DOC_COUNT} 件以上必要です（送信件数: {n}）。"
            )
        if n > MAX_DOC_COUNT:
            raise ValidationError(
                f"ドキュメントは {MAX_DOC_COUNT} 件以下にしてください（送信件数: {n}）。"
            )

    def _check_total_size(self, raw_files: list[RawFile]) -> None:
        total = sum(f.size_bytes for f in raw_files)
        if total > MAX_TOTAL_BYTES:
            raise FileTooLargeError(
                f"リクエスト合計サイズが上限（{MAX_TOTAL_BYTES // 1024 // 1024} MB）を超えています。"
            )

    def _check_single_size(self, raw: RawFile) -> None:
        if raw.size_bytes > MAX_FILE_BYTES:
            raise FileTooLargeError(
                f"ファイル '{raw.filename}' のサイズが上限（{MAX_FILE_BYTES // 1024 // 1024} MB）を超えています。"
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
        except Exception as e:
            logger.warning("PDF テキスト抽出に失敗しました: %s", raw.filename)
            raise UnprocessableFileError(
                f"ファイル '{raw.filename}' からテキストを抽出できませんでした。"
            ) from e
        # 抽出結果が空白のみ（スキャン画像PDF等）→ 422（Requirements 1.5）
        if not text.strip():
            raise UnprocessableFileError(
                f"ファイル '{raw.filename}' からテキストを抽出できませんでした"
                "（スキャン画像のみのPDFの可能性があります）。"
            )
        return text

    def _check_not_empty(self, filename: str, text: str) -> None:
        if not text.strip():
            raise ValidationError(
                f"ファイル '{filename}' にテキストが含まれていません（空ファイルまたは空白文字のみ）。"
            )

    def _check_total_chars(self, documents: list[Document]) -> None:
        # ADR-2: バイトサイズ検証を通過しても Claude のコンテキストウィンドウを
        # 超過するリクエストを事前に拒否する（Requirements 1.10）
        total = sum(d.char_count for d in documents)
        if total > MAX_TOTAL_CHARS:
            raise FileTooLargeError(
                f"抽出後テキストの合計文字数（{total:,} 文字）が"
                f"上限（{MAX_TOTAL_CHARS:,} 文字）を超えています。"
            )
