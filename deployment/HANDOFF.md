# Render deployment — verified 2026-12-02

React is the primary frontend, Python/FastAPI the backend and PostgreSQL the hosting database. Streamlit presents the Python engine. SQLite is only a development fallback. Code and the real Tranco dataset are published in https://github.com/Takeshy24/ASM-lite. The owner authorized deployment, completed on Render using render.yaml at commit d5eb75ff70cc87840a9a84f32fc0417ac5f97765.

## Live services and verification

| Component | URL / Render ID | Plan |
| --- | --- | --- |
| React | https://asm-lite-takeshy-web.onrender.com — srv-dc889utg1s2s7392f94g | Free static site |
| FastAPI | https://asm-lite-takeshy-api.onrender.com — srv-dc887qdg1s2s739297q0 | Free |
| Streamlit | https://asm-lite-takeshy-engine.onrender.com — srv-dc8890dg1s2s7392cnt0 | Free |
| PostgreSQL 16 | dpg-dc8879lg1s2s73927oq0-a | Free; expires 2027-01-01 |

Blueprint: https://dashboard.render.com/blueprint/exs-dc88755g1s2s73927ch0 . Automatic Blueprint sync and individual automatic deployments are disabled; updates require a deliberate manual sync/deploy.

Verified HTTPS API /health, successful PostgreSQL migrations, login from React and Streamlit, and inference through both interfaces. Inputs previous_rank=99000 and onset_rank_capped=105000 produced probability 0.2830800601794759, model hist_gradient_boosting, human_review_required. PostgreSQL audit displayed both prediction events. GitHub Actions validation succeeded for the deployed commit. Physical microphone behavior has not been tested.

Access: username admin. Retrieve the existing generated password from the API service's Environment page, ASM_ADMIN_PASSWORD. Do not publish it or use the local development password. Render also generated the signing key and service token. The database permits no public inbound IPs; the API uses its internal connection string. Streamlit uses the HTTPS API.

Free PostgreSQL expires January 1, 2027. Export and migrate the data before expiry; no backup or paid upgrade has been scheduled. Free web instances sleep after inactivity and share the workspace's monthly instance-hour allowance. Ollama, active scanners and n8n are not deployed. Tranco prediction does not require them. The model experiment JSON retains its historical predeployment description; this section records the current operational status.

## Frontend

Build `cd frontend && npm ci && npm run build`; publish frontend/dist as a static site. Set VITE_API_URL and VITE_ENGINE_URL to the HTTPS service URLs before building. public/_redirects provides SPA fallback for compatible static hosts. Never put secrets in VITE_ variables.

## FastAPI and PostgreSQL

Use backend as service root. Install requirements.txt with constraints-ai.txt. Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Health check: /health. Set ASM_DATABASE_URL to a PostgreSQL psycopg URL, including provider-required SSL; ASM_SECRET_KEY, ASM_ADMIN_PASSWORD, ASM_SERVICE_TOKEN, ASM_CORS_ORIGINS (exact frontend origin), ASM_LLM_URL, ASM_CHAT_OLLAMA_URL, ASM_LLM_MODEL and ASM_UI_URL. Run `alembic upgrade head` as release command. Keep ASM_SCAN_ENABLED=false. Production monitoring requires Redis. Back up any existing database before migration.

## Streamlit engine

The Render service installs streamlit_app/requirements.txt with backend/constraints-ai.txt. Entry point: streamlit_app/app.py. ASM_API_URL references the HTTPS FastAPI URL; ASM_ENGINE_ONLY=true. Keep secrets in hosting settings. The engine authenticates against FastAPI separately; never pass JWT in a URL.

## Free hosting constraints

A static frontend and a small API/database may fit free tiers, subject to current quotas and availability. A 3B Ollama model will not fit a typical free 512 MB API instance: point ASM_CHAT_OLLAMA_URL at an authorized reachable Ollama server. Unavailable inference returns 503 honestly. Verify free-tier terms, sleep policies, resource limits and PostgreSQL SSL at deployment time; no zero-cost complete AI hosting is guaranteed.

## GitHub handoff

Review .gitignore and choose a code license. The principal dataset is datasets/tranco/: ten verified historical lists and twelve policy replays. Review original Tranco redistribution terms; synthetic LLM examples are testing fixtures only. The owner authorized this repository update and deployment. Do not upload .env, SQLite databases, local n8n state, output/, tmp/, recordings or conversations. CI is provided and contains no deployment job.

## Before release

Run tests and frontend build. Verify PostgreSQL migrations, all roles, audit integrity, ES/EN and themes. Test voice on HTTPS with microphone consent and a browser without recognition support. Verify unavailable-model recovery, exact CORS origins and engine HTTPS URL. Configure backups and rotate development credentials. Publish and deploy only after these checks.

Official references checked 2026-12-01: https://render.com/docs/free and https://docs.streamlit.io/deploy/streamlit-community-cloud .

For the standalone Streamlit engine set ASM_ENGINE_ONLY=true. Its first view is the trained Tranco AI engine, followed by the twelve-policy study. All authenticated roles can consult metrics; inference requires Administrator or Analyst. Existing full Streamlit views remain available for local maintenance when this flag is false. React UI is bilingual; original evidence and backend category/status identifiers retain their source values. Browser speech support varies; HTTPS and microphone permission must be verified on the final host.

Validation 2026-12-01: React production build passed; backend suite 30/30 passed, including model inference, role restrictions, input validation and auditing. Streamlit AppTest rendered the central model, real metrics, EDA, training and inference form. The Tranco study is separate from synthetic LLM benchmarks. Target-host verification followed on 2026-12-02 as recorded above; actual microphone hardware has not been exercised.

## Article integration

Package backend/app/data/tranco/study.json with the API (the Docker COPY app includes it). React route /tranco and Streamlit Estudio Tranco load the authenticated, audited API. The standalone engine exposes Tranco and AI evaluation. Run python scripts/align_tranco.py before release; it validates the archived raw data and reproduces twelve policies. Raw data belong in datasets/tranco, not in the operational asset inventory. No network scans are performed. The updated article includes the executed CRISP-DM reentry experiment. Model inference is central in React and Streamlit.

## Central trained model

Install `pip install -r backend/requirements.txt -c backend/constraints-ai.txt`. Ship backend/app/data/tranco/reentry_model.joblib, ai_report.json and test_examples.json together. The API verifies the model hash and sklearn version before inference and fails with 503 on mismatch. Never accept user-uploaded joblib files. Endpoints: GET /api/research/tranco/ai, POST /api/research/tranco/predict (Administrator/Analyst only). All model usage is audited in the configured PostgreSQL database. The predictive model runs in the deployed API process and does not require Ollama; Ollama remains the separately configured conversational provider.
