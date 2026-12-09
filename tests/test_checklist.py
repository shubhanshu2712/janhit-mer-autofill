from __future__ import annotations

import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app.checklist import (
    ClaimScenario,
    evaluate_batch_checklist,
    verify_claim_data,
)
from app.extractor import (
    BulkFileClassification,
    ExtractedFileClassification,
    GeminiExtractionPayload,
    apply_bulk_segregation,
    build_claim_data_from_payload,
    classify_documents_for_checklist,
)
from app.main import app
from app.schemas import BillLineItem, MERClaimData, UploadedDocInfo


def _make_doc(slot: str, idx: int = 1, locked: bool = True) -> UploadedDocInfo:
    return UploadedDocInfo(
        doc_id=f"doc_{slot}_{idx}",
        original_filename=f"{slot}_{idx}.pdf",
        original_path=f"tmp/{slot}_{idx}.pdf",
        prepared_pdf_path=f"tmp/{slot}_{idx}_prepared.pdf",
        slot=slot,  # type: ignore[arg-type]
        slot_locked=locked,
        custom_name=slot,
        file_size_bytes=2048,
    )


def _minimal_valid_claim() -> MERClaimData:
    claim = MERClaimData()
    claim.employee.applicant_category = "Pensioner"
    claim.employee.ppo_or_id_no = "PPO-123456"
    claim.employee.full_name = "Ramesh Kumar"
    claim.employee.father_or_husband_name = "Suresh Kumar"
    claim.employee.designation = "Junior Engineer"
    claim.employee.department_name = "IRRIGATION"
    claim.employee.basic_salary_or_pension = "26800"
    claim.employee.dob = "01/06/1960"
    claim.employee.mobile_no = "9800000000"
    claim.employee.district = "Lucknow"
    claim.employee.address = "123 Gomti Nagar, Lucknow"
    claim.employee.joining_or_retirement_date = "31/05/2020"

    claim.employer.office_name = "Executive Engineer Irrigation"
    claim.employer.hod_or_superintendent_name = "R. K. Sharma"
    claim.employer.hod_or_superintendent_designation = "Executive Engineer"
    claim.employer.address = "Canal Colony, Lucknow"
    claim.employer.district = "Lucknow"

    claim.patient.reimbursement_for = "Self"

    claim.treatment.district = "Lucknow"
    claim.treatment.hospital_name = "SGPGI Hospital"
    claim.treatment.hospital_address = "Raebareli Road, Lucknow"
    claim.treatment.doctor_name = "Dr. A. K. Gupta"
    claim.treatment.treatment_from_date = "01/10/2026"
    claim.treatment.treatment_to_date = "05/10/2026"
    claim.treatment.treatment_description = "Post-op cardiology follow-up and medicines"

    claim.page2.bills = [
        BillLineItem(
            bill_no="INV-101",
            bill_date="02/10/2026",
            amount=1500.0,
            description="OPD Medicines",
        )
    ]
    return claim


def test_checklist_opd_self_within_up_transitions_to_completed():
    scenario = ClaimScenario(
        treatment_type="For OPD Treatment",
        reimbursement_for="Self",
        location_of_treatment="Within UP",
        has_forwarding_letter="Yes",
    )

    empty_summary = evaluate_batch_checklist(scenario, [])
    assert empty_summary.all_mandatory_completed is False
    assert empty_summary.completed_mandatory_count == 0
    assert empty_summary.total_mandatory_count == 8
    assert len(empty_summary.missing_mandatory) == 8

    partial_summary = evaluate_batch_checklist(scenario, [_make_doc("prescription")])
    assert partial_summary.all_mandatory_completed is False
    assert partial_summary.completed_mandatory_count == 1
    assert any(item.slot == "prescription" and item.completed for item in partial_summary.items)
    assert len(partial_summary.missing_mandatory) == 7

    mandatory_slots = [
        "identity_or_ppo_doc",
        "prescription",
        "bill_attachment",
        "forwarding_letter",
        "appendix_c",
        "certificate_a",
        "format_4",
        "format_1",
    ]
    full_docs = [_make_doc(s) for s in mandatory_slots]
    complete_summary = evaluate_batch_checklist(scenario, full_docs)
    assert complete_summary.all_mandatory_completed is True
    assert complete_summary.completed_mandatory_count == 8
    assert complete_summary.total_mandatory_count == 8
    assert complete_summary.missing_mandatory == []


def test_checklist_dependent_ipd_outside_up_mandatory_slots():
    scenario = ClaimScenario(
        treatment_type="For IPD Treatment",
        reimbursement_for="Dependent",
        location_of_treatment="Outside UP",
        has_forwarding_letter="No",
    )

    summary = evaluate_batch_checklist(scenario, [])
    required_slots = {item.slot for item in summary.items if item.required}
    assert required_slots == {
        "identity_or_ppo_doc",
        "prescription",
        "bill_attachment",
        "appendix_a",
        "appendix_c",
        "certificate_b",
        "discharge_or_death",
        "format_4",
        "format_2",
    }
    assert summary.total_mandatory_count == 9


