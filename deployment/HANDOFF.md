# Handoff for deployment — NOT DEPLOYED

React is the primary frontend, Python/FastAPI the backend and PostgreSQL the hosting database. Streamlit remains the separate Python engine. SQLite is only a development fallback. The code is prepared for the existing Takeshy24/ASM-lite GitHub repository. Hosting remains undeployed.

## Frontend

Build `cd frontend && npm ci && npm run build`; publish frontend/dist as a static site. Set VITE_API_URL and VITE_ENGINE_URL to the HTTPS service URLs before building. public/_redirects provides SPA fallback for compatible static hosts. Never put secrets in VITE_ variables.

## FastAPI and PostgreSQL

Use backend as service root. Install requirements.txt with constraints-ai.txt. Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Health check: /health. Set ASM_DATABASE_URL to a PostgreSQL psycopg URL, including provider-required SSL; ASM_SECRET_KEY, ASM_ADMIN_PASSWORD, ASM_SERVICE_TOKEN, ASM_CORS_ORIGINS (exact frontend origin), ASM_LLM_URL, ASM_CHAT_OLLAMA_URL, ASM_LLM_MODEL and ASM_UI_URL. Run `alembic upgrade head` as release command. Keep ASM_SCAN_ENABLED=false. Production monitoring requires Redis. Back up any existing database before migration.

## Streamlit engine

Install backend/requirements.txt and streamlit_app/requirements.txt. Entry point: streamlit_app/app.py. Set ASM_API_URL to the HTTPS FastAPI URL. Streamlit Community Cloud may import the code after the next developer authorizes the repository. Keep secrets in hosting settings. The engine authenticates against FastAPI separately; never pass JWT in a URL.

## Free hosting constraints

A static frontend and a small API/database may fit free tiers, subject to current quotas and availability. A 3B Ollama model will not fit a typical free 512 MB API instance: point ASM_CHAT_OLLAMA_URL at an authorized reachable Ollama server. Unavailable inference returns 503 honestly. Verify free-tier terms, sleep policies, resource limits and PostgreSQL SSL at deployment time; no zero-cost complete AI hosting is guaranteed.

## GitHub handoff

Review .gitignore and choose a code license. The principal dataset is datasets/tranco/: ten verified historical lists and twelve policy replays. Review original Tranco redistribution terms; synthetic LLM examples are testing fixtures only. The owner has authorized this repository update. Deploy hosting only when separately authorized. Do not upload .env, SQLite databases, local n8n state, output/, tmp/, recordings or conversations. CI is provided and contains no deployment job.

## Before release

Run tests and frontend build. Verify PostgreSQL migrations, all roles, audit integrity, ES/EN and themes. Test voice on HTTPS with microphone consent and a browser without recognition support. Verify unavailable-model recovery, exact CORS origins and engine HTTPS URL. Configure backups and rotate development credentials. Publish and deploy only after these checks.

Official references checked 2026-12-01: https://render.com/docs/free and https://docs.streamlit.io/deploy/streamlit-community-cloud .

For the standalone Streamlit engine set ASM_ENGINE_ONLY=true. Its first view is the trained Tranco AI engine, followed by the twelve-policy study. All authenticated roles can consult metrics; inference requires Administrator or Analyst. Existing full Streamlit views remain available for local maintenance when this flag is false. React UI is bilingual; original evidence and backend category/status identifiers retain their source values. Browser speech support varies; HTTPS and microphone permission must be verified on the final host.

Validation 2026-12-01: React production build passed; backend suite 30/30 passed, including model inference, role restrictions, input validation and auditing. Streamlit AppTest rendered the central model, real metrics, EDA, training and inference form. The Tranco study is separate from synthetic LLM benchmarks. Actual microphone hardware and target-host deployment have not been exercised.

## Article integration

Package backend/app/data/tranco/study.json with the API (the Docker COPY app includes it). React route /tranco and Streamlit Estudio Tranco load the authenticated, audited API. The standalone engine exposes Tranco and AI evaluation. Run python scripts/align_tranco.py before release; it validates the archived raw data and reproduces twelve policies. Raw data belong in datasets/tranco, not in the operational asset inventory. No network scans are performed. The updated article includes the executed CRISP-DM reentry experiment. Model inference is central in React and Streamlit.

## Central trained model

Install `pip install -r backend/requirements.txt -c backend/constraints-ai.txt`. Ship backend/app/data/tranco/reentry_model.joblib, ai_report.json and test_examples.json together. The API verifies the model hash and sklearn version before inference and fails with 503 on mismatch. Never accept user-uploaded joblib files. Endpoints: GET /api/research/tranco/ai, POST /api/research/tranco/predict (Administrator/Analyst only). All model usage is audited in the configured PostgreSQL database. The predictive model runs in the API process and does not require Ollama; Ollama remains the conversational provider. No external deployment has been performed.
