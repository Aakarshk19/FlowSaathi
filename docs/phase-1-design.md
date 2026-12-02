# FlowSaathi — Phase 1 Product & Technical Design

## 1. Product boundaries

FlowSaathi helps people record menstrual-health data, see personalized predictions, and ask health questions in a calm, supportive chat experience. It delivers education and trend observations, never a diagnosis, prescription, or promise of accuracy. Emergency or potentially serious symptoms trigger a clear, sensitive escalation to local emergency services or a qualified clinician.

**Primary users:** menstruating adults and teens (with age-appropriate consent/experience work defined before launch). **Primary markets:** India initially; localization, data residency, clinical review, and legal requirements must be confirmed per launch market.

### Functional requirements

| Area | Required behaviour |
|---|---|
| Identity | Email/password account, Google OAuth, JWT session renewal, password reset, account export/deletion, and consent capture. |
| Daily journal | Calendar-based flow, mood, symptoms/severity, notes, medication reminders, water, sleep, and exercise logging. |
| Cycle intelligence | Historical-pattern prediction of period, ovulation and fertile window, variation range, confidence, and understandable factors. |
| Assistant | Streaming, Markdown-safe chat; conversation search/rename/pin/delete; reactions; generated title; context-aware memory retrieval. |
| Insights | Upcoming period, trend charts, summaries, AI observations grounded in recorded data, and actionable non-diagnostic wellness guidance. |
| Notifications | User-controlled period, ovulation, medication, mood, hydration, activity, sleep and daily-tip reminders. |
| Settings | Profile, cycle preferences, notification timing, assistant/data consent, data export/deletion, theme, locale and timezone. |
| Knowledge | Curated, versioned sources from trusted public-health/clinical organizations; source attribution in health answers. |

### Non-functional requirements

- **Privacy/security:** least privilege, TLS, encryption at rest through managed vendors, field-level envelope encryption for highly sensitive free text, hashed passwords (Argon2id), audit events, rate limiting, secure headers, CSRF protection for cookie endpoints, and no secrets in clients/logs.
- **Availability/performance:** API p95 under 500 ms excluding AI streaming; first chat token target under 2.5 s; graceful provider fallback; idempotent writes; background jobs for notifications/embeddings.
- **Accessibility:** WCAG 2.2 AA target, semantic controls, keyboard operation, visible focus, color-independent status, reduced-motion support, and screen-reader labels.
- **Reliability:** migrations, transactional writes, backups/PITR, retry queues with dead-letter handling, health/readiness endpoints, correlation IDs, and alerting.
- **Compliance posture:** minimize data, explicit consent, retention/deletion policy, vendor DPAs, privacy review and clinical-content review before production. Formal HIPAA/GDPR/DPDP compliance claims require counsel and operational controls, not code alone.

## 2. Architecture

The system is a modular monolith first: it keeps health-data transactions simple while preserving explicit boundaries for later extraction. The browser communicates only with FastAPI; it never accesses Neon, Chroma, model providers, or secrets directly.

```mermaid
flowchart LR
  UI[React web app] -->|HTTPS/JWT| API[FastAPI presentation]
  API --> APP[Application services]
  APP --> DOMAIN[Domain: cycles, journal, chat]
  APP --> REPO[Repository ports]
  REPO --> PG[(PostgreSQL / Neon)]
  APP --> AI[AI orchestration]
  AI --> VDB[(ChromaDB)]
  AI --> LLM[Configurable model API]
  API --> JOBS[Worker / scheduler]
  JOBS --> PG
  JOBS --> NOTIFY[Email / push provider]
  API --> OBS[Structured logs, metrics, traces]
```

### Backend module layout

```text
backend/
  app/
    api/                 # routers, request/response schemas, dependencies
    application/         # use cases and commands/queries
    domain/              # entities, value objects, policies, repository ports
    infrastructure/      # SQLAlchemy, Chroma, LLM, auth, storage, jobs
    ai/                  # orchestration, retrieval, prompts, safety, evaluators
    config/              # settings and dependency container
    tests/               # unit, integration, API, AI pipeline tests
  alembic/
frontend/
  src/
    app/ components/ features/ lib/ routes/ styles/ test/
infra/                   # Docker, deployment manifests, runbooks
docs/
```

**Dependency direction:** `api → application → domain`; infrastructure implements domain/application ports and is injected at startup. AI orchestration is called by application use cases and has no dependency on HTTP or database implementations.

## 3. Data design

PostgreSQL holds transactional, user-owned data. Chroma only holds embedding documents plus opaque IDs and minimal metadata; authoritative content and deletion state remain in PostgreSQL.

