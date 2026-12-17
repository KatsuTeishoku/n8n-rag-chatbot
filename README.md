# RAG Knowledge-Base Chatbot (Vector DB + Clickable Citations + n8n), v2.0.0

A 100% free, self-hosted Retrieval-Augmented Generation chatbot for company and personal documents. It runs on **Windows 11 + Docker Desktop** or on Linux, and plugs into a **self-hosted n8n**.
Built with **Qdrant** (vector DB) · **Ollama** (`nomic-embed-text` embeddings + `qwen2.5:3b` answers, with an optional free **Gemini** fallback) · **FastAPI** + a monochrome web UI · **n8n** webhooks.

Every answer cites its sources as clickable `[1]`, `[2]` badges (file, section, similarity score, exact snippet). Questions outside the knowledge base are refused instead of made up.

![Demo: upload a document, ask a question, get a cited answer, out-of-scope refusal](demo/demo.gif)

*Full demo video: [`demo/demo.mp4`](demo/demo.mp4) (26.5 s, 1280x720). Screenshots are in [`demo/`](demo/).*

## Results (measured live, CPU-only, 8 vCPU)
| Metric | Value |
|---|---|
| Live verification | `verify.sh` **52/52** · `verify.ps1` **39/39** (PowerShell 7.7.1) · n8n live integration **8/8** |
| Answer quality (10 in-domain + 5 out-of-scope) | **100%** fact accuracy · **100%** citation validity and precision · **100%** out-of-scope refusal |
| Latency | Qdrant search **3.71 ms** mean (p95 5.67 ms) · answer **2.30 s** mean (p95 3.75 s; LLM = 90.65% of the time) · through n8n + Caddy: **2.3-2.6 s** answer, **0.17 s** refusal |
| Retrieval | hybrid BM25 lifts exact-identifier Hit@1 from **0.625 to 0.875** (+25 pp) |
| Ingestion | 6 docs into 32 chunks in **2.221 s** (14.41 chunks/s); 6/6 identical re-uploads skipped (SHA-256) |
| Security | 19 checks from `scripts/security-scan.py`; see [SECURITY.md](SECURITY.md) |

## Architecture
| How it runs on Windows 11 | n8n workflows |
|---|---|
| ![Windows 11 architecture](docs/diagrams/windows11-architecture.png) | ![n8n workflows](docs/diagrams/n8n-workflows-combined.png) |

Separate diagrams: [chat workflow](docs/diagrams/n8n-rag-chat-workflow.png) · [ingest workflow](docs/diagrams/n8n-rag-ingest-workflow.png). SVGs sit next to the PNGs.

## Prerequisites (install or download first)
| Item | Version verified | Purpose / notes |
|---|---|---|
| Windows 11 (Home/Pro, 22H2+, 64-bit) | - | virtualization on in BIOS/UEFI; Windows 10 22H2 should work (untested) |
| WSL2 | latest (`wsl --install`, `wsl --update`) | the Docker Desktop backend |
| Docker Desktop | 4.x with Engine 26+ / Compose v2 (verified: Engine 26.1.5, Compose 2.26.1) | runs all containers (Linux containers, WSL2 engine) |
| PowerShell | 7.x recommended (verified 7.7.1); Windows PowerShell 5.1 is supported | `scripts/windows/*.ps1` |
| Git for Windows | optional | clone; `.gitattributes` keeps LF line endings |
| Self-hosted n8n | Project 1 stack (n8n 3.5.6 + PostgreSQL 16 + Caddy 2) | runs the two workflows |
| Images (pulled automatically) | ollama/ollama 0.40.22 (5.07 GB), qdrant/qdrant 1.20.3 (196 MB), python:3.12-slim (119 MB, makes rag-chatbot-app:local 139 MB) | |
| Models (pulled by `rag-ollama-init`) | nomic-embed-text (274 MB), qwen2.5:3b Q4_K_M (1.9 GB) | 2.204 GB volume |
| Optional | Gemini API key (free tier); NVIDIA GPU + WSL driver (`docker-compose.gpu.yml`, untested) | |

## Windows 11 Quick Start

From Command Prompt in this folder, `startRagChatbot.cmd` runs setup when `.env` is missing, then starts the stack. `stopRagChatbot.cmd` stops it. The index and the models stay.

```powershell
# 0) Docker Desktop running ("Engine running"), project unzipped or cloned to e.g. C:\Projects\n8n-rag-chatbot
cd C:\Projects\n8n-rag-chatbot
Set-ExecutionPolicy -Scope Process Bypass        # this window only
.\scripts\windows\setup.ps1                      # checks Docker/WSL2/RAM, creates .env with random secrets
.\scripts\windows\start.ps1                      # compose up --build, waits until healthy, first run pulls ~2.2 GB of models
.\scripts\windows\ingest-samples.ps1             # indexes the 6 sample docs (re-runs report "skipped")
.\scripts\windows\verify.ps1                     # expect: == RESULT: 39/39 passed, 0 failed ==
start http://localhost:8095                      # chat UI: upload your own .pdf/.md/.txt
# n8n (Project 1 stack running at https://localhost:8443)
.\scripts\windows\connect-n8n.ps1                # n8n joins the RAG network -> http://rag-app:8095
.\scripts\windows\import-n8n-workflows.ps1       # imports + publishes both workflows
.\scripts\windows\test-n8n-webhooks.ps1          # expect: == RESULT: 5/5 passed ==
.\scripts\windows\stop.ps1                       # stop (data kept); -Down removes containers; -Purge also deletes data
```
Call the webhooks yourself:
```powershell
curl.exe -k -X POST https://localhost:8443/webhook/rag-chat -H "Content-Type: application/json" -d '{\"question\":\"How many PTO days do employees get?\"}'
```
Problems? See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) (Windows issues first, plus an FAQ). **Honest status:** the Windows scripts were run with PowerShell 7.7.1 against the live Linux Docker stack (all checks passed) and linted with PSScriptAnalyzer (0 findings with the project settings, including PS 5.1 syntax compatibility). They have **not** yet run on a physical Windows 11 PC; the confirmation checklist is in the v2 PDF, section 14.

