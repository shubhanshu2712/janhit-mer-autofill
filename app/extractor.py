"""Gemini API multimodal extractor for Janhit UP Medical Reimbursement documents."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, Field

from google import genai
from google.genai import types

from app.config import DEFAULT_GEMINI_MODEL, PREPARED_DOCS_DIR
from app.pdf_tools import guess_mime_type, prepare_portal_pdf
from app.portal_catalog import PORTAL_DISEASES, map_diseases_to_portal
from app.schemas import (
    ApplicantCategory,
    BillCategory,
    BillLineItem,
    DocumentSlot,
    EmployeeDetails,
    EmployerPostingDetails,
    HospitalAndTreatmentDetails,
    MERClaimData,
    Page2BillingAndCompliance,
    Page3Documents,
    PatientDetails,
    TreatmentType,
    UploadedDocInfo,
)


class ExtractedFileClassification(BaseModel):
    filename: str
    slot: DocumentSlot
    custom_document_name: str = ""
    confidence_note: str = ""


class BulkFileClassification(BaseModel):
    filename: str
    slot: DocumentSlot = "other_document"
    custom_document_name: str = ""
    confidence_note: str = ""
    contains_additional_slots: list[DocumentSlot] = Field(default_factory=list)


class BulkSegregationPayload(BaseModel):
    classifications: list[BulkFileClassification] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExtractedBill(BaseModel):
    source_filename: str = ""
    category: BillCategory = "Medicine Charges"
    sub_category: str = ""
    items_count: int = 1
    amount: float = 0.0
    bill_no: str = ""
    bill_date: str = ""  # dd/mm/yyyy
    description: str = ""


class GeminiExtractionPayload(BaseModel):
    applicant_category: ApplicantCategory = "Pensioner"
    retired_before_2016: Literal["Yes", "No"] = "No"
    ehrms_code: str = ""
    department_name: str = ""
    directorate_name: str = ""
    has_forwarding_letter: Literal["Yes", "No"] = "No"
    ppo_or_id_no: str = ""
    full_name: str = ""
    father_or_husband_name: str = ""
    designation: str = ""
    basic_salary_or_pension: str = ""
    dob: str = ""
    gender: Literal["Male", "Female", "Transgender"] = "Male"
    marital_status: Literal["Unmarried", "Married", "Divorced", "Widowed"] = "Married"
    mobile_no: str = ""
    email: str = ""
    state: str = "Uttar Pradesh"
    district: str = ""
    address: str = ""
    pincode: str = ""
    pay_matrix: str = ""
    joining_or_retirement_date: str = ""

    office_type: Literal["HQ", "Regional Office", "District Office", "Block Level Office", "Other"] = "HQ"
    office_name: str = ""
    hod_or_superintendent_name: str = ""
    hod_or_superintendent_designation: str = ""
    posting_address: str = ""
    posting_state: str = "Uttar Pradesh"
    posting_district: str = ""
    posting_pincode: str = ""

    reimbursement_for: Literal["Self", "Dependent"] = "Self"
    relation_with_employee: str = "Self"
    patient_name: str = ""
    patient_age: str = ""
    patient_gender: Literal["Male", "Female", "Other"] = "Male"
    patient_monthly_income: str = "0"
    residing_with_employee: Literal["Yes", "No"] = "Yes"
    is_referred: Literal["Yes", "No"] = "No"
    referring_hospital_name: str = ""
    referring_hospital_district: str = ""
    referring_doctor_name: str = ""
    referral_date: str = ""

    location_of_treatment: Literal["Within UP", "Outside UP"] = "Within UP"
    hospital_type: Literal["Govt.", "Pvt."] = "Pvt."
    hospital_sub_type: str = ""
    treating_state: str = "Uttar Pradesh"
    treating_district: str = ""
    hospital_name: str = ""
    hospital_address: str = ""
    hospital_pincode: str = ""
    raw_diseases: list[str] = Field(default_factory=list)
    treatment_description: str = ""
    doctor_name: str = ""
    treatment_from_date: str = ""
    treatment_to_date: str = ""
    treatment_type: TreatmentType = "For OPD Treatment"

    advance_taken: Literal["Yes", "No"] = "No"
    advance_amount: str = "0"
    advance_sanction_no: str = ""
    advance_sanction_date: str = ""
    insurance_claimed: Literal["Yes", "No"] = "No"
    insurance_company_name: str = ""
    insurance_claimed_amount: str = "0"
    nodal_forwarded_to: Literal["CMO", "CMS"] = "CMO"
    intimated_within_30_days: Literal["Yes", "No"] = "Yes"
    submitted_within_90_days: Literal["Yes", "No"] = "Yes"
    delay_reason: str = ""

    bills: list[ExtractedBill] = Field(default_factory=list)
    file_classifications: list[ExtractedFileClassification] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


EXTRACTION_PROMPT = """You are extracting structured application data for the Uttar Pradesh Government Janhit Medical Reimbursement (MER) portal (https://janhit.dgmhup.in/online/MER/MERRegistration_New).

Read ALL uploaded documents (PDFs / images — Hindi and English, including PPO orders, Service IDs, Forwarding Letters, Doctor Prescriptions, Discharge Summaries, Hospital/Pharmacy/Lab Bills, and UP MER Appendices/Formats such as परिशिष्ट-क / Appendix-A, परिशिष्ट-ग / Appendix-C, प्रमाण पत्र-क/ख / Certificate-A/B, प्रारूप-4 / Format-4, प्रारूप-1/2 / Format-1/2, घोषणा पत्र / Declaration).

Rules:
1. Dates MUST be in dd/mm/yyyy format (e.g., 13/08/2026). Convert any date like 2026-08-13 or 13-Aug-2026 to dd/mm/yyyy.
2. Amounts must be numeric strings or numbers without currency symbols (e.g., "26800.00", 1400.00).
3. Never invent values that do not appear in the documents; leave unknown text fields as "" and add a concise note in `warnings`.
4. For `raw_diseases`, list the exact diagnoses AND also prefer matching labels from this official portal list where applicable:
""" + ", ".join(PORTAL_DISEASES[:40]) + ", ... and 'Other' if not directly listed." + """
5. For `bills`: extract EVERY distinct medical/pharmacy/pathology/radiology/consultation/hospital bill found across the documents. Set `source_filename` to the exact uploaded filename containing that bill.
   - If a single bill contains multiple expense heads (e.g., Diagnostics + Medicine), split it into separate `ExtractedBill` entries pointing to the same `source_filename`, each with its respective `category`, `sub_category`, `items_count`, and `amount`.
   - Common sub_category values:
     - Diagnostics Charges -> "Pathology" or "Radiology"
     - Medicine Charges -> "Medicines"
6. For `file_classifications`: classify EVERY uploaded filename into its exact slot:
   - `forwarding_letter`: Office Head / Reporting Officer signed Forwarding Letter (अग्रसारण पत्र / Vibhagiya Pramanpatra)
   - `prescription`: Doctor's Prescription / OPD consultation slip
   - `discharge_or_death`: IPD Discharge Summary or Death Certificate
   - `dependency_affidavit`: Dependency affidavit (आश्रित शपथ पत्र)
   - `disability_certificate`: Disability certificate for disabled dependent
   - `referral_letter`: Referral slip / letter from referring hospital
   - `advance_sanction`: Advance sanction order
   - `insurance_settlement`: Insurer settlement/claim letter
   - `intimation_30_days`: Intimation letter submitted to office head within 30 days
   - `condonation_90_days`: Delay condonation application
   - `appendix_a`: परिशिष्ट-क / Appendix-A (Health Form - Dependent Family Members)
   - `appendix_c`: परिशिष्ट-ग / Appendix-C (Application Form for Reimbursement Claim)
   - `certificate_a`: परिशिष्ट-ङ / प्रमाण पत्र-क / Certificate-A (OPD Treatment Certificate)
   - `certificate_b`: प्रमाण पत्र-ख / Certificate-B (IPD Treatment Certificate)
   - `format_4`: प्रारूप-4 / Format-4 (Treatment Essentiality Certificate / उपचार अपरिहार्यता प्रमाण पत्र)
   - `format_1`: प्रारूप-1 / Format-1 (Within-UP Claim Examination by CMO/CMS)
   - `format_2`: प्रारूप-2 / Format-2 (Outside-UP Claim Examination)
   - `declaration_letter`: घोषणा पत्र / Self Declaration Letter (for Other Document Section)
   - `bill_attachment`: Medical/pharmacy/diagnostic invoice/bill
   - `identity_or_ppo_doc`: PPO order, Aadhaar, Employee ID card
   - `other_document`: Any other supporting certificate/affidavit (provide clear `custom_document_name`)
7. Set `has_forwarding_letter` to `"Yes"` if a signed forwarding letter file was uploaded; otherwise `"No"`.
8. Check consistency between `joining_or_retirement_date` and `retired_before_2016`: if `applicant_category` is `"Pensioner"` and retirement year >= 2016, set `retired_before_2016` to `"No"`.
9. In `treatment_description`, write a crisp clinical summary (max 250 characters, since the portal textarea has `maxlength="250"`!).
"""


def _normalize_date_str(val: str) -> str:
    """Ensure dd/mm/yyyy if ISO yyyy-mm-dd was returned."""
    s = (val or "").strip()
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", s)
    if m:
        y, mo, d = m.groups()
        return f"{int(d):02d}/{int(mo):02d}/{y}"
    return s


_SLOT_DESCRIPTIONS_FOR_PROMPT = """Valid `slot` values:
- `identity_or_ppo_doc`: PPO order, Aadhaar, Employee ID card
- `prescription`: Doctor's Prescription / OPD consultation slip
- `bill_attachment`: Medical / pharmacy / diagnostic / hospital invoice or bill
- `forwarding_letter`: Office Head signed Forwarding Letter (अग्रसारण पत्र / Vibhagiya Pramanpatra)
- `appendix_a`: परिशिष्ट-क / Appendix-A (Dependent Family Health Form)
- `appendix_c`: परिशिष्ट-ग / Appendix-C (Medical Reimbursement Application Form)
- `certificate_a`: परिशिष्ट-ङ / प्रमाण पत्र-क / Certificate-A (OPD Treatment Certificate)
- `certificate_b`: प्रमाण पत्र-ख / Certificate-B (IPD Treatment Certificate)
- `discharge_or_death`: IPD Discharge Summary or Death Certificate
- `format_4`: प्रारूप-4 / Format-4 (Treatment Essentiality Certificate / उपचार अपरिहार्यता प्रमाण पत्र)
- `format_1`: प्रारूप-1 / Format-1 (Within-UP Claim Examination by CMO/CMS)
- `format_2`: प्रारूप-2 / Format-2 (Outside-UP Claim Examination)
- `declaration_letter`: घोषणा पत्र / Self Declaration Letter
- `intimation_30_days`: Intimation letter submitted to office head within 30 days
- `dependency_affidavit`: Dependency affidavit (आश्रित शपथ पत्र)
- `disability_certificate`: Disability certificate for disabled dependent
- `referral_letter`: Referral slip / letter from referring hospital
- `advance_sanction`: Advance sanction order
- `insurance_settlement`: Insurer settlement/claim letter
- `condonation_90_days`: Delay condonation application
- `other_document`: Any other supporting certificate/affidavit"""

SEGREGATION_PROMPT = (
    "You are classifying uploaded documents for a UP Government Janhit Medical Reimbursement (MER) claim "
    "so each bulk-uploaded file can be mapped to its exact mandatory/optional checklist slot.\n"
    + _SLOT_DESCRIPTIONS_FOR_PROMPT
    + "\nRules:\n"
    "1. Inspect EVERY listed file visually/textually (Hindi and English headings, forms, bills, Rx, PPO).\n"
    "2. Return one BulkFileClassification per uploaded filename with its primary `slot`.\n"
    "3. If a single combined PDF contains pages for more than one distinct document type, pick the first/main one for `slot` "
    "and list the extra slot(s) in `contains_additional_slots`.\n"
    "4. Provide a short readable `custom_document_name` and optional `confidence_note`.\n"
)

_FILENAME_SLOT_RULES: tuple[tuple[DocumentSlot, str, str], ...] = (
    ("format_4", r"(?:format|prarup)[_\s-]*4\b|essentiality", "Format-4 (Essentiality)"),
    ("format_1", r"(?:format|prarup)[_\s-]*1\b|within[_\s-]*up", "Format-1 (Within UP)"),
    ("format_2", r"(?:format|prarup)[_\s-]*2\b|outside[_\s-]*up", "Format-2 (Outside UP)"),
    ("appendix_a", r"(?:appendix|parishisht)[_\s-]*(?:a|ka)\b|family[_\s-]*health", "Appendix-A"),
    ("appendix_c", r"(?:appendix|parishisht)[_\s-]*(?:c|ga)\b|reimbursement[_\s-]*app", "Appendix-C"),
    ("certificate_a", r"(?:cert(?:ificate)?|parishisht|praman)[_\s-]*(?:a|da|opd)\b|opd[_\s-]*cert", "Certificate-A (OPD)"),
    ("certificate_b", r"(?:cert(?:ificate)?|praman)[_\s-]*(?:b|kha|ipd)\b|ipd[_\s-]*cert", "Certificate-B (IPD)"),
    ("forwarding_letter", r"forward|agrasar|vibhagiya|cover[_\s-]*letter", "Forwarding Letter"),
    ("identity_or_ppo_doc", r"\bppo\b|pension[_\s-]*order|aadhaa?r|service[_\s-]*id|emp[_\s-]*id|\bid[_\s-]*card\b", "PPO / ID Card"),
    ("discharge_or_death", r"discharge|death[_\s-]*cert|mrityu", "Discharge / Death Cert"),
    ("prescription", r"prescrip|\brx\b|parcha|opd[_\s-]*slip|consultation", "Prescription"),
    ("bill_attachment", r"\bbills?\b|invoice|receipt|pharma|pharmacy|chemist|lab[_\s-]*report|patholog|diagnost|cash[_\s-]*memo", "Medical / Lab Bill"),
    ("declaration_letter", r"declar|ghoshna|self[_\s-]*decl", "Declaration Letter"),
    ("intimation_30_days", r"intimat|30[_\s-]*day|suchna", "30-Day Intimation"),
    ("referral_letter", r"refer(?:ral)?", "Referral Letter"),
    ("dependency_affidavit", r"affidavit|shapath|dependen", "Dependency Affidavit"),
    ("disability_certificate", r"disab|divyang", "Disability Certificate"),
    ("advance_sanction", r"advance[_\s-]*sanction", "Advance Sanction"),
    ("insurance_settlement", r"insur|mediclaim|\btpa\b", "Insurance Letter"),
    ("condonation_90_days", r"condon|delay|90[_\s-]*day|vilamb", "Delay Condonation"),
)


def guess_slot_from_filename(filename: str) -> tuple[DocumentSlot, str]:
    """Best-effort deterministic slot guess from filename keywords."""
    stem = re.sub(r"[_.\-]+|[^\w]+", " ", Path(filename or "").stem.lower()).strip()
    for slot, pattern, label in _FILENAME_SLOT_RULES:
        if re.search(pattern, stem, flags=re.IGNORECASE):
            return slot, label
    return "other_document", ""


def _scenario_hint_text(scenario: Any | None) -> str:
    if scenario is None:
        return ""
    return (
        "Applicant Scenario Hint (user confirmed): "
        f"treatment_type={scenario.treatment_type}, "
        f"reimbursement_for={scenario.reimbursement_for}, "
        f"location_of_treatment={scenario.location_of_treatment}, "
        f"has_forwarding_letter={scenario.has_forwarding_letter}"
    )


def _attach_doc_parts(
    client: genai.Client,
    docs: list[UploadedDocInfo],
    parts: list[types.Part | str],
) -> list[Any]:
    """Read uploaded doc bytes (or upload >10 MB via Files API) and append Gemini prompt parts."""
    uploaded_remote_files: list[Any] = []
    for doc in docs:
        src = Path(doc.original_path)
        if not src.exists():
            continue
        mime = guess_mime_type(src)
        raw = src.read_bytes()
        parts.append(f"=== FILE: {doc.original_filename} ===")
        if len(raw) <= 10 * 1024 * 1024:
            parts.append(types.Part.from_bytes(data=raw, mime_type=mime))
        else:
            uploaded = client.files.upload(file=str(src))
            uploaded_remote_files.append(uploaded)
            parts.append(uploaded)
    return uploaded_remote_files


def _cleanup_remote_files(client: genai.Client, remote_files: list[Any]) -> None:
    for rf in remote_files:
        try:
            client.files.delete(name=rf.name)
        except Exception:
            pass


def _find_match_for_doc(doc: UploadedDocInfo, by_name: dict[str, Any]) -> Any | None:
    key = doc.original_filename.lower()
    if key in by_name:
        return by_name[key]
    stem = Path(key).stem
    for fname, item in by_name.items():
        if stem and (stem in fname or Path(fname).stem in key):
            return item
    return None


def apply_bulk_segregation(
    docs: list[UploadedDocInfo],
    classifications: list[BulkFileClassification],
) -> tuple[list[UploadedDocInfo], int, list[str]]:
    """Apply classified slots to unlocked bulk ('other_document') files and collect multi-doc warnings."""
    by_name = {c.filename.lower(): c for c in classifications if c.filename}
    segregated_count = 0
    multi_doc_warnings: list[str] = []
    updated: list[UploadedDocInfo] = []

    for doc in docs:
        copy_doc = doc.model_copy()
        if not copy_doc.slot_locked and copy_doc.slot == "other_document":
            match = _find_match_for_doc(copy_doc, by_name)
            if match is not None and match.slot != "other_document":
                copy_doc.slot = match.slot
                if match.custom_document_name and not copy_doc.custom_name:
                    copy_doc.custom_name = match.custom_document_name
                if match.confidence_note:
                    copy_doc.notes = match.confidence_note
                segregated_count += 1
                extras = [s for s in (match.contains_additional_slots or []) if s != match.slot]
                if extras:
                    multi_doc_warnings.append(
                        f"'{copy_doc.original_filename}' also seems to contain {', '.join(extras)} — "
                        "Page 3 of the Janhit portal expects a separate PDF for each slot."
                    )
        updated.append(copy_doc)

    return updated, segregated_count, multi_doc_warnings


def classify_documents_for_checklist(
    docs: list[UploadedDocInfo],
    api_key: str = "",
    model_name: str = DEFAULT_GEMINI_MODEL,
    scenario: Any | None = None,
    use_ai: bool = True,
) -> tuple[list[UploadedDocInfo], dict[str, Any]]:
    """Segregate unassigned bulk files into portal slots without running full claim data extraction."""
    targets = [d for d in docs if not d.slot_locked and d.slot == "other_document"]
    if not targets:
        return [d.model_copy() for d in docs], {
            "method": "none",
            "segregated_count": 0,
            "multi_doc_warnings": [],
        }

    method = "filename_fallback"
    warnings: list[str] = []
    classifications: list[BulkFileClassification] = []

    if use_ai and api_key:
        client = genai.Client(api_key=api_key)
        parts: list[types.Part | str] = [SEGREGATION_PROMPT]
        hint = _scenario_hint_text(scenario)
        if hint:
            parts.append(hint)
        parts.append("Files to classify:\n" + "\n".join(f"- {d.original_filename}" for d in targets))
        remote_files: list[Any] = []
        try:
            remote_files = _attach_doc_parts(client, targets, parts)
            response = client.models.generate_content(
                model=model_name or DEFAULT_GEMINI_MODEL,
                contents=parts,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=BulkSegregationPayload,
                    temperature=0.1,
                ),
            )
            payload = BulkSegregationPayload.model_validate(json.loads(response.text or "{}"))
            classifications = payload.classifications
            warnings.extend(payload.warnings)
            method = "gemini_ai"
        except Exception as exc:
            warnings.append(
                f"AI classification fell back to filename matching ({exc}). Please review assigned slots."
            )
        finally:
            _cleanup_remote_files(client, remote_files)
    elif use_ai and not api_key:
        warnings.append(
            "Gemini API key is not set — sorted by filename keywords only. Add a key in Settings to inspect document content."
        )

    matched_names = {c.filename.lower() for c in classifications}
    for d in targets:
        if d.original_filename.lower() not in matched_names:
            guessed_slot, label = guess_slot_from_filename(d.original_filename)
            if guessed_slot != "other_document":
                classifications.append(
                    BulkFileClassification(
                        filename=d.original_filename,
                        slot=guessed_slot,
                        custom_document_name=label,
                        confidence_note="Matched from filename",
                    )
                )

    updated_docs, count, multi_warnings = apply_bulk_segregation(docs, classifications)
    return updated_docs, {
        "method": method,
        "segregated_count": count,
        "multi_doc_warnings": warnings + multi_warnings,
    }


def extract_claim_from_documents(
    uploaded_docs: list[UploadedDocInfo],
    api_key: str,
    model_name: str = DEFAULT_GEMINI_MODEL,
    batch_id: str = "default",
    scenario: Any | None = None,
) -> MERClaimData:
    """Call Gemini multimodal API on all uploaded files and map to MERClaimData."""
    if not api_key:
        raise ValueError("Gemini API key is required for automatic document extraction.")
    if not uploaded_docs:
        raise ValueError("Please upload at least one document before running extraction.")

    client = genai.Client(api_key=api_key)

    parts: list[types.Part | str] = [EXTRACTION_PROMPT]
    hint = _scenario_hint_text(scenario)
    if hint:
        parts.append(hint)
    filename_list = [f"{d.original_filename} (assigned_slot={d.slot})" for d in uploaded_docs]
    parts.append("Uploaded filenames:\n" + "\n".join(f"- {name}" for name in filename_list))

    uploaded_remote_files: list[Any] = []
    try:
        uploaded_remote_files = _attach_doc_parts(client, uploaded_docs, parts)

        response = client.models.generate_content(
            model=model_name or DEFAULT_GEMINI_MODEL,
            contents=parts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeminiExtractionPayload,
                temperature=0.1,
            ),
        )
    finally:
        _cleanup_remote_files(client, uploaded_remote_files)

    raw_text = response.text or "{}"
    payload = GeminiExtractionPayload.model_validate(json.loads(raw_text))
    return build_claim_data_from_payload(payload, uploaded_docs, batch_id=batch_id)


def build_claim_data_from_payload(
    payload: GeminiExtractionPayload,
    uploaded_docs: list[UploadedDocInfo],
    batch_id: str = "default",
) -> MERClaimData:
    """Convert Gemini payload + uploaded files into a validated, PDF-prepared MERClaimData."""
    doc_by_name = {d.original_filename.lower(): d for d in uploaded_docs}
    classification_by_name = {c.filename.lower(): c for c in payload.file_classifications}

    prepared_dir = PREPARED_DOCS_DIR / batch_id
    prepared_docs: list[UploadedDocInfo] = []
    doc_paths = Page3Documents()
    warnings = list(payload.warnings)

    slot_to_field = {
        "forwarding_letter": "forwarding_letter_pdf",
        "prescription": "prescription_pdf",
        "dependency_affidavit": "dependency_affidavit_pdf",
        "disability_certificate": "disability_certificate_pdf",
        "referral_letter": "referral_letter_pdf",
        "advance_sanction": "advance_sanction_pdf",
        "insurance_settlement": "insurance_settlement_pdf",
        "discharge_or_death": "discharge_or_death_pdf",
        "intimation_30_days": "intimation_30_days_pdf",
        "condonation_90_days": "condonation_90_days_pdf",
        "appendix_a": "appendix_a_pdf",
        "appendix_c": "appendix_c_pdf",
        "certificate_a": "certificate_a_pdf",
        "certificate_b": "certificate_b_pdf",
        "format_4": "format_4_pdf",
        "format_1": "format_1_pdf",
        "format_2": "format_2_pdf",
    }

    for doc in uploaded_docs:
        cls_info = classification_by_name.get(doc.original_filename.lower())
        chosen_slot: DocumentSlot = doc.slot
        if doc.slot_locked and doc.slot != "other_document":
            chosen_slot = doc.slot
        elif cls_info is not None:
            chosen_slot = cls_info.slot
            if cls_info.custom_document_name and not doc.custom_name:
                doc.custom_name = cls_info.custom_document_name
            if cls_info.confidence_note:
                doc.notes = cls_info.confidence_note
        doc.slot = chosen_slot

        try:
            prep_path = prepare_portal_pdf(
                doc.original_path,
                slot_prefix=chosen_slot,
                output_dir=prepared_dir,
            )
            doc.prepared_pdf_path = str(prep_path)
            doc.file_size_bytes = prep_path.stat().st_size
        except Exception as exc:
            warnings.append(f"Could not convert '{doc.original_filename}' to portal PDF: {exc}")
            doc.prepared_pdf_path = doc.original_path

        prepared_docs.append(doc)

        if chosen_slot in slot_to_field and doc.prepared_pdf_path:
            field_name = slot_to_field[chosen_slot]
            if not getattr(doc_paths, field_name):
                setattr(doc_paths, field_name, doc.prepared_pdf_path)
        elif chosen_slot in ("declaration_letter", "other_document") and doc.prepared_pdf_path:
            label = doc.custom_name or (
                "Declaration letter" if chosen_slot == "declaration_letter" else Path(doc.original_filename).stem
            )
            doc_paths.other_documents.append({"name": label, "pdf_path": doc.prepared_pdf_path})

    # Attach prepared PDFs to extracted bills
    bill_items: list[BillLineItem] = []
    for b in payload.bills:
        matched_doc = doc_by_name.get((b.source_filename or "").lower())
        if matched_doc is None and b.source_filename:
            for k, v in doc_by_name.items():
                if b.source_filename.lower() in k or k in b.source_filename.lower():
                    matched_doc = v
                    break
        bill_items.append(
            BillLineItem(
                category=b.category,
                sub_category=b.sub_category,
                items_count=max(1, int(b.items_count or 1)),
                amount=float(b.amount or 0.0),
                bill_no=b.bill_no.strip(),
                bill_date=_normalize_date_str(b.bill_date),
                attachment_doc_id=matched_doc.doc_id if matched_doc else "",
                attachment_path=matched_doc.prepared_pdf_path if matched_doc else "",
                description=b.description.strip(),
            )
        )

    mapped_diseases = map_diseases_to_portal(payload.raw_diseases)
    if len(payload.treatment_description or "") > 250:
        warnings.append("Treatment description exceeded 250 characters and was trimmed to fit the portal limit.")

    # Auto-add mandatory missing document warnings
    has_fwd = "Yes" if doc_paths.forwarding_letter_pdf else payload.has_forwarding_letter
    if payload.reimbursement_for == "Dependent" and not doc_paths.appendix_a_pdf:
        warnings.append("Dependent selected: Parishisht-Ka (Appendix-A) PDF is required on Page 3.")
    if not doc_paths.appendix_c_pdf:
        warnings.append("Parishisht-Ga (Appendix-C) PDF is required on Page 3.")
    if payload.treatment_type in ("For OPD Treatment", "For Both IPD & OPD Treatment") and not doc_paths.certificate_a_pdf:
        warnings.append("OPD treatment selected: Certificate-A (परिशिष्ट-ङ) PDF is required on Page 3.")
    if payload.treatment_type in ("For IPD Treatment", "For Both IPD & OPD Treatment") and not doc_paths.certificate_b_pdf:
        warnings.append("IPD treatment selected: Certificate-B PDF is required on Page 3.")
    if not doc_paths.format_4_pdf:
        warnings.append("Format-4 (प्रारूप-4 / Essentiality Certificate) PDF is required on Page 3.")
    if payload.location_of_treatment == "Within UP" and not doc_paths.format_1_pdf:
        warnings.append("Within-UP treatment: Format-1 (प्रारूप-1) PDF is required on Page 3.")
    if payload.location_of_treatment == "Outside UP" and not doc_paths.format_2_pdf:
        warnings.append("Outside-UP treatment: Format-2 (प्रारूप-2) PDF is required on Page 3.")
    if not doc_paths.prescription_pdf:
        warnings.append("Doctor's Prescription PDF is required on Page 1.")

    return MERClaimData(
        profile_name=f"{payload.patient_name or payload.full_name or 'MER'} Claim",
        employee=EmployeeDetails(
            applicant_category=payload.applicant_category,
            retired_before_2016=payload.retired_before_2016,
            ehrms_code=payload.ehrms_code.strip(),
            department_name=payload.department_name.strip(),
            directorate_name=payload.directorate_name.strip(),
            has_forwarding_letter=has_fwd,
            ppo_or_id_no=payload.ppo_or_id_no.strip(),
            full_name=payload.full_name.strip(),
            father_or_husband_name=payload.father_or_husband_name.strip(),
            designation=payload.designation.strip(),
            basic_salary_or_pension=str(payload.basic_salary_or_pension).strip(),
            dob=_normalize_date_str(payload.dob),
            gender=payload.gender,
            marital_status=payload.marital_status,
            mobile_no=re.sub(r"\D", "", payload.mobile_no or "")[:10],
            email=payload.email.strip(),
            state=payload.state.strip() or "Uttar Pradesh",
            district=payload.district.strip(),
            address=payload.address.strip(),
            pincode=re.sub(r"\D", "", payload.pincode or "")[:6],
            pay_matrix=payload.pay_matrix.strip(),
            joining_or_retirement_date=_normalize_date_str(payload.joining_or_retirement_date),
        ),
        employer=EmployerPostingDetails(
            office_type=payload.office_type or "HQ",
            office_name=payload.office_name.strip(),
            hod_or_superintendent_name=payload.hod_or_superintendent_name.strip(),
            hod_or_superintendent_designation=payload.hod_or_superintendent_designation.strip(),
            address=payload.posting_address.strip(),
            state=payload.posting_state.strip() or "Uttar Pradesh",
            district=payload.posting_district.strip(),
            pincode=re.sub(r"\D", "", payload.posting_pincode or "")[:6],
        ),
        patient=PatientDetails(
            reimbursement_for=payload.reimbursement_for,
            relation_with_employee=payload.relation_with_employee.strip()
            or ("Self" if payload.reimbursement_for == "Self" else "Wife"),
            patient_name=(payload.patient_name or (payload.full_name if payload.reimbursement_for == "Self" else "")).strip(),
            patient_age=re.sub(r"\D", "", str(payload.patient_age or "")) or "1",
            patient_gender=payload.patient_gender,
            patient_monthly_income=str(payload.patient_monthly_income or "0").strip(),
            residing_with_employee=payload.residing_with_employee,
            is_referred=payload.is_referred,
            referring_hospital_name=payload.referring_hospital_name.strip(),
            referring_hospital_district=payload.referring_hospital_district.strip(),
            referring_doctor_name=payload.referring_doctor_name.strip(),
            referral_date=_normalize_date_str(payload.referral_date),
        ),
        treatment=HospitalAndTreatmentDetails(
            location_of_treatment=payload.location_of_treatment,
            hospital_type=payload.hospital_type,
            hospital_sub_type=payload.hospital_sub_type.strip(),
            state=payload.treating_state.strip() or "Uttar Pradesh",
            district=payload.treating_district.strip(),
            hospital_name=payload.hospital_name.strip(),
            hospital_address=payload.hospital_address.strip(),
            hospital_pincode=re.sub(r"\D", "", payload.hospital_pincode or "")[:6],
            diseases=mapped_diseases,
            treatment_description=(payload.treatment_description or "").strip()[:250],
            doctor_name=payload.doctor_name.strip(),
            treatment_from_date=_normalize_date_str(payload.treatment_from_date),
            treatment_to_date=_normalize_date_str(payload.treatment_to_date),
            treatment_type=payload.treatment_type,
        ),
        page2=Page2BillingAndCompliance(
            advance_taken=payload.advance_taken,
            advance_amount=str(payload.advance_amount or "0").strip(),
            advance_sanction_no=payload.advance_sanction_no.strip(),
            advance_sanction_date=_normalize_date_str(payload.advance_sanction_date),
            insurance_claimed=payload.insurance_claimed,
            insurance_company_name=payload.insurance_company_name.strip(),
            insurance_claimed_amount=str(payload.insurance_claimed_amount or "0").strip(),
            bills=bill_items,
            nodal_forwarded_to=payload.nodal_forwarded_to,
            intimated_within_30_days=payload.intimated_within_30_days,
            submitted_within_90_days=payload.submitted_within_90_days,
            delay_reason=payload.delay_reason.strip(),
        ),
        documents=doc_paths,
        uploaded_files=prepared_docs,
        extraction_warnings=warnings,
    )
