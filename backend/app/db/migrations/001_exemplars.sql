-- Enable pgvector extension on Neon Serverless Postgres
CREATE EXTENSION IF NOT EXISTS vector;

-- Exemplar bank for semantic intent routing (384-dim paraphrase-multilingual-MiniLM-L12-v2)
CREATE TABLE IF NOT EXISTS exemplars (
    id BIGSERIAL PRIMARY KEY,
    text TEXT NOT NULL,
    intent TEXT NOT NULL,
    language TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT exemplars_text_intent_uniq UNIQUE (text, intent)
);

CREATE INDEX IF NOT EXISTS exemplars_embedding_hnsw
    ON exemplars USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS exemplars_language_idx
    ON exemplars (language);
