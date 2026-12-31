# credit-policy-hub

[![CI](https://github.com/d-wf/credit-policy-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/d-wf/credit-policy-hub/actions/workflows/ci.yml)

Internal search and Q&A desk for credit underwriting manuals, risk policies, and BCB/CMN regulatory circulars. Built so analysts get exact clause citations without sending borrower PII to external LLM APIs.

## Architecture

```mermaid
flowchart LR
    UI["Next.js Web App<br/>(apps/web)"] --> API["FastAPI Service<br/>(services/api)"]
    API --> PII["PII Redaction<br/>(CPF / CNPJ / Accounts)"]
    PII --> CACHE["Redis<br/>(Cache + Rate Limit)"]
    PII --> DB["PostgreSQL + pgvector<br/>(Vector + FTS Hybrid)"]
    DB --> RERANK["Reranker + LLM"]
```

## Repository Layout

```text
credit-policy-hub/
├── apps/
│   └── web/                  # Next.js 15 (TypeScript strict) analyst UI + SSE citations
├── infra/
│   └── postgres/init.sql     # pgvector extension + policy_chunks table (vector + tsvector)
├── services/
│   └── api/
│       ├── app/
│       │   ├── api/          # FastAPI routers (health, documents, search, query SSE)
│       │   ├── core/         # Config, Redis/in-memory query cache, rate limiter
│       │   ├── generation/   # Grounded answer synthesis with clause citations
│       │   ├── ingestion/    # Policy chunking & metadata extraction
│       │   ├── privacy/      # CPF, numeric/alphanumeric CNPJ, account & email masking
│       │   └── retrieval/    # Hybrid search (pgvector + tsvector), RRF & reranking
│       └── tests/            # pytest unit and API suite
└── docker-compose.yml
```

## Key Decisions

- **`pgvector` in PostgreSQL over a dedicated vector DB:** Keeps policy versions, document ACLs, and embeddings in one transactional database.
- **Hybrid search (dense + `tsvector`) with reranking:** Pure vector search often misses exact regulatory codes (`CMN 4.966`, `SCR 3040`, `CET`), while lexical search catches them.
- **PII masking before model calls:** Redacts CPF, CNPJ, and bank account numbers before prompts leave the service boundary.

## Local Setup

```bash
cp .env.example .env
docker compose up --build
```

### Run Checks

```bash
cd services/api && ruff check . && mypy app tests && pytest
cd apps/web && npm run typecheck && npm run build
```
