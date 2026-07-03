"""
InputValidator プロパティベーステスト（Hypothesis）

Property 1: バリデーション境界の一貫性
Property 2: サイズ制限の一貫性
Property 3: 非対応MIMEタイプの拒否
Property 4: 空ドキュメントの拒否
"""
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.models import (
    FileTooLargeError,
    RawFile,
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

validator = InputValidator()

VALID_TEXT = st.text(min_size=1, max_size=100).filter(lambda t: t.strip())
VALID_MIME = st.sampled_from(["text/plain"])


def make_raw_from_text(text: str, filename: str = "doc.txt") -> RawFile:
    content = text.encode("utf-8")
    return RawFile(filename=filename, content=content, mime_type="text/plain", size_bytes=len(content))


# -----------------------------------------------------------------------
# Property 1: バリデーション境界の一貫性
# Feature: document-comparison-report-generator, Property 1
# -----------------------------------------------------------------------

@settings(max_examples=100)
@given(n=st.integers(min_value=MIN_DOCUMENTS, max_value=MAX_DOCUMENTS))
def test_property1_valid_count_passes(n):
    """N が 2〜10 の範囲内であればバリデーションを通過する"""
    files = [make_raw_from_text(f"content {i}", f"doc{i}.txt") for i in range(n)]
    result = validator.validate(files)
    assert len(result) == n


@settings(max_examples=100)
@given(n=st.integers(min_value=0, max_value=MIN_DOCUMENTS - 1))
def test_property1_too_few_raises(n):
    """N < 2 であれば ValidationError を返す"""
    files = [make_raw_from_text(f"content {i}", f"doc{i}.txt") for i in range(n)]
    with pytest.raises(ValidationError):
        validator.validate(files)


@settings(max_examples=100)
@given(n=st.integers(min_value=MAX_DOCUMENTS + 1, max_value=MAX_DOCUMENTS + 20))
def test_property1_too_many_raises(n):
    """N > 10 であれば ValidationError を返す"""
    files = [make_raw_from_text(f"content {i}", f"doc{i}.txt") for i in range(n)]
    with pytest.raises(ValidationError):
        validator.validate(files)


# -----------------------------------------------------------------------
# Property 2: サイズ制限の一貫性
# Feature: document-comparison-report-generator, Property 2
# -----------------------------------------------------------------------

@settings(max_examples=50)
@given(extra=st.integers(min_value=1, max_value=1024))
def test_property2_single_file_over_limit_raises(extra):
    """単体ファイルが 5MB 超であれば FileTooLargeError を返す"""
    big = b"x" * (MAX_SINGLE_FILE_BYTES + extra)
    files = [
        RawFile("big.txt", big, "text/plain", len(big)),
        make_raw_from_text("normal content", "normal.txt"),
    ]
    with pytest.raises(FileTooLargeError):
        validator.validate(files)


# -----------------------------------------------------------------------
# Property 3: 非対応MIMEタイプの拒否
# Feature: document-comparison-report-generator, Property 3
# -----------------------------------------------------------------------

UNSUPPORTED_MIMES = st.sampled_from([
    "text/html", "application/json", "image/png", "application/zip", "text/csv"
])


@settings(max_examples=100)
@given(mime=UNSUPPORTED_MIMES)
def test_property3_unsupported_mime_raises(mime):
    """text/plain と application/pdf 以外のMIMEタイプは UnsupportedMediaTypeError を返す"""
    content = b"some content"
    files = [
        RawFile("file.dat", content, mime, len(content)),
        make_raw_from_text("normal content", "normal.txt"),
    ]
    with pytest.raises(UnsupportedMediaTypeError):
        validator.validate(files)


# -----------------------------------------------------------------------
# Property 4: 空ドキュメントの拒否
# Feature: document-comparison-report-generator, Property 4
# -----------------------------------------------------------------------

WHITESPACE_ONLY = st.text(alphabet=st.characters(whitelist_categories=("Zs", "Cc")), min_size=1)


@settings(max_examples=100)
@given(blank=WHITESPACE_ONLY)
def test_property4_whitespace_only_raises(blank):
    """空白文字のみのドキュメントは ValidationError を返す"""
    files = [
        make_raw_from_text(blank, "blank.txt") if blank.strip() == "" else
        RawFile("blank.txt", blank.encode("utf-8", errors="ignore"), "text/plain",
                len(blank.encode("utf-8", errors="ignore"))),
        make_raw_from_text("normal content", "normal.txt"),
    ]
    # ファイルが実際に空白のみの場合のみチェック
    if not blank.strip():
        with pytest.raises(ValidationError):
            validator.validate(files)


# -----------------------------------------------------------------------
# Property 17: 合計文字数上限の一貫性
# Feature: document-comparison-report-generator, Property 17
# -----------------------------------------------------------------------

@settings(max_examples=50, deadline=None)
@given(
    excess=st.integers(min_value=1, max_value=1000),
    n_docs=st.integers(min_value=2, max_value=4),
)
def test_property17_total_chars_over_limit_raises(excess, n_docs):
    """抽出後テキスト合計が 400,000 文字を超える場合 FileTooLargeError (413) を返す"""
    from src.constants import MAX_TOTAL_CHARS

    total = MAX_TOTAL_CHARS + excess
    per_doc = total // n_docs + 1
    files = [make_raw_from_text("a" * per_doc, f"doc{i}.txt") for i in range(n_docs)]
    with pytest.raises(FileTooLargeError):
        validator.validate(files)
