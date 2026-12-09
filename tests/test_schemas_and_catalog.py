from app.config import _DEPRECATED_MODEL_MAP, DEFAULT_GEMINI_MODEL
from app.portal_catalog import PORTAL_DISEASES, map_diseases_to_portal


def test_deprecated_model_mapping():
    assert DEFAULT_GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert _DEPRECATED_MODEL_MAP["gemini-2.5-flash"] == "gemini-3.5-flash-lite"


def test_portal_diseases_count_and_other():
    assert len(PORTAL_DISEASES) == 122
    assert "Thyroid Disorders" in PORTAL_DISEASES
    assert "Other" in PORTAL_DISEASES


def test_disease_mapping_synonyms_and_fallback():
    mapped = map_diseases_to_portal(
        [
            "Hypothyroidism",
            "Chronic Constipation",
            "Hepatopathy",
            "Thyroid Disorders",  # duplicate after mapping
            "Unknown Rare Syndrome XYZ",
        ]
    )
    assert mapped == ["Thyroid Disorders", "Gastritis", "Other"]


def test_empty_diseases_defaults_to_other():
    assert map_diseases_to_portal([]) == ["Other"]
