"""Verified Janhit UP MER portal dropdown catalogs, template URLs, and matching helpers."""

from __future__ import annotations

import difflib
from app.config import PORTAL_BASE_URL

# Verified 122 disease categories from #Specialities in MERRegistration_New (step_200.json)
PORTAL_DISEASES: list[str] = [
    "Tuberculosis (TB)",
    "Hepatitis A/B/C/E",
    "HIV/AIDS",
    "Dengue Fever",
    "Malaria",
    "Typhoid",
    "COVID-19",
    "Influenza (Flu)",
    "Measles",
    "Chickenpox",
    "Cholera",
    "Diabetes Mellitus (Type 1 & 2)",
    "Hypertension",
    "Asthma",
    "COPD",
    "Thyroid Disorders",
    "Cancer (e.g., Breast, Lung, Colon)",
    "Heart Disease (CAD, CHF)",
    "Epilepsy",
    "Arthritis (Osteoarthritis, Rheumatoid)",
    "Stroke",
    "Parkinson’s Disease",
    "Alzheimer’s Disease",
    "Multiple Sclerosis",
    "Migraine",
    "Gastritis",
    "Peptic Ulcer",
    "Liver Cirrhosis",
    "Gallstones",
    "Pancreatitis",
    "Crohn’s Disease",
    "Ulcerative Colitis",
    "Chronic Kidney Disease (CKD)",
    "Kidney Stones",
    "Urinary Tract Infections (UTI)",
    "Nephrotic Syndrome",
    "Pneumonia",
    "Pulmonary Fibrosis",
    "Psoriasis",
    "Eczema",
    "Fungal Infections (e.g., Ringworm)",
    "Vitiligo",
    "Acne",
    "Scabies",
    "Systemic Lupus Erythematosus (SLE)",
    "Sjögren’s Syndrome",
    "Ankylosing Spondylitis",
    "Depression",
    "Anxiety Disorders",
    "Bipolar Disorder",
    "Schizophrenia",
    "Obsessive-Compulsive Disorder (OCD)",
    "Congenital Heart Defect",
    "Thalassemia",
    "Cerebral Palsy",
    "Pediatric Asthma",
    "Autism Spectrum Disorder",
    "Cataract",
    "Glaucoma",
    "Retinal Disorders",
    "Diabetic Retinopathy",
    "Corneal Disorders",
    "Macular Degeneration",
    "Pregnancy / Antenatal Care",
    "Maternity / Childbirth",
    "Cesarean Section (C-Section)",
    "Ectopic Pregnancy",
    "Pregnancy Complications",
    "Infertility",
    "Uterine Fibroids",
    "Endometriosis",
    "Ovarian Cysts",
    "Fracture",
    "Joint Replacement",
    "Osteoporosis",
    "Back / Spinal Disorders",
    "Slip Disc",
    "Ligament / Tendon Injury",
    "Coronary Artery Disease (CAD)",
    "Congenital Heart Disease",
    "Heart Valve Disorders",
    "Arrhythmia",
    "Myocardial Infarction (Heart Attack)",
    "Brain Tumor",
    "Meningitis",
    "Encephalitis",
    "Dementia",
    "Peripheral Neuropathy",
    "Hernia",
    "Appendicitis",
    "Hemorrhoids / Piles",
    "Anal Fissure",
    "Intestinal Obstruction",
    "Kidney Failure / End-Stage Renal Disease",
    "Benign Prostatic Hyperplasia (BPH)",
    "Prostate Cancer",
    "Urinary Incontinence",
    "Chronic Sinusitis",
    "Tonsillitis",
    "Otitis Media",
    "Hearing Loss",
    "Deviated Nasal Septum",
    "Sleep Apnea",
    "Bronchitis",
    "Sepsis",
    "Severe Burns",
    "Major Trauma / Accident",
    "Organ Transplant",
    "Blood Cancer / Leukemia",
    "Lymphoma",
    "Hemophilia",
    "Sickle Cell Disease",
    "Dental Caries (Tooth Decay / Cavities)",
    "Gingivitis",
    "Periodontitis / Periodontal Disease",
    "Dental Abscess",
    "Impacted Tooth / Impacted Wisdom Tooth",
    "Pulpitis",
    "Tooth Fracture",
    "Oral Cancer",
    "Root Canal Treatment (RCT)",
    "Other",
]

