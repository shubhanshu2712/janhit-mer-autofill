"""Document photo clarity analyzer, auto-enhancer, and A4 PDF scan formatter."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Literal

import numpy as np
import pymupdf
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageStat
from pydantic import BaseModel, Field

from app.config import DEFAULT_GEMINI_MODEL, MAX_PORTAL_PDF_BYTES, PREPARED_DOCS_DIR
from app.pdf_tools import sanitize_pdf_stem

EnhanceMode = Literal["color_scan", "bw_scan", "original"]


class ClarityIssue(BaseModel):
    code: str
    en: str
    hi: str


class ClarityReport(BaseModel):
    is_clear: bool
    status: Literal["clear", "warn", "retake_recommended"]
    width: int
    height: int
    sharpness_score: float
    brightness: float
    contrast: float
    glare_ratio: float
    issues: list[ClarityIssue] = Field(default_factory=list)
    ai_checked: bool = False
    ai_summary_en: str = ""
    ai_summary_hi: str = ""


class VisionClaritySchema(BaseModel):
    is_readable: bool
    edges_cut_off: bool
    summary_en: str
    summary_hi: str


def _open_upright_rgb(image_bytes: bytes) -> Image.Image:
    with Image.open(io.BytesIO(image_bytes)) as raw:
        upright = ImageOps.exif_transpose(raw)
        return upright.convert("RGB")


def analyze_image_clarity(image_bytes: bytes) -> ClarityReport:
    """Analyze sharpness, exposure, contrast, glare, and resolution of a captured doc photo."""
    img = _open_upright_rgb(image_bytes)
    orig_w, orig_h = img.size
    long_edge = max(orig_w, orig_h)
    short_edge = min(orig_w, orig_h)

    # Normalize analysis size while keeping aspect ratio for consistent sharpness threshold
    analysis_img = img.copy()
    if long_edge > 1200:
        analysis_img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)

    gray = analysis_img.convert("L")
    arr = np.asarray(gray, dtype=np.float32)

    # 2D discrete Laplacian variance (center*4 - neighbors)
    center = arr[1:-1, 1:-1]
    lap = (
        4.0 * center
        - arr[:-2, 1:-1]
        - arr[2:, 1:-1]
        - arr[1:-1, :-2]
        - arr[1:-1, 2:]
    )
    sharpness = float(np.var(lap))

    stat = ImageStat.Stat(gray)
    brightness = float(stat.mean[0])
    contrast = float(stat.stddev[0])
    glare_ratio = float(np.mean(arr >= 252.0))
    dark_ratio = float(np.mean(arr <= 25.0))

    issues: list[ClarityIssue] = []

    if long_edge < 800 or short_edge < 500:
        issues.append(
            ClarityIssue(
                code="low_res",
                en="Photo resolution is too low — move closer so the full paper fills the screen.",
                hi="फोटो बहुत छोटी/कम साफ़ है — कैमरा कागज़ के पास लाएं ताकि पूरा पन्ना स्क्रीन में आए।",
            )
        )

    if sharpness < 45.0:
        issues.append(
            ClarityIssue(
                code="blurry",
                en="Photo looks blurry — hold your phone steady, tap on the text to focus, and retake.",
                hi="फोटो धुंधली है — फोन को स्थिर पकड़ें, अक्षरों पर टैप करके फोकस करें और दोबारा फोटो लें।",
            )
        )

    if brightness < 65.0 or dark_ratio > 0.55:
        issues.append(
            ClarityIssue(
                code="too_dark",
                en="Photo is too dark — move to a brighter place or turn on the camera flash.",
                hi="फोटो में बहुत अंधेरा है — अच्छी रोशनी में जाएं या कैमरे की फ्लैश लाइट चालू करें।",
            )
        )

    if brightness > 232.0 or (glare_ratio > 0.42 and contrast < 35.0):
        issues.append(
            ClarityIssue(
                code="glare",
                en="Too much light or flash glare is hiding text — tilt the paper slightly away from direct light.",
                hi="तेज़ रोशनी या फ्लैश की चमक से अक्षर छिप रहे हैं — कागज़ को थोड़ा तिरछा रखकर दोबारा लें।",
            )
        )

    if contrast < 22.0:
        issues.append(
            ClarityIssue(
                code="low_contrast",
                en="Text looks faint — place the white paper on a dark flat table in good daylight.",
                hi="अक्षर बहुत हल्के दिख रहे हैं — सफ़ेद कागज़ को किसी गहरे रंग की मेज़ पर रखकर रोशनी में लें।",
            )
        )

    severe_codes = {"blurry", "too_dark", "low_res"}
    has_severe = any(i.code in severe_codes for i in issues)
    if has_severe or len(issues) >= 2:
        status = "retake_recommended"
        is_clear = False
    elif issues:
        status = "warn"
        is_clear = False
    else:
        status = "clear"
        is_clear = True

    return ClarityReport(
        is_clear=is_clear,
        status=status,
        width=orig_w,
        height=orig_h,
        sharpness_score=round(sharpness, 2),
        brightness=round(brightness, 2),
        contrast=round(contrast, 2),
        glare_ratio=round(glare_ratio, 3),
        issues=issues,
    )


def analyze_clarity_with_gemini(
    image_bytes: bytes,
    api_key: str,
    model_name: str = DEFAULT_GEMINI_MODEL,
) -> VisionClaritySchema:
    """Ask Gemini Vision whether the document photo text/amounts are legible and complete."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = (
        "Inspect this photo of a medical/government document (prescription, medical bill, PPO, or form). "
        "Check: (1) Can you read the names, dates, amounts, and doctor/hospital text clearly? "
        "(2) Are important borders or totals cut off? "
        "Respond with short, simple, elder-friendly advice in both English (summary_en) and Hindi (summary_hi)."
    )
    response = client.models.generate_content(
        model=model_name or DEFAULT_GEMINI_MODEL,
        contents=[prompt, types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=VisionClaritySchema,
            temperature=0.1,
        ),
    )
    return VisionClaritySchema.model_validate(json.loads(response.text or "{}"))


