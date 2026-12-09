"""Mandatory document checklist rules and extracted data completeness verifier."""

from __future__ import annotations

import re
from typing import Literal
from pydantic import BaseModel, Field

from app.portal_catalog import OFFICIAL_TEMPLATES
from app.schemas import DocumentSlot, MERClaimData, TreatmentType, UploadedDocInfo


class ClaimScenario(BaseModel):
    treatment_type: TreatmentType = "For OPD Treatment"
    reimbursement_for: Literal["Self", "Dependent"] = "Self"
    location_of_treatment: Literal["Within UP", "Outside UP"] = "Within UP"
    has_forwarding_letter: Literal["Yes", "No"] = "Yes"


class ChecklistItemStatus(BaseModel):
    slot: DocumentSlot
    required: bool
    completed: bool
    en: str
    hi: str
    allow_multiple: bool = False
    template_url: str = ""
    uploaded_files: list[UploadedDocInfo] = Field(default_factory=list)


class BatchChecklistSummary(BaseModel):
    all_mandatory_completed: bool
    completed_mandatory_count: int
    total_mandatory_count: int
    missing_mandatory: list[ChecklistItemStatus] = Field(default_factory=list)
    items: list[ChecklistItemStatus] = Field(default_factory=list)


class MissingFieldItem(BaseModel):
    field_id: str
    section: str
    en: str
    hi: str
    input_type: Literal["text", "number", "select"] = "text"
    placeholder: str = ""
    options: list[str] = Field(default_factory=list)


class DataVerificationResult(BaseModel):
    is_complete: bool
    verified_count: int
    total_required: int
    missing_fields: list[MissingFieldItem] = Field(default_factory=list)
    bill_issues: list[str] = Field(default_factory=list)


