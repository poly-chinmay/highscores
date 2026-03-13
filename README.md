# AI-Driven Adaptive Diagnostic Engine

A modular FastAPI prototype of a 1-dimensional adaptive assessment engine that estimates student ability dynamically using a simplified 1-PL Item Response Theory update loop and generates post-assessment learning recommendations.

---

## 1. Project Overview

This project implements a lightweight Computerized Adaptive Testing (CAT) backend where each answer updates an estimated student ability score (`θ`), and the next question is selected near that estimate.

Instead of serving a fixed sequence of questions, the engine continuously adjusts difficulty based on prior responses, allowing the assessment to converge toward an approximate ability level in fewer items.

Core goals:
- update student ability after every response
- select the nearest unanswered item by difficulty
- persist session state safely in MongoDB
- summarize weak areas after completion
- generate a targeted AI study plan from performance data

---

## 2. System Architecture

The project follows a **layered backend architecture** with strict separation of concerns across five structural domains:

```text
app/
├── api/            # Route handlers — HTTP boundary, input validation only
│   ├── session.py
│   ├── question.py
│   └── answer.py
├── services/       # Business logic — IRT computation, AI integration
│   ├── adaptive.py
│   └── ai_plan.py
├── repositories/   # Data access — all MongoDB queries isolated here
│   ├── question_repo.py
│   └── session_repo.py
├── models/         # Pydantic domain models — internal data contracts
│   ├── session_model.py
│   └── question_model.py
└── schemas/        # Request/response schemas — API-facing contracts
    ├── requests.py
    └── responses.py
```

**Layer responsibilities:**

| Layer | Responsibility |
|---|---|
| `api/` | Receives HTTP requests, validates input via Pydantic schemas, delegates to services |
| `services/` | Owns all business logic: ability estimation, question selection, AI plan generation |
| `repositories/` | Executes all database reads/writes; services never touch the DB driver directly |
| `models/` | Internal Python representations of domain entities |
| `schemas/` | Request bodies and response shapes exposed at the API boundary |

This separation ensures that swapping the database layer or transport layer (e.g., REST → gRPC) requires changes in exactly one module.

---

## 3. Adaptive Algorithm Logic

The engine uses a **1-Parameter Logistic (1-PL) IRT model** — also known as the Rasch model — which characterizes item difficulty as a single scalar value `b` on the same scale as student ability `θ`.

The prototype uses a simplified 1-PL logistic model:

```text
P(θ) = 1 / (1 + exp(-(θ - b)))
```

After each response:

```text
θ_new = θ_old + k * (response - P(θ))
```

Where:
- `θ` = current student ability
- `b` = question difficulty
- `k` = update rate

The updated ability is bounded to `[0.0, 1.0]` to keep early-session estimates stable in a short prototype assessment.

### Question Selection

After each ability update, the repository fetches the question whose difficulty `b` minimizes `|b - θ_new|` among unanswered items. This targets maximum Fisher information at the current ability estimate — the standard CAT selection criterion under the Rasch model.

---

## 4. MongoDB Schema Design

### Collection: `questions`

```json
{
  "_id": "ObjectId",
  "prompt": "string",
  "topic": "string",
  "tags": ["string"],
  "difficulty": "float",
  "correct_answer": "string",
  "options": ["string"]
}
```

### Collection: `user_sessions`

```json
{
  "_id": "ObjectId",
  "session_id": "string (uuid4)",
  "created_at": "datetime",
  "current_ability": "float",
  "answered_questions": [
    {
      "question_id": "string",
      "topic": "string",
      "tags": ["string"],
      "difficulty": "float",
      "is_correct": "bool"
    }
  ],
  "topic_performance": {
    "algebra": { "correct": 3, "total": 5 },
    "geometry": { "correct": 1, "total": 3 }
  },
  "status": "active | completed"
}
```

### Indexing Strategy

A compound index on `{ difficulty: 1, topic: 1 }` in the `questions` collection is defined at startup:

```python
await db.questions.create_index([("difficulty", 1), ("topic", 1)])
```

This supports the primary access pattern — range queries on `difficulty` filtered by `topic` — in `O(log n)` rather than a full collection scan. At scale, this index is the single most impactful performance decision for question selection latency under concurrent session load.

---

## 5. API Endpoints

Request and response bodies are validated via Pydantic schemas at the route layer.

---

### `POST /session/start`

Initializes a new adaptive testing session.

**Request body:**
```json
{
  "student_id": "string",
  "topic": "string",
  "max_questions": 10
}
```

**Response:**
```json
{
  "session_id": "uuid4",
  "current_ability": 0.5,
  "max_questions": 10
}
```

---

### `GET /question/next/{session_id}`

Returns the next question selected by the adaptive engine for the given session.

**Response:**
```json
{
  "question_id": "string",
  "prompt": "string",
  "options": ["string"],
  "topic": "string"
}
```

Difficulty is intentionally omitted from the response — exposing `b` to the client would invalidate the adaptive model.

---

### `POST /answer/submit`

Submits a student's answer, triggers ability update, and persists the result.

**Request body:**
```json
{
  "session_id": "string",
  "question_id": "string",
  "answer": "string"
}
```

**Response:**
```json
{
  "is_correct": true,
  "updated_ability": 0.72,
  "questions_remaining": 6
}
```

---

### `GET /session/result/{session_id}`

Returns the completed session summary and AI-generated remediation plan.

