# Deck Brief Data — Project 3: RAG Knowledge-Base Chatbot (Vector DB + Clickable Citations)

All numbers below were measured live on 13 Dec 2026 (Asia/Manila, PHT) on the build box (8 vCPU, 15 GiB RAM, CPU-only).
Sources: `test-evidence/verify-output.txt`, `test-evidence/benchmark-results.json`, `test-evidence/benchmark-summary.txt`, `test-evidence/benchmark-results-run1-before-refusal-strip-fix.json`.
Theme for the deck: white background, black/charcoal/grayscale only (standing rule).

## Title
**RAG Knowledge-Base Chatbot on Company & Personal Docs** — Vector DB + clickable citations, 100% free & self-hosted (Qdrant · Ollama nomic-embed-text + qwen2.5:3b · FastAPI · n8n). Author: Jhaycee Anthony P. Acain.

## Headline KPIs
- Live verification: **51/51 checks passed**, 0 failed, exit 0, 8 s (`bash scripts/verify.sh`)
- In-domain answer fact accuracy: **100.0%** (10/10); grounded 100.0%; false refusals 0.0%
- Citation validity: **100.0%** (0 invalid indices); citation precision **100.0%** (10 citations)
- Out-of-scope refusal accuracy: **100.0%** (5/5: 2 deterministic below min_score, 3 by the LLM)
- Qdrant search: **3.71 ms mean / 3.41 p50 / 5.67 p95** (n=30, 0% errors)
- Hybrid vs semantic on exact identifiers: Hit@1 **0.625 → 0.875 (+25.0 pp)**
- Software cost: **$0**

## Containers (versions & RAM, docker stats --no-stream after verify)
| Container | Image / version | RAM | Limit |
|---|---|---|---|
| rag-qdrant | qdrant/qdrant 1.20.3 | 51.86 MiB | 1 GiB |
| rag-ollama | ollama/ollama 0.40.22 (nomic-embed-text + qwen2.5:3b loaded) | 3.069 GiB | 6 GiB |
| rag-app | rag-chatbot-app:local 1.0.0 (Python 3.12.16, FastAPI 0.115.12) | 49.14 MiB | 512 MiB |
Host ports (127.0.0.1): app/UI 8095, Qdrant 6333 (REST/dashboard) + 6334 (gRPC), Ollama 11435.

## Prerequisites (mandatory slide)
| Item | Version verified | Purpose | Download / size |
|---|---|---|---|
| Docker Engine | 26.1.5 | runs all containers | docs.docker.com (Docker Desktop on Win/macOS) |
| Docker Compose v2 | 2.26.1 | `docker compose up -d --build` | bundled |
| ollama/ollama:latest | 0.40.22 | local embeddings + LLM | ≈5.07 GB image |
| nomic-embed-text | latest (137M) | 768-dim embeddings | ≈274 MB |
| qwen2.5:3b | Q4_K_M | grounded answers | ≈1.9 GB |
| qdrant/qdrant:latest | 1.20.3 | vector DB (cosine HNSW) | ≈196 MB |
| python:3.12-slim → rag-chatbot-app:local | Python 3.12.16 (image 139 MB) | FastAPI app | ≈119 MB base |
| Python pkgs (auto) | fastapi 0.115.12, uvicorn 0.34.2, httpx 0.28.1, pypdf 5.4.0, python-multipart 0.0.20 | API, PDF parsing, uploads | via requirements.txt |
| bash, curl, python3 (host) | any | verify.sh / benchmark.py (stdlib) | preinstalled / WSL2 |
| Optional: n8n | Community Edition | import workflows | free |
| Optional: Gemini API key | free tier | cloud LLM fallback (LLM_PROVIDER=gemini) | aistudio.google.com/apikey |
| Hardware | min 8 GB RAM / 4 cores / ~8 GB disk; rec. 16 GB / 8 vCPU | — | ports 8095, 6333, 6334, 11435 (127.0.0.1) |