def get_scenario_checklist_defs(scenario: ClaimScenario) -> list[dict]:
    """Return ordered mandatory + optional document definitions for the chosen claim scenario."""
    defs: list[dict] = [
        {
            "slot": "identity_or_ppo_doc",
            "required": True,
            "en": "PPO Order / Employee Service ID Card",
            "hi": "पीपीओ (PPO) कॉपी या सरकारी पहचान पत्र",
            "allow_multiple": False,
            "template_url": "",
        },
        {
            "slot": "prescription",
            "required": True,
            "en": "Doctor's Prescription / OPD Slip (Page 1)",
            "hi": "डॉक्टर का पर्चा / OPD स्लिप (पेज 1)",
            "allow_multiple": True,
            "template_url": "",
        },
        {
            "slot": "bill_attachment",
            "required": True,
            "en": "Medical / Pharmacy / Lab Bills (at least 1)",
            "hi": "दवा, जांच या अस्पताल के बिल (कम से कम 1)",
            "allow_multiple": True,
            "template_url": "",
        },
    ]

    if scenario.has_forwarding_letter == "Yes":
        defs.append(
            {
                "slot": "forwarding_letter",
                "required": True,
                "en": "Signed Forwarding Letter (Page 1)",
                "hi": "अधिकारी का हस्ताक्षरित अग्रसारण पत्र (पेज 1)",
                "allow_multiple": False,
                "template_url": OFFICIAL_TEMPLATES["forwarding_letter"]["url"],
            }
        )

    if scenario.reimbursement_for == "Dependent":
        defs.append(
            {
                "slot": "appendix_a",
                "required": True,
                "en": "Appendix-A: Dependent Family Health Form (Page 3)",
                "hi": "परिशिष्ट-क: आश्रित पारिवारिक स्वास्थ्य पत्रक (पेज 3)",
                "allow_multiple": False,
                "template_url": OFFICIAL_TEMPLATES["appendix_a"]["url"],
            }
        )

    defs.append(
        {
            "slot": "appendix_c",
            "required": True,
            "en": "Appendix-C: Medical Reimbursement Application Form (Page 3)",
            "hi": "परिशिष्ट-ग: चिकित्सा प्रतिपूर्ति प्रार्थना-पत्र (पेज 3)",
            "allow_multiple": False,
            "template_url": OFFICIAL_TEMPLATES["appendix_c"]["url"],
        }
    )

    if scenario.treatment_type in ("For OPD Treatment", "For Both IPD & OPD Treatment"):
        defs.append(
            {
                "slot": "certificate_a",
                "required": True,
                "en": "Certificate-A (परिशिष्ट-ङ): Outpatient OPD Certificate (Page 3)",
                "hi": "प्रमाण पत्र-क (परिशिष्ट-ङ): बहिरंग उपचार प्रमाण पत्र (पेज 3)",
                "allow_multiple": False,
                "template_url": OFFICIAL_TEMPLATES["certificate_a"]["url"],
            }
        )

    if scenario.treatment_type in ("For IPD Treatment", "For Both IPD & OPD Treatment"):
        defs.extend(
            [
                {
                    "slot": "certificate_b",
                    "required": True,
                    "en": "Certificate-B: Inpatient IPD Certificate (Page 3)",
                    "hi": "प्रमाण पत्र-ख: अस्पताल भर्ती उपचार प्रमाण पत्र (पेज 3)",
                    "allow_multiple": False,
                    "template_url": OFFICIAL_TEMPLATES["certificate_b"]["url"],
                },
                {
                    "slot": "discharge_or_death",
                    "required": True,
                    "en": "IPD Discharge Summary / Death Certificate (Page 2)",
                    "hi": "अस्पताल डिस्चार्ज स्लिप / मृत्यु प्रमाण पत्र (पेज 2)",
                    "allow_multiple": False,
                    "template_url": "",
                },
            ]
        )

    defs.append(
        {
            "slot": "format_4",
            "required": True,
            "en": "Format-4: Treatment Essentiality Certificate (Page 3)",
            "hi": "प्रारूप-4: उपचार अपरिहार्यता प्रमाण पत्र (पेज 3)",
            "allow_multiple": False,
            "template_url": OFFICIAL_TEMPLATES["format_4"]["url"],
        }
    )

    if scenario.location_of_treatment == "Within UP":
        defs.append(
            {
                "slot": "format_1",
                "required": True,
                "en": "Format-1: Within-UP CMO/CMS Claim Verification (Page 3)",
                "hi": "प्रारूप-1: प्रदेश के भीतर उपचार दावा परीक्षण (पेज 3)",
                "allow_multiple": False,
                "template_url": OFFICIAL_TEMPLATES["format_1"]["url"],
            }
        )
    else:
        defs.append(
            {
                "slot": "format_2",
                "required": True,
                "en": "Format-2: Outside-UP CMO/CMS Claim Verification (Page 3)",
                "hi": "प्रारूप-2: प्रदेश के बाहर उपचार दावा परीक्षण (पेज 3)",
                "allow_multiple": False,
                "template_url": OFFICIAL_TEMPLATES["format_2"]["url"],
            }
        )

    # Optional supporting docs
    defs.extend(
        [
            {
                "slot": "declaration_letter",
                "required": False,
                "en": "Self-Declaration Letter / Ghoshna Patra (Optional)",
                "hi": "स्व-घोषणा पत्र (यदि लागू हो — वैकल्पिक)",
                "allow_multiple": False,
                "template_url": "",
            },
            {
                "slot": "intimation_30_days",
                "required": False,
                "en": "30-Day Intimation Application Copy (If applicable)",
                "hi": "30 दिन में कार्यालय को दी गई सूचना की प्रति (यदि हो)",
                "allow_multiple": False,
                "template_url": "",
            },
            {
                "slot": "other_document",
                "required": False,
                "en": "Other Supporting Affidavit / Extra Document (Optional)",
                "hi": "अन्य सहायक शपथ पत्र / दस्तावेज़ (वैकल्पिक)",
                "allow_multiple": True,
                "template_url": OFFICIAL_TEMPLATES["dependency_affidavit"]["url"],
            },
        ]
    )
    return defs


def evaluate_batch_checklist(
    scenario: ClaimScenario, files: list[UploadedDocInfo]
) -> BatchChecklistSummary:
    """Compute which mandatory and optional documents are already uploaded."""
    defs = get_scenario_checklist_defs(scenario)
    by_slot: dict[str, list[UploadedDocInfo]] = {}
    for f in files:
        by_slot.setdefault(f.slot, []).append(f)

    items: list[ChecklistItemStatus] = []
    missing_mandatory: list[ChecklistItemStatus] = []
    mandatory_total = 0
    mandatory_done = 0

    for d in defs:
        slot = d["slot"]
        matched = by_slot.get(slot, [])
        completed = len(matched) > 0
        item = ChecklistItemStatus(
            slot=slot,
            required=d["required"],
            completed=completed,
            en=d["en"],
            hi=d["hi"],
            allow_multiple=d["allow_multiple"],
            template_url=d["template_url"],
            uploaded_files=matched,
        )
        items.append(item)
        if d["required"]:
            mandatory_total += 1
            if completed:
                mandatory_done += 1
            else:
                missing_mandatory.append(item)

    return BatchChecklistSummary(
        all_mandatory_completed=(len(missing_mandatory) == 0),
        completed_mandatory_count=mandatory_done,
        total_mandatory_count=mandatory_total,
        missing_mandatory=missing_mandatory,
        items=items,
    )