| Entity | Key fields / relationships |
|---|---|
| users | id, email, password_hash, name, timezone, locale, status, created_at |
| auth_identities | user_id, provider, provider_subject, verified_at |
| consents | user_id, type, policy_version, granted_at, revoked_at |
| user_preferences | user_id, cycle defaults, theme, assistant/privacy/notification preferences |
| cycles | user_id, start_date, end_date, period_length, source, confidence; one row per observed/predicted cycle |
| daily_logs | user_id, log_date, flow, note_ciphertext, water_ml, sleep_minutes, exercise_minutes |
| symptom_logs | daily_log_id, symptom_code/custom_label, severity(1–5), duration, note_ciphertext |
| mood_logs | daily_log_id, mood_code, intensity(1–5), note_ciphertext |
| medication_reminders | user_id, name_ciphertext, dosage_ciphertext, schedule, active |
| conversations | user_id, title, summary_ciphertext, pinned_at, last_message_at, deleted_at |
| messages | conversation_id, role, content_ciphertext, safety_flags, created_at |
| memory_items | user_id, source_type/id, text_ciphertext, topics, importance, expires_at, embedding_status |
| embeddings | owner_type/id, provider, model, vector_ref, checksum, version |
| knowledge_documents/chunks | source URL, publisher, license/review metadata, text, chunk order, vector_ref, version |
| notifications | user_id, type, scheduled_for, delivery status, payload_ciphertext |
| audit_logs | actor_id, action, target_type/id, request_id, IP hash, created_at |

All user-owned tables have `user_id` and repository queries scope on it. Dates use the user timezone; timestamps are UTC. Sensitive notes/messages and reminder details are encrypted before persistence with per-user data-encryption keys wrapped by an environment-managed KMS key.

```mermaid
erDiagram
  USERS ||--o{ CYCLES : records
  USERS ||--o{ DAILY_LOGS : writes
  DAILY_LOGS ||--o{ SYMPTOM_LOGS : contains
  DAILY_LOGS ||--o{ MOOD_LOGS : contains
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--o{ MESSAGES : has
  USERS ||--o{ MEMORY_ITEMS : derives
  USERS ||--|| USER_PREFERENCES : configures
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ CONSENTS : grants
  USERS ||--o{ AUDIT_LOGS : produces
```

## 4. API design

REST endpoints are versioned under `/api/v1`, JSON uses ISO 8601 dates/timestamps, and every mutating request validates with Pydantic, authorizes ownership, and returns a request ID. OpenAPI is generated by FastAPI.

| Resource | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `/login`, `/refresh`, `/logout`, `/password/forgot`, `/password/reset`; `GET /auth/google/start`, `/callback` |
| Profile/settings | `GET/PATCH /me`, `GET/PATCH /me/preferences`, `POST /me/export`, `DELETE /me` |
| Journal/cycles | `GET/POST /cycles`, `PATCH/DELETE /cycles/{id}`, `GET/PUT /daily-logs/{date}`, `POST/DELETE /daily-logs/{date}/symptoms`, `/moods` |
| Predictions/insights | `GET /predictions/cycle`, `GET /insights/dashboard`, `GET /calendar?month=YYYY-MM` |
| Chat | `GET/POST /conversations`, `PATCH/DELETE /conversations/{id}`, `GET /conversations/{id}/messages`, `POST /conversations/{id}/messages` (SSE stream) |
| Notifications | `GET/POST /notifications`, `PATCH/DELETE /notifications/{id}` |
| Platform | `GET /healthz`, `/readyz`, authenticated `GET /metrics` |

SSE events are `metadata`, `delta`, `citation`, `safety`, `complete`, and `error`. The API never returns encrypted raw fields to another user or exposes provider prompts/keys.

## 5. AI and RAG design

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant O as AI orchestrator
  participant D as Profile/cycle repositories
  participant V as Chroma
  participant M as Model provider
  U->>A: Message
  A->>O: authenticated request + request ID
  O->>O: intent and risk triage
  O->>D: retrieve minimum relevant profile/journal context
  O->>V: semantic search: memories + approved knowledge chunks
  O->>O: assemble bounded, source-aware prompt
  O->>M: stream completion
  O->>O: post-generation safety/citation validation
  O-->>A: safe streamed response + citations
  A-->>U: SSE events
  O->>D: persist message, summary and selected memory candidate
