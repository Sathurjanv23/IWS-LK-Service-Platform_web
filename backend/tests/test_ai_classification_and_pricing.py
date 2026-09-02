"""
Regression and Quality Tests for AI Task Classification, Entity Extraction,
Clarification Detection, and Fair-Price Estimation in IWS.LK.
"""

import pytest
from fastapi.testclient import TestClient
from main import app
from app.ml.inference import understand_task, predict_fair_price

client = TestClient(app)


def test_software_engineer_short_input_clarification():
    """
    Short or ambiguous 'Software Engineer' input MUST resolve to IT / Software Development,
    must NOT resolve to Cleaning, must flag needs_clarification=True, and must not provide a confident price estimate.
    """
    res = understand_task("Software Engineer")
    assert res["category"] == "IT"
    assert res["subcategory"] == "Software Development"
    assert res["suggested_title"] == "Software Engineering Service"
    assert res["needs_clarification"] is True
    assert res["estimate_available"] is False
    assert res["price_estimate"] is None
    assert "project scope" in res["missing_information"]
    assert "Software Development" in res["required_skills"]
    # Ensure unmentioned skills like React or Python are NOT hallucinated
    assert "React" not in res["required_skills"]
    assert "Python" not in res["required_skills"]


def test_detailed_software_engineer_request():
    """
    Detailed software engineer prompt with tech and scope must resolve to IT,
    extract mentioned skills, flag needs_clarification=False, and calculate a realistic price range.
    """
    text = "I need a software engineer to build a React and FastAPI inventory management system within four weeks."
    res = understand_task(text)
    assert res["category"] == "IT"
    assert res["subcategory"] == "Software Development"
    assert res["needs_clarification"] is False
    assert res["estimate_available"] is True
    assert "React" in res["required_skills"]
    assert "FastAPI" in res["required_skills"]
    assert res["price_estimate"] is not None
    assert res["price_estimate"]["recommended_price_lkr"] >= 5000


def test_web_development_and_mobile_apps():
    """Verify other IT subcategories."""
    web_res = understand_task("Need a React website for my restaurant in Colombo")
    assert web_res["category"] == "IT"
    assert web_res["subcategory"] == "Web Development"
    assert "React" in web_res["required_skills"]

    mobile_res = understand_task("Mobile application developer required for Flutter Android and iOS app")
    assert mobile_res["category"] == "IT"
    assert mobile_res["subcategory"] == "Mobile App Development"
    assert "Mobile App Development" in mobile_res["required_skills"]

    fastapi_res = understand_task("Build a Python FastAPI backend API with PostgreSQL database")
    assert fastapi_res["category"] == "IT"
    assert "FastAPI" in fastapi_res["required_skills"]
    assert "Python" in fastapi_res["required_skills"]


def test_non_it_control_categories():
    """Non-IT service requests must resolve to their correct respective categories and never cross-contaminate."""
    plumbing_res = understand_task("Fix leaking water pipe in kitchen bathroom floor")
    assert plumbing_res["category"] == "Plumbing"
    assert plumbing_res["category"] != "Cleaning"
    assert plumbing_res["category"] != "IT"

    cleaning_res = understand_task("Deep clean my house and shampoo living room sofa")
    assert cleaning_res["category"] == "Cleaning"
    assert cleaning_res["category"] != "IT"

    electrical_res = understand_task("Repair electrical wiring and replace tripping circuit breaker")
    assert electrical_res["category"] == "Electrical"
    assert electrical_res["category"] != "Cleaning"

    tutor_res = understand_task("Mathematics tutor required for O/L student in Kandy")
    assert tutor_res["category"] == "Education & Tutoring"
    assert tutor_res["category"] != "IT"


def test_multilingual_inputs():
    """Verify Tamil and Sinhala inputs for IT and trades."""
    # Tamil Software Engineer
    ta_it = understand_task("மென்பொருள் பொறியாளர் (Software Engineer) தேவை")
    assert ta_it["category"] == "IT"

    # Sinhala Software Engineer
    si_it = understand_task("මෘදුකාංග ඉංජිනේරුවෙකු (Software Engineer) අවශ්‍යයි")
    assert si_it["category"] == "IT"

    # Tamil Plumbing
    ta_plumb = understand_task("குளியலறை குழாயில் நீர் கசிவு சரிசெய்ய பிளம்பர் தேவை")
    assert ta_plumb["category"] == "Plumbing"

    # Sinhala Electrical
    si_elec = understand_task("ප්‍රධාන ස්විච් පුවරුවේ ගිනි පුපුරු එයි, විදුලි කාර්මිකයෙකු අවශ්‍යයි")
    assert si_elec["category"] == "Electrical"


def test_empty_and_whitespace_input():
    """Empty or blank inputs return safe fallback requiring clarification."""
    empty_res = understand_task("")
    assert empty_res["needs_clarification"] is True
    assert empty_res["estimate_available"] is False

    blank_res = understand_task("   ")
    assert blank_res["needs_clarification"] is True


def test_api_endpoint_task_understanding():
    """Test POST /ai/task-understanding HTTP endpoint."""
    res = client.post(
        "/ai/task-understanding",
        json={"text": "Software Engineer"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "IT"
    assert data["subcategory"] == "Software Development"
    assert data["needs_clarification"] is True
    assert data["estimate_available"] is False


def test_api_endpoint_price_estimate():
    """Test POST /ai/price-estimate HTTP endpoint."""
    res = client.post(
        "/ai/price-estimate",
        json={
            "category": "IT",
            "subcategory": "Software Development",
            "urgency": "MEDIUM",
            "district": "Colombo",
            "duration_hours": 4.0,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert "recommended_price_lkr" in data
    assert data["recommended_price_lkr"] >= 5000
    assert data["currency"] == "LKR"
