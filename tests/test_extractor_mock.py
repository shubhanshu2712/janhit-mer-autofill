from pathlib import Path
from PIL import Image

import app.extractor as extractor_mod
from app.extractor import (
    BulkSegregationPayload,
    ExtractedBill,
    ExtractedFileClassification,
    GeminiExtractionPayload,
    build_claim_data_from_payload,
)
from app.doc_quality import VisionClaritySchema
from app.schemas import UploadedDocInfo


def _collect_enums(node, found=None):
    if found is None:
        found = []
    if isinstance(node, dict):
        if "enum" in node and isinstance(node["enum"], list):
            found.append(node["enum"])
        for v in node.values():
            _collect_enums(v, found)
    elif isinstance(node, list):
        for item in node:
            _collect_enums(item, found)
    return found


def test_gemini_response_schemas_have_no_empty_enums():
    from google.genai import _transformers, types

    for model_cls in (GeminiExtractionPayload, BulkSegregationPayload, VisionClaritySchema):
        schema = model_cls.model_json_schema()
        enums = _collect_enums(schema)
        if model_cls in (GeminiExtractionPayload, BulkSegregationPayload):
            assert enums, f"Expected enum definitions in {model_cls.__name__}"
        for enum_vals in enums:
            assert all(isinstance(x, str) and x != "" for x in enum_vals), f"Invalid empty enum in {enum_vals}"
        cfg = types.GenerateContentConfig(response_mime_type="application/json", response_schema=model_cls)
        converted = _transformers.t_schema(None, cfg.response_schema)
        assert converted is not None


def test_build_claim_data_from_payload(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(extractor_mod, "PREPARED_DOCS_DIR", tmp_path / "prepared")
    rx_img = tmp_path / "rx slip.jpg"
    bill_img = tmp_path / "apollo bill.png"
    decl_img = tmp_path / "ghoshna.png"
    for p in (rx_img, bill_img, decl_img):
        Image.new("RGB", (200, 200), color=(255, 255, 255)).save(p)

    uploaded = [
        UploadedDocInfo(doc_id="1", original_filename="rx slip.jpg", original_path=str(rx_img)),
        UploadedDocInfo(doc_id="2", original_filename="apollo bill.png", original_path=str(bill_img)),
        UploadedDocInfo(doc_id="3", original_filename="ghoshna.png", original_path=str(decl_img)),
    ]

    payload = GeminiExtractionPayload(
        applicant_category="Pensioner",
        retired_before_2016="No",
        ppo_or_id_no="PPO-000001",
        full_name="Ramesh Kumar",
        dob="1960-06-01",
        reimbursement_for="Dependent",
        relation_with_employee="Wife",
        patient_name="Sunita Devi",
        patient_age="62",
        patient_gender="Female",
        raw_diseases=["Hypothyroidism", "Hepatopathy"],
        treatment_description="A" * 280,
        treatment_from_date="2026-08-13",
        treatment_to_date="2026-08-18",
        treatment_type="For OPD Treatment",
        bills=[
            ExtractedBill(
                source_filename="apollo bill.png",
                category="Medicine Charges",
                sub_category="Medicines",
                items_count=4,
                amount=700.0,
                bill_no="UP008141",
                bill_date="2026-08-13",
            )
        ],
        file_classifications=[
            ExtractedFileClassification(filename="rx slip.jpg", slot="prescription"),
            ExtractedFileClassification(filename="apollo bill.png", slot="bill_attachment"),
            ExtractedFileClassification(
                filename="ghoshna.png",
                slot="declaration_letter",
                custom_document_name="Declaration letter",
            ),
        ],
    )

    claim = build_claim_data_from_payload(payload, uploaded, batch_id="test_batch")

    assert claim.employee.dob == "01/06/1960"
    assert claim.treatment.treatment_from_date == "13/08/2026"
    assert claim.treatment.diseases == ["Thyroid Disorders", "Other"]
    assert len(claim.treatment.treatment_description) == 250
    assert Path(claim.documents.prescription_pdf).exists()
    assert Path(claim.page2.bills[0].attachment_path).exists()
    assert claim.page2.bills[0].bill_date == "13/08/2026"
    assert len(claim.documents.other_documents) == 1
    assert claim.documents.other_documents[0]["name"] == "Declaration letter"
    # Verify missing mandatory Page 3 appendix warnings are flagged
    assert any("Appendix-A" in w for w in claim.extraction_warnings)
    assert any("Format-1" in w for w in claim.extraction_warnings)
