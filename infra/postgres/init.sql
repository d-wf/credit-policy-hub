CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    source_code TEXT NOT NULL,
    title TEXT NOT NULL,
    version TEXT NOT NULL,
    content TEXT NOT NULL,
    embedding vector(64) NOT NULL,
    tsv tsvector GENERATED ALWAYS AS (
        to_tsvector(
            'simple',
            coalesce(source_code, '') || ' ' || coalesce(title, '') || ' ' || coalesce(content, '')
        )
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_policy_chunks_tsv ON policy_chunks USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_policy_chunks_doc_id ON policy_chunks (doc_id);