# Verified non-blank departments rendered in #departmentId (step_106.json)
# Note: Options 41-96 on the portal are known to render blank for manual pre-2016 retired flow.
POPULATED_DEPARTMENTS: dict[str, str] = {
    "1": "ADMINISTRATIVE REFORMS DEPARTMENT",
    "2": "AGRICULTURE",
    "3": "AGRICULTURE EDUCATION",
    "4": "ANIMAL HUSBANDRY",
    "5": "PERSONNEL AND APPOINTMENT",
    "6": "AYUSH",
    "7": "BACKWARD CLASS WELFARE DEPARTMENT",
    "8": "BASIC EDUCATION",
    "9": "CANE DEVELOPMENT",
    "10": "CENTRAL GOVERNMENT",
    "11": "CIVIL AVIATION",
    "12": "CIVIL DEFENCE DEPARTMENT",
    "13": "CM OFFICE",
    "14": "COMMERCIAL TAX (STATE TAX)",
    "15": "CONSUMER PROTECTION & WEIGHTS, MEASURES",
    "16": "COOPERATIVE",
    "17": "COORDINATION DEPARTMENT",
    "18": "CULTURE",
    "19": "DAIRY DEVELOPMENT",
    "20": "DEPARTMENT OF CHARITABLE WORKS (DHARMARTH KARYA)",
    "21": "DEPARTMENT OF PUBLIC ENTERPRISES",
    "22": "DISTRICT GAZETTEER",
    "23": "DIVYANGJAN EMPOWERMENT",
    "24": "ELECTION",
    "25": "ENERGY",
    "26": "ENVIRONMENT",
    "27": "EXCISE",
    "28": "FINANCE",
    "29": "FISHERIES",
    "30": "FOOD",
    "31": "FOOD SEFETY AND DRUG ADMINISTRATION",
    "32": "FOREST",
    "33": "GOPAN DEPARTMENT",
    "34": "GOVERNOR SECRETARIAT",
    "35": "HIGHER EDUCATION",
    "36": "HOME",
    "37": "HOME GUARDS",
    "38": "HORTICULTURE",
    "39": "HOUSING AND URBAN PLANNING",
    "40": "ICDS",
}

PAY_MATRIX_OPTIONS: list[str] = [
    "5200-20200 (Level 1)",
    "5200-20200 (Level 2)",
    "5200-20200 (Level 3)",
    "5200-20200 (Level 4)",
    "5200-20200 (Level 5)",
    "9300-34800 (Level 6)",
    "9300-34800 (Level 7)",
    "9300-34800 (Level 8)",
    "9300-34800 (Level 9)",
    "15600-39100 (Level 10)",
    "15600-39100 (Level 11)",
    "15600-39100 (Level 12)",
    "37400-67000 (Level 13)",
    "37400-67000 (Level 13क)",
    "37400-67000 (Level 14)",
    "67000-79000 (Level 15)",
    "75500-80000 (Level 16)",
    "80000 (Level 17)",
    "90000 (Level 18)",
]

OFFICE_TYPES: dict[str, str] = {
    "1": "HQ",
    "2": "Regional Office",
    "3": "District Office",
    "4": "Block Level Office",
    "5": "Other",
}

DEPENDENT_RELATIONS: list[str] = [
    "Husband",
    "Wife",
    "Son",
    "Daughter",
    "Stepson",
    "Stepdaughter",
    "Brother",
    "Sister",
    "Parents",
    "Stepmother",
    "Stepchildren",
    "Self",
]

TREATMENT_TYPES: dict[str, str] = {
    "1": "For OPD Treatment",
    "2": "For IPD Treatment",
    "3": "For Both IPD & OPD Treatment",
}

