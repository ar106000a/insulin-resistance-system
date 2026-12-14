# 🎓 VIVA PREPARATION — defend your FYP with confidence

Read this twice before demo day. Examiners don't expect perfection — they expect that **you understand what you built and can be honest about its limits**.

---

## 1. Your 60-second pitch (memorise the shape, not the words)

> "Insulin resistance develops silently for years before type-2 diabetes is diagnosed. My system lets a user enter four simple inputs — age, BMI from weight and height, fasting glucose, and family history — and a machine-learning classifier trained on a real public medical dataset, selected by cross-validation, estimates their risk as Low, Medium or High, with an explanation. A lifestyle module scores diet, activity and sleep, correlates them with the risk, and a knowledge-based recommender generates prioritised advice — diet first when glucose is high. Every assessment is stored, so the system tracks trends and raises a smart alert when risk genuinely escalates, with a noise filter against one-off fluctuations. Administrators manage model versions and alert parameters from an admin console. It's a React + TypeScript frontend, a FastAPI backend, PostgreSQL, Celery and Redis, deployed with Docker, with JWT plus rotating refresh tokens, bcrypt and AES-256 encryption of personal data. It is explicitly a risk-awareness tool, not a diagnostic device."

## 2. The AI methodology (your strongest technical story)

1. **Dataset:** Pima Indians Diabetes Dataset (NIDDK) — 768 real patient records, public, widely cited.
2. **Cleaning:** zeros in glucose/insulin/BMI mean "missing" → removed → 392 usable records.
3. **Label engineering:** the dataset has no insulin-resistance label, so one is derived: an IR index in the HOMA-IR form `glucose × insulin / 405` (Matthews et al., 1985). Because Pima's insulin is **2-hour post-load** (not fasting), universal fasting cutoffs (1.9/2.9) don't apply — so risk bands are the **cohort tertiles** (bottom third = Low, middle = Medium, top third = High), a standard epidemiological technique when no universal threshold exists.
4. **Features:** exactly the SRS inputs — age, BMI, glucose, family history (pedigree ≥ 0.5 as proxy).
5. **Models compared:** Logistic Regression (scaled, balanced), Random Forest (300 trees, depth 6, balanced) and Gradient Boosting (150 shallow trees). An 80/20 stratified split, then **5-fold stratified cross-validation on the training set** to choose the model, so the test set is touched only once. Fixed seeds for reproducibility.
6. **Result:** CV macro-F1 is LR 0.678, RF 0.678, GB **0.686**, so Gradient Boosting is selected: **69.6% test accuracy, 0.70 macro-F1** on 3 classes (chance = 33%). Random Forest scored slightly higher on the single test split (72%), but CV is the more honest selector with only 392 records. Glucose dominates (~0.76 importance), then BMI and age, which is medically plausible.
7. **Deployment:** each training run is a versioned artifact registered in the `ai_models` table. An administrator compares versions and activates one in the admin console, with instant rollback. A transparent rule-based fallback answers if the model fails (SDD §11.2).

## 3. Fifteen questions examiners actually ask — with answers

**Q1. Why tree ensembles and not deep learning?**
392 usable records is small data. Deep models overfit small tabular datasets; tree ensembles handle non-linear feature interactions, need no scaling, give feature importances, and train in seconds. I compared three algorithms with 5-fold cross-validation and selected the best macro-F1. With a larger dataset (e.g., NHANES), deeper models become worth testing.

