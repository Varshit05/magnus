from __future__ import annotations

import io
from dataclasses import dataclass
from typing import List

import pypdfium2 as pdfium
from PIL import Image

MAX_PAGES_DEFAULT = 5
MAX_RENDER_WIDTH = 1600


@dataclass
class PdfInspection:
    page_count: int
    metadata: dict
    texts: List[str]
    signals: List[str]


def _normalize_rgb(img: Image.Image, max_width: int = MAX_RENDER_WIDTH) -> Image.Image:
    rgb = img.convert("RGB")
    if rgb.width > max_width:
        ratio = max_width / float(rgb.width)
        new_size = (max_width, max(1, int(round(rgb.height * ratio))))
        rgb = rgb.resize(new_size, Image.Resampling.LANCZOS)
    return rgb


def is_pdf(file_bytes: bytes, filename: str = "") -> bool:
    return filename.lower().endswith(".pdf") or file_bytes.lstrip().startswith(b"%PDF")


def render_pages_to_rgb(
    file_bytes: bytes,
    filename: str = "",
    max_pages: int = MAX_PAGES_DEFAULT,
    scale: float = 2.0,
) -> tuple[List[Image.Image], PdfInspection | None]:
    """Render PDF pages (up to max_pages) or decode an image file into RGB PIL images."""
    if is_pdf(file_bytes, filename):
        pdf = pdfium.PdfDocument(file_bytes)
        try:
            total_pages = len(pdf)
            pages_to_render = min(total_pages, max_pages)
            images: List[Image.Image] = []
            texts: List[str] = []
            for idx in range(pages_to_render):
                page = pdf[idx]
                bitmap = page.render(scale=scale)
                pil_img = bitmap.to_pil()
                images.append(_normalize_rgb(pil_img))
                try:
                    textpage = page.get_textpage()
                    texts.append(textpage.get_text_range() or "")
                except Exception:
                    texts.append("")

            metadata: dict = {}
            signals: List[str] = []
            try:
                raw_meta = pdf.get_metadata_dict() or {}
                metadata = {k: str(v) for k, v in raw_meta.items() if v is not None}
            except Exception:
                metadata = {}

            # Lightweight PDF byte-level forensic signals
            eof_count = file_bytes.count(b"%%EOF")
            if eof_count > 1:
                signals.append("pdf_incremental_updates")

            creator = (metadata.get("Creator") or "").lower()
            producer = (metadata.get("Producer") or "").lower()
            suspicious_tools = ("photoshop", "gimp", "canva", "ilovepdf", "sejda", "smallpdf", "inkscape", "foxit")
            if any(t in creator or t in producer for t in suspicious_tools):
                signals.append("pdf_edited_with_graphics_or_editor_tool")

            creation = metadata.get("CreationDate", "")
            mod = metadata.get("ModDate", "")
            if creation and mod and creation != mod:
                signals.append("pdf_modified_after_creation")

            return images, PdfInspection(
                page_count=total_pages,
                metadata=metadata,
                texts=texts,
                signals=signals,
            )
        finally:
            pdf.close()

    with Image.open(io.BytesIO(file_bytes)) as img:
        return [_normalize_rgb(img)], None