# Verified official blank template URLs from RegistrationInstructions (step_284_hud.txt)
OFFICIAL_TEMPLATES: dict[str, dict[str, str]] = {
    "go_pdf": {
        "label": "GO for Medical Reimbursement",
        "url": f"{PORTAL_BASE_URL}/Content/GO/MedicalReimbursementUpdateGO.pdf",
    },
    "forwarding_letter": {
        "label": "Forwarding Letter (Vibhagiya Pramanpatra)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Vibhagiya_Pramanpatra.pdf",
    },
    "dependency_affidavit": {
        "label": "Dependent Affidavit (आश्रित शपथ पत्र)",
        "url": f"{PORTAL_BASE_URL}/Content/MERAffidavitFormat/Dependent_Affidavit.pdf",
    },
    "disability_certificate": {
        "label": "Disability Dependent Affidavit",
        "url": f"{PORTAL_BASE_URL}/Content/MERAffidavitFormat/Disability_Dependent_Affidavit.pdf",
    },
    "daughter_sister_affidavit": {
        "label": "Widowed/Divorced/Abandoned Daughter/Sister Affidavit",
        "url": f"{PORTAL_BASE_URL}/Content/MERAffidavitFormat/Sister_Daughter_Dependent_Affidavit.pdf",
    },
    "appendix_a": {
        "label": "Appendix-A / परिशिष्ट-क (Dependent Family Health Form)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Parishist_Ka.pdf",
    },
    "appendix_b": {
        "label": "Appendix-B / परिशिष्ट-ख (Advance Proforma)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Parishisht_Kha.pdf",
    },
    "appendix_c": {
        "label": "Appendix-C / परिशिष्ट-ग (Reimbursement Claim Form)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Parishisht_Ga.pdf",
    },
    "format_4": {
        "label": "Format-4 / प्रारूप-4 (Treatment Essentiality Certificate)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Upchar_Aparihaaryata_Praman_Patra.pdf",
    },
    "format_1": {
        "label": "Format-1 / प्रारूप-1 (Within-UP Claim Review)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Prarup1.pdf",
    },
    "format_2": {
        "label": "Format-2 / प्रारूप-2 (Outside-UP Claim Review)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/Prarup2.pdf",
    },
    "certificate_a": {
        "label": "Certificate-A / परिशिष्ट-ङ (OPD Treatment Certificate)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/AppendixA_Certificate_A.pdf",
    },
    "certificate_b": {
        "label": "Certificate-B / प्रमाण पत्र-ख (IPD Treatment Certificate)",
        "url": f"{PORTAL_BASE_URL}/Content/ApplicableDocuments/AppendixA_Certificate_B.pdf",
    },
}

# Common medical condition synonyms -> Portal's 122 standardized categories
DISEASE_SYNONYMS: dict[str, str] = {
    "hypothyroidism": "Thyroid Disorders",
    "hyperthyroidism": "Thyroid Disorders",
    "hypothyroid": "Thyroid Disorders",
    "tsh": "Thyroid Disorders",
    "goitre": "Thyroid Disorders",
    "constipation": "Gastritis",
    "acidity": "Gastritis",
    "gerd": "Gastritis",
    "dyspepsia": "Gastritis",
    "hepatopathy": "Other",
    "fatty liver": "Other",
    "diabetes": "Diabetes Mellitus (Type 1 & 2)",
    "sugar": "Diabetes Mellitus (Type 1 & 2)",
    "bp": "Hypertension",
    "high blood pressure": "Hypertension",
    "uti": "Urinary Tract Infections (UTI)",
    "cad": "Coronary Artery Disease (CAD)",
    "heart attack": "Myocardial Infarction (Heart Attack)",
    "ckd": "Chronic Kidney Disease (CKD)",
    "piles": "Hemorrhoids / Piles",
    "tb": "Tuberculosis (TB)",
    "rct": "Root Canal Treatment (RCT)",
    "viral fever": "Other",
}


def map_diseases_to_portal(raw_diseases: list[str]) -> list[str]:
    """Map arbitrary clinical diagnosis names onto the portal's 122 standardized disease labels."""
    mapped: list[str] = []
    lower_lookup = {d.lower(): d for d in PORTAL_DISEASES}

    for item in raw_diseases:
        cleaned = (item or "").strip()
        if not cleaned:
            continue
        low = cleaned.lower()

        if low in lower_lookup:
            choice = lower_lookup[low]
        elif low in DISEASE_SYNONYMS:
            choice = DISEASE_SYNONYMS[low]
        else:
            # Check substring synonym matches
            choice = ""
            for syn, target in DISEASE_SYNONYMS.items():
                if syn in low:
                    choice = target
                    break
            if not choice:
                # Check fuzzy match against official 122 portal labels
                matches = difflib.get_close_matches(cleaned, PORTAL_DISEASES, n=1, cutoff=0.55)
                choice = matches[0] if matches else "Other"

        if choice not in mapped:
            mapped.append(choice)

    return mapped or ["Other"]
