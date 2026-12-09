import io
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

import app.main as main_mod
import app.pdf_tools as pdf_tools_mod


def test_health_and_ui():
    client = TestClient(main_mod.app)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

    ui = client.get("/")
    assert ui.status_code == 200
    assert "Medical Reimbursement Helper" in ui.text

    phone = client.get("/phone?batch_id=test123")
    assert phone.status_code == 200
    assert "Phone Document Camera" in phone.text


def test_network_info_and_qr():
    client = TestClient(main_mod.app)
    r = client.get("/api/network-info?batch_id=abc123")
    assert r.status_code == 200
    data = r.json()
    assert "/phone?batch_id=abc123" in data["phone_url"]
    assert "<svg" in data["qr_svg"]


def test_catalog_endpoint():
    client = TestClient(main_mod.app)
    r = client.get("/api/catalog")
    assert r.status_code == 200
    data = r.json()
    assert len(data["diseases"]) == 122
    assert "appendix_a" in data["templates"]


def test_camera_analyze_reprocess_accept_and_batch_sync(tmp_path: Path, monkeypatch):
    uploads = tmp_path / "uploads"
    prepared = tmp_path / "prepared"
    uploads.mkdir()
    prepared.mkdir()

    monkeypatch.setattr(main_mod, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main_mod, "PREPARED_DOCS_DIR", prepared)

    im = Image.new("RGB", (1000, 1300), color=(248, 248, 245))
    draw = ImageDraw.Draw(im)
    for y in range(80, 1200, 80):
        draw.rectangle([70, y, 930, y + 10], fill=(20, 20, 20))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)

    client = TestClient(main_mod.app)
    res = client.post(
        "/api/camera/analyze",
        files={"file": ("cam.jpg", buf.getvalue(), "image/jpeg")},
        data={"batch_id": "cam_batch", "enhance_mode": "color_scan", "use_ai_check": "false"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["clarity"]["is_clear"] is True
    cid = data["capture_id"]

    # Preview endpoint works
    prev = client.get(data["preview_url"])
    assert prev.status_code == 200
    assert prev.headers["content-type"] == "image/jpeg"

    # Reprocess to bw_scan
    rep = client.post(
        "/api/camera/reprocess",
        json={"batch_id": "cam_batch", "capture_id": cid, "enhance_mode": "bw_scan"},
    )
    assert rep.status_code == 200
    assert "mode=bw_scan" in rep.json()["preview_url"]

    # Accept & convert to A4 PDF
    acc = client.post(
        "/api/camera/accept",
        json={
            "batch_id": "cam_batch",
            "capture_id": cid,
            "document_name": "Doctor Rx",
            "enhance_mode": "bw_scan",
            "slot": "prescription",
        },
    )
    assert acc.status_code == 200
    acc_json = acc.json()
    assert len(acc_json["files"]) == 1
    assert Path(acc_json["doc"]["prepared_pdf_path"]).exists()

    # Batch sync endpoint returns the accepted file
    listed = client.get("/api/batch/cam_batch/files")
    assert listed.status_code == 200
    assert len(listed.json()["files"]) == 1

    # Delete removes it from manifest
    doc_id = acc_json["doc"]["doc_id"]
    deleted = client.delete(f"/api/batch/cam_batch/files/{doc_id}")
    assert deleted.status_code == 200
    assert deleted.json()["files"] == []


def test_upload_and_profile_crud(tmp_path: Path, monkeypatch):
    uploads = tmp_path / "uploads"
    prepared = tmp_path / "prepared"
    profiles = tmp_path / "profiles"
    uploads.mkdir()
    prepared.mkdir()
    profiles.mkdir()

    monkeypatch.setattr(main_mod, "UPLOADS_DIR", uploads)
    monkeypatch.setattr(main_mod, "PROFILES_DIR", profiles)
    monkeypatch.setattr(pdf_tools_mod, "PREPARED_DOCS_DIR", prepared)

    client = TestClient(main_mod.app)
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), color=(200, 220, 240)).save(buf, format="PNG")

    up = client.post(
        "/api/upload",
        files=[("files", ("rx test.png", buf.getvalue(), "image/png"))],
        data={"batch_id": "pytest_batch"},
    )
    assert up.status_code == 200
    up_json = up.json()
    assert up_json["batch_id"] == "pytest_batch"
    assert len(up_json["files"]) == 1

    slot_up = client.post(
        "/api/upload-slot",
        files={"file": ("format1 scan.png", buf.getvalue(), "image/png")},
        data={"slot": "format_1", "batch_id": "pytest_batch"},
    )
    assert slot_up.status_code == 200
    assert slot_up.json()["prepared_filename"].endswith(".pdf")
    assert Path(slot_up.json()["prepared_pdf_path"]).exists()

    blank = client.post("/api/profiles/blank")
    assert blank.status_code == 200
    pid = blank.json()["profile_id"]
    claim = blank.json()["claim"]
    claim["employee"]["full_name"] = "Test Applicant"

    saved = client.put(f"/api/profiles/{pid}", json=claim)
    assert saved.status_code == 200

    loaded = client.get(f"/api/profiles/{pid}")
    assert loaded.status_code == 200
    assert loaded.json()["claim"]["employee"]["full_name"] == "Test Applicant"