```

1. Validate input and classify intent (cycle, symptom, emotional support, product help, urgent safety).
2. Run deterministic red-flag rules before model use (e.g., severe bleeding, fainting, severe one-sided pain, pregnancy-related emergency indicators, self-harm). Show an immediate escalation card; the model may provide only supportive, non-delaying context.
3. Retrieve only necessary profile, recent relevant cycle/journal events, a rolling conversation summary, and top semantically similar user memories. Apply strict user-ID filters and token budgets.
4. Retrieve approved knowledge chunks by embedding similarity, source/review status, recency/version, and reranking. Include source title/URL in the response where medical claims are made.
5. Apply a system policy: empathetic tone; uncertainty; no diagnosis/prescribing; no fabricated records/citations; encourage clinical care when warranted.
6. Stream answer, then validate output for red flags, unsupported medical claims, citation mismatch, PII leakage, and unsafe instructions. Replace/block with a safe response when required.
7. Persist encrypted message content. A background task generates a concise summary and proposes memory facts; a policy gate stores only durable, user-relevant, consented facts.

Knowledge ingestion is an offline, reviewed process: acquire permitted authoritative material, retain source/license/retrieval date, normalize to Markdown/JSON, chunk with heading context, embed/version, inspect samples, and activate only after medical-content review. No broad scraping in the production request path.

## 6. Cycle prediction policy

With at least two complete historical cycles, calculate a recency-weighted moving average of cycle lengths; detect outliers with robust deviation; calculate variance; and derive a prediction interval. Recent complete cycles receive higher weight. Period duration uses a similar weighted estimate. Ovulation and fertile-window estimates are explicitly labeled estimates and use the predicted next period minus a configurable luteal-phase assumption, widened for irregularity.

Confidence combines sample size, variance, completeness, and recency. Fewer than two cycles yields a transparent low-confidence onboarding estimate rather than false precision. Stress, symptoms, and mood may inform *insights* only unless validation shows a clinically responsible predictive benefit. Every response exposes factors and a variation range, never hidden “AI certainty.”

## 7. UX wireframes and journey

Desktop uses a persistent sidebar; mobile uses bottom navigation. The visual system is soft pink, warm white, restrained gradients, high-contrast text, rounded 16px cards, and dark mode. Health status is never represented by color alone.

```text
┌──────────────┬─────────────────────────────────────────┐
│ FlowSaathi   │ Good morning, Aisha      [Profile]       │
│ Home         │ ┌ Next period ──────────┐ ┌ Insight ──┐ │
│ Calendar     │ │ In 6–9 days · 72%     │ │ mood trend│ │
│ Journal      │ └────────────────────────┘ └───────────┘ │
│ Chat         │ ┌ Cycle / mood / symptoms charts ──────┐ │
│ Insights     │ └──────────────────────────────────────┘ │
│ Settings     │ Recent chats             Daily check-in   │
└──────────────┴─────────────────────────────────────────┘
```

Journey: welcome → consent + privacy explanation → optional cycle baseline → home/dashboard → daily check-in/calendar → insight or chat → sources/care guidance → settings and data controls. The chat composer always includes a subtle medical disclaimer and an accessible emergency-help entry point.

## 8. Authentication, operations, and delivery

Authentication uses short-lived access JWTs and rotating refresh tokens stored in `HttpOnly`, `Secure`, `SameSite` cookies; refresh-token families support theft/reuse detection. Google OAuth uses PKCE, state/nonce validation, approved redirect origins, and account linking only after verified ownership. API authorization is enforced server-side for every resource.

Configuration is validated at boot from environment variables: `DATABASE_URL`, `REDIS_URL`, `JWT_*`, `GOOGLE_*`, `OPENAI_API_KEY`, `AI_PROVIDER`, `EMBEDDING_*`, `CHROMA_*`, `SUPABASE_*`, encryption/KMS settings, CORS origins, and observability DSN. Local development uses Docker Compose; production deploys frontend to Vercel and API/worker to Railway or Render, with managed Neon, Chroma deployment, and Supabase. CI runs format/lint/typecheck, tests, dependency/security scans, migrations, and build.

## 9. Testing and observability

- Unit: cycle estimator, domain policies, encryption, repositories via fakes, safety rules.
- Integration: PostgreSQL migrations/repositories, Chroma adapter, auth rotation, queue jobs.
- API: schema, authorization isolation, validation, rate limits, SSE contract.
- AI: fixture-driven retrieval, prompt budget, citation/source validation, red-flag evaluations and provider mock streaming.
- E2E: onboarding, log data, calendar, predicted cycle, chat recovery, accessibility smoke tests.

JSON logs include timestamp, service, level, request ID, route, latency and safe error class—never message bodies, notes, tokens, authorization headers or medical data. Metrics include request/error/latency, queue depth, retrieval quality proxies, model latency/cost, and safety interventions.

## 10. Implementation sequence and decisions requiring approval

1. Foundation: monorepo, Docker, CI, config, FastAPI/React shells, database migrations, auth, security baseline.
2. Cycle and journal: normalized logs, calendar, prediction engine, dashboard core.
3. AI: curated knowledge ingestion, retrieval, safety, streaming chat, conversation memory.
4. Notifications, exports/deletion, observability, accessibility hardening, test/evaluation suite, deployment runbooks.

Before Phase 2, approve: initial launch jurisdiction/age policy; model provider and budget; email/push vendor; KMS/encryption vendor; clinician/content-review owner; and whether the product will make any regulated compliance claim.