def test_verify_claim_data_detects_missing_and_validates_complete():
    empty_res = verify_claim_data(MERClaimData())
    assert empty_res.is_complete is False
    missing_ids = {f.field_id for f in empty_res.missing_fields}
    assert {"f_full_name", "f_office_name", "f_hospital_name", "f_department_name"}.issubset(
        missing_ids
    )
    assert len(empty_res.bill_issues) == 1

    valid_claim = _minimal_valid_claim()
    ok_res = verify_claim_data(valid_claim)
    assert ok_res.is_complete is True
    assert ok_res.missing_fields == []
    assert ok_res.bill_issues == []
    assert ok_res.verified_count == ok_res.total_required

    dep_claim = _minimal_valid_claim()
    dep_claim.patient.reimbursement_for = "Dependent"
    dep_claim.patient.patient_name = ""
    dep_claim.patient.patient_age = ""
    dep_res = verify_claim_data(dep_claim)
    dep_missing = {f.field_id for f in dep_res.missing_fields}
    assert {"f_patient_name", "f_patient_age"}.issubset(dep_missing)
    assert dep_res.is_complete is False


def test_build_claim_data_preserves_locked_slot():
    locked_doc = _make_doc("certificate_a", locked=True)
    unlocked_doc = _make_doc("other_document", locked=False)

    payload = GeminiExtractionPayload(
        full_name="Test Applicant",
        file_classifications=[
            ExtractedFileClassification(
                filename=locked_doc.original_filename,
                slot="bill_attachment",
                custom_document_name="Wrongly Guessed Bill",
            ),
            ExtractedFileClassification(
                filename=unlocked_doc.original_filename,
                slot="forwarding_letter",
                custom_document_name="Detected Forwarding Letter",
            ),
        ],
    )

    claim = build_claim_data_from_payload(payload, [locked_doc, unlocked_doc], batch_id="b1")
    by_id = {d.doc_id: d for d in claim.uploaded_files}
    assert by_id[locked_doc.doc_id].slot == "certificate_a"
    assert by_id[unlocked_doc.doc_id].slot == "forwarding_letter"


def test_api_upload_checklist_verify_and_extract_gate():
    client = TestClient(app)
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 595 842]/Parent 2 0 R>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n"
    )

    batch_id = "pytest_checklist_batch"
    batch_dir: Path | None = None
    try:
        up_resp = client.post(
            "/api/upload",
            data={"batch_id": batch_id, "slot": "prescription", "slot_locked": "true"},
            files=[("files", ("rx_note.pdf", minimal_pdf, "application/pdf"))],
        )
        assert up_resp.status_code == 200, up_resp.text
        up_data = up_resp.json()
        assert up_data["batch_id"] == batch_id
        assert len(up_data["files"]) == 1
        uploaded = up_data["files"][0]
        assert uploaded["slot"] == "prescription"
        assert uploaded["slot_locked"] is True
        batch_dir = Path(uploaded["original_path"]).parent

        chk_resp = client.post(
            "/api/checklist/status",
            json={
                "batch_id": batch_id,
                "scenario": ClaimScenario().model_dump(),
            },
        )
        assert chk_resp.status_code == 200, chk_resp.text
        chk_data = chk_resp.json()
        assert chk_data["completed_mandatory_count"] == 1
        assert chk_data["all_mandatory_completed"] is False

        ext_resp = client.post(
            "/api/extract",
            json={
                "batch_id": batch_id,
                "files": up_data["files"],
                "scenario": ClaimScenario().model_dump(),
                "enforce_mandatory": True,
            },
        )
        assert ext_resp.status_code == 400

        ver_resp = client.post("/api/verify-claim", json=MERClaimData().model_dump())
        assert ver_resp.status_code == 200, ver_resp.text
        ver_data = ver_resp.json()
        assert ver_data["is_complete"] is False
        assert len(ver_data["missing_fields"]) > 0
    finally:
        if batch_dir and batch_dir.exists() and batch_dir.name == batch_id:
            shutil.rmtree(batch_dir, ignore_errors=True)