## Linux / macOS / WSL Quick Start
```bash
sh scripts/generate-env.sh && docker compose up -d --build
docker compose logs -f rag-ollama-init            # wait for the model pull
bash scripts/ingest-samples.sh && bash scripts/verify.sh     # expect 52/52
python3 scripts/n8n-live-test.py                  # n8n end-to-end test (needs the Project 1 stack + sudo docker)
```

## Hardware & cost
| | Minimum | Recommended | Measured on the build box |
|---|---|---|---|
| RAM | 8 GB (WSL VM at 6 GB or more) | 16 GB (WSL VM 8-12 GB) | rag-ollama 3.14 GiB (both models loaded) · rag-qdrant 52 MiB · rag-app 40 MiB · n8n stack ~740 MiB |
| CPU | 4 cores x86-64 | 8 threads | 8 vCPU: 2.30 s mean answer, ~15 tokens/s |
| Disk | ~12 GB free | 20 GB+ SSD | RAG images 5.41 GB + models 2.20 GB + Qdrant volume 0.46 GB = 8.07 GB; plus the n8n stack ~1.7 GB |
| GPU | none | NVIDIA 6 GB+ VRAM (optional, untested) | CPU-only |
| Monthly cost | **₱0 / $0** | ₱0 / $0 | all components are free and open source; electricity only. The optional Gemini free tier is rate-limited and sends data to Google |

## Features
- Ingests `.md`, `.txt`, `.pdf` with heading-aware chunking (900/150) and metadata; SHA-256 idempotent dedup (`skipped` / `updated`)
- Semantic (cosine HNSW) or Hybrid (0.7 cosine + 0.3 BM25) retrieval; `top_k` and `min_score` settings
- Grounded generation plus a deterministic citation post-check; refuses deterministically below `min_score` without calling the LLM
- Security: upload allowlist, size limit, filename sanitizing, PDF magic check, Qdrant key, optional app key, internal network, read-only non-root app
- Web page (15 Dec 2026): documents, the conversation, and sources sit on separate gray surfaces. A header control switches Light and Dark. The choice is stored in this browser. A first visit follows the system theme. Colors ease over 0.22 seconds. That fade is skipped when the system asks for reduced motion.

## API
| Method & path | Purpose |
|---|---|
| GET / | web chat + document manager |
| GET /api/health | versions, models ready |
| GET /api/documents · DELETE /api/documents/{doc_id} | list · delete |
| POST /api/upload (multipart: file, category) · POST /api/ingest-text {filename,text,category} | ingest |
| POST /api/retrieve · POST /api/chat {question,mode,top_k,min_score} | retrieval only · grounded answer + citations |
| GET /api/stats | collection, HNSW, payload indexes, config |

## Project structure
```
docker-compose.yml, docker-compose.gpu.yml, .env.example   stack (+ optional GPU override), placeholder config
app/                     FastAPI backend (app.py), monochrome UI (static/index.html), hardened Dockerfile
sample-docs/             6 labelled sample docs (5 .md + quarterly-ops-brief.pdf), fictional "Northwind Labs PH"
workflows/               rag-chat-n8n-workflow.json, rag-ingest-n8n-workflow.json (v2)
scripts/                 verify.sh, ingest-samples.sh, generate-env.sh, benchmark.py, n8n-live-test.py,
                         security-scan.py, build-diagrams.py, record-demo.py, build-docs*.py, ollama-fetch-model.sh
scripts/windows/         setup / start / ingest-samples / verify / connect-n8n / import-n8n-workflows /
                         test-n8n-webhooks / stop .ps1, common.ps1, PSScriptAnalyzerSettings.psd1
docs/                    Documentation PDFs (v1 + v2), diagrams/, TROUBLESHOOTING.md, deck-brief-data(-v2).md, deck v1
demo/                    demo.mp4, demo.gif, 4 screenshots
test-evidence/           verify logs (bash + PowerShell), n8n live integration, benchmarks, security checklist
SECURITY.md  CHANGELOG.md  VERSION  LICENSE
```

## Documentation
- Formal PDF: [docs/RAG-Knowledge-Base-Chatbot-Documentation-v2.pdf](docs/RAG-Knowledge-Base-Chatbot-Documentation-v2.pdf) (v1 kept for reference)
- [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md) · [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## License
[MIT](LICENSE) © 2026 Jhaycee Anthony P. Acain. Third-party models and images keep their own licenses (qwen2.5:3b is under the Qwen Research License).
