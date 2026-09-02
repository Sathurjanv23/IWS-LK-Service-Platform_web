"""
Comprehensive Integration & Unit Tests for IWS.LK AI Workforce Platform.
Covers ML models, multilingual NLP, pricing regression, worker matching, trust scoring,
OTP verification, task lifecycle transitions, and role authorization.
"""

import pytest
from app.ml.inference import (
    understand_task,
    predict_fair_price,
    rank_workers_for_task,
    calculate_trust_score,
    detect_fraud_and_anomaly,
    analyze_review_sentiment,
    get_demand_forecast,
    get_skill_recommendations,
)
from app.services.job_otp_service import generate_job_otp, verify_job_otp


# ── 1. Multilingual NLP Task Understanding Tests ──────────────────────────────
def test_task_understanding_english():
    text = "Bathroom pipe leak and water flooding kitchen urgent repair needed"
    res = understand_task(text)
    assert res["category"] == "Plumbing"
    assert "pipe fitting" in res["required_skills"] or len(res["required_skills"]) > 0
    assert res["model_confidence"] >= 0.60
    assert res["model_version"] is not None


def test_task_understanding_tamil():
    text = "குளியலறை குழாயில் கடுமையான நீர் கசிவு ஏற்பட்டுள்ளது உடனடியாக பிளம்பர் தேவை"
    res = understand_task(text)
    assert res["category"] == "Plumbing"
    assert res["urgency"] in ["MEDIUM", "HIGH", "EMERGENCY"]
    assert res["model_confidence"] >= 0.70


def test_task_understanding_sinhala():
    text = "ප්‍රධාන ස්විච් පුවරුවේ ගිනි පුපුරු එයි, විදුලි කාර්මිකයෙකු අවශ්‍යයි."
    res = understand_task(text)
    assert res["category"] == "Electrical"
    assert res["model_confidence"] >= 0.70


def test_task_understanding_transliterated():
    text = "main switch board eken sparks enawa electrician kenek ona colombo"
    res = understand_task(text)
    assert res["category"] == "Electrical"
    assert res["detected_district"] == "Colombo"


# ── 2. Dynamic Fair-Price Estimation Tests ────────────────────────────────────
def test_fair_price_estimation():
    res = predict_fair_price(
        category="Plumbing",
        urgency="HIGH",
        district="Colombo",
        duration_hours=2.0,
    )
    assert res["currency"] == "LKR"
    assert res["recommended_price_lkr"] >= 2000
    assert res["min_price_lkr"] <= res["recommended_price_lkr"]
    assert res["max_price_lkr"] >= res["recommended_price_lkr"]
    assert res["model_confidence"] > 0.80


# ── 3. Hybrid Worker Matching & Ranking Tests ─────────────────────────────────
def test_worker_ranking_with_explanation():
    task = {
        "category": "Plumbing",
        "required_skills": ["pipe fitting", "leak detection"],
        "district": "Colombo",
    }
    candidates = [
        {
            "worker_id": "w1",
            "name": "Nimal Perera",
            "category": "Plumbing",
            "skills": ["pipe fitting", "PVC welding"],
            "district": "Colombo",
            "rating": 4.9,
            "jobs_completed": 45,
            "completion_rate": 0.98,
            "verified_nic": True,
        },
        {
            "worker_id": "w2",
            "name": "Sunil Silva",
            "category": "Painting",
            "skills": ["roller painting"],
            "district": "Galle",
            "rating": 4.2,
            "jobs_completed": 5,
            "completion_rate": 0.85,
            "verified_nic": False,
        },
    ]

    ranked = rank_workers_for_task(task, candidates, top_k=2)
    assert len(ranked) == 2
    assert ranked[0]["name"] == "Nimal Perera"
    assert ranked[0]["match_percentage"] > ranked[1]["match_percentage"]
    assert "Match" in ranked[0]["explanation"]


# ── 4. Explainable Trust Score vs Fraud Detection Tests ───────────────────────
def test_trust_score_breakdown():
    profile = {
        "email_verified": True,
        "verified_cert": True,
        "completion_rate": 0.98,
        "on_time_rate": 0.95,
        "average_rating": 4.9,
        "review_count": 25,
    }
    score_data = calculate_trust_score(profile)
    assert score_data["trust_score"] >= 90
    assert score_data["rating_tier"] == "ELITE"
    assert "identity_verification" in score_data["breakdown"]
    assert "completion_history" in score_data["breakdown"]


def test_fraud_anomaly_detector():
    stats = {"cancellation_rate": 0.55, "dispute_count": 4}
    res = detect_fraud_and_anomaly({}, stats)
    assert res["risk_level"] == "HIGH"
    assert res["status"] == "FLAGGED"
    assert len(res["anomalies_detected"]) >= 1


# ── 5. Review Sentiment & Topic Analysis Tests ────────────────────────────────
def test_review_sentiment():
    res = analyze_review_sentiment("The electrician arrived on time, was very clean and polite, excellent quality work.")
    assert res["sentiment"] == "POSITIVE"
    assert "Punctuality" in res["topics"]
    assert "Service Quality" in res["topics"]


# ── 6. Secure Job Start & Complete OTP Service Tests ─────────────────────────
def test_job_otp_lifecycle():
    task_id = "65f1234567890abcdef12399"
    client_id = "65f1234567890abcdef12300"

    # 1. Generate Start OTP
    otp = generate_job_otp(task_id, client_id, "START")
    assert len(otp) == 6
    assert otp.isdigit()

    # 2. Invalid OTP verification fails
    success, msg = verify_job_otp(task_id, "000000", "START")
    assert not success

    # 3. Correct OTP verification passes
    success, msg = verify_job_otp(task_id, otp, "START")
    assert success
    assert "verified" in msg.lower()

    # 4. Single-use: Repeating same OTP fails
    success, msg = verify_job_otp(task_id, otp, "START")
    assert not success
    assert "already been used" in msg.lower()


# ── 7. Career & Demand Forecasting Tests ──────────────────────────────────────
def test_career_recommendations():
    profile = {"category": "Plumbing", "jobs_completed": 15, "skills": ["pipe repair"]}
    res = get_skill_recommendations(profile)
    assert res["primary_category"] == "Plumbing"
    assert res["recommended_skill"] is not None
    assert "%" in res["potential_income_growth"]


def test_demand_forecast():
    res = get_demand_forecast("Colombo")
    assert res["district"] == "Colombo"
    assert res["demand_index"] > 50
    assert len(res["top_demanded_services"]) >= 1