**Q2. Is ~70% accuracy good?**
For 3 classes with chance at 33% and only 392 records, ~70% (macro-F1 0.70, CV 0.69 ± 0.04) is a solid result — and I report the full confusion matrix, not just accuracy. The Medium class is hardest (it's between two neighbours). This is a screening-awareness tool; clinical use would require validated fasting-insulin data and proper clinical evaluation.

**Q3. Where did the labels come from? The dataset is about diabetes, not insulin resistance.**
Correct — that's the core data challenge I solved. I derived an IR index (HOMA-IR formula form) from glucose × insulin, then banded it by cohort tertiles because Pima's insulin is post-load. This is documented in metrics.json and stated as a limitation. The pipeline accepts any dataset with the same columns, so swapping in fasting-insulin data (e.g., NHANES) requires no code change.

**Q4. What is HOMA-IR?**
Homeostatic Model Assessment of Insulin Resistance: fasting glucose × fasting insulin / 405 (mg/dL units), published by Matthews et al. in 1985. It estimates insulin resistance from a single fasting blood sample and is the standard research surrogate for the euglycaemic clamp.

**Q5. How does the risk score (0–100) work?**
The model outputs class probabilities P(Low), P(Medium), P(High). Score = 0.5·P(Medium) + 1.0·P(High), scaled to 100 — an expected-severity measure. The displayed level is the argmax class. Both are shown, with the probabilities, so nothing is hidden.

**Q6. How does authentication work end to end?**
Registration: validate → check duplicate email → bcrypt-hash password → AES-256-GCM-encrypt contact → store. Login: verify bcrypt → issue a JWT access token (HS256, 1-hour expiry), kept only in browser memory, plus an opaque refresh token in an httpOnly cookie. Each refresh rotates the token; replaying an old one revokes the whole session (theft detection, SDD §11 "token rotation"). Five failed attempts lock the account for 5 minutes (SDD UC-04), and auth endpoints are rate-limited per IP. Every security event goes to an audit log.

**Q7. Why bcrypt and not SHA-256/MD5 for passwords?**
bcrypt is deliberately slow and salted, making brute-force and rainbow-table attacks impractical. Fast hashes like MD5/SHA are designed for speed — the opposite of what password storage needs.

**Q8. What exactly is encrypted at rest?**
The patient's name and contact number (PII), with AES-256-GCM (authenticated encryption, which detects tampering) through a custom SQLAlchemy column type, so the database only ever holds ciphertext. Passwords are bcrypt-hashed with cost 12 (one-way, not encryption). Health metrics stay numeric so trends and aggregates can be computed, and are protected by per-user access control and database-volume encryption. TLS is terminated in front of nginx. In production the app refuses to start with default keys.

**Q9. How are you protected against SQL injection?**
Every query goes through SQLAlchemy's ORM, which parameterises values — user input never becomes SQL text. Plus Pydantic validates types/ranges before anything touches the database.

**Q10. How does the smart alert avoid false alarms?**
Three gates: (1) at least two records exist; (2) the new level must be strictly worse than the previous level; (3) the new score must exceed the historical average by ≥ 0.08 — the noise margin. And one alert per record maximum (dedupe). A single weird reading can't trigger it.

**Q11. Why is the recommender "AI" if it's rules?**
It's a knowledge-based (expert-system) recommender — a classical AI technique where domain knowledge is encoded as rules and an inference/prioritisation engine selects and ranks advice per user. For health guidance, transparent rules grounded in WHO/ADA guidance are safer and more explainable than opaque generation. The SRS itself asks to "query the recommendation engine for relevant health tips" and prioritise them — which is exactly what it does (diet outranks exercise when glucose is high).

**Q12. Why FastAPI and PostgreSQL?**
FastAPI: async Python (keeps ML in the same language), automatic validation via Pydantic, auto-generated OpenAPI docs. PostgreSQL: the SDD standard — relational integrity for linked health records, UUID keys, indexing for trend queries, mature encryption/backup story. SQLAlchemy lets the same code run on SQLite as a dev fallback.

**Q13. Your SDD mentions Docker, Kubernetes, Celery, Redis. Where are they?**
`docker compose up` runs the SDD §10 deployment: nginx serving the SPA, a FastAPI API on gunicorn, a Celery worker and Celery beat on Redis, PostgreSQL 16, and a nightly backup job. Beat runs the scheduled alert sweep, the worker retrains models, and Redis caches predictions for 10 minutes. Alerts are also evaluated right after each record so UC-05's on-screen alert is immediate. The images are stateless with health checks, so they deploy to Kubernetes unchanged; I did not write Kubernetes manifests.

**Q14. How would this scale to 500 concurrent users (NFR-04)?**
The API is stateless (JWT), already runs multiple gunicorn workers, and scales by adding replicas behind a load balancer. Database connections are pooled; the model is loaded once per worker and predicts in milliseconds; Redis caches repeated inputs and holds shared rate-limit counters; retraining and sweeps run on Celery workers. I have not load-tested 500 users yet, and that is the next verification step.

**Q15. Is this a medical device? What are the ethics?**
No — and the system says so everywhere: every result carries a disclaimer, alerts advise consulting a doctor, and the SRS constraint ("analysis, not diagnosis") is enforced in the UI. Data minimisation: only what the model needs. Users see only their own records (ownership checks on every endpoint). Honest limitations are documented, which is itself an ethical requirement for health software.

## 4. Limitations & future work (say these BEFORE they ask)

- **Proxy labels:** post-load insulin → tertile bands, not clinical fasting HOMA-IR cutoffs. Future: NHANES fasting data with clinical thresholds.
- **Small dataset:** 392 usable records from one cohort (Pima women ≥21) — generalisation is limited. Future: larger, diverse, multi-cohort data; quarterly retraining (SDD risk table).
- **Self-reported inputs:** no lab integration. Future: glucometer/lab API integration.
- **Alerts are on-screen only.** Future: email/SMS through the existing Celery worker.
- **Load testing:** NFR-04 (500 concurrent users) is designed for but not yet measured.
- **No Kubernetes manifests:** the Compose stack is production-shaped; Kubernetes is the next deployment target.
- **Health metrics are not field-encrypted** (PII is), so they can be aggregated; volume-level encryption covers them.

## 5. Report chapter checklist (where everything comes from)

| Report chapter | Take from |
|---|---|
| Implementation | ARCHITECTURE.md §1–2 |
| Database design | database/schema.sql + ARCHITECTURE.md §4 + pgAdmin screenshot of tables |
| AI methodology & results | VIVA_PREP §2 + ml/artifacts/models/<version>/metrics.json + Admin › AI models screenshot |
| API design | localhost:8000/docs screenshots + routers files |
| Security | ARCHITECTURE.md §5 + OPERATIONS.md configuration table (never show real keys) |
| Testing | `pytest` output screenshot (63 passed, 93% coverage) + CI run |
| Traceability | ARCHITECTURE.md §3 (FR → UC → component → code → tests) |
| Deployment/future work | OPERATIONS.md + docker-compose.yml + VIVA_PREP §4 |

**Demo-day checklist:** laptop charged ✔ Docker Desktop running and `docker compose up -d` done ✔ `seed_demo.py` re-run for fresh alerts ✔ browser tabs pre-opened (patient on localhost:8080, admin in a private window) ✔ a sample PDF report downloaded ✔ phone hotspot as backup internet ✔ this file read twice ✔.

Good luck, Maheen — you understand this system now. Act like it. 🎓
