"""
AI & Machine Learning Routes for IWS.LK Workforce Intelligence Platform.
Endpoints for Multimodal Task Understanding, Dynamic Fair Pricing,
Explainable Worker Matching, Trust Scoring, Demand Forecasting, and Career Growth.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authz_audit_logger,
    get_authorization_engine,
    get_policy_principal,
    require_permission,
)
from app.database import users_collection
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.ml.inference import (
    analyze_review_sentiment,
    calculate_trust_score,
    get_demand_forecast,
    get_skill_recommendations,
    predict_fair_price,
    rank_workers_for_task,
    understand_task,
)
from app.modules.authorization import (
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
)
from app.modules.authorization.engine import AuthorizationPolicyEngine
from app.utils.auth import get_current_user
from app.utils.helpers import parse_object_id, serialize_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["AI & Machine Learning"])


# ── Pydantic Request Schemas ──────────────────────────────────────────────────
class TaskUnderstandingRequest(BaseModel):
    text: str = Field(..., description="Problem description in English, Tamil, Sinhala, or Singlish/Tanglish")
    language: Optional[str] = None


class PriceEstimateRequest(BaseModel):
    category: str
    subcategory: Optional[str] = None
    urgency: str = "MEDIUM"
    district: str = "Colombo"
    duration_hours: float = 2.0


class WorkerRecommendationRequest(BaseModel):
    task_id: Optional[str] = None
    category: str
    required_skills: List[str] = []
    district: str = "Colombo"
    budget: Optional[float] = None
    limit: int = 5


class SentimentAnalysisRequest(BaseModel):
    review_text: str


class EmergencyMatchRequest(BaseModel):
    category: str
    district: str
    description: str


# ── 1. Multilingual Task Understanding ────────────────────────────────────────
@router.post("/task-understanding")
def ai_task_understanding(data: TaskUnderstandingRequest):
    """
    NLP Entity Extractor & Classifier:
    Analyzes raw text in EN/TA/SI and extracts category, subcategory, urgency, skills, and duration.
    """
    result = understand_task(data.text, data.language)
    return result


# ── 2. Dynamic Fair Price Advisor ─────────────────────────────────────────────
@router.post("/price-estimate")
def ai_price_estimate(data: PriceEstimateRequest):
    """
    Predicts fair price benchmark and confidence range in Sri Lankan Rupees (LKR).
    """
    result = predict_fair_price(
        category=data.category,
        subcategory=data.subcategory,
        urgency=data.urgency,
        district=data.district,
        duration_hours=data.duration_hours,
    )
    return result


# ── 3. Explainable Worker Recommendations ─────────────────────────────────────
@router.post("/worker-recommendations")
def ai_worker_recommendations(
    data: WorkerRecommendationRequest,
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.RECOMMENDATION_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
):
    """
    Ranks top workers for a task with match scores and natural language explanations.
    """
    # Fetch candidate workers from MongoDB
    db_workers = list(users_collection.find({"role": "WORKER"}).limit(50))
    candidate_list = [serialize_user(w) for w in db_workers]

    task_dict = {
        "category": data.category,
        "required_skills": data.required_skills,
        "district": data.district,
        "budget": data.budget,
    }

    ranked = rank_workers_for_task(task_dict, candidate_list, top_k=data.limit)
    return {"recommendations": ranked, "total_matched": len(ranked)}


# ── 4. AI Trust Score Breakdown ───────────────────────────────────────────────
@router.get("/trust-score/{user_id}")
def ai_trust_score(
    user_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AI_INSIGHT_READ,
            resource_type=ResourceType.AI_INSIGHT,
        )
    ),
):
    """
    Returns the explainable 0-100 Trust Score breakdown for a worker or client.
    """
    user = users_collection.find_one({"_id": parse_object_id(user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    target_uid = str(user["_id"])
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.AI_INSIGHT_READ,
        relationship=RelationshipPredicate.ADMIN_OR_SELF,
        facts=ResourceFacts(
            resource_type=ResourceType.AI_INSIGHT,
            resource_id=target_uid,
            owner_id=target_uid,
            target_user_id=target_uid,
        ),
        request=request,
    )

    trust_info = calculate_trust_score(user)
    return trust_info


# ── 5. Review Sentiment & Quality Mining ──────────────────────────────────────
@router.post("/sentiment-analysis")
def ai_review_sentiment(data: SentimentAnalysisRequest):
    """
    Classifies review sentiment and identifies key service quality topics.
    """
    return analyze_review_sentiment(data.review_text)


# ── 6. Geographic Demand Heatmap Forecast ─────────────────────────────────────
@router.get("/demand-forecast")
def ai_demand_forecast(
    district: str = Query("Colombo"),
    category: Optional[str] = Query(None),
):
    """
    Provides real-time demand forecasts and high-growth category insights for Sri Lankan districts.
    """
    return get_demand_forecast(district=district, category=category)


# ── 7. Worker Career & Skill Growth Recommendations ──────────────────────────
@router.get("/skill-recommendations")
def ai_skill_recommendations(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.AI_INSIGHT_READ,
            resource_type=ResourceType.AI_INSIGHT,
        )
    ),
):
    """
    Personalized career development, high-demand skill gaps, and income growth insights.
    """
    return get_skill_recommendations(current_user)


# ── 8. Emergency SOS Rapid Match ──────────────────────────────────────────────
@router.post("/emergency-match")
def ai_emergency_match(
    data: EmergencyMatchRequest,
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.RECOMMENDATION_READ,
            resource_type=ResourceType.RECOMMENDATION,
        )
    ),
):
    """
    Instant priority matching for emergency service dispatch (short circuit, burst pipe, lockout).
    """
    db_workers = list(users_collection.find({"role": "WORKER", "district": data.district}).limit(20))
    candidate_list = [serialize_user(w) for w in db_workers]

    task_dict = {
        "category": data.category,
        "required_skills": ["emergency response"],
        "district": data.district,
        "urgency": "EMERGENCY",
    }

    matched = rank_workers_for_task(task_dict, candidate_list, top_k=3)
    price_info = predict_fair_price(category=data.category, urgency="EMERGENCY", district=data.district)

    return {
        "emergency_id": f"SOS-{parse_object_id(str(current_user['_id']))[:6].upper()}",
        "priority": "IMMEDIATE_DISPATCH",
        "price_protection_lkr": price_info["recommended_price_lkr"],
        "nearest_workers": matched,
        "safety_instructions": "Turn off main water/power valve if hazard threatens premises. For medical/fire life threats, contact 119/110.",
    }
