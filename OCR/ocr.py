from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


def resolve_tesseract_cmd() -> str | None:
    """Cross-platform Tesseract binary detection (env, PATH, common Windows/Unix paths)."""
    env_cmd = os.getenv("TESSERACT_CMD")
    if env_cmd and Path(env_cmd).exists():
        return env_cmd

    found = shutil.which("tesseract")
    if found:
        return found

    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
        "/opt/homebrew/bin/tesseract",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def tesseract_version() -> str | None:
    cmd = resolve_tesseract_cmd()
    if not cmd:
        return None
    try:
        out = subprocess.check_output([cmd, "--version"], stderr=subprocess.STDOUT, text=True, timeout=5)
        first = out.splitlines()[0].strip() if out else ""
        return first or cmd
    except Exception:
        return None


def is_ocr_available() -> bool:
    try:
        import pymupdf  # noqa: F401
        import pytesseract  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    return resolve_tesseract_cmd() is not None


def _preprocess_for_ocr(image: Any) -> Any:
    """Enhance contrast, sharpen edges, and upscale small scans for higher OCR accuracy."""
    from PIL import Image, ImageFilter, ImageOps

    img = ImageOps.exif_transpose(image)
    if img.mode not in ("L", "RGB"):
        img = img.convert("RGB")
    img = ImageOps.grayscale(img)
    # Upscale low-resolution screenshots / thumbnails so Tesseract reads small text cleanly
    w, h = img.size
    if max(w, h) < 1400 and w > 0 and h > 0:
        scale = min(2.5, 1600.0 / max(w, h))
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    img = ImageOps.autocontrast(img, cutoff=1)
    img = img.filter(ImageFilter.SHARPEN)
    return img


def ocr_image_file(image_path: str | Path, language: str = "eng") -> str:
    """Extract text directly from an image file (.png, .jpg, .webp, .tiff, .bmp)."""
    cmd = resolve_tesseract_cmd()
    if not cmd:
        raise RuntimeError(
            "Tesseract OCR is not installed or not found on PATH. "
            "Install Tesseract or set TESSERACT_CMD in .env."
        )
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("pytesseract and pillow are required for image OCR.") from exc

    pytesseract.pytesseract.tesseract_cmd = cmd
    with Image.open(image_path) as raw_img:
        processed = _preprocess_for_ocr(raw_img)
        text = pytesseract.image_to_string(processed, lang=language, config="--oem 3 --psm 3")
    return (text or "").strip()


class PDFOCR:
    """Hybrid per-page PDF extractor with automatic Tesseract OCR fallback."""

    def __init__(self, language: str = "eng", dpi: int = 240, min_text_chars: int = 40):
        self.language = language
        self.dpi = max(120, min(int(dpi), 400))
        self.min_text_chars = min_text_chars
        self.tesseract_cmd = resolve_tesseract_cmd()

    def process(
        self,
        pdf_path: str | Path,
        start_page: int = 1,
        end_page: int | None = None,
        force_ocr: bool = False,
    ) -> list[dict[str, Any]]:
        import pymupdf

        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        document = pymupdf.open(pdf_path)
        try:
            total_pages = len(document)
            if total_pages == 0:
                return []
            if start_page < 1:
                raise ValueError("start_page must be >= 1")
            end_page = total_pages if end_page is None else min(end_page, total_pages)
            if start_page > end_page:
                raise ValueError("start_page cannot be greater than end_page")

            results: list[dict[str, Any]] = []
            for page_number in range(start_page, end_page + 1):
                page = document[page_number - 1]
                native_text = (page.get_text("text") or "").strip()

                # Use native text layer only when page genuinely contains enough text
                if not force_ocr and len(native_text) >= self.min_text_chars:
                    results.append(
                        {
                            "page": page_number,
                            "text": native_text,
                            "method": "native",
                        }
                    )
                    continue

                ocr_text = self._ocr_page(page)
                if len(ocr_text) >= len(native_text) and ocr_text:
                    results.append(
                        {
                            "page": page_number,
                            "text": ocr_text,
                            "method": "ocr",
                        }
                    )
                else:
                    results.append(
                        {
                            "page": page_number,
                            "text": native_text,
                            "method": "native",
                        }
                    )
            return results
        finally:
            document.close()

    def _ocr_page(self, page: Any) -> str:
        if not self.tesseract_cmd:
            return ""
        try:
            import pymupdf
            import pytesseract
            from PIL import Image

            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd
            zoom = self.dpi / 72.0
            matrix = pymupdf.Matrix(zoom, zoom)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)
            processed = _preprocess_for_ocr(image)
            text = pytesseract.image_to_string(
                processed,
                lang=self.language,
                config="--oem 3 --psm 3",
            )
            return (text or "").strip()
        except Exception:
            return ""


def save_text(pages: list[dict[str, Any]], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        for page in pages:
            file.write(f"\n\n===== PAGE {page['page']} ({page.get('method', 'native')}) =====\n\n")
            file.write(page["text"])


def save_json(pages: list[dict[str, Any]], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(pages, file, indent=2, ensure_ascii=False)


def save_metadata(pdf_path: str | Path, pages: list[dict[str, Any]], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "source_file": Path(pdf_path).name,
        "start_page": pages[0]["page"] if pages else None,
        "end_page": pages[-1]["page"] if pages else None,
        "pages_processed": len(pages),
        "ocr_pages": sum(1 for p in pages if p.get("method") == "ocr"),
        "total_characters": sum(len(p["text"]) for p in pages),
        "pages_with_text": sum(bool(p["text"].strip()) for p in pages),
    }
    with output_path.open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract text from normal, mixed, or scanned PDFs with per-page OCR fallback."
    )
    parser.add_argument("pdf", help="Path to PDF")
    parser.add_argument("--dpi", type=int, default=240, help="OCR resolution")
    parser.add_argument("--lang", default="eng", help="Tesseract language code")
    parser.add_argument("--start-page", type=int, default=1, help="First page")
    parser.add_argument("--end-page", type=int, default=None, help="Last page")
    parser.add_argument("--force-ocr", action="store_true", help="Force OCR on all pages")
    parser.add_argument("--output-dir", default="output", help="Output directory")
    args = parser.parse_args()

    ocr = PDFOCR(language=args.lang, dpi=args.dpi)
    pages = ocr.process(
        args.pdf,
        start_page=args.start_page,
        end_page=args.end_page,
        force_ocr=args.force_ocr,
    )

    stem = Path(args.pdf).stem
    safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in stem).strip() or "document"
    output_dir = Path(args.output_dir) / safe_name
    output_dir.mkdir(parents=True, exist_ok=True)

    save_text(pages, output_dir / "extracted_text.txt")
    save_json(pages, output_dir / "extracted_pages.json")
    save_metadata(args.pdf, pages, output_dir / "metadata.json")
    print(f"Processed {len(pages)} pages -> {output_dir}")


if __name__ == "__main__":
    main()
