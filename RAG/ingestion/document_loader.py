from __future__ import annotations

import csv
import html as html_mod
import io
import json
import re
import sys
from pathlib import Path
from typing import List

from langchain_core.documents import Document

from core.config import OCR_DPI, OCR_LANG, REPO_ROOT, SUPPORTED_EXTENSIONS

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class UniversalDocumentLoader:
    """
    Production universal document loader for Aura:
      - PDF (per-page native PyMuPDF + automatic Tesseract OCR fallback on scanned pages)
      - Images (.png, .jpg, .jpeg, .webp, .tif, .tiff, .bmp) via Tesseract OCR
      - DOCX (paragraphs + tables)
      - Markdown, TXT, CSV, JSON, HTML
    """

    SUPPORTED_FORMATS = SUPPORTED_EXTENSIONS

    def load(self, file_path: str, workspace_path: str | None = None) -> List[Document]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        if not path.is_file():
            raise ValueError(f"Path is not a file: {path}")

        extension = path.suffix.lower()
        kind = self.SUPPORTED_FORMATS.get(extension)
        if not kind:
            supported = ", ".join(sorted(self.SUPPORTED_FORMATS.keys()))
            raise ValueError(f"Unsupported file format: {extension}. Supported: {supported}")

        if kind == "pdf":
            docs = self._load_pdf(path)
        elif kind == "image":
            docs = self._load_image(path)
        elif kind == "text":
            docs = self._load_text(path)
        elif kind == "markdown":
            docs = self._load_markdown(path)
        elif kind == "docx":
            docs = self._load_docx(path)
        elif kind == "csv":
            docs = self._load_csv(path)
        elif kind == "json":
            docs = self._load_json(path)
        elif kind == "html":
            docs = self._load_html(path)
        else:
            raise ValueError(f"Unsupported file format: {extension}")

        return self._normalize(docs, path)

    def _load_pdf(self, path: Path) -> List[Document]:
        docs: List[Document] = []
        last_error: str | None = None

        # Primary: PyMuPDF per-page with automatic Tesseract OCR fallback
        try:
            from OCR.ocr import PDFOCR, resolve_tesseract_cmd

            ocr = PDFOCR(language=OCR_LANG, dpi=OCR_DPI, min_text_chars=40)
            pages = ocr.process(path)
            for page_data in pages:
                text = (page_data.get("text") or "").strip()
                if not text:
                    continue
                method = page_data.get("method", "native")
                docs.append(
                    Document(
                        page_content=text,
                        metadata={
                            "source": str(path),
                            "page": int(page_data["page"]),
                            "source_type": "ocr" if method == "ocr" else "pdf",
                            "ocr_used": method == "ocr",
                        },
                    )
                )
            if docs:
                return docs
            if pages and not resolve_tesseract_cmd():
                last_error = (
                    f"'{path.name}' appears to be a scanned/image PDF and Tesseract OCR "
                    "is not installed on this server."
                )
            elif pages:
                last_error = f"'{path.name}' contains no readable text even after OCR."
        except ImportError as exc:
            last_error = f"PyMuPDF is not installed ({exc})."
        except Exception as exc:
            last_error = f"PDF extraction error: {exc}"

        # Secondary fallback: pypdf native text layer
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            for idx, page in enumerate(reader.pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    docs.append(
                        Document(
                            page_content=text,
                            metadata={
                                "source": str(path),
                                "page": idx,
                                "source_type": "pdf",
                                "ocr_used": False,
                            },
                        )
                    )
            if docs:
                return docs
        except ImportError:
            pass
        except Exception as exc:
            last_error = last_error or f"pypdf error: {exc}"

        raise ValueError(
            last_error
            or f"Could not extract text from '{path.name}'. Ensure PyMuPDF and Tesseract OCR are installed."
        )

    def _load_image(self, path: Path) -> List[Document]:
        from OCR.ocr import ocr_image_file

        text = ocr_image_file(path, language=OCR_LANG)
        if not text:
            raise ValueError(f"OCR found no readable text in image '{path.name}'.")
        return [
            Document(
                page_content=text,
                metadata={
                    "source": str(path),
                    "page": 1,
                    "source_type": "ocr",
                    "ocr_used": True,
                },
            )
        ]

    def _load_text(self, path: Path) -> List[Document]:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not text:
            raise ValueError("The text file is empty.")
        return [
            Document(
                page_content=text,
                metadata={"source": str(path), "page": 1, "source_type": "text"},
            )
        ]

    def _load_markdown(self, path: Path) -> List[Document]:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not text:
            raise ValueError("The markdown file is empty.")
        return [
            Document(
                page_content=text,
                metadata={"source": str(path), "page": 1, "source_type": "markdown"},
            )
        ]

    def _load_docx(self, path: Path) -> List[Document]:
        try:
            import docx

            document = docx.Document(str(path))
            parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_txt:
                        parts.append(row_txt)
            text = "\n\n".join(parts).strip()
        except ImportError:
            try:
                import docx2txt

                text = (docx2txt.process(str(path)) or "").strip()
            except ImportError as exc:
                raise ValueError("python-docx is required to parse .docx files.") from exc

        if not text:
            raise ValueError("The DOCX file contains no extractable text.")
        return [
            Document(
                page_content=text,
                metadata={"source": str(path), "page": 1, "source_type": "docx"},
            )
        ]

    def _load_csv(self, path: Path) -> List[Document]:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        reader = csv.reader(io.StringIO(raw))
        rows = list(reader)
        if not rows:
            raise ValueError("The CSV file is empty.")
        headers = rows[0]
        lines = [" | ".join(headers)]
        for row in rows[1:]:
            pairs = [
                f"{headers[i]}: {val}" if i < len(headers) and headers[i] else val
                for i, val in enumerate(row)
                if val.strip()
            ]
            if pairs:
                lines.append(" · ".join(pairs))
        return [
            Document(
                page_content="\n".join(lines),
                metadata={"source": str(path), "page": 1, "source_type": "csv"},
            )
        ]

    def _load_json(self, path: Path) -> List[Document]:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        formatted = json.dumps(data, indent=2, ensure_ascii=False)
        return [
            Document(
                page_content=formatted,
                metadata={"source": str(path), "page": 1, "source_type": "json"},
            )
        ]

    def _load_html(self, path: Path) -> List[Document]:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
        cleaned = re.sub(r"<br\s*/?>|</p>|</div>|</h[1-6]>|</li>", "\n", cleaned, flags=re.I)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = html_mod.unescape(cleaned)
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        if not cleaned:
            raise ValueError("No readable text found in HTML file.")
        return [
            Document(
                page_content=cleaned,
                metadata={"source": str(path), "page": 1, "source_type": "html"},
            )
        ]

    def _normalize(self, documents: List[Document], path: Path) -> List[Document]:
        normalized: List[Document] = []
        for index, doc in enumerate(documents):
            text = (doc.page_content or "").strip()
            if not text:
                continue
            metadata = dict(doc.metadata or {})
            metadata.setdefault("source", str(path))
            metadata["filename"] = path.name
            metadata["file_type"] = path.suffix.lower()
            metadata.setdefault("document_index", index)
            metadata.setdefault("source_type", "document")
            metadata.setdefault("ocr_used", False)
            normalized.append(Document(page_content=text, metadata=metadata))

        if not normalized:
            raise ValueError(f"No readable text found in {path.name}")
        return normalized

    @classmethod
    def supports(cls, file_path: str) -> bool:
        return Path(file_path).suffix.lower() in cls.SUPPORTED_FORMATS

    @classmethod
    def supported_formats(cls) -> list[str]:
        return list(cls.SUPPORTED_FORMATS.keys())
