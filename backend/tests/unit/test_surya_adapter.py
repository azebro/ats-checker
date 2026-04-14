from __future__ import annotations

import pytest

from ats_checker.core.errors import ParsingError
from ats_checker.core.models import FileFormat
from ats_checker.parsers.surya_adapter import SuryaAdapter

pytestmark = pytest.mark.unit


class TestSuryaAdapterSupports:
    def test_supports_pdf(self) -> None:
        adapter = SuryaAdapter()
        assert adapter.supports(FileFormat.PDF) is True

    def test_supports_image(self) -> None:
        adapter = SuryaAdapter()
        assert adapter.supports(FileFormat.IMAGE) is True

    def test_does_not_support_docx(self) -> None:
        adapter = SuryaAdapter()
        assert adapter.supports(FileFormat.DOCX) is False


class TestEnsurePredictors:
    def test_raises_when_surya_not_installed(self) -> None:
        adapter = SuryaAdapter()
        # Surya optional deps are not installed in unit test env,
        # so _ensure_predictors will raise ImportError
        with pytest.raises(ImportError, match="optional GPU dependency"):
            adapter._ensure_predictors()


class TestRenderPages:
    def test_render_image(self) -> None:
        adapter = SuryaAdapter()
        # Create a tiny valid PNG
        import io

        from PIL import Image

        img = Image.new("RGB", (10, 10), "white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()

        pages = adapter._render_pages(png_bytes, FileFormat.IMAGE)
        assert len(pages) == 1
        assert pages[0].mode == "RGB"

    def test_render_unsupported_format_raises(self) -> None:
        adapter = SuryaAdapter()
        with pytest.raises(ParsingError, match="PDF and image"):
            adapter._render_pages(b"dummy", FileFormat.DOCX)

    def test_render_pdf(self) -> None:
        adapter = SuryaAdapter()
        import pymupdf

        doc = pymupdf.open()
        page = doc.new_page(width=100, height=100)
        page.insert_text((10, 50), "Hello")
        pdf_bytes = doc.tobytes()

        pages = adapter._render_pages(pdf_bytes, FileFormat.PDF)
        assert len(pages) == 1

    def test_render_password_protected_pdf_raises(self) -> None:
        adapter = SuryaAdapter()
        import pymupdf

        doc = pymupdf.open()
        doc.new_page()
        # Encrypt the PDF
        encrypted = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret")

        with pytest.raises(ParsingError, match="Password-protected"):
            adapter._render_pages(encrypted, FileFormat.PDF)


class TestParse:
    def test_parse_raises_without_surya(self) -> None:
        adapter = SuryaAdapter()
        with pytest.raises(ImportError, match="optional GPU dependency"):
            adapter.parse(b"dummy", FileFormat.PDF)