## Verification breakdown (51 checks)
| Group | Passed |
|---|---|
| Containers & isolation (3 healthy, internal network, read-only non-root app) | 5/5 |
| Health & UI (/ 200, /api/health, /api/documents, /api/stats, security headers) | 5/5 |
| Qdrant collection (green, 768-d Cosine, 4 keyword payload indexes, 401 without key, payload fields) | 4/4 |
| Ingestion & SHA-256 dedup (6 docs/32 chunks, PDF + 5 MD, re-upload 6× skipped, ingest→skip→update→delete) | 12/12 |
| Upload security (../ and ..\ traversal 400, .exe/.sh 415, 6 MB 413, fake PDF 400, ingest-text traversal 400, no leaks) | 8/8 |
| Retrieval semantic + hybrid (top-1 correct, fields, PDF fact, bm25/hybrid_score) | 6/6 |
| Grounded chat with citations (18 days fact, valid [n], HR + PDF citations) | 5/5 |
| Out-of-scope refusal + input validation (refused, LLM not called, 422s) | 4/4 |
| n8n workflow JSON | 2/2 |

## Benchmarks
### Ingestion
- 6 docs (5 .md + 1 .pdf) → **32 chunks in 2.221 s = 14.41 chunks/s**; avg chunk 274.6 chars
- Embedding per chunk: batched mean 64.87 ms; unbatched mean/p95 62.99/84.96 ms (n=32)
- Dedup: re-upload all 6 → 6/6 skipped, 0 duplicate vectors
- Per doc: company-hr-leave-policy.md 6 chunks 431 ms; it-security-incident-runbook.md 5 chunks 384 ms; engineering-onboarding-guide.md 6 chunks 444 ms; product-api-pricing-faq.md 5 chunks 302 ms; n8n-automation-standards.md 5 chunks 328 ms; quarterly-ops-brief.pdf 5 chunks 312 ms

### Retrieval latency (n=30, hybrid, top_k=4, 0 errors)
| Stage | mean | p50 | p95 (ms) |
|---|---|---|---|
| Query embedding | 27.27 | 24.48 | 43.63 |
| Qdrant search | 3.71 | 3.41 | 5.67 |
| Hybrid BM25 rerank | 0.1 | 0.1 | 0.13 |
| /api/retrieve round trip | 34.65 | 32.21 | 53.13 |

### Retrieval quality (chunk-level gold)
| Set | Mode | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
|---|---|---|---|---|---|
| 18 natural-language | Semantic | 1 | 1 | 1 | 1 |
| 18 natural-language | Hybrid | 0.9444 | 1 | 1 | 0.9722 |
| 8 exact identifiers | Semantic | 0.625 | 0.75 | – | 0.7188 |
| 8 exact identifiers | Hybrid | 0.875 | 0.875 | – | 0.875 |

### End-to-end (10 in-domain + 5 out-of-scope, qwen2.5:3b, hybrid, top_k=4, 1 rep)
- Fact accuracy 100.0% · grounded 100.0% · false refusals 0.0% · citation validity 100.0% · citation precision 100.0% · OOS refusal 100.0%
- Latency in-domain mean/p50/p95 **2.30 / 2.26 / 3.75 s**; OOS mean 0.95 s
- Latency breakdown: LLM **90.65%**, query embedding 9.15%, Qdrant 0.2%, rerank 0.01%
- LLM speed: 13.77 tokens/s mean (min 11.89, max 15.98)
- OOS traps (max cosine → path): "What is the capital of France?" 0.4891 → below_min_score; "Give me a recipe for chicken adobo." 0.568 → llm_no_answer; "Who won the 2022 FIFA World Cup?" 0.5029 → below_min_score; "What is the company's parental leave policy?" 0.7358 → llm_no_answer; "What is Northwind Labs' current stock price?" 0.7118 → llm_no_answer
- Before/after post-check fix (run 1 → final): grounded 90.0% → 100.0%; citation precision 90.9% → 100.0% (qwen2.5:3b had appended a refusal line + stray [4] after a correct cited answer)

## 11-slide outline
1. **Title** — project name, stack, author, KPI strip (51/51, 100% facts, 100% citation validity, 100% refusal, $0)
2. **Prerequisites & Dependencies** — table above (Docker 26.1.5, Compose 2.26.1, Ollama 0.40.22 + nomic-embed-text 274 MB + qwen2.5:3b 1.9 GB, Qdrant 1.20.3, Python 3.12, optional n8n/Gemini, 8–16 GB RAM, ports)
3. **System Architecture** — User/n8n → rag-app (sanitize+dedup → chunk → retrieve → gate → generate → post-check) → Qdrant + Ollama; rag_internal_net internal
4. **Ingestion, Chunking & Citation Pipeline** — heading-aware chunks (900/150), payload fields, SHA-256 skip/update, citation post-check, sample JSON
5. **Security & Guardrails** — allowlist, traversal, 5 MB limit, PDF magic, API keys, read-only non-root, 2-layer refusal
6. **Live Verification** — 51/51 by group + container versions & RAM
7. **Ingestion & Retrieval Latency** — 32 chunks/2.221 s, 14.41 chunks/s; stage latency bar chart
8. **Semantic vs Hybrid** — grouped bars (NL Hit@1/MRR, ID Hit@1/Hit@3/MRR)
9. **End-to-End Accuracy & Latency Breakdown** — fact/citation/refusal metrics, LLM 90.65% bar, before/after fix
10. **Findings, Practical Usage & n8n** — 5 findings + use cases + 2 workflows
11. **Pros / Cons / Limitations + Next Steps & Quick Start**

