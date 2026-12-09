"""Pydantic data models for the complete Janhit UP MER Application."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


ApplicantCategory = Literal[
    "In Service Employee",
    "Pensioner",
    "Sitting MLA/MLC",
    "Ex MLA/MLC",
]

TreatmentType = Literal[
    "For OPD Treatment",
    "For IPD Treatment",
    "For Both IPD & OPD Treatment",
]

BillCategory = Literal[
    "Administrative Charges",
    "Room Charges",
    "Surgery Charges",
    "Dialysis Charges",
    "Oncotherapy Charges",
    "Physiotherapy Charges",
    "Diagnostics Charges",
    "Medicine Charges",
    "Implant Charges",
    "Doctor Consultation Charges",
    "Miscellaneous Charges",
]

DocumentSlot = Literal[
    "forwarding_letter",
    "prescription",
    "discharge_or_death",
    "dependency_affidavit",
    "disability_certificate",
    "referral_letter",
    "advance_sanction",
    "insurance_settlement",
    "intimation_30_days",
    "condonation_90_days",
    "appendix_a",
    "appendix_c",
    "certificate_a",
    "certificate_b",
    "format_4",
    "format_1",
    "format_2",
    "declaration_letter",
    "other_document",
    "bill_attachment",
    "identity_or_ppo_doc",
]


class UploadedDocInfo(BaseModel):
    """Metadata for a single uploaded source document and its prepared PDF."""

    doc_id: str
    original_filename: str
    original_path: str
    prepared_pdf_path: str = ""
    slot: DocumentSlot = "other_document"
    slot_locked: bool = False
    custom_name: str = ""
    notes: str = ""
    file_size_bytes: int = 0


class BillLineItem(BaseModel):
    """Single medical bill line item for Page 2 expense categories."""

    category: BillCategory = "Medicine Charges"
    sub_category: str = ""
    items_count: int = 1
    amount: float = 0.0
    bill_no: str = ""
    bill_date: str = ""  # dd/mm/yyyy
    attachment_doc_id: str = ""
    attachment_path: str = ""
    description: str = ""


class PortalAuthConfig(BaseModel):
    """Portal login info (CAPTCHA is always completed manually by user)."""

    mobile: str = ""
    password: str = ""
    ehrms_code: str = ""


class EmployeeDetails(BaseModel):
    """Page 1 - Applicant Category & Employee / Pensioner Details."""

    applicant_category: ApplicantCategory = "Pensioner"
    retired_before_2016: Literal["Yes", "No"] = "No"
    ehrms_code: str = ""
    department_name: str = ""
    directorate_name: str = ""
    has_forwarding_letter: Literal["Yes", "No"] = "Yes"
    ppo_or_id_no: str = ""
    full_name: str = ""
    father_or_husband_name: str = ""
    designation: str = ""
    basic_salary_or_pension: str = ""
    dob: str = ""  # dd/mm/yyyy
    gender: Literal["Male", "Female", "Transgender"] = "Male"
    marital_status: Literal["Unmarried", "Married", "Divorced", "Widowed"] = "Married"
    mobile_no: str = ""
    email: str = ""
    state: str = "Uttar Pradesh"
    district: str = ""
    address: str = ""
    pincode: str = ""
    pay_matrix: str = ""
    joining_or_retirement_date: str = ""  # dd/mm/yyyy


class EmployerPostingDetails(BaseModel):
    """Page 1 - Employer / Last Posted Office Details."""

    office_type: Literal[
        "HQ",
        "Regional Office",
        "District Office",
        "Block Level Office",
        "Other",
    ] = "HQ"
    office_name: str = ""
    hod_or_superintendent_name: str = ""
    hod_or_superintendent_designation: str = ""
    address: str = ""
    state: str = "Uttar Pradesh"
    district: str = ""  # Pension Paying Treasury District / Posting District
    pincode: str = ""


class PatientDetails(BaseModel):
    """Page 1 - Patient & Referral Details."""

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


class HospitalAndTreatmentDetails(BaseModel):
    """Page 1 - Treating Hospital & Treatment Details."""

    location_of_treatment: Literal["Within UP", "Outside UP"] = "Within UP"
    hospital_type: Literal["Govt.", "Pvt."] = "Pvt."
    hospital_sub_type: str = ""  # e.g., Medical College(MC), District Hospital(DH), Special Hospital(SH)
    state: str = "Uttar Pradesh"
    district: str = ""
    hospital_name: str = ""
    hospital_address: str = ""
    hospital_pincode: str = ""
    diseases: list[str] = Field(default_factory=list)
    treatment_description: str = ""
    doctor_name: str = ""
    treatment_from_date: str = ""  # dd/mm/yyyy
    treatment_to_date: str = ""  # dd/mm/yyyy
    treatment_type: TreatmentType = "For OPD Treatment"


class Page2BillingAndCompliance(BaseModel):
    """Page 2 - Advance, Insurance, Bills, Nodal Officer, and Timeline Compliance."""

    advance_taken: Literal["Yes", "No"] = "No"
    advance_amount: str = "0"
    advance_sanction_no: str = ""
    advance_sanction_date: str = ""
    insurance_claimed: Literal["Yes", "No"] = "No"
    insurance_company_name: str = ""
    insurance_claimed_amount: str = "0"
    bills: list[BillLineItem] = Field(default_factory=list)
    nodal_forwarded_to: Literal["CMO", "CMS"] = "CMO"
    intimated_within_30_days: Literal["Yes", "No"] = "Yes"
    submitted_within_90_days: Literal["Yes", "No"] = "Yes"
    delay_reason: str = ""


class Page3Documents(BaseModel):
    """Mapping of document slots to prepared PDF file paths for Page 1, 2, 3."""

    forwarding_letter_pdf: str = ""
    prescription_pdf: str = ""
    dependency_affidavit_pdf: str = ""
    disability_certificate_pdf: str = ""
    referral_letter_pdf: str = ""
    advance_sanction_pdf: str = ""
    insurance_settlement_pdf: str = ""
    discharge_or_death_pdf: str = ""
    intimation_30_days_pdf: str = ""
    condonation_90_days_pdf: str = ""
    appendix_a_pdf: str = ""
    appendix_c_pdf: str = ""
    certificate_a_pdf: str = ""
    certificate_b_pdf: str = ""
    format_4_pdf: str = ""
    format_1_pdf: str = ""
    format_2_pdf: str = ""
    other_documents: list[dict[str, str]] = Field(default_factory=list)  # [{name, pdf_path}]


class MERClaimData(BaseModel):
    """Complete structured representation of a Janhit UP MER application."""

    profile_name: str = "New MER Application"
    portal_auth: PortalAuthConfig = Field(default_factory=PortalAuthConfig)
    employee: EmployeeDetails = Field(default_factory=EmployeeDetails)
    employer: EmployerPostingDetails = Field(default_factory=EmployerPostingDetails)
    patient: PatientDetails = Field(default_factory=PatientDetails)
    treatment: HospitalAndTreatmentDetails = Field(default_factory=HospitalAndTreatmentDetails)
    page2: Page2BillingAndCompliance = Field(default_factory=Page2BillingAndCompliance)
    documents: Page3Documents = Field(default_factory=Page3Documents)
    uploaded_files: list[UploadedDocInfo] = Field(default_factory=list)
    extraction_warnings: list[str] = Field(default_factory=list)
