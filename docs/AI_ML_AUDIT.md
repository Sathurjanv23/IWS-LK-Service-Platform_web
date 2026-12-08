# 06 | AI/ML audit and intelligence platform

**Status:** Verified baseline inventory (FEAT-001).

## Verified Inventory (`backend/app/ml/`)
- **Training & Data:** `data_generator.py` (synthetic Sri Lankan workforce benchmark dataset), `train_models.py`.
- **Inference:** `inference.py` loads 5 `.joblib` artifacts from `backend/app/ml/artifacts/` at FastAPI startup (`lifespan` in `main.py`).
- **Artifacts:**
  - `task_category_model.joblib` — Multilingual Character N-Gram + Calibrated Logistic Regression (`en`, `ta`, `si`, `transliterated`; 8 classes). Reported `model_metadata.json` (`2.1.0-prod`) accuracy: `1.0` on 432-sample synthetic benchmark.
  - `task_urgency_model.joblib` — Urgency classifier. Reported `urgency_macro_f1`: `0.2342` (low).
  - `price_estimator_model.joblib` — Gradient Boosting Regressor (LKR). Reported `mae_lkr`: `1319.07`, `rmse_lkr`: `1753.85`, `mape_percentage`: `10.54%`.
  - `review_sentiment_model.joblib` — Sentiment classifier.
  - `benchmark_workers.joblib` — Benchmark worker dataset/model.
- **Serving Routes (`backend/app/routes/ai_routes.py` & `recommendation_routes.py`):**
  - `POST /ai/task-understanding`, `POST /ai/price-estimate`, `POST /ai/worker-recommendations`, `GET /ai/trust-score/{user_id}`, `POST /ai/sentiment-analysis`, `GET /ai/demand-forecast`, `GET /ai/skill-recommendations`, `POST /ai/emergency-match`.
- **LLM Integration:** Optional Ollama (`OLLAMA_URL`, `OLLAMA_MODEL=llama3`) used in `chat_routes.py` (`/bot`).

## Key Findings
1. **Synthetic Training Data:** Models are trained on synthetic data (`data_generator.py`), not consented production data. Reported `1.0` category accuracy reflects synthetic benchmark overfitting, not real-world generalization.
2. **Low Urgency F1:** `urgency_macro_f1` is `0.2342`, indicating weak urgency classification.
3. **No MLOps Registry/Drift Monitoring:** Artifacts are committed directly as `.joblib` files in git; `ai_predictions_collection` logs predictions, but no automated drift detection or evaluation pipeline exists.