def _is_positive_amount(val: str) -> bool:
    try:
        return float(str(val or "").strip()) > 0
    except ValueError:
        return False


def verify_claim_data(claim: MERClaimData) -> DataVerificationResult:
    """Verify all mandatory Janhit MER portal fields and report any gaps for manual input."""
    emp = claim.employee
    post = claim.employer
    pat = claim.patient
    trt = claim.treatment

    checks: list[tuple[bool, MissingFieldItem]] = [
        (
            bool(emp.full_name.strip()),
            MissingFieldItem(
                field_id="f_full_name",
                section="Employee",
                en="Employee / Pensioner Full Name",
                hi="कर्मचारी / पेंशनर का पूरा नाम",
                placeholder="e.g., Ramesh Kumar",
            ),
        ),
        (
            bool(emp.father_or_husband_name.strip()),
            MissingFieldItem(
                field_id="f_father_or_husband_name",
                section="Employee",
                en="Father / Husband Name",
                hi="पिता / पति का नाम",
            ),
        ),
        (
            bool(emp.designation.strip()),
            MissingFieldItem(
                field_id="f_designation",
                section="Employee",
                en="Designation (Post)",
                hi="पद का नाम",
            ),
        ),
        (
            _is_positive_amount(emp.basic_salary_or_pension),
            MissingFieldItem(
                field_id="f_basic_salary_or_pension",
                section="Employee",
                en="Basic Salary / Pension Amount (₹)",
                hi="मूल वेतन / पेंशन राशि (₹)",
                input_type="number",
                placeholder="e.g., 26800",
            ),
        ),
        (
            bool(emp.dob.strip()),
            MissingFieldItem(
                field_id="f_dob",
                section="Employee",
                en="Date of Birth (dd/mm/yyyy)",
                hi="जन्म तिथि (dd/mm/yyyy)",
                placeholder="01/06/1960",
            ),
        ),
        (
            len(re.sub(r"\D", "", emp.mobile_no or "")) == 10,
            MissingFieldItem(
                field_id="f_mobile_no",
                section="Employee",
                en="10-Digit Mobile Number",
                hi="10 अंकों का मोबाइल नंबर",
                placeholder="9800000000",
            ),
        ),
        (
            bool(emp.district.strip()),
            MissingFieldItem(
                field_id="f_district",
                section="Employee",
                en="Residential District",
                hi="निवास जिला",
                placeholder="e.g., Lucknow",
            ),
        ),
        (
            bool(emp.address.strip()),
            MissingFieldItem(
                field_id="f_address",
                section="Employee",
                en="Residential Home Address",
                hi="घर का पूरा पता",
            ),
        ),
        (
            bool(emp.joining_or_retirement_date.strip()),
            MissingFieldItem(
                field_id="f_joining_or_retirement_date",
                section="Employee",
                en="Joining / Retirement Date (dd/mm/yyyy)",
                hi="कार्यभार ग्रहण / सेवानिवृत्ति तिथि",
                placeholder="31/05/2020",
            ),
        ),
    ]

    if emp.applicant_category == "Pensioner":
        checks.append(
            (
                bool(emp.ppo_or_id_no.strip()),
                MissingFieldItem(
                    field_id="f_ppo_or_id_no",
                    section="Employee",
                    en="PPO Number",
                    hi="पीपीओ (PPO) नंबर",
                ),
            )
        )

    if not emp.ehrms_code.strip():
        checks.append(
            (
                bool(emp.department_name.strip()),
                MissingFieldItem(
                    field_id="f_department_name",
                    section="Employee",
                    en="Department Name (or enter eHRMS Code)",
                    hi="विभाग का नाम (या eHRMS कोड डालें)",
                    placeholder="e.g., IRRIGATION",
                ),
            )
        )

    # Employer / Posting Office checks
    checks.extend(
        [
            (
                bool(post.office_name.strip()),
                MissingFieldItem(
                    field_id="f_office_name",
                    section="Office",
                    en="Posting / Last Posted Office Name",
                    hi="कार्यालय का नाम",
                ),
            ),
            (
                bool(post.hod_or_superintendent_name.strip()),
                MissingFieldItem(
                    field_id="f_hod_or_superintendent_name",
                    section="Office",
                    en="Office Head / Reporting Officer Name",
                    hi="कार्यालयाध्यक्ष / रिपोर्टिंग अधिकारी का नाम",
                ),
            ),
            (
                bool(post.hod_or_superintendent_designation.strip()),
                MissingFieldItem(
                    field_id="f_hod_or_superintendent_designation",
                    section="Office",
                    en="Office Head / Reporting Officer Designation",
                    hi="अधिकारी का पद",
                ),
            ),
            (
                bool(post.address.strip()),
                MissingFieldItem(
                    field_id="f_posting_address",
                    section="Office",
                    en="Office Full Address",
                    hi="कार्यालय का पूरा पता",
                ),
            ),
            (
                bool(post.district.strip()),
                MissingFieldItem(
                    field_id="f_posting_district",
                    section="Office",
                    en="Treasury / Office District",
                    hi="कोषागार / कार्यालय का जिला",
                ),
            ),
        ]
    )

    if pat.reimbursement_for == "Dependent":
        checks.extend(
            [
                (
                    bool(pat.patient_name.strip()),
                    MissingFieldItem(
                        field_id="f_patient_name",
                        section="Patient",
                        en="Patient Full Name",
                        hi="मरीज़ का पूरा नाम",
                    ),
                ),
                (
                    bool(pat.patient_age.strip()),
                    MissingFieldItem(
                        field_id="f_patient_age",
                        section="Patient",
                        en="Patient Age (Completed Years)",
                        hi="मरीज़ की उम्र (वर्षों में)",
                        input_type="number",
                    ),
                ),
            ]
        )

    checks.extend(
        [
            (
                bool(trt.district.strip()),
                MissingFieldItem(
                    field_id="f_treating_district",
                    section="Hospital",
                    en="Treating Hospital District",
                    hi="अस्पताल का जिला",
                ),
            ),
            (
                bool(trt.hospital_name.strip()),
                MissingFieldItem(
                    field_id="f_hospital_name",
                    section="Hospital",
                    en="Hospital / Clinic Name",
                    hi="अस्पताल / क्लिनिक का नाम",
                ),
            ),
            (
                bool(trt.hospital_address.strip()),
                MissingFieldItem(
                    field_id="f_hospital_address",
                    section="Hospital",
                    en="Hospital Address",
                    hi="अस्पताल का पूरा पता",
                ),
            ),
            (
                bool(trt.doctor_name.strip()),
                MissingFieldItem(
                    field_id="f_doctor_name",
                    section="Treatment",
                    en="Treating Doctor Name",
                    hi="इलाज करने वाले डॉक्टर का नाम",
                ),
            ),
            (
                bool(trt.treatment_from_date.strip()),
                MissingFieldItem(
                    field_id="f_treatment_from_date",
                    section="Treatment",
                    en="Treatment Start Date (dd/mm/yyyy)",
                    hi="इलाज शुरू होने की तारीख",
                    placeholder="dd/mm/yyyy",
                ),
            ),
            (
                bool(trt.treatment_to_date.strip()),
                MissingFieldItem(
                    field_id="f_treatment_to_date",
                    section="Treatment",
                    en="Treatment End Date (dd/mm/yyyy)",
                    hi="इलाज खत्म होने की तारीख",
                    placeholder="dd/mm/yyyy",
                ),
            ),
            (
                bool(trt.treatment_description.strip()),
                MissingFieldItem(
                    field_id="f_treatment_description",
                    section="Treatment",
                    en="Brief Description of Illness & Treatment",
                    hi="बीमारी और इलाज का संक्षिप्त विवरण",
                ),
            ),
        ]
    )

    missing_fields = [item for ok, item in checks if not ok]
    verified_count = len(checks) - len(missing_fields)

    bill_issues: list[str] = []
    if not claim.page2.bills:
        bill_issues.append(
            "No bill line items were extracted — please add at least 1 bill row in Tab 3 (Bills & Dates). / "
            "कोई भी बिल नहीं मिला — कृपया '3. बिल और तारीखें' टैब में कम से कम 1 बिल जोड़ें।"
        )
    else:
        for i, b in enumerate(claim.page2.bills, start=1):
            if b.amount <= 0 or not b.bill_no.strip() or not b.bill_date.strip():
                bill_issues.append(
                    f"Bill #{i} is missing amount, bill number, or date — please complete it in Tab 3 (Bills & Dates). / "
                    f"बिल #{i} में राशि, बिल नंबर या तारीख अधूरी है — कृपया टैब 3 में भरें।"
                )

    return DataVerificationResult(
        is_complete=(len(missing_fields) == 0 and len(bill_issues) == 0),
        verified_count=verified_count,
        total_required=len(checks),
        missing_fields=missing_fields,
        bill_issues=bill_issues,
    )
