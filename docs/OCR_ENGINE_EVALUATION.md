# TruClaim — OCR Engine Evaluation

**Phase:** 13 (Document Intelligence)

## 1. Candidates Evaluated (Windows 11, Python 3.12)
1. **Tesseract (`pytesseract` + `tesseract.exe`):**
   - `where.exe tesseract` confirmed no native `tesseract.exe` binary installed on the Windows host.
   - Requires external OS-level binary installation outside `pip` and lacks built-in table structure extraction.
2. **PaddleOCR (`paddleocr` / `rapidocr-onnxruntime`) + PyMuPDF (`pymupdf`):**
   - Full `paddlepaddle` + `paddleocr` carries heavy C++/DLL dependencies (>500 MB) on Windows Python 3.12.
   - **`rapidocr-onnxruntime==1.4.4`** packages the official PaddleOCR detection/recognition ONNX models with clean `pip` installation on Windows Python 3.12 and per-line confidence scores.
   - **`pymupdf==2.3`** provides fast native PDF text extraction, `page.find_tables()` table extraction, and high-DPI rasterization for scanned PDFs.

## 2. Selected Stack
- **Primary PDF Engine:** `pymupdf` (`pymupdf_text` for embedded text pages, `page.find_tables()` for tables).
- **Primary Image / Scanned-Page OCR Engine:** `rapidocr-onnxruntime` (`rapidocr_paddle_onnx` PaddleOCR ONNX).
- **Limitations:** Handwritten clinical notes and heavily skewed low-DPI scans can reduce OCR confidence; low-confidence extractions must never trigger autonomous fraud conclusions.
