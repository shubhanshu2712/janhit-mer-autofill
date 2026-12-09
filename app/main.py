"""FastAPI backend for Janhit UP Medical Reimbursement (MER) Automation App."""

from __future__ import annotations

import asyncio
import io
import json
import socket
import uuid
from pathlib import Path
from typing import Any

import segno
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.autofill import AutofillSession, run_autofill_session
from app.checklist import (
    ClaimScenario,
    evaluate_batch_checklist,
    verify_claim_data,
)
from app.config import (
    DATA_DIR,
    DEFAULT_GEMINI_MODEL,
    PREPARED_DOCS_DIR,
    PROFILES_DIR,
    STATIC_DIR,
    UPLOADS_DIR,
    get_settings,
    save_settings,
)
from app.doc_quality import (
    EnhanceMode,
    analyze_clarity_with_gemini,
    analyze_image_clarity,
    enhance_document_image,
    save_enhanced_photo_as_a4_pdf,
)
from app.extractor import classify_documents_for_checklist, extract_claim_from_documents
from app.pdf_tools import prepare_portal_pdf, sanitize_pdf_stem
from app.portal_catalog import (
    DEPENDENT_RELATIONS,
    OFFICE_TYPES,
    OFFICIAL_TEMPLATES,
    PAY_MATRIX_OPTIONS,
    POPULATED_DEPARTMENTS,
    PORTAL_DISEASES,
    TREATMENT_TYPES,
)
from app.portal_inspector import inspect_mer_portal
from app.schemas import DocumentSlot, MERClaimData, UploadedDocInfo

