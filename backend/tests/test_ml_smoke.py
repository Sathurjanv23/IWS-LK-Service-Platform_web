"""Deterministic ML artifact loading, trust confinement, and inference smoke tests."""

import json
import os
import pytest

from app.ml import inference


def test_ml_artifacts_exist_and_load_deterministically():
    inference.load_models()
    assert inference._CATEGORY_MODEL is not None
    assert inference._URGENCY_MODEL is not None
    assert inference._PRICE_MODEL_DATA is not None
    assert inference._SENTIMENT_MODEL is not None
    assert inference._BENCHMARK_WORKERS is not None
    assert inference._METADATA is not None


def test_metadata_records_verified_urgency_f1():
    meta_path = os.path.join(inference.ARTIFACTS_DIR, "model_metadata.json")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    assert meta["models"]["task_classifier"]["metrics"]["urgency_macro_f1"] == 0.2342
    assert meta["dataset_origin"] == "IWS.LK Sri Lanka Workforce Benchmark"


def test_untrusted_joblib_paths_rejected():
    with pytest.raises(ValueError):
        inference._safe_load_joblib("../evil.joblib")
    with pytest.raises(ValueError):
        inference._safe_load_joblib("not_a_model.pkl")


def test_inference_smoke_and_fallback():
    res1 = inference.understand_task("Fix leaking kitchen sink pipe in Colombo")
    res2 = inference.understand_task("Fix leaking kitchen sink pipe in Colombo")
    assert res1["category"] == res2["category"] == "Plumbing"

    price = inference.predict_fair_price("Plumbing", "Pipe Repair", "MEDIUM", "Colombo", 2.0)
    assert price["recommended_price_lkr"] > 0

    blank = inference.understand_task("")
    assert blank["needs_clarification"] is True
