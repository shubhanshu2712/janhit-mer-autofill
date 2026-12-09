"""PDF and image preparation utilities for Janhit UP MER portal constraints."""

from __future__ import annotations

import re
from pathlib import Path
import pymupdf
from PIL import Image, ImageOps

from app.config import MAX_PORTAL_PDF_BYTES, PREPARED_DOCS_DIR

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def sanitize_pdf_stem(name: str, fallback: str = "document") -> str:
    """Sanitize filename to ASCII alphanumeric and underscores only (portal requirement)."""
    stem = Path(name).stem
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", stem).strip("_")
    if not cleaned:
        cleaned = fallback
    return cleaned[:64]


def _image_to_pdf(image_path: Path, out_pdf: Path) -> None:
    """Auto-orient an image (EXIF) and place it neatly on an A4 PDF page."""
    with Image.open(image_path) as raw:
        rgb = ImageOps.exif_transpose(raw).convert("RGB")
        w, h = rgb.size
        page_w, page_h = (842.0, 595.0) if w > h else (595.0, 842.0)
        margin = 18.0
        scale = min((page_w - 2 * margin) / w, (page_h - 2 * margin) / h)
        draw_w, draw_h = w * scale, h * scale
        x0, y0 = (page_w - draw_w) / 2.0, (page_h - draw_h) / 2.0

        import io
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=88, optimize=True)
        doc = pymupdf.open()
        page = doc.new_page(width=page_w, height=page_h)
        page.insert_image(pymupdf.Rect(x0, y0, x0 + draw_w, y0 + draw_h), stream=buf.getvalue())
        doc.save(out_pdf, deflate=True)
        doc.close()


def _compress_pdf_if_needed(src_pdf: Path, dst_pdf: Path, max_bytes: int = MAX_PORTAL_PDF_BYTES) -> None:
    """Copy src_pdf to dst_pdf, re-sampling pages if file size exceeds max_bytes."""
    raw = src_pdf.read_bytes()
    if len(raw) <= max_bytes:
        # Validate PDF opens cleanly
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.page_count == 0:
                raise ValueError(f"PDF '{src_pdf.name}' has 0 pages.")
        dst_pdf.write_bytes(raw)
        return

    # Try progressive DPI reduction using PyMuPDF rasterization to JPEG-backed PDF
    with pymupdf.open(src_pdf) as src_doc:
        if src_doc.page_count == 0:
            raise ValueError(f"PDF '{src_pdf.name}' has 0 pages.")

        for dpi, quality in ((150, 80), (120, 70), (96, 60), (72, 50), (60, 40)):
            out_doc = pymupdf.open()
            zoom = dpi / 72.0
            mat = pymupdf.Matrix(zoom, zoom)
            for page in src_doc:
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img_bytes = pix.tobytes("jpeg", jpg_quality=quality)
                rect = pymupdf.Rect(0, 0, page.rect.width, page.rect.height)
                out_page = out_doc.new_page(width=rect.width, height=rect.height)
                out_page.insert_image(rect, stream=img_bytes)
            candidate = out_doc.tobytes(deflate=True)
            out_doc.close()
            if len(candidate) <= max_bytes:
                dst_pdf.write_bytes(candidate)
                return

        raise ValueError(
            f"PDF '{src_pdf.name}' ({len(raw) / (1024 * 1024):.2f} MB) could not be compressed under "
            f"{max_bytes / (1024 * 1024):.1f} MB."
        )


def prepare_portal_pdf(
    source_path: str | Path,
    slot_prefix: str = "doc",
    output_dir: Path | None = None,
    max_bytes: int = MAX_PORTAL_PDF_BYTES,
) -> Path:
    """Normalize any uploaded PDF or image into a portal-ready <=5MB clean-named PDF."""
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Source file not found: {src}")

    out_dir = output_dir or PREPARED_DOCS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    safe_prefix = sanitize_pdf_stem(slot_prefix, fallback="doc")
    safe_stem = sanitize_pdf_stem(src.name, fallback="file")
    dst = out_dir / f"{safe_prefix}_{safe_stem}.pdf"

    ext = src.suffix.lower()
    if ext == ".pdf":
        _compress_pdf_if_needed(src, dst, max_bytes=max_bytes)
        return dst

    if ext in IMAGE_EXTENSIONS:
        tmp_pdf = out_dir / f"__tmp_{safe_prefix}_{safe_stem}.pdf"
        try:
            _image_to_pdf(src, tmp_pdf)
            _compress_pdf_if_needed(tmp_pdf, dst, max_bytes=max_bytes)
        finally:
            if tmp_pdf.exists():
                tmp_pdf.unlink()
        return dst

    raise ValueError(f"Unsupported document type '{ext}'. Upload a PDF or image (.png/.jpg/.jpeg/.webp).")


def merge_pdfs(pdf_paths: list[str | Path], output_path: str | Path) -> Path:
    """Merge multiple PDF files in order into one PDF."""
    merged = pymupdf.open()
    try:
        for p in pdf_paths:
            with pymupdf.open(p) as doc:
                merged.insert_pdf(doc)
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        merged.save(out, deflate=True)
        return out
    finally:
        merged.close()


def guess_mime_type(path: str | Path) -> str:
    """Return MIME type for PDF or common image extensions."""
    ext = Path(path).suffix.lower()
    return {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".tif": "image/tiff",
        ".tiff": "image/tiff",
    }.get(ext, "application/octet-stream")
