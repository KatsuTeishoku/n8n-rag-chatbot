# Troubleshooting & FAQ - RAG Knowledge-Base Chatbot v2.0.0

Windows 11 issues come first. Run every command from the project folder in PowerShell. Status note: the scripts were verified with PowerShell 7.7.1 and Docker 26.1 on Linux. They have **not** yet been run on a physical Windows 11 PC.

## Windows 11

| Symptom | Cause | Fix |
|---|---|---|
| `setup.ps1`: "Docker engine not reachable" / `error during connect: ... dockerDesktopLinuxEngine` | Docker Desktop isn't running, or is still starting | Start Docker Desktop and wait for **Engine running** (whale icon steady), then re-run. Settings > General > *Use the WSL 2 based engine* must be ticked. |
| `wsl --status` fails / Docker asks for WSL | WSL2 isn't installed, or virtualization is off | In an **admin** terminal: `wsl --install`, reboot, `wsl --update`. Turn on Intel VT-x / AMD-V (SVM) in BIOS/UEFI. Check: Task Manager > Performance > CPU > *Virtualization: Enabled*. |
| "running scripts is disabled on this system" | PowerShell execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or run `powershell -ExecutionPolicy Bypass -File .\scripts\windows\start.ps1`. For a downloaded zip: `Get-ChildItem -Recurse \| Unblock-File` |
| Answers are very slow or rag-ollama restarts (OOM) | The WSL2 VM has too little memory (default is 50% of RAM) | Create `%USERPROFILE%\.wslconfig` with `[wsl2]`, `memory=8GB` (12GB on a 16 GB PC), `processors=6`, `swap=4GB`, then `wsl --shutdown` and restart Docker Desktop. `setup.ps1` prints how much memory Docker can see. |
| `Bind for 127.0.0.1:8095 failed: port is already allocated` | Another app is using the port | `Get-NetTCPConnection -LocalPort 8095 \| Select OwningProcess` then `Get-Process -Id <pid>`. Or change `APP_PORT`, `QDRANT_HTTP_PORT`, `QDRANT_GRPC_PORT` or `OLLAMA_PORT` in `.env` and run `start.ps1` again. Hyper-V reserves port ranges too: `netsh int ipv4 show excludedportrange protocol=tcp` |
| A container exits with `/bin/sh^M: bad interpreter` or `exec format error` | CRLF line endings from a Windows git checkout | The repo ships `.gitattributes` (LF for sh/py/yml/Dockerfile). If you cloned before it existed: `git config core.autocrlf false`, `git rm --cached -r .`, `git reset --hard`, then `start.ps1` (which rebuilds the image). |
| `.env` seems ignored / "QDRANT_API_KEY ... run scripts/generate-env.sh" | `.env` is missing, or was saved as UTF-8 **with BOM** (Notepad on older Windows) | Re-run `setup.ps1 -Force` (writes UTF-8 without BOM, LF). In VS Code: *Save with Encoding > UTF-8*. |
| Image pull or model download is slow or blocked | Antivirus web filtering, corporate proxy or firewall | Allow Docker Desktop through Windows Defender Firewall. Set a proxy in Docker Desktop > Settings > Resources > Proxies. Watch the model pull with `docker logs -f rag-ollama-init`. |
| Windows Defender is slow on the project folder | Real-time scanning of the Docker/WSL disk | Optionally exclude `%LOCALAPPDATA%\Docker\wsl` (your call, a security tradeoff). |
| n8n can't reach `http://rag-app:8095` (ECONNREFUSED / ENOTFOUND) | The n8n container isn't on the RAG network (the join is lost when n8n is re-created) | `.\scripts\windows\connect-n8n.ps1`. Or point both HTTP Request nodes at `http://host.docker.internal:8095`. |
| A webhook returns 404 "not registered" | The workflow isn't published yet, or was just re-imported | `.\scripts\windows\import-n8n-workflows.ps1`, then wait about 30 s (otherwise `docker restart n8n`). Production URLs use `/webhook/`; `/webhook-test/` only works while the editor is listening. |
| A webhook returns 500 "Error in workflow" | Bad request body, e.g. no `question`/`text` field; rag-app answers 4xx | Send JSON with `question` (chat) or `filename` + `text` (ingest). See the execution in n8n > Executions. |
| `curl` in PowerShell 5.1 acts strangely | `curl` is an alias for `Invoke-WebRequest` there | Type `curl.exe` (the scripts already do this). |
| Self-signed TLS warning at https://localhost:8443 | Caddy's internal CA | Expected for localhost. Scripts use `-k`; in the browser click *Advanced > Continue*. |
| Slow answers (5-30 s) | CPU-only inference on a laptop | Expected on CPU. Close heavy apps, keep qwen2.5:3b, try `start.ps1 -Gpu` with an NVIDIA GPU (untested), or `LLM_PROVIDER=gemini`. |
| A PDF is ingested with 0 chunks / "no extractable text" | Scanned PDF without a text layer | Run OCR first (e.g. OCRmyPDF, or *Save as text* from Word or Acrobat), or upload a .txt/.md export. |

