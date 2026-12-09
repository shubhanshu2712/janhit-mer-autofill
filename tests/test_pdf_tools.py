from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw

from app.pdf_tools import merge_pdfs, prepare_portal_pdf, sanitize_pdf_stem


def test_sanitize_pdf_stem():
    assert sanitize_pdf_stem("Bill #1 (Pharmacy & Lab)!.pdf") == "Bill_1_Pharmacy_Lab"
    assert sanitize_pdf_stem("   ---   ") == "document"


def test_image_converted_to_clean_pdf(tmp_path: Path):
    img_path = tmp_path / "pharmacy bill & rx.png"
    Image.new("RGB", (400, 300), color=(240, 240, 240)).save(img_path)

    out_pdf = prepare_portal_pdf(img_path, slot_prefix="prescription", output_dir=tmp_path / "out")
    assert out_pdf.exists()
    assert out_pdf.suffix == ".pdf"
    assert out_pdf.name == "prescription_pharmacy_bill_rx.pdf"

    with pymupdf.open(out_pdf) as doc:
        assert doc.page_count == 1


def test_pdf_compression_when_exceeding_limit(tmp_path: Path):
    # Create an uncompressed large scan-style PDF and compress under limit
    big_img = tmp_path / "big.png"
    im = Image.new("RGB", (1800, 2400), color=(250, 248, 240))
    draw = ImageDraw.Draw(im)
    for y in range(60, 2300, 70):
        draw.text((80, y), f"Medical Receipt Item {y} - INR 450.00 - Diagnostics", fill=(20, 20, 20))
    im.save(big_img)

    src_pdf = tmp_path / "big_scan.pdf"
    doc = pymupdf.open()
    for _ in range(3):
        page = doc.new_page(width=1800, height=2400)
        page.insert_image(pymupdf.Rect(0, 0, 1800, 2400), filename=str(big_img))
    doc.save(src_pdf)
    doc.close()

    orig_size = src_pdf.stat().st_size
    assert orig_size > 200_000
    target_limit = orig_size // 2
    compressed = prepare_portal_pdf(
        src_pdf, slot_prefix="bill", output_dir=tmp_path / "out", max_bytes=target_limit
    )
    assert compressed.exists()
    assert compressed.stat().st_size <= target_limit


def test_merge_pdfs(tmp_path: Path):
    p1 = tmp_path / "a.pdf"
    p2 = tmp_path / "b.pdf"
    for p in (p1, p2):
        d = pymupdf.open()
        d.new_page()
        d.save(p)
        d.close()

    merged = merge_pdfs([p1, p2], tmp_path / "merged.pdf")
    with pymupdf.open(merged) as d:
        assert d.page_count == 2
