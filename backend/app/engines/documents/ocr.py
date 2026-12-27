"""Multi-page PDF and image OCR extraction using PyMuPDF and RapidOCR (PaddleOCR ONNX)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

import fitz  # PyMuPDF
from PIL import Image

try:
    from rapidocr_onnxruntime import RapidOCR
except ImportError:  # pragma: no cover
    RapidOCR = None  # type: ignore[assignment]

_RAPID_OCR_INSTANCE: Any = None


class OCRExtractionError(Exception):
    """Raised when a document cannot be parsed or OCR fails."""


@dataclass(frozen=True)
class PageOCRResult:
    page_number: int
    ocr_engine: str
    raw_text: str
    normalized_text: str
    tables: list[list[list[str]]] = field(default_factory=list)
    confidence: float = 0.0


@dataclass(frozen=True)
class DocumentOCRResult:
    ocr_engine: str
    page_count: int
    overall_confidence: float
    combined_text: str
    pages: list[PageOCRResult]


def normalize_ocr_text(text: str) -> str:
    """Normalize whitespace and line breaks while preserving page structure."""
    if not text:
        return ""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned.strip()


def _get_rapid_ocr() -> Any:
    global _RAPID_OCR_INSTANCE
    if RapidOCR is None:
        raise OCRExtractionError("RapidOCR (PaddleOCR ONNX) is not installed.")
    if _RAPID_OCR_INSTANCE is None:
        _RAPID_OCR_INSTANCE = RapidOCR()
    return _RAPID_OCR_INSTANCE


def _ocr_image_path_or_bytes(image_source: str | bytes) -> tuple[str, float, str]:
    """Run RapidOCR on an image path or PNG bytes; returns (raw_text, confidence, engine)."""
    ocr = _get_rapid_ocr()
    result, _elapsed = ocr(image_source)
    if not result:
        return "", 0.0, "rapidocr_paddle_onnx"
    lines: list[str] = []
    confs: list[float] = []
    for item in result:
        # RapidOCR returns [box, text, score]
        if len(item) >= 3:
            text_val = str(item[1]).strip()
            score_val = float(item[2])
            if text_val:
                lines.append(text_val)
                confs.append(max(0.0, min(1.0, score_val)))
    avg_conf = round(sum(confs) / len(confs), 4) if confs else 0.0
    return "\n".join(lines), avg_conf, "rapidocr_paddle_onnx"


def extract_document_ocr(file_path: Path, mime_type: str) -> DocumentOCRResult:
    """
    Extract page-level text, tables, and confidence scores from PDF or image files.
    """
    if not file_path.exists():
        raise OCRExtractionError("Stored document file does not exist.")

    pages_out: list[PageOCRResult] = []

    if mime_type == "application/pdf" or file_path.suffix.lower() == ".pdf":
        try:
            doc = fitz.open(str(file_path))
        except Exception as exc:
            raise OCRExtractionError(f"Unable to open PDF document: {exc}") from exc

        try:
            if doc.page_count == 0:
                raise OCRExtractionError("PDF document has zero pages.")
            for idx in range(doc.page_count):
                page = doc.load_page(idx)
                native_text = (page.get_text("text") or "").strip()
                tables_data: list[list[list[str]]] = []
                try:
                    finder = page.find_tables()
                    for tbl in getattr(finder, "tables", []):
                        extracted = tbl.extract()
                        if extracted:
                            tables_data.append(
                                [
                                    [str(cell or "").strip() for cell in row]
                                    for row in extracted
                                ]
                            )
                except Exception:
                    tables_data = []

                if len(native_text) >= 15:
                    raw = native_text
                    conf = 0.98
                    engine = "pymupdf_text"
                else:
                    pix = page.get_pixmap(dpi=180)
                    raw, conf, engine = _ocr_image_path_or_bytes(pix.tobytes("png"))
                    if not raw and native_text:
                        raw = native_text
                        conf = 0.85
                        engine = "pymupdf_text"

                norm = normalize_ocr_text(raw)
                pages_out.append(
                    PageOCRResult(
                        page_number=idx + 1,
                        ocr_engine=engine,
                        raw_text=raw,
                        normalized_text=norm,
                        tables=tables_data,
                        confidence=round(conf, 4),
                    )
                )
        finally:
            doc.close()

    elif mime_type.startswith("image/") or file_path.suffix.lower() in (
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
    ):
        try:
            with Image.open(file_path) as img:
                img.verify()
        except Exception as exc:
            raise OCRExtractionError(f"Invalid or corrupted image file: {exc}") from exc

        raw, conf, engine = _ocr_image_path_or_bytes(str(file_path))
        norm = normalize_ocr_text(raw)
        pages_out.append(
            PageOCRResult(
                page_number=1,
                ocr_engine=engine,
                raw_text=raw,
                normalized_text=norm,
                tables=[],
                confidence=round(conf, 4),
            )
        )
    else:
        raise OCRExtractionError(f"Unsupported document format for OCR: {mime_type}")

    confs = [p.confidence for p in pages_out if p.normalized_text]
    overall_conf = round(sum(confs) / len(confs), 4) if confs else 0.0
    combined = "\n\n".join(
        f"[Page {p.page_number}]\n{p.normalized_text}"
        for p in pages_out
        if p.normalized_text
    )
    engines_used = sorted({p.ocr_engine for p in pages_out})
    engine_label = "+".join(engines_used) if engines_used else "rapidocr_paddle_onnx"

    return DocumentOCRResult(
        ocr_engine=engine_label,
        page_count=len(pages_out),
        overall_confidence=overall_conf,
        combined_text=combined,
        pages=pages_out,
    )