## General

| Symptom | Fix |
|---|---|
| `/api/health` shows `models_ready:false` | Models are still downloading (about 2.2 GB): `docker logs -f rag-ollama-init`. If the pull is blocked: `sh scripts/ollama-fetch-model.sh qwen2.5:3b rag-ollama` (Linux/WSL) |
| Every question is refused | The index is empty (run ingest-samples), or `min_score` is too high for your corpus. Try 0.45-0.50 in the UI, then set `MIN_SCORE` in `.env` |
| Answers cite the wrong document | Switch to *Semantic* for paraphrased questions or *Hybrid* for exact IDs, raise `top_k`, give documents clear headings |
| Start over completely | `.\scripts\windows\stop.ps1 -Purge` (deletes the index and models), then `start.ps1` |

## FAQ

**Can I use my own PDFs or Word docs?** Yes for **PDF (with a text layer), .md and .txt**, up to 5 MB each (`MAX_UPLOAD_MB`). Upload them in the UI, run `.\scripts\windows\ingest-samples.ps1 -Folder C:\path\to\docs -Category hr`, or send them through the n8n ingest webhook. Word (.docx) isn't parsed directly yet: export it as PDF or .txt (adding python-docx is on the roadmap). Re-uploading an unchanged file is skipped (SHA-256), and a changed file replaces its old chunks.

**Can I use a bigger model or Gemini?** Yes. Set `OLLAMA_MODEL=qwen2.5:7b` (about 4.7 GB, needs about 8 GB free RAM for the WSL VM) or `llama3.1:8b` in `.env`, run `docker exec rag-ollama ollama pull <model>`, then `docker compose up -d rag-app`. For the free Gemini tier, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` (aistudio.google.com/apikey). Free-tier rate limits apply, and your questions and retrieved context go to Google. Changing the **embedding** model means re-ingesting everything, because the vectors change.

**Does it need internet?** Only once, to pull the images (about 5.4 GB) and models (about 2.2 GB). After that it runs fully offline with the default Ollama provider. Gemini mode needs internet.

**Can I use Supabase pgvector instead of Qdrant?** Yes, by swapping the vector store, but that isn't implemented in this repo. Replace the Qdrant calls in `app/app.py` (create collection, upsert, search, delete by `doc_id`) with a `vector(768)` table and an HNSW index, `ORDER BY embedding <=> $1`. Supabase's free tier works, or self-host Postgres with pgvector. Expect a similar quality and a slightly higher search latency than the measured 3.71 ms.

**Can several people use it?** Yes, on one PC or a LAN with `RAG_API_KEY` set. There are no per-user permissions yet (see the roadmap).

**Does it work on Windows 10 or macOS?** Windows 10 22H2 with WSL2 and Docker Desktop should work (untested). On macOS, use Docker Desktop and the bash scripts.

**How much does it cost?** ₱0 / $0 a month for software. You pay only for electricity and your own hardware. Gemini's free tier is optional and rate-limited.
