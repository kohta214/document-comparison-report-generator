"""
InputValidator ユニットテスト
"""
import pytest

from src.models import (
    FileTooLargeError,
    RawFile,
    UnprocessableFileError,
    UnsupportedMediaTypeError,
    ValidationError,
)
from src.validator import (
    MAX_DOCUMENTS,
    MAX_SINGLE_FILE_BYTES,
    MAX_TOTAL_BYTES,
    MIN_DOCUMENTS,
    InputValidator,
)


def make_raw(filename: str = "test.txt", text: str = "hello", mime: str = "text/plain") -> RawFile:
    content = text.encode("utf-8")
    return RawFile(filename=filename, content=content, mime_type=mime, size_bytes=len(content))


@pytest.fixture
def validator():
    return InputValidator()


class TestDocumentCount:
    def test_minimum_count_accepted(self, validator):
        files = [make_raw(f"doc{i}.txt", f"content {i}") for i in range(MIN_DOCUMENTS)]
        result = validator.validate(files)
        assert len(result) == MIN_DOCUMENTS

    def test_maximum_count_accepted(self, validator):
        files = [make_raw(f"doc{i}.txt", f"content {i}") for i in range(MAX_DOCUMENTS)]
        result = validator.validate(files)
        assert len(result) == MAX_DOCUMENTS

    def test_below_minimum_raises(self, validator):
        files = [make_raw("doc.txt", "content")]
        with pytest.raises(ValidationError):
            validator.validate(files)

    def test_above_maximum_raises(self, validator):
        files = [make_raw(f"doc{i}.txt", f"content {i}") for i in range(MAX_DOCUMENTS + 1)]
        with pytest.raises(ValidationError):
            validator.validate(files)


class TestMimeType:
    def test_text_plain_accepted(self, validator):
        files = [make_raw("a.txt", "hello", "text/plain"), make_raw("b.txt", "world", "text/plain")]
        assert len(validator.validate(files)) == 2

    def test_unsupported_mime_raises(self, validator):
        files = [make_raw("a.html", "hello", "text/html"), make_raw("b.txt", "world", "text/plain")]
        with pytest.raises(UnsupportedMediaTypeError):
            validator.validate(files)


class TestFileSize:
    def test_single_file_over_limit_raises(self, validator):
        large_content = b"x" * (MAX_SINGLE_FILE_BYTES + 1)
        files = [
            RawFile("big.txt", large_content, "text/plain", len(large_content)),
            make_raw("small.txt", "content"),
        ]
        with pytest.raises(FileTooLargeError):
            validator.validate(files)

    def test_total_size_over_limit_raises(self, validator):
        chunk = MAX_TOTAL_BYTES // 2 + 1
        files = [
            RawFile(f"f{i}.txt", b"x" * chunk, "text/plain", chunk)
            for i in range(2)
        ]
        with pytest.raises(FileTooLargeError):
            validator.validate(files)


class TestEmptyDocument:
    def test_whitespace_only_raises(self, validator):
        files = [make_raw("blank.txt", "   \n\t"), make_raw("ok.txt", "content")]
        with pytest.raises(ValidationError):
            validator.validate(files)


class TestEncoding:
    def test_non_utf8_raises(self, validator):
        latin1_content = "café".encode("latin-1")
        files = [
            RawFile("latin.txt", latin1_content, "text/plain", len(latin1_content)),
            make_raw("ok.txt", "content"),
        ]
        with pytest.raises(ValidationError):
            validator.validate(files)


class TestTotalChars:
    """ADR-2 / Requirements 1.10: 抽出後テキスト合計文字数の上限"""

    def test_over_char_limit_raises(self, validator):
        from src.constants import MAX_TOTAL_CHARS
        per_doc = MAX_TOTAL_CHARS // 2 + 1
        files = [make_raw(f"doc{i}.txt", "a" * per_doc) for i in range(2)]
        with pytest.raises(FileTooLargeError):
            validator.validate(files)

    def test_at_char_limit_passes(self, validator):
        from src.constants import MAX_TOTAL_CHARS
        per_doc = MAX_TOTAL_CHARS // 2
        files = [make_raw(f"doc{i}.txt", "a" * per_doc) for i in range(2)]
        assert len(validator.validate(files)) == 2


class TestPdfExtraction:
    """Requirements 1.5: テキストを抽出できないPDFは 422"""

    def test_blank_pdf_raises_unprocessable(self, validator):
        import io
        from pypdf import PdfWriter

        buf = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(buf)
        content = buf.getvalue()

        files = [
            RawFile("scan.pdf", content, "application/pdf", len(content)),
            make_raw("ok.txt", "content"),
        ]
        with pytest.raises(UnprocessableFileError):
            validator.validate(files)