app = FastAPI(title="Janhit UP MER Form Automator", version="1.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

_ACTIVE_SESSIONS: dict[str, AutofillSession] = {}


class SettingsUpdateRequest(BaseModel):
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    janhit_mobile: str | None = None
    janhit_password: str | None = None


class ExtractRequest(BaseModel):
    batch_id: str
    files: list[UploadedDocInfo]
    scenario: ClaimScenario = Field(default_factory=ClaimScenario)
    enforce_mandatory: bool = True


class ChecklistStatusRequest(BaseModel):
    batch_id: str
    scenario: ClaimScenario = Field(default_factory=ClaimScenario)
    files: list[UploadedDocInfo] | None = None


class SegregateRequest(BaseModel):
    batch_id: str
    scenario: ClaimScenario = Field(default_factory=ClaimScenario)
    use_ai: bool = True
    files: list[UploadedDocInfo] | None = None


class FileSlotUpdateRequest(BaseModel):
    slot: DocumentSlot
    scenario: ClaimScenario = Field(default_factory=ClaimScenario)


class AutofillStartRequest(BaseModel):
    claim: MERClaimData


class CameraReprocessRequest(BaseModel):
    batch_id: str
    capture_id: str
    enhance_mode: EnhanceMode = "color_scan"


class CameraAcceptRequest(BaseModel):
    batch_id: str
    capture_id: str
    document_name: str = "Scanned Document"
    enhance_mode: EnhanceMode = "color_scan"
    slot: DocumentSlot = "other_document"


def _mask_secret(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 6:
        return "*" * len(val)
    return f"{val[:3]}...{val[-4:]}"


def _profile_path(profile_id: str) -> Path:
    safe_id = sanitize_pdf_stem(profile_id, fallback="profile")
    return PROFILES_DIR / f"{safe_id}.json"


def _get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def _manifest_path(batch_id: str) -> Path:
    bid = sanitize_pdf_stem(batch_id, fallback="default")
    d = UPLOADS_DIR / bid
    d.mkdir(parents=True, exist_ok=True)
    return d / "batch_manifest.json"


def _read_batch_manifest(batch_id: str) -> list[UploadedDocInfo]:
    mp = _manifest_path(batch_id)
    if not mp.exists():
        return []
    try:
        raw = json.loads(mp.read_text(encoding="utf-8"))
        return [UploadedDocInfo.model_validate(item) for item in raw]
    except Exception:
        return []


def _write_batch_manifest(batch_id: str, items: list[UploadedDocInfo]) -> None:
    mp = _manifest_path(batch_id)
    mp.write_text(json.dumps([i.model_dump() for i in items], indent=2), encoding="utf-8")


def _append_to_batch_manifest(batch_id: str, new_items: list[UploadedDocInfo]) -> list[UploadedDocInfo]:
    existing = _read_batch_manifest(batch_id)
    by_id = {x.doc_id: x for x in existing}
    for item in new_items:
        by_id[item.doc_id] = item
    merged = list(by_id.values())
    _write_batch_manifest(batch_id, merged)
    return merged


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="UI index.html not found")
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/phone", response_class=HTMLResponse)
def phone_scanner_page() -> HTMLResponse:
    phone_file = STATIC_DIR / "phone.html"
    if not phone_file.exists():
        raise HTTPException(status_code=404, detail="Phone scanner UI not found")
    return HTMLResponse(phone_file.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/network-info")
def network_info(batch_id: str = Query(default=""), port: int = Query(default=8765)) -> dict[str, str]:
    lan_ip = _get_lan_ip()
    bid = sanitize_pdf_stem(batch_id, fallback="default") if batch_id else ""
    lan_url = f"http://{lan_ip}:{port}"
    phone_url = f"{lan_url}/phone?batch_id={bid}" if bid else f"{lan_url}/phone"
    qr = segno.make(phone_url)
    svg_buf = io.BytesIO()
    qr.save(svg_buf, kind="svg", scale=5, xmldecl=False)
    return {
        "lan_ip": lan_ip,
        "local_url": f"http://127.0.0.1:{port}",
        "lan_url": lan_url,
        "phone_url": phone_url,
        "qr_svg": svg_buf.getvalue().decode("utf-8"),
    }


@app.get("/api/settings")
def read_settings() -> dict[str, Any]:
    s = get_settings()
    return {
        "has_gemini_api_key": bool(s["gemini_api_key"]),
        "gemini_api_key_masked": _mask_secret(s["gemini_api_key"]),
        "gemini_model": s["gemini_model"] or DEFAULT_GEMINI_MODEL,
        "janhit_mobile": s["janhit_mobile"],
        "has_janhit_password": bool(s["janhit_password"]),
    }


@app.post("/api/settings")
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    save_settings(
        gemini_api_key=req.gemini_api_key,
        gemini_model=req.gemini_model,
        janhit_mobile=req.janhit_mobile,
        janhit_password=req.janhit_password,
    )
    return read_settings()


@app.get("/api/catalog")
def get_catalog() -> dict[str, Any]:
    return {
        "diseases": PORTAL_DISEASES,
        "departments": list(POPULATED_DEPARTMENTS.values()),
        "pay_matrices": PAY_MATRIX_OPTIONS,
        "office_types": list(OFFICE_TYPES.values()),
        "relations": DEPENDENT_RELATIONS,
        "treatment_types": list(TREATMENT_TYPES.values()),
        "templates": OFFICIAL_TEMPLATES,
    }


@app.get("/api/batch/{batch_id}/files")
def get_batch_files(batch_id: str) -> dict[str, Any]:
    bid = sanitize_pdf_stem(batch_id, fallback="default")
    items = _read_batch_manifest(bid)
    return {"batch_id": bid, "files": [i.model_dump() for i in items]}


@app.delete("/api/batch/{batch_id}/files/{doc_id}")
def delete_batch_file(batch_id: str, doc_id: str) -> dict[str, Any]:
    bid = sanitize_pdf_stem(batch_id, fallback="default")
    items = [i for i in _read_batch_manifest(bid) if i.doc_id != doc_id]
    _write_batch_manifest(bid, items)
    return {"batch_id": bid, "files": [i.model_dump() for i in items]}


@app.post("/api/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    batch_id: str = Form(default=""),
    slot: DocumentSlot = Form(default="other_document"),
    slot_locked: bool = Form(default=False),
) -> dict[str, Any]:
    bid = sanitize_pdf_stem(batch_id, fallback=uuid.uuid4().hex[:8]) if batch_id else uuid.uuid4().hex[:8]
    batch_dir = UPLOADS_DIR / bid
    batch_dir.mkdir(parents=True, exist_ok=True)

    saved: list[UploadedDocInfo] = []
    for f in files:
        orig_name = Path(f.filename or "document.pdf").name
        ext = Path(orig_name).suffix.lower() or ".pdf"
        safe_name = f"{sanitize_pdf_stem(orig_name)}_{uuid.uuid4().hex[:4]}{ext}"
        dest = batch_dir / safe_name
        content = await f.read()
        dest.write_bytes(content)

        saved.append(
            UploadedDocInfo(
                doc_id=uuid.uuid4().hex[:8],
                original_filename=orig_name,
                original_path=str(dest),
                slot=slot,
                slot_locked=slot_locked or (slot != "other_document"),
                file_size_bytes=len(content),
            )
        )

    all_items = _append_to_batch_manifest(bid, saved)
    return {"batch_id": bid, "files": [item.model_dump() for item in all_items]}


@app.post("/api/camera/analyze")
async def camera_analyze(
    file: UploadFile = File(...),
    batch_id: str = Form(default=""),
    enhance_mode: EnhanceMode = Form(default="color_scan"),
    use_ai_check: bool = Form(default=False),
) -> dict[str, Any]:
    """Analyze a camera-captured document photo for clarity and generate an enhanced preview."""
    bid = sanitize_pdf_stem(batch_id, fallback=uuid.uuid4().hex[:8]) if batch_id else uuid.uuid4().hex[:8]
    cam_dir = UPLOADS_DIR / bid / "__camera_tmp"
    cam_dir.mkdir(parents=True, exist_ok=True)

    capture_id = uuid.uuid4().hex[:10]
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty image uploaded.")

    raw_path = cam_dir / f"{capture_id}_raw.jpg"
    raw_path.write_bytes(raw_bytes)

    clarity = analyze_image_clarity(raw_bytes)
    enhanced_bytes = enhance_document_image(raw_bytes, mode=enhance_mode)
    enh_path = cam_dir / f"{capture_id}_{enhance_mode}.jpg"
    enh_path.write_bytes(enhanced_bytes)

    if use_ai_check:
        s = get_settings()
        if s["gemini_api_key"]:
            try:
                vis = await asyncio.to_thread(
                    analyze_clarity_with_gemini,
                    enhanced_bytes,
                    s["gemini_api_key"],
                    s["gemini_model"],
                )
                clarity.ai_checked = True
                clarity.ai_summary_en = vis.summary_en
                clarity.ai_summary_hi = vis.summary_hi
                if not vis.is_readable or vis.edges_cut_off:
                    clarity.is_clear = False
                    clarity.status = "retake_recommended"
            except Exception as exc:
                clarity.ai_summary_en = f"AI check skipped: {exc}"
                clarity.ai_summary_hi = "AI जांच नहीं हो सकी — कृपया नीचे दी गई जांच देखें।"

    return {
        "batch_id": bid,
        "capture_id": capture_id,
        "enhance_mode": enhance_mode,
        "clarity": clarity.model_dump(),
        "preview_url": f"/api/preview-image?batch_id={bid}&capture_id={capture_id}&mode={enhance_mode}",
    }


@app.post("/api/camera/reprocess")
def camera_reprocess(req: CameraReprocessRequest) -> dict[str, Any]:
    """Switch scan enhancement mode (color_scan / bw_scan / original) on an existing capture."""
    bid = sanitize_pdf_stem(req.batch_id, fallback="default")
    cid = sanitize_pdf_stem(req.capture_id, fallback="cap")
    cam_dir = UPLOADS_DIR / bid / "__camera_tmp"
    raw_path = cam_dir / f"{cid}_raw.jpg"
    if not raw_path.exists():
        raise HTTPException(status_code=404, detail="Captured image not found.")

    enhanced_bytes = enhance_document_image(raw_path.read_bytes(), mode=req.enhance_mode)
    enh_path = cam_dir / f"{cid}_{req.enhance_mode}.jpg"
    enh_path.write_bytes(enhanced_bytes)
    return {
        "batch_id": bid,
        "capture_id": cid,
        "enhance_mode": req.enhance_mode,
        "preview_url": f"/api/preview-image?batch_id={bid}&capture_id={cid}&mode={req.enhance_mode}",
    }


@app.post("/api/camera/accept")
def camera_accept(req: CameraAcceptRequest) -> dict[str, Any]:
    """Format an accepted camera capture into a portal-ready <=5 MB A4 PDF and stage it."""
    bid = sanitize_pdf_stem(req.batch_id, fallback="default")
    cid = sanitize_pdf_stem(req.capture_id, fallback="cap")
    cam_dir = UPLOADS_DIR / bid / "__camera_tmp"
    raw_path = cam_dir / f"{cid}_raw.jpg"
    if not raw_path.exists():
        raise HTTPException(status_code=404, detail="Captured image not found.")

    pdf_dir = PREPARED_DOCS_DIR / bid
    stem = sanitize_pdf_stem(req.document_name, fallback=f"doc_{cid}")
    out_pdf = save_enhanced_photo_as_a4_pdf(
        raw_path.read_bytes(),
        filename_stem=f"{stem}_{cid[:4]}",
        slot_prefix=req.slot,
        enhance_mode=req.enhance_mode,
        output_dir=pdf_dir,
    )

    doc_info = UploadedDocInfo(
        doc_id=cid[:8],
        original_filename=f"{stem}.pdf",
        original_path=str(out_pdf),
        prepared_pdf_path=str(out_pdf),
        slot=req.slot,
        slot_locked=(req.slot != "other_document"),
        custom_name=req.document_name,
        file_size_bytes=out_pdf.stat().st_size,
    )
    all_items = _append_to_batch_manifest(bid, [doc_info])
    return {
        "batch_id": bid,
        "doc": doc_info.model_dump(),
        "files": [i.model_dump() for i in all_items],
    }


@app.get("/api/preview-image")
def preview_image(
    batch_id: str = Query(...),
    capture_id: str = Query(...),
    mode: EnhanceMode = Query(default="color_scan"),
) -> FileResponse:
    bid = sanitize_pdf_stem(batch_id, fallback="default")
    cid = sanitize_pdf_stem(capture_id, fallback="cap")
    target = (UPLOADS_DIR / bid / "__camera_tmp" / f"{cid}_{mode}.jpg").resolve()
    root = UPLOADS_DIR.resolve()
    if not target.is_relative_to(root) or not target.exists():
        raise HTTPException(status_code=404, detail="Preview image not found")
    return FileResponse(target, media_type="image/jpeg")


@app.post("/api/upload-slot")
async def upload_single_slot_file(
    file: UploadFile = File(...),
    slot: DocumentSlot = Form(...),
    batch_id: str = Form(default="manual"),
) -> dict[str, Any]:
    """Upload and immediately normalize a single PDF/image for a specific portal slot."""
    bid = sanitize_pdf_stem(batch_id, fallback="manual")
    batch_dir = UPLOADS_DIR / bid
    batch_dir.mkdir(parents=True, exist_ok=True)

    orig_name = Path(file.filename or f"{slot}.pdf").name
    ext = Path(orig_name).suffix.lower() or ".pdf"
    dest = batch_dir / f"{sanitize_pdf_stem(orig_name)}_{uuid.uuid4().hex[:4]}{ext}"
    dest.write_bytes(await file.read())

    prepared = prepare_portal_pdf(dest, slot_prefix=slot)
    return {
        "slot": slot,
        "original_filename": orig_name,
        "original_path": str(dest),
        "prepared_pdf_path": str(prepared),
        "prepared_filename": prepared.name,
        "file_size_bytes": prepared.stat().st_size,
    }


@app.post("/api/checklist/status")
def checklist_status(req: ChecklistStatusRequest) -> dict[str, Any]:
    files = req.files if req.files is not None else _read_batch_manifest(req.batch_id)
    summary = evaluate_batch_checklist(req.scenario, files)
    return summary.model_dump()


@app.post("/api/checklist/segregate")
async def segregate_checklist_files(req: SegregateRequest) -> dict[str, Any]:
    """Auto-classify unassigned ('other_document') bulk files into mandatory/optional slots."""
    bid = sanitize_pdf_stem(req.batch_id, fallback="default")
    manifest_files = _read_batch_manifest(bid)
    files = manifest_files if manifest_files else (req.files or [])

    s = get_settings()
    updated_files, meta = await asyncio.to_thread(
        classify_documents_for_checklist,
        files,
        s["gemini_api_key"],
        s["gemini_model"],
        req.scenario,
        req.use_ai,
    )
    if manifest_files:
        _write_batch_manifest(bid, updated_files)

    summary = evaluate_batch_checklist(req.scenario, updated_files)
    return {
        "batch_id": bid,
        "method": meta["method"],
        "segregated_count": meta["segregated_count"],
        "multi_doc_warnings": meta["multi_doc_warnings"],
        "files": [f.model_dump() for f in updated_files],
        "checklist": summary.model_dump(),
    }


@app.post("/api/batch/{batch_id}/files/{doc_id}/slot")
def update_batch_file_slot(batch_id: str, doc_id: str, req: FileSlotUpdateRequest) -> dict[str, Any]:
    """Manually assign or correct the document slot for an uploaded batch file."""
    bid = sanitize_pdf_stem(batch_id, fallback="default")
    items = _read_batch_manifest(bid)
    found = False
    for item in items:
        if item.doc_id == doc_id:
            item.slot = req.slot
            item.slot_locked = True
            found = True
            break
    if not found:
        raise HTTPException(status_code=404, detail="Uploaded file not found in batch.")
    _write_batch_manifest(bid, items)
    summary = evaluate_batch_checklist(req.scenario, items)
    return {
        "batch_id": bid,
        "files": [i.model_dump() for i in items],
        "checklist": summary.model_dump(),
    }


@app.post("/api/verify-claim")
def verify_claim_endpoint(claim: MERClaimData) -> dict[str, Any]:
    return verify_claim_data(claim).model_dump()


@app.post("/api/extract")
async def run_extraction(req: ExtractRequest) -> dict[str, Any]:
    s = get_settings()
    if not s["gemini_api_key"]:
        raise HTTPException(
            status_code=400,
            detail="Gemini API key is not configured. Please add your Gemini API key in Settings first.",
        )

    if req.enforce_mandatory:
        summary = evaluate_batch_checklist(req.scenario, req.files)
        if not summary.all_mandatory_completed:
            missing_names = ", ".join(m.en for m in summary.missing_mandatory)
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cannot process yet — {len(summary.missing_mandatory)} mandatory document(s) missing: "
                    f"{missing_names}"
                ),
            )

    try:
        claim = await asyncio.to_thread(
            extract_claim_from_documents,
            req.files,
            s["gemini_api_key"],
            s["gemini_model"],
            req.batch_id,
            req.scenario,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {exc}") from exc

    if not claim.portal_auth.mobile and s["janhit_mobile"]:
        claim.portal_auth.mobile = s["janhit_mobile"]
    if not claim.portal_auth.password and s["janhit_password"]:
        claim.portal_auth.password = s["janhit_password"]

    profile_id = sanitize_pdf_stem(f"{claim.employee.full_name or 'claim'}_{req.batch_id}")
    _profile_path(profile_id).write_text(claim.model_dump_json(indent=2), encoding="utf-8")
    verification = verify_claim_data(claim).model_dump()

    return {"profile_id": profile_id, "claim": claim.model_dump(), "verification": verification}


@app.get("/api/profiles")
def list_profiles() -> dict[str, Any]:
    items = []
    for p in sorted(PROFILES_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items.append(
                {
                    "profile_id": p.stem,
                    "profile_name": data.get("profile_name", p.stem),
                    "employee_name": data.get("employee", {}).get("full_name", ""),
                    "patient_name": data.get("patient", {}).get("patient_name", ""),
                    "bill_count": len(data.get("page2", {}).get("bills", [])),
                }
            )
        except Exception:
            continue
    return {"profiles": items}


@app.get("/api/profiles/{profile_id}")
def get_profile(profile_id: str) -> dict[str, Any]:
    p = _profile_path(profile_id)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Profile not found")
    return {"profile_id": profile_id, "claim": json.loads(p.read_text(encoding="utf-8"))}


@app.put("/api/profiles/{profile_id}")
def save_profile(profile_id: str, claim: MERClaimData) -> dict[str, Any]:
    p = _profile_path(profile_id)
    p.write_text(claim.model_dump_json(indent=2), encoding="utf-8")
    return {"profile_id": profile_id, "saved": True}


@app.post("/api/profiles/blank")
def create_blank_profile() -> dict[str, Any]:
    s = get_settings()
    claim = MERClaimData()
    claim.portal_auth.mobile = s["janhit_mobile"]
    claim.portal_auth.password = s["janhit_password"]
    pid = f"manual_{uuid.uuid4().hex[:6]}"
    _profile_path(pid).write_text(claim.model_dump_json(indent=2), encoding="utf-8")
    return {"profile_id": pid, "claim": claim.model_dump()}


@app.post("/api/inspect-portal")
async def run_portal_inspector() -> dict[str, Any]:
    s = get_settings()
    logs: list[str] = []
    out_path = await inspect_mer_portal(
        mobile=s["janhit_mobile"],
        password=s["janhit_password"],
        log_cb=logs.append,
    )
    return {"snapshot_path": str(out_path), "logs": logs}


@app.post("/api/autofill/start")
async def start_autofill(req: AutofillStartRequest) -> dict[str, Any]:
    s = get_settings()
    claim = req.claim
    if not claim.portal_auth.mobile and s["janhit_mobile"]:
        claim.portal_auth.mobile = s["janhit_mobile"]
    if not claim.portal_auth.password and s["janhit_password"]:
        claim.portal_auth.password = s["janhit_password"]

    session = AutofillSession()
    _ACTIVE_SESSIONS[session.session_id] = session
    session.task = asyncio.create_task(run_autofill_session(claim, session))
    return {"session_id": session.session_id, "status": session.status}


@app.post("/api/autofill/{session_id}/stop")
async def stop_autofill(session_id: str) -> dict[str, Any]:
    session = _ACTIVE_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.stop_requested = True
    session.emit("stopped", "Stop requested by user; closing browser session...", event_type="done")
    return {"session_id": session_id, "stopping": True}


@app.get("/api/autofill/{session_id}/events")
async def autofill_events(session_id: str) -> StreamingResponse:
    session = _ACTIVE_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    q: asyncio.Queue = asyncio.Queue()
    session.listeners.append(q)

    async def event_generator():
        try:
            for msg in list(session.logs):
                payload = json.dumps({"event_type": "log", "status": session.status, "message": msg})
                yield f"data: {payload}\n\n"

            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=20.0)
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'event_type': 'ping', 'status': session.status, 'message': ''})}\n\n"
                    continue
                payload = json.dumps(
                    {
                        "event_type": ev.event_type,
                        "status": ev.status,
                        "message": ev.message,
                    }
                )
                yield f"data: {payload}\n\n"
                if ev.event_type in ("done", "error"):
                    break
        finally:
            if q in session.listeners:
                session.listeners.remove(q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