## Findings & interpretation
1. Generation dominates: LLM 90.65% of time; Qdrant 3.71 ms (0.2%). Speed-ups must come from GPU/smaller model/streaming/Gemini, not the vector DB.
2. Semantic search is saturated on clean natural-language questions (Hit@1 1.0); hybrid lost one query to rank 2 (Hit@1 0.944, MRR 0.972) because BM25 boosted another "incident" chunk.
3. Hybrid wins on exact identifiers (headers, env vars, names, commands): Hit@1 0.625 → 0.875, MRR@5 0.719 → 0.875 — reason the UI defaults to Hybrid with a toggle.
4. Two-layer refusal: far-off questions (0.49–0.50 cosine) refused deterministically with no LLM call (<1 s); near-domain traps (0.57–0.74) refused by the grounded prompt. Threshold alone is not enough.
5. Deterministic post-checks matter for 3B models: fixed a real run-1 failure (grounded 90% → 100%, precision 90.9% → 100%).
6. Ingestion is cheap: 14.41 chunks/s CPU → ~2,000-chunk handbook in ≈2.3 min; dedup makes re-syncs nearly free.
7. min_score 0.55 is corpus-calibrated (in-domain min ≈0.64, off-topic max ≈0.53).

## Practical usage
HR/policy help desk · IT/security runbook assistant · engineering onboarding bot · customer-facing API FAQ · private personal KB (thesis/research PDFs, offline) · small-business SOP assistant (e.g. water refilling station). n8n: `rag-chat-n8n-workflow.json` (Webhook → HTTP /api/chat → Code format → Switch grounded/refused → Respond ×2) and `rag-ingest-n8n-workflow.json` (Webhook → HTTP /api/ingest-text → Respond); ready for Slack/Telegram/Messenger front-ends or Drive auto-ingest.

## Pros
$0 & offline/private · verifiable clickable citations · 2-layer hallucination guard + citation post-check · idempotent SHA-256 ingestion · semantic/hybrid toggle · hardened containers & API keys · n8n webhooks · small non-LLM footprint (~50 MB each)

## Cons
CPU answers ≈2.3 s mean (≈14 tok/s), slower on laptops · 3B model can over-cite/mis-phrase · hybrid α=0.7 slightly hurt one paraphrase query · ≈5 GB Ollama image

## Limitations
Small eval (6 docs/32 chunks, 18+8 retrieval queries, 15 e2e, 1 rep; near ceiling) · keyword-based fact grading · text-layer PDFs only (no OCR/tables) · in-memory BM25 (single replica) · no per-user ACL/multi-tenancy · no conversation memory · threshold must be recalibrated per corpus · on the build box models installed via SHA-256-verified fetch script (registry pull blocked by DNS proxy).

## Potential & next steps
1. 100+ question eval with human/RAGAS faithfulness 2. cross-encoder reranker + α sweep / RRF 3. streaming + GPU/Gemini benchmark 4. Qdrant native sparse vectors 5. OCR + table-aware PDF, DOCX/Drive connectors 6. OIDC auth + per-category ACL 7. conversation memory, Filipino/Cebuano 8. Slack/Messenger front-end + feedback logging. Potential: SME/school help desks, support deflection, freelance "private RAG chatbot" offering.

## Quick start
```
sh scripts/generate-env.sh
docker compose up -d --build
bash scripts/ingest-samples.sh
open http://localhost:8095
bash scripts/verify.sh        # 51/51
python3 scripts/benchmark.py
```

## Files
- Docs PDF: `/workspace/n8n-rag-chatbot/docs/RAG-Knowledge-Base-Chatbot-Documentation.pdf` (17 pages, A4)
- Zip: `/workspace/n8n-rag-chatbot.zip`