def test_bulk_segregation_marks_mandatory_completed_and_preserves_locked():
    scenario = ClaimScenario()
    docs = [
        UploadedDocInfo(
            doc_id="d1",
            original_filename="PPO_Order_Shiv.pdf",
            original_path="tmp/PPO_Order_Shiv.pdf",
            slot="other_document",
            slot_locked=False,
        ),
        UploadedDocInfo(
            doc_id="d2",
            original_filename="Doctor_Rx_OPD.jpg",
            original_path="tmp/Doctor_Rx_OPD.jpg",
            slot="other_document",
            slot_locked=False,
        ),
        UploadedDocInfo(
            doc_id="d3",
            original_filename="Apollo_Pharmacy_Bill.pdf",
            original_path="tmp/Apollo_Pharmacy_Bill.pdf",
            slot="other_document",
            slot_locked=False,
        ),
        UploadedDocInfo(
            doc_id="d4",
            original_filename="Appendix_C_form.pdf",
            original_path="tmp/Appendix_C_form.pdf",
            slot="other_document",
            slot_locked=False,
        ),
        UploadedDocInfo(
            doc_id="d5",
            original_filename="Scan_9912_ppo.pdf",
            original_path="tmp/Scan_9912_ppo.pdf",
            slot="other_document",
            slot_locked=True,  # Explicitly placed in Other Document slot; must stay locked
        ),
    ]

    updated, meta = classify_documents_for_checklist(docs, use_ai=False, scenario=scenario)
    assert meta["method"] == "filename_fallback"
    assert meta["segregated_count"] == 4
    by_id = {d.doc_id: d for d in updated}
    assert by_id["d1"].slot == "identity_or_ppo_doc"
    assert by_id["d2"].slot == "prescription"
    assert by_id["d3"].slot == "bill_attachment"
    assert by_id["d4"].slot == "appendix_c"
    assert by_id["d5"].slot == "other_document"

    summary = evaluate_batch_checklist(scenario, updated)
    assert summary.completed_mandatory_count == 4
    assert summary.total_mandatory_count == 8
    assert summary.all_mandatory_completed is False


def test_apply_bulk_segregation_multi_doc_warning():
    combined = UploadedDocInfo(
        doc_id="c1",
        original_filename="combined_bundle.pdf",
        original_path="tmp/combined_bundle.pdf",
        slot="other_document",
        slot_locked=False,
    )
    updated, count, warns = apply_bulk_segregation(
        [combined],
        [
            BulkFileClassification(
                filename="combined_bundle.pdf",
                slot="appendix_c",
                custom_document_name="Combined Forms",
                contains_additional_slots=["format_4"],
            )
        ],
    )
    assert count == 1
    assert updated[0].slot == "appendix_c"
    assert len(warns) == 1 and "format_4" in warns[0]


def test_api_bulk_segregate_and_manual_slot_assignment():
    client = TestClient(app)
    minimal_pdf = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 595 842]/Parent 2 0 R>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n"
    )
    batch_id = "pytest_bulk_segregate_batch"
    batch_dir: Path | None = None
    try:
        up = client.post(
            "/api/upload",
            data={"batch_id": batch_id, "slot": "other_document", "slot_locked": "false"},
            files=[
                ("files", ("PPO_copy.pdf", minimal_pdf, "application/pdf")),
                ("files", ("Medical_Bill.pdf", minimal_pdf, "application/pdf")),
                ("files", ("Unlabeled_Page_3.pdf", minimal_pdf, "application/pdf")),
            ],
        )
        assert up.status_code == 200, up.text
        up_files = up.json()["files"]
        batch_dir = Path(up_files[0]["original_path"]).parent

        # Segregate bulk batch without hitting live Gemini network
        seg = client.post(
            "/api/checklist/segregate",
            json={
                "batch_id": batch_id,
                "scenario": ClaimScenario().model_dump(),
                "use_ai": False,
            },
        )
        assert seg.status_code == 200, seg.text
        seg_data = seg.json()
        assert seg_data["segregated_count"] == 2
        assert seg_data["checklist"]["completed_mandatory_count"] == 2
        assert seg_data["checklist"]["all_mandatory_completed"] is False

        # Extraction gate still blocks when remaining 6 mandatory docs are missing
        ext = client.post(
            "/api/extract",
            json={
                "batch_id": batch_id,
                "files": seg_data["files"],
                "scenario": ClaimScenario().model_dump(),
                "enforce_mandatory": True,
            },
        )
        assert ext.status_code == 400

        # Manually assign the remaining unlabeled file to Format-4
        unlabeled = next(f for f in seg_data["files"] if "Unlabeled_Page_3" in f["original_filename"])
        patch = client.post(
            f"/api/batch/{batch_id}/files/{unlabeled['doc_id']}/slot",
            json={"slot": "format_4", "scenario": ClaimScenario().model_dump()},
        )
        assert patch.status_code == 200, patch.text
        pdata = patch.json()
        assert pdata["checklist"]["completed_mandatory_count"] == 3
    finally:
        if batch_dir and batch_dir.exists() and batch_dir.name == batch_id:
            shutil.rmtree(batch_dir, ignore_errors=True)
