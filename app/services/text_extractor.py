from __future__ import annotations

import io
import mimetypes
from pathlib import Path

from app.models import OCRResult

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None

try:
    import pytesseract
    from pytesseract import Output
except ImportError:  # pragma: no cover
    pytesseract = None
    Output = None


class TextExtractor:
    def __init__(self, enable_image_ocr: bool = True, tesseract_cmd: str | None = None) -> None:
        self.enable_image_ocr = enable_image_ocr
        if pytesseract and tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    def extract(self, path: Path | str, content: bytes, content_type: str | None = None) -> OCRResult:
        if isinstance(path, str):
            path = Path(path)
        resolved_type = content_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        suffix = path.suffix.lower()
        if suffix == ".txt" or resolved_type == "text/plain":
            return OCRResult(text=content.decode("utf-8", errors="ignore"), source="plain-text")
        if suffix == ".pdf" or resolved_type == "application/pdf":
            return self._extract_pdf(content)
        if suffix in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}:
            return self._extract_image(content)
        raise ValueError("Unsupported file type. Use PDF, TXT, or a common image format.")

    def _extract_pdf(self, content: bytes) -> OCRResult:
        if PdfReader is None:
            raise RuntimeError("PDF support is unavailable because pypdf is not installed.")

        reader = PdfReader(io.BytesIO(content))
        pages = []
        warnings: list[str] = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                warnings.append(
                    f"Page {index} did not expose selectable text. Image-based PDFs need an OCR pass."
                )
            pages.append(text)
        combined = "\n\n".join(section for section in pages if section)
        if not combined:
            raise RuntimeError("No extractable text found in the PDF.")
        return OCRResult(text=combined, source="pdf-text", warnings=warnings)

    def _extract_image(self, content: bytes) -> OCRResult:
        if not self.enable_image_ocr:
            raise RuntimeError("Image OCR is disabled in the current configuration.")
        if Image is None or pytesseract is None:
            raise RuntimeError(
                "Image OCR needs Pillow and pytesseract installed in the environment."
            )

        image = Image.open(io.BytesIO(content))
        if Output is not None:
            data = pytesseract.image_to_data(image, output_type=Output.DICT)
            blocks = []
            for i in range(len(data["text"])):
                text_val = data["text"][i].strip()
                if not text_val:
                    continue
                blocks.append(
                    {
                        "text": text_val,
                        "x": data["left"][i],
                        "y": data["top"][i],
                        "width": data["width"][i],
                        "height": data["height"][i],
                    }
                )
            full_text = pytesseract.image_to_string(image)
            return OCRResult(text=full_text, source="tesseract", blocks=blocks)

        text = pytesseract.image_to_string(image)
        if not text.strip():
            raise RuntimeError("OCR finished but no readable text was detected in the image.")
        return OCRResult(text=text, source="tesseract")