**Response:**
```json
{
  "session_id": "string",
  "final_ability": 0.68,
  "topic_performance": { "algebra": { "correct": 3, "total": 5 } },
  "hardest_difficulty_reached": 0.85,
  "ai_learning_plan": "string"
}
```

---

## 6. AI Integration

On session completion, the engine assembles a structured context payload from session state and dispatches it to the OpenAI Chat Completions API (`gpt-4o`). The prompt is constructed programmatically — not templated ad hoc — and includes:

- **Weak topics:** Topics where `correct / total < 0.5`
- **Hardest difficulty reached:** Max `b` value across all answered questions
- **Missed tags:** Tags associated with incorrectly answered questions

The model is instructed via system prompt to return a structured learning plan as plain text covering: concept gaps to address, recommended practice difficulty range, and topic sequencing advice. The output is stored on the session document and returned in the result response.

Example prompt payload generation:

```python
# services/ai_plan.py
def build_prompt(session: UserSessionModel) -> str:
    weak_topics = [t for t, p in session.topic_performance.items()
                   if p["attempted"] > 0 and p["correct"] / p["attempted"] < 0.5]
    missed_tags = list({
        tag for q in session.responses
        if not q.is_correct for tag in q.tags # (Assumes tags joined to response log)
    })
    return (
        f"Student ability estimate: {session.current_ability:.2f}\n"
        f"Weak topics: {', '.join(weak_topics)}\n"
        f"Hardest difficulty reached: {session.hardest_attempted:.2f}\n"
        f"Tags with errors: {', '.join(missed_tags)}\n"
        "Generate a targeted learning plan."
    )
```

---

## 7. AI Log

AI tools were used to accelerate development in three places:
- initial FastAPI project scaffolding
- repository and schema boilerplate
- debugging async MongoDB integration

Manual engineering decisions were still required for:
- selecting a simplified IRT update rule instead of raw score progression
- tuning bounded theta updates for short sessions
- aligning MongoDB indexes with nearest-difficulty retrieval
- refining the learning-plan prompt so outputs reflected missed tags rather than generic advice

---
which 
## 8. Design Tradeoff

A full psychometric CAT engine typically operates on a wider latent ability scale and a much larger calibrated item bank.

This prototype keeps theta bounded to `[0, 1]` and uses a small seeded question bank so convergence remains interpretable within 10 questions.

---
## 9. Running Instructions

### Prerequisites

- Python 3.11+
- MongoDB 6.0+ (local or Atlas URI)
- OpenAI API key

### Environment Setup

```bash
cp .env.example .env
```

Populate `.env`:

```env
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=adaptive_engine
OPENAI_API_KEY=sk-...
```

### Install Dependencies

```bash
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Seed the Database

```bash
python seed/seed_questions.py
```

This inserts a sample question bank with calibrated difficulty values across multiple topics.

### Run the Server

```bash
uvicorn app.main:app --reload --port 8000
```

Interactive API docs available at: `http://localhost:8000/docs`

---

## 9. Example API Flow

To simulate a complete adaptive assessment:

1. **Start a session**: `POST /session/start`
2. **Request next item**: `GET /question/next/{session_id}`
3. **Submit answer**: `POST /answer/submit`
4. **Repeat steps 2 and 3** until maximum questions are reached or session terminates.
5. **Retrieve final summary**: `GET /session/result/{session_id}`

---

## 10. Future Extensions

The current prototype implements a minimal viable adaptive engine. The following extensions represent a credible path toward a production-grade system:

**Multidimensional IRT (MIRT)**
Extend the latent trait model from a single `θ` scalar to a vector `θ ∈ ℝⁿ`, where each dimension corresponds to a distinct competency domain (e.g., algebra, logic, geometry). Item discrimination vectors replace the scalar difficulty parameter, enabling cross-domain ability estimation.

**Item Exposure Control**
Under maximum-information selection, high-information items near the mean ability concentration are systematically overexposed. A Sympson-Hetter randomization layer or content-balancing constraint would enforce maximum exposure rates per item and prevent test compromise at scale.

**Confidence-Based Stopping Rules**
Replace the fixed `max_questions` termination criterion with a standard error threshold: stop when the Standard Error of Measurement `SEM(θ) < δ` for a configurable `δ`. This reduces mean test length while preserving measurement precision — a key efficiency property of adaptive systems over fixed-form tests.

**Shadow Test Assembly**
Implement linear programming-based shadow test construction to enforce content specification constraints (topic balance, tag coverage) at each item selection step, aligning the engine with real-world CAT operational requirements.

**Ability Prior Distribution**
Replace the fixed `θ₀ = 0.5` initialization with a prior drawn from a student's historical session distribution, reducing cold-start estimation variance for returning users.

## 11. Verified Runtime Execution

A full live execution was completed against MongoDB Atlas.

Observed adaptive progression during verification:
- Initial ability: 0.5000
- After correct response on difficulty 0.55: 0.6537
- After correct response on difficulty 0.65: 0.8035
- After incorrect response on difficulty 0.85: 0.6570

Final verified session summary:
- `topic_performance` persisted correctly across topics
- `hardest_difficulty_reached` updated to 0.85
- session termination triggered correctly after max question limit

Unit verification status:
- 15 / 15 tests passing
- adaptive engine, repositories, and session flow verified

---

*Built as an internship backend prototype with AI-assisted scaffolding and manually refined adaptive logic.*
