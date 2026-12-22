from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
import pymupdf

from ingestion.document_loader import UniversalDocumentLoader
from OCR.ocr import is_ocr_available, ocr_image_file


def test_real_ocr_and_scanned_pdf(tmp_path: Path):
    assert is_ocr_available() is True

    # 1. Create a real rasterized image containing text (simulating a scanned page / screenshot)
    img_path = tmp_path / "scanned_page.png"
    img = Image.new("RGB", (1400, 400), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 48)
    except Exception:
        font = ImageFont.load_default()
    draw.text((60, 120), "Aura Scanned Document Test 2026", fill=(0, 0, 0), font=font)
    img.save(img_path)

    # Test direct image OCR via UniversalDocumentLoader
    img_docs = UniversalDocumentLoader().load(str(img_path))
    assert len(img_docs) == 1
    assert img_docs[0].metadata["ocr_used"] is True
    assert "Aura" in img_docs[0].page_content

    # 2. Build a real image-only SCANNED PDF (zero native text layer!)
    pdf_path = tmp_path / "scanned_doc.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=700, height=200)
    page.insert_image(page.rect, filename=str(img_path))
    doc.save(str(pdf_path))
    doc.close()

    # Confirm zero native text layer exists
    verify_doc = pymupdf.open(str(pdf_path))
    assert verify_doc[0].get_text().strip() == ""
    verify_doc.close()

    # Test hybrid PDF OCR extraction end-to-end
    pdf_docs = UniversalDocumentLoader().load(str(pdf_path))
    assert len(pdf_docs) == 1
    assert pdf_docs[0].metadata["ocr_used"] is True
    assert "Scanned" in pdf_docs[0].page_content or "Aura" in pdf_docs[0].page_content
