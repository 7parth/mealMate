# MealMate AI — NLU Optimization: Semantic Router + Deterministic Safety

This document describes the migration of MealMate AI's Natural Language Understanding (NLU) layer from a lexicon-first, rule-heavy pipeline to a **two-layer Semantic Router + Deterministic Safety** architecture backed by **Neon Serverless Postgres (`pgvector`)**.

---

## 1. Architecture Overview

MealMate separates **Intent Discovery** (probabilistic, multilingual, code-mixed generalization) from **Safety Validation** (deterministic, bounded, unit-tested constraints):

```mermaid
flowchart TD
    U["User Utterance (EN / HI / MR / Hinglish / Marathlish)"] --> S["Deterministic Safety Bypasses<br/>(active pending_question, cancel, confirm, ordinals)"]
    S -->|No bypass| N["Code-Mixed Normalization<br/>(backend/app/lang/normalize.py)"]
    N --> E["FastEmbed ONNX<br/>paraphrase-multilingual-MiniLM-L12-v2 (384-dim)"]
    E --> V["VectorStoreBase -> NeonVectorStore<br/>(Neon Postgres + pgvector HNSW cosine KNN)"]
    V --> C{"Confidence = sim[0] * agreement"}
    C -->|">= 0.85"| High["extract_slots(query, intent, ctx)<br/>(LLM slots + Lexicon safety validation)"]
    C -->|"0.60 - 0.84"| Med["Ask Intent Confirmation<br/>('Did I get that right?')"]
    C -->|"< 0.60"| Low["Clarification Chips<br/>(top_k[:2], do not guess)"]
```

### Two-Layer Separation
1. **Layer 1 — Intent Discovery (`backend/app/agent/semantic_router.py`)**:
   - Normalizes code-mixed verb frames, embeds the utterance with `paraphrase-multilingual-MiniLM-L12-v2`, and queries `NeonVectorStore` via `VectorStoreBase` for the top-$k$ nearest exemplars.
   - The LLM is **not** responsible for intent discovery; it is only invoked for slot extraction when confidence $\ge 0.85$ and the intent is already known.
2. **Layer 2 — Deterministic Safety (`backend/app/lang/{en,hi,mr,hinglish}.py` + `llm.py`)**:
   - Lexicons are demoted from routing and retained strictly for safety-critical validation:
     - **Explicit confirmations & cancellations** (`yes`, `no`, `confirm`, `cancel`, `हाँ`, `होय`, `नको`)
     - **Ordinals** (`1st`–`5th`, `पहला`–`पांचवां`, `पहिला`–`पाचवा`)
     - **Quantities** (`1`–`10` clamp, preventing accidental huge cart quantities)
     - **Known delivery addresses** (`Hostel`, `Home`, `Office` — never saving food phrases as addresses)

---

## 2. Algorithms & Design Choices

### A. Embedding Model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim)
- **Why it fits the constraints:** Covers English, Hindi (Devanagari), Marathi (Devanagari), and Romanized Hinglish/Marathlish in a single shared 384-dimensional vector space. Runs via **FastEmbed ONNX** on CPU with no PyTorch dependency and zero API keys required.

### B. Storage: Neon Serverless Postgres + `pgvector` (`HNSW`)
- **Schema (`backend/app/db/migrations/001_exemplars.sql`):**
  - `exemplars (id, text, intent, language, embedding VECTOR(384), created_at)` with `UNIQUE (text, intent)` for idempotent seeding.
  - `exemplars_embedding_hnsw` index using `vector_cosine_ops` (`<=>` cosine distance operator) and `exemplars_language_idx` for optional `WHERE language = ...` metadata filtering.
