import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFilter

from app.doc_quality import analyze_image_clarity, save_enhanced_photo_as_a4_pdf


def _make_sample_doc_bytes(width=1200, height=1600, bg=(248, 248, 245), fg=(15, 15, 15), blur=0) -> bytes:
    im = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(im)
    for y in range(100, height - 100, 90):
        draw.rectangle([90, y, width - 90, y + 8], fill=fg)
        draw.text((90, y + 18), f"Medical Prescription / Receipt Line {y} - Rs 1400.00", fill=fg)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def test_clear_document_passes_clarity_check():
    raw = _make_sample_doc_bytes()
    rep = analyze_image_clarity(raw)
    assert rep.is_clear is True
    assert rep.status == "clear"
    assert rep.issues == []


def test_blurry_document_flagged_for_retake():
    raw = _make_sample_doc_bytes(blur=6)
    rep = analyze_image_clarity(raw)
    assert rep.is_clear is False
    assert rep.status == "retake_recommended"
    assert any(i.code == "blurry" for i in rep.issues)


def test_dark_document_flagged():
    raw = _make_sample_doc_bytes(bg=(25, 25, 25), fg=(45, 45, 45))
    rep = analyze_image_clarity(raw)
    assert rep.is_clear is False
    assert any(i.code == "too_dark" for i in rep.issues)


def test_low_resolution_flagged():
    raw = _make_sample_doc_bytes(width=320, height=420)
    rep = analyze_image_clarity(raw)
    assert rep.is_clear is False
    assert any(i.code == "low_res" for i in rep.issues)


def test_save_enhanced_photo_as_a4_pdf(tmp_path: Path):
    raw = _make_sample_doc_bytes(width=1200, height=1600)
    pdf_color = save_enhanced_photo_as_a4_pdf(
        raw, filename_stem="Prescription Page 1", slot_prefix="prescription", enhance_mode="color_scan", output_dir=tmp_path
    )
    pdf_bw = save_enhanced_photo_as_a4_pdf(
        raw, filename_stem="Bill #2", slot_prefix="bill_attachment", enhance_mode="bw_scan", output_dir=tmp_path
    )
    assert pdf_color.exists() and pdf_bw.exists()
    with pymupdf.open(pdf_color) as doc:
        assert doc.page_count == 1
        assert abs(doc[0].rect.width - 595.0) < 1.0
        assert abs(doc[0].rect.height - 842.0) < 1.0