def enhance_document_image(image_bytes: bytes, mode: EnhanceMode = "color_scan") -> bytes:
    """Auto-rotate, enhance contrast/sharpness, and return JPEG bytes ready for portal PDF."""
    img = _open_upright_rgb(image_bytes)

    # Cap absurd camera megapixels (e.g. 12MP+) to crisp ~2200px long edge for fast clean PDFs
    if max(img.size) > 2200:
        img.thumbnail((2200, 2200), Image.Resampling.LANCZOS)

    if mode == "original":
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88, optimize=True)
        return out.getvalue()

    if mode == "bw_scan":
        gray = ImageOps.grayscale(img)
        gray = ImageOps.autocontrast(gray, cutoff=2)
        gray = ImageEnhance.Contrast(gray).enhance(1.55)
        gray = gray.filter(ImageFilter.UnsharpMask(radius=1.4, percent=140, threshold=3))
        out_img = gray.convert("RGB")
    else:
        # color_scan: crisp white-balanced readable scan preserving colored stamps & signatures
        enhanced = ImageOps.autocontrast(img, cutoff=1)
        enhanced = ImageEnhance.Contrast(enhanced).enhance(1.2)
        enhanced = ImageEnhance.Brightness(enhanced).enhance(1.04)
        enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
        out_img = enhanced

    out = io.BytesIO()
    out_img.save(out, format="JPEG", quality=86, optimize=True)
    return out.getvalue()


def save_enhanced_photo_as_a4_pdf(
    image_bytes: bytes,
    filename_stem: str,
    slot_prefix: str = "scan",
    enhance_mode: EnhanceMode = "color_scan",
    output_dir: Path | None = None,
    max_bytes: int = MAX_PORTAL_PDF_BYTES,
) -> Path:
    """Format an enhanced document image onto a clean A4 PDF under 5 MB."""
    enhanced_bytes = enhance_document_image(image_bytes, mode=enhance_mode)
    out_dir = output_dir or PREPARED_DOCS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    safe_prefix = sanitize_pdf_stem(slot_prefix, fallback="scan")
    safe_stem = sanitize_pdf_stem(filename_stem, fallback="document")
    dst = out_dir / f"{safe_prefix}_{safe_stem}.pdf"

    with Image.open(io.BytesIO(enhanced_bytes)) as im:
        w, h = im.size

    # A4 portrait (595 x 842 pt) or landscape (842 x 595 pt) matching image orientation
    page_w, page_h = (842.0, 595.0) if w > h else (595.0, 842.0)
    margin = 18.0
    avail_w = page_w - 2 * margin
    avail_h = page_h - 2 * margin
    scale = min(avail_w / w, avail_h / h)
    draw_w = w * scale
    draw_h = h * scale
    x0 = (page_w - draw_w) / 2.0
    y0 = (page_h - draw_h) / 2.0

    for quality in (86, 72, 58, 45):
        if quality != 86:
            with Image.open(io.BytesIO(enhanced_bytes)) as im:
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=quality, optimize=True)
                img_stream = buf.getvalue()
        else:
            img_stream = enhanced_bytes

        doc = pymupdf.open()
        page = doc.new_page(width=page_w, height=page_h)
        page.insert_image(pymupdf.Rect(x0, y0, x0 + draw_w, y0 + draw_h), stream=img_stream)
        pdf_bytes = doc.tobytes(deflate=True)
        doc.close()

        if len(pdf_bytes) <= max_bytes:
            dst.write_bytes(pdf_bytes)
            return dst

    raise ValueError("Formatted PDF still exceeded the 5 MB portal limit.")