- **Why it fits:** Neon is already available in the project, provides ACID compliance and row-level locking (eliminating SQLite's single-writer lock), supports native SQL metadata filtering alongside vector search, and scales seamlessly with HNSW.
- **Fail-fast invariant:** `backend/app/db/vector_store.py` checks `DATABASE_URL` (or its optional `NEON_DATABASE_URL` / `VECTOR_DATABASE_URL` overrides) at import time and raises `RuntimeError("DATABASE_URL is required (or set NEON_DATABASE_URL / VECTOR_DATABASE_URL to override)")` rather than silently falling back to SQLite.

### C. Confidence Aggregation: `top_scores[0] * agreement`
- Given the $k=5$ nearest neighbors from `search_similar`:
  $$\text{agreement} = \frac{\text{count}(\text{label}_i == \text{best\_label})}{k}, \quad \text{confidence} = \text{similarity}_0 \times \text{agreement}$$
- **Why it fits:** A raw top-1 cosine similarity can be overconfident when a single outlier exemplar happens to match a surface word in a code-mixed utterance. Multiplying by top-$k$ agreement penalizes ambiguous neighborhoods where neighbors disagree, cleanly separating high-confidence (`>= 0.85`), confirmation (`0.60–0.84`), and clarification (`< 0.60`) tiers.

### D. Code-Mixed Normalization (`backend/app/lang/normalize.py`)
- Maps phrase-level Hinglish/Marathlish verb frames (`book karna` → `book`, `chalu kar` → `start`, `ghyaycha aahe` → `want`, `bhej do` → `send`, `confirm kar` → `confirm`, `add kar` → `add`, `hata do` → `remove`) before embedding.
- **Why it fits:** Word-level lexicons miss morphological and phrase-level code-mixing. Normalizing verb frames bridges Romanized surface forms to the exemplar bank without replacing semantic generalization.

### E. Held-Out Evaluation Gate (`backend/app/agent/eval_set.json`, `test_nlu_accuracy.py`)
- Evaluates 250 held-out utterances (50 each for `en`, `hi`, `mr`, `hinglish`, `marathlish`) and enforces:
  - `overall > 0.85`
  - `marathi > 0.75`
  - `hinglish > 0.80`
- **Why it fits:** Turns NLU quality from subjective spot-checking into an automated, regression-tested CI gate.

---

## 3. What Was Not Chosen (and Why)

| Alternative | Why Rejected |
|---|---|
| **`sqlite-vec`** | The project does not use SQLite for vector storage; adding it would introduce a second database alongside Neon and reintroduce SQLite's single-writer lock. |
| **Chroma** | Embedded but stateful in its own persistence directory; redundant when Neon Postgres + `pgvector` is already available. |
| **Pure NumPy / FAISS** | Lacks native SQL metadata filtering (`WHERE language = ...`) and transactional persistence beyond manual save/load files. |
| **Pinecone / Qdrant** | Dedicated web-scale vector infrastructure is overkill for a few hundred exemplars and adds an unnecessary second service. |

---

## 4. Scalability, Concurrency & Cold-Start Strategy

1. **No Single-Writer Lock:** Because `exemplars` lives in Neon Postgres rather than SQLite, concurrent sessions can read and insert exemplars with full ACID compliance and row-level locking.
2. **Pooled Connections via `-pooler`:** `NeonVectorStore` connects through Neon's PgBouncer `-pooler` endpoint using `psycopg_pool.ConnectionPool(min_size=1, max_size=10, open=True)` with `prepare_threshold=None` (the `psycopg` v3 equivalent of `statement_cache_size=0`, required for PgBouncer transaction-pooling mode) and `autocommit=True` (avoiding extra `BEGIN`/`ROLLBACK` network round-trips on read-only KNN queries, cutting per-query `route()` latency from ~1120 ms to ~333 ms over WAN and sub-50 ms when co-located; measured FastEmbed CPU embed time is ~4.4 ms).
3. **Cold-Start Mitigation (4-Minute Keep-Alive):** Neon Serverless scales compute to zero after inactivity (~5 minutes), causing ~800 ms cold-start latency on the first query after suspension. In non-test mode, `backend/app/main.py` runs an async lifespan task that pings `GET /health` every **4 minutes (`240s`)** to keep the worker warm.
4. **Storage Abstraction (`VectorStoreBase`):** `SemanticRouter` accepts `VectorStoreBase` via constructor injection and never imports `NeonVectorStore`.
5. **Future Migration Trigger:** We will move off Neon to a self-hosted Postgres or a dedicated vector database only if **(a)** the HNSW index exceeds what fits comfortably on the Neon instance tier, **(b)** sustained vector write throughput exceeds what PgBouncer transaction pooling can serve within our latency SLO, or **(c)** a data-residency or cost requirement forces self-hosting. Until then, `VectorStoreBase` means such a migration touches only one new class.

---

## 5. Setup & Migration Commands

1. Set `DATABASE_URL` in `.env` (using the Neon `-pooler` connection string; `NEON_DATABASE_URL` and `VECTOR_DATABASE_URL` are optional overrides).
2. Run the migration once against Neon:
   ```bash
   psql "$DATABASE_URL" -f backend/app/db/migrations/001_exemplars.sql
   ```
   *(Note: on a fresh clone before `.env` is configured, `pytest` skips the live DB accuracy gates when `DATABASE_URL` is unset, which is expected.)*
3. Seed the exemplar bank (idempotent):
   ```python
   from app.db.vector_store import seed_exemplars
   seed_exemplars()
   ```
4. Run the accuracy gate:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest app/agent/test_nlu_accuracy.py -v
   ```
