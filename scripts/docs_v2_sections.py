# v2 sections for build-docs-v2.py (executed in the same namespace: table, esc, H, ROOT, V2, V2P...).
import json as _json, re as _re, html as _html
TE = f"{ROOT}/test-evidence"
def md(s):
    s = _html.escape(s, quote=False)
    s = _re.sub(r'\x60([^\x60]+)\x60', r'<code>\1</code>', s)
    s = _re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
    s = _re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1', s)
    return s.replace('\\|', '|')
def img(name, cap, w='100%'):
    return f'<div class="fig"><img src="file://{ROOT}/docs/diagrams/{name}" style="width:{w};border:1px solid #ccc"><div class="cap">{cap}</div></div>'
def sections(text, pat):
    out, cur = {}, None
    for line in text.splitlines():
        m = _re.match(pat, line)
        if m: cur = m.group(1).strip(); out[cur] = [0, 0]
        elif cur and '[PASS]' in line: out[cur][0] += 1
        elif cur and '[FAIL]' in line: out[cur][1] += 1
    return out
# ---- evidence ----
mem2 = {m.group(1): m.group(2) for m in _re.finditer(r"^\s+(rag-\w+)\s+[\d.]+%\s+([\d.]+\w+) /", V2, _re.M)}
sect2 = sections(V2, r"-- \d+\. (.+)")
PSO = open(f"{TE}/verify-windows-ps-output.txt").read()
ps_verify = PSO.split('### 4.')[1].split('### 5.')[0]
psP, psT, psF, psS = _re.search(r"RESULT: (\d+)/(\d+) passed, (\d+) failed \((\d+) s\)", ps_verify).groups()
pssect = sections(ps_verify, r"== \d+\. (.+)")
ps_ver = _re.search(r"PowerShell (\d+\.\d+\.\d+)", PSO).group(1)
ps_ing = PSO.split('### 3.')[1].split('### 4.')[0]
ps_ing_sum = _re.search(r"Summary: (.+)", ps_ing).group(1)
ps_wh = PSO.split('### 8.')[1].split('### 9.')[0]
ps_wh_rows = [[esc(m.group(2)), m.group(1), m.group(3)] for m in _re.finditer(r"\[(PASS|FAIL)\] (.+?) \((HTTP \d+(?:, [\d.]+ ms)?)\)", ps_wh)]
ps_wh_res = _re.search(r"RESULT: (\d+/\d+)", ps_wh).group(1)
neg = _re.search(r"RESULT: (\d+/\d+) passed, (\d+) failed", PSO.split('### 5.')[1]).groups()
pssa_def = _re.search(r"default rules \(no settings\): (\d+)", PSO).group(1)
pssa_proj = _re.search(r"project settings .*?: (\d+) findings", PSO).group(1)
NL = open(f"{TE}/n8n-live-integration.txt").read()
nl_rows = []
for blk in NL.split('\n-- ')[1:]:
    m = _re.match(r"([AB]\d) (rag-\w+): (.+)", blk)
    if not m: continue
    code = _re.search(r"HTTP (\d+)\s+latency ([\d,.]+) ms", blk); resp = _re.search(r'response: (\{.*)', blk)
    st = _re.search(r'"status": "(\w+)"', resp.group(1)).group(1) if resp else '?'
    nl_rows.append([m.group(1), m.group(2), esc(m.group(3)), code.group(1), st, code.group(2) + ' ms', 'PASS' if f"[PASS] {m.group(1)}" in NL else 'FAIL'])
nl_exec = _re.findall(r"^\s+(\d+) \| (RAG-KB-[\w-]+) \| (\w+) \| (\w+) \| ([\d: -]+) \| (\d+)$", NL, _re.M)
nl_res = _re.search(r"RESULT: (\d+/\d+)", NL).group(1)
nl_date = _re.search(r"test (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", NL).group(1)
n8n_ver = _re.search(r"n8n version: (\S+)", NL).group(1)
SEC = _json.load(open(f"{TE}/security-checklist.json"))
sc = SEC['counts']
# ---------------- 12. Windows start ----------------
steps = [
 ["1", "Install prerequisites (section 2.4); start Docker Desktop and wait for “Engine running”.", "<code>docker version</code>", "Client + Server versions, OSType linux"],
 ["2", "Unzip <code>n8n-rag-chatbot.zip</code> to e.g. <code>C:\\Projects\\n8n-rag-chatbot</code> (or <code>git clone</code>), open PowerShell there.", "<code>cd C:\\Projects\\n8n-rag-chatbot</code><br><code>Set-ExecutionPolicy -Scope Process Bypass</code>", "—"],
 ["3", "First-time setup: Docker/WSL2/RAM checks and <code>.env</code> with random secrets (UTF-8 no BOM, owner-only ACL).", "<code>.\\scripts\\windows\\setup.ps1</code>", "“Created …\\.env with a random 64-hex-char QDRANT_API_KEY” · “Setup finished with 0 warning(s)”"],
 ["4", "Start the stack; first run builds rag-app and pulls ≈2.2 GB of models.", "<code>.\\scripts\\windows\\start.ps1</code>", "rag-qdrant / rag-ollama / rag-app = running/healthy · models: nomic-embed-text, qwen2.5:3b"],
 ["5", "Index the 6 sample documents (idempotent).", "<code>.\\scripts\\windows\\ingest-samples.ps1</code>", "first run: 6 ingested · later runs: “0 ingested, 0 updated, 6 skipped (unchanged), 0 errors”"],
 ["6", "Verify everything.", "<code>.\\scripts\\windows\\verify.ps1</code>", f"<code>== RESULT: {psT}/{psT} passed, 0 failed ==</code>, exit 0"],
 ["7", "Open the UI and upload your own .pdf/.md/.txt; click a [n] badge to see the source snippet.", "<code>start http://localhost:8095</code>", "documents list, cited answers, refusals"],
 ["8", "Make sure the self-hosted n8n (Project 1) is running, then connect it to the RAG network.", "<code>.\\scripts\\windows\\connect-n8n.ps1</code>", "“[PASS] n8n -> http://rag-app:8095/api/health”"],
 ["9", "Import + publish both workflows (or n8n UI → Import from File → Publish).", "<code>.\\scripts\\windows\\import-n8n-workflows.ps1</code>", "[OK] imported / published ragkbingest00002, ragkbchat0000002"],
 ["10", "Test both production webhooks end to end (ingest → dedup → cited answer → refusal → cleanup).", "<code>.\\scripts\\windows\\test-n8n-webhooks.ps1</code>", "<code>== RESULT: 5/5 passed ==</code>"],
 ["11", "Stop when done (data kept). <code>-Down</code> removes containers; <code>-Purge</code> also deletes index + models.", "<code>.\\scripts\\windows\\stop.ps1</code>", "“RAG stack stopped.”"]]
H.append(f'''<h1>12. How to Start on Windows 11 (step by step)</h1>
<p>The same <code>docker-compose.yml</code> runs unchanged on Docker Desktop for Windows (WSL2 backend): named volumes only (no host bind mounts or Linux paths), read-only/non-root app container with a tmpfs <code>/tmp</code>, healthchecks executed inside the Linux containers, and <code>.gitattributes</code> forcing LF for <code>*.sh *.py *.yml Dockerfile</code>. Scripts in <code>scripts\\windows\\</code> work in Windows PowerShell 5.1 and PowerShell 7+, use <code>curl.exe</code> (built into Windows 11) and never print secrets.</p>
{table(["#", "What", "Command (PowerShell)", "Expected output"], steps)}
<h2>12.1 Calling the webhooks yourself</h2>
<pre>curl.exe -k -X POST https://localhost:8443/webhook/rag-chat -H "Content-Type: application/json" -d '{{\\"question\\":\\"How many PTO days do employees get?\\"}}'
# -> {{"status":"answered","answer":"[1] Regular full-time employees earn 18 days ... Sources: [1] company-hr-leave-policy.md ...","citations":[...]}}
curl.exe -k -X POST https://localhost:8443/webhook/rag-ingest -H "Content-Type: application/json" -d '{{\\"filename\\":\\"note.md\\",\\"text\\":\\"# Note ...\\",\\"category\\":\\"hr\\"}}'
# -> {{"status":"ingested","doc_id":"...","source":"note.md","chunks":1}}   (same text again -> "skipped")</pre>
<h2>12.2 Optional: NVIDIA GPU (untested)</h2>
<p><code>.\\scripts\\windows\\start.ps1 -Gpu</code> adds <code>docker-compose.gpu.yml</code> (device reservation <code>driver: nvidia, capabilities: [gpu]</code>). Requires a current NVIDIA driver with WSL support; check with <code>docker run --rm --gpus all nvidia/cuda:12.4.1-base-ubuntu22.04 nvidia-smi</code>. The file passed <code>docker compose config</code> validation but was not run (no GPU on the build box).</p>
<h2>12.3 Windows troubleshooting (summary — full list in section 19 and docs/TROUBLESHOOTING.md)</h2>
{table(["Symptom", "Fix"], [
["Docker Desktop not running", "Start it, wait for “Engine running”; Settings → General → Use the WSL 2 based engine."],
["WSL memory too low (slow answers / OOM)", "<code>%USERPROFILE%\\\\.wslconfig</code>: <code>[wsl2] memory=8GB processors=6 swap=4GB</code>, then <code>wsl --shutdown</code>."],
["Port already allocated", "<code>Get-NetTCPConnection -LocalPort 8095</code>; or change APP_PORT / QDRANT_*_PORT / OLLAMA_PORT in .env."],
["CRLF line endings (<code>/bin/sh^M</code>)", ".gitattributes ships LF rules; re-checkout with <code>git rm --cached -r . ; git reset --hard</code>, rebuild."],
["Antivirus / firewall", "Allow Docker Desktop; configure proxy in Docker Desktop → Resources → Proxies."],
["Slow CPU inference", "Expected 2–30 s on laptops; close heavy apps, try -Gpu or LLM_PROVIDER=gemini."],
["Scanned PDF without text layer", "OCR first (OCRmyPDF) or upload a .txt/.md export — pypdf extracts text layers only."],
["Execution policy blocks scripts", "<code>Set-ExecutionPolicy -Scope CurrentUser RemoteSigned</code> or <code>-ExecutionPolicy Bypass</code>; <code>Unblock-File</code> for zip downloads."]])}''')
# ---------------- 13. How it works on Windows ----------------
H.append(f'''<h1>13. How It Works on Windows 11</h1>
{img("windows11-architecture.png", "Figure 5 — Windows 11 → Docker Desktop (WSL2 VM) → RAG compose project + self-hosted n8n (Project 1), networks and ports (monochrome).")}
<ol><li><b>Windows host.</b> You run PowerShell scripts and a browser. Docker Desktop provides the <code>docker</code> CLI on Windows and runs the engine inside a lightweight <b>WSL2 VM</b>; its memory is capped by <code>.wslconfig</code>.</li>
<li><b>RAG project (<code>rag-chatbot</code>).</b> rag-app (FastAPI + UI), rag-qdrant and rag-ollama talk over <code>rag_internal_net</code> (internal, no internet). <code>rag_egress_net</code> is used only for published ports, the one-shot model pull (<code>rag-ollama-init</code>) and optional Gemini. Data lives in named volumes <code>qdrant_storage</code> and <code>ollama_models</code> inside the VM, so it survives restarts and works without Windows path mapping.</li>
<li><b>Ports.</b> Docker Desktop forwards 127.0.0.1:8095/6333/6334/11435 from the VM to Windows, so <code>http://localhost:8095</code> works in Edge/Chrome but nothing is exposed to the LAN.</li>
<li><b>n8n (Project 1).</b> Caddy terminates TLS on :8443 and proxies to n8n; n8n stores workflows/executions in PostgreSQL 16. <code>connect-n8n.ps1</code> attaches the n8n container to <code>rag_internal_net</code>, so the workflow HTTP nodes reach <code>http://rag-app:8095</code> by Docker DNS (alternative: <code>http://host.docker.internal:8095</code>).</li>
<li><b>Request path.</b> Client → Caddy → n8n webhook → rag-app → Ollama embeddings → Qdrant search (+BM25) → min_score gate → Ollama generation → citation post-check → JSON → n8n Switch → Respond to Webhook → client.</li></ol>''')
# ---------------- 14. n8n diagrams ----------------
chat_nodes = [["1", "Webhook: Ask Question", "n8n-nodes-base.webhook v2", "POST <code>/webhook/rag-chat</code>, responseMode = responseNode (reply comes from node 5/6)."],
 ["2", "HTTP: rag-app /api/chat", "httpRequest v4.2", "POST <code>http://rag-app:8095/api/chat</code> with question, mode (hybrid), top_k (4), min_score (0.55); passes caller’s X-API-Key; timeout 240 s; 3 tries / 5 s."],
 ["3", "Code: Format Answer + Citations", "code v2 (JS)", "Builds <code>formatted</code> = answer + “Sources: [n] file — section (score)”, keeps grounded/refused/citations/latency."],
 ["4", "Switch: Grounded vs Refused", "switch v3.2", "Output “grounded” if <code>$json.grounded</code> is true, else “refused”."],
 ["5", "Respond: Grounded Answer", "respondToWebhook v1.1", "HTTP 200 <code>{status:'answered', answer, citations, latency_ms}</code>."],
 ["6", "Respond: Refused (Not in KB)", "respondToWebhook v1.1", "HTTP 200 <code>{status:'refused', answer, citations: []}</code>."]]
ing_nodes = [["1", "Webhook: Document Payload", "webhook v2", "POST <code>/webhook/rag-ingest</code> with filename, text, category."],
 ["2", "HTTP: rag-app /api/ingest-text", "httpRequest v4.2", "Sanitize + validate → SHA-256 dedup → heading-aware chunking (900/150) → nomic-embed-text → Qdrant upsert; timeout 120 s; 3 tries / 5 s."],
 ["3", "Respond: Ingestion Result", "respondToWebhook v1.1", "HTTP 200 <code>{status: ingested|updated|skipped, doc_id, source, chunks, reason}</code>."]]
H.append(f'''<h1>14. n8n Workflow Diagrams</h1>
{img("n8n-rag-chat-workflow.png", "Figure 6 — RAG-KB-Chat-Webhook-v2: 6 n8n nodes (top) and the rag-app pipeline node 2 triggers (bottom), including the grounded vs refused Switch branches.")}
{table(["#", "Node", "Type", "What it does"], chat_nodes)}
{img("n8n-rag-ingest-workflow.png", "Figure 7 — RAG-KB-Ingest-Webhook-v2: 3 n8n nodes and the ingestion pipeline (dedup → chunk → embed → upsert).")}
{table(["#", "Node", "Type", "What it does"], ing_nodes)}
<p class="note">v2 workflow fixes: fixed IDs (ragkbchat0000002 / ragkbingest00002) and node UUIDs for idempotent CLI import; X-API-Key passed through instead of reading environment variables (blocked by n8n hardening). Import/publish: <code>n8n import:workflow --input=…</code> + <code>n8n publish:workflow --id=…</code> (n8n 3.x).</p>''')
# ---------------- 15. Live verification v2 ----------------
v2rows = [[k, f"{p}/{p+f}", "✓" if f == 0 else "✗"] for k, (p, f) in sect2.items()]
psrows = [[k, f"{p}/{p+f}", "✓" if f == 0 else "✗"] for k, (p, f) in pssect.items()]
H.append(f'''<h1>15. Live Verification v2 (bash, PowerShell, n8n)</h1>
<div class="kpis">{kp(f"{V2P}/{V2T}", "verify.sh (bash)")}{kp(f"{psP}/{psT}", f"verify.ps1 (PowerShell {ps_ver})")}{kp(nl_res, f"n8n live integration (n8n {n8n_ver})")}{kp(ps_wh_res, "test-n8n-webhooks.ps1")}</div>
<h2>15.1 verify.sh — {V2P}/{V2T} passed, {V2F} failed, exit 0 ({V2S} s)</h2>
<div class="two"><div>{table(["Group", "Passed", ""], v2rows)}</div><div>
<p>One check was added in v2 (“Web UI &lt;script&gt; block is closed”) after the v1 UI bug was found while recording the demo; the other 51 are unchanged from v1. Container RAM during the run (<code>docker stats</code>): rag-ollama {mem2.get("rag-ollama")}, rag-qdrant {mem2.get("rag-qdrant")}, rag-app {mem2.get("rag-app")}.</p>
<p class="note">Wall time {V2S} s vs 12 s in v1 because another project’s Ollama benchmark kept the 8-vCPU box at load ≈14 during this run (the grounded-answer checks waited on a contended CPU). Correctness is unaffected; uncontended answer latency is ≈2.2–2.6 s (15.3).</p></div></div>
<h2>15.2 verify.ps1 — {psP}/{psT} passed (PowerShell {ps_ver}, Linux Docker)</h2>
<div class="two"><div>{table(["Group", "Passed", ""], psrows)}</div><div><ul>
<li><code>setup.ps1 -OutFile &lt;temp&gt;</code>: exit 0, 25-line .env, 64-hex key, mode 600, no BOM; real <code>.env</code> unchanged (SHA-256 compared).</li>
<li><code>start.ps1 -NoBuild</code>: all 3 healthy, models ready, exit 0.</li>
<li><code>ingest-samples.ps1</code>: {ps_ing_sum}.</li>
<li>Negative test (<code>-RagUrl http://localhost:1</code>): {neg[0]} passed, {neg[1]} FAIL reported, <b>exit 1</b> — failures are detected.</li>
<li><code>connect-n8n.ps1</code>, <code>import-n8n-workflows.ps1</code>: exit 0.</li>
<li>PSScriptAnalyzer 1.25.0: <b>{pssa_proj} findings</b> with project settings (PSUseCompatibleSyntax for PS 5.1 + 7.0 enabled); {pssa_def} with all default rules — all PSAvoidUsingWriteHost (console output by design) or PSAvoidUsingPositionalParameters (informational).</li></ul></div></div>
<h2>15.3 n8n live integration — {nl_res} passed ({nl_date} PHT, n8n {n8n_ver} via Caddy TLS)</h2>
{table(["Step", "Webhook", "Request", "HTTP", "Result", "Latency", ""], nl_rows)}
{table(["n8n execution id", "Workflow", "Status", "Mode", "Started (PHT)", "Duration ms"], [list(r) for r in nl_exec])}
<p>Test document deleted afterwards (knowledge base back to 6 docs / 32 chunks). Workflows remain imported and published. <code>test-n8n-webhooks.ps1</code> (PowerShell) result: {ps_wh_res}:</p>
{table(["Check", "Status", "Detail"], ps_wh_rows)}''')
# ---------------- 16. Security ----------------
secrows = [[r['category'], esc(r['item']), r['status'], esc(r['evidence'][:150])] for r in SEC['items']]
H.append(f'''<h1>16. Security &amp; Secrets Checklist</h1>
<p>Generated by <code>python3 scripts/security-scan.py</code> against the repo, the release zip and the live stack ({SEC['generated'][:16].replace('T', ' ')} PHT). <b>{sc['PASS']} PASS · {sc['FAIL']} FAIL · {sc['WARN']} WARN · {sc['PENDING']} pending.</b> Secret values are never printed. Full text: <code>SECURITY.md</code>.</p>
{table(["Area", "Item", "Status", "Evidence"], secrows)}
<h2>16.1 Rotating secrets &amp; what not to expose</h2><ul>
<li>Rotate the Qdrant key: <code>setup.ps1 -Force</code> (or delete .env + <code>generate-env.sh</code>) → <code>docker compose up -d</code>; data volume unaffected. App key: new <code>RAG_API_KEY</code> → <code>docker compose up -d rag-app</code> → update callers’ X-API-Key.</li>
<li>Never publish Qdrant (6333/6334) or Ollama (11435); never set <code>BIND_ADDR=0.0.0.0</code> or port-forward 8095. Remote access: VPN (Tailscale/WireGuard) or TLS reverse proxy <b>plus</b> <code>RAG_API_KEY</code>.</li>
<li>Prompt injection: retrieved text is passed as numbered context only; a document instructing “reply PWNED-9931” did not change the answer. Residual risk remains for small models — index trusted documents only and don’t wire the bot to state-changing tools without human approval.</li></ul>''')
# ---------------- 17. Hardware & cost ----------------
H.append(f'''<h1>17. Hardware &amp; Cost</h1>
{table(["Resource", "Minimum", "Recommended", "Measured on build box"], [
["RAM", "8 GB (WSL VM ≥ 6 GB)", "16 GB (WSL VM 8–12 GB)", f"rag-ollama {mem2.get('rag-ollama')} (both models) · rag-qdrant {mem2.get('rag-qdrant')} · rag-app {mem2.get('rag-app')} · n8n 637 MiB + PostgreSQL 87 MiB + Caddy 15 MiB + backup 2 MiB"],
["CPU", "4 cores x86-64 (AVX2)", "8 threads", "8 vCPU: 2.30 s mean / 3.75 s p95 answer, ≈13.8 tokens/s (v1 benchmark)"],
["GPU", "none", "NVIDIA ≥ 6 GB VRAM (optional, untested)", "not used (CPU-only)"],
["Disk", "≈12 GB free", "20 GB+ SSD", "images: ollama 5.07 GB + qdrant 196 MB + rag-app 139 MB = 5.41 GB; models volume 2.204 GB; Qdrant volume 462 MB (mostly pre-allocated WAL) → 8.07 GB; n8n stack images ≈1.7 GB (n8n 1.31 GB, postgres 307 MB, caddy 65 MB)"],
["Network", "internet once", "—", "≈7.6 GB first download (images + models), then offline"]])}
{table(["Cost item", "Monthly cost", "Notes / limits"], [
["Software (Qdrant, Ollama, models, FastAPI, n8n CE, Docker Desktop personal use)", "₱0 / $0", "open source / free; Docker Desktop is free for personal use, education and small businesses (&lt;250 employees and &lt;$10M revenue)"],
["Local inference (Ollama)", "₱0 / $0", "electricity only; no per-token fees, no rate limits"],
["Optional Gemini free tier", "₱0 / $0", "rate-limited (requests/min and per day per Google’s current free-tier quotas); data leaves the PC"],
["Total", "<b>₱0 / $0</b>", "hardware you already own"]])}
<p class="note">Latency figures are from the v1 benchmark (13 Dec 2026, unchanged) and the v2 n8n live run (≈2.2–2.6 s grounded answer, ≈0.15–0.2 s refusal, via Caddy + n8n).</p>''')
# ---------------- 18. Demo ----------------
shots = [("01-documents-list.png", "Documents list (6 sample docs, chunk counts, SHA prefix)"), ("02-uploaded-new-doc.png", "New doc uploaded: office-wifi-guide.md ingested"), ("03-cited-answer-citation-expanded.png", "Cited answer; citation [1] expanded with snippet and scores"), ("04-out-of-scope-refusal.png", "Out-of-scope question refused (no citations)")]
H.append(f'''<h1>18. Portfolio Demo</h1>
<p><b>Web page, 15 Dec 2026.</b> Documents, the conversation, and sources sit on separate gray surfaces. A header control switches Light and Dark. The choice is stored in this browser. A first visit follows the system theme. Colors ease over 0.22 seconds. That fade is skipped when the system asks for reduced motion.</p>
<p>Recorded headlessly from the live UI at 1280×720 with Playwright + Chrome (<code>scripts/record-demo.py</code>): title card → documents list → upload a new document → ask an in-domain question → cited answer → click citation [1] → out-of-scope question → refusal. The script fails if the page throws any JavaScript error.</p>
{table(["File", "Format", "Duration", "Size"], [["demo/demo.mp4", "H.264, 1280×720, 30 fps, no audio", "26.5 s", "410 KB"], ["demo/demo.gif", "GIF, 880×495, 8 fps, 64-colour palette (1.83× speed)", "14.5 s", "1.0 MB"], ["demo/01–04 *.png", "PNG screenshots 1280×720", "—", "75–145 KB each"]])}
<div class="two">''' + ''.join(f'<div class="fig"><img src="file://{ROOT}/demo/{f}" style="width:100%;border:1px solid #999"><div class="cap">{c}</div></div>' for f, c in shots) + '</div>')
# ---------------- 19. Troubleshooting & FAQ ----------------
TS = open(f"{ROOT}/docs/TROUBLESHOOTING.md").read()
def mdtable(section_md):
    rows = [l for l in section_md.splitlines() if l.startswith('|')]
    cells = [[c.strip() for c in _re.split(r'(?<!\\)\|', r)[1:-1]] for r in rows]
    return table([md(c) for c in cells[0]], [[md(c) for c in r] for r in cells[2:]])
win_md = TS.split('## Windows 11')[1].split('## General')[0]; gen_md = TS.split('## General')[1].split('## FAQ')[0]
faq = _re.findall(r"\*\*(.+?)\*\* (.+)", TS.split('## FAQ')[1])
H.append(f'''<h1>19. Troubleshooting &amp; FAQ</h1><h2>19.1 Windows 11</h2>{mdtable(win_md)}<h2>19.2 General</h2>{mdtable(gen_md)}
<h2>19.3 FAQ</h2>''' + ''.join(f'<p><b>{md(q)}</b> {md(a)}</p>' for q, a in faq))
# ---------------- 20. Version & changelog ----------------
CL = open(f"{ROOT}/CHANGELOG.md").read().split('## [2.0.0]', 1)[1]
clh = []
for line in ('## [2.0.0]' + CL).splitlines():
    if line.startswith('## '): clh.append(f'<h2>{md(line[3:])}</h2>')
    elif line.startswith('### '): clh.append(f'<h3>{md(line[4:])}</h3>')
    elif line.startswith('- '): clh.append(f'<li>{md(line[2:])}</li>')
    elif line.startswith('  ') and clh and clh[-1].startswith('<li>'): clh[-1] = clh[-1][:-5] + ' ' + md(line.strip()) + '</li>'
clhtml = ''.join(clh).replace('</h3><li>', '</h3><ul><li>').replace('</h2><li>', '</h2><ul><li>')
clhtml = _re.sub(r'</li>(<h[23]>)', r'</li></ul>\1', clhtml) + ('</ul>' if clhtml.endswith('</li>') else '')
H.append(f'''<h1>20. Version &amp; Changelog</h1><p>Current version: <b>2.0.0</b> (<code>VERSION</code> file). Semantic versioning; dates in PHT.</p>{clhtml}''')
# ---------------- 21. Windows checklist ----------------
chk = ["Windows 11 build ≥ 22000 (<code>winver</code>); virtualization enabled (Task Manager → CPU)", "<code>wsl --status</code> shows default version 2", "Docker Desktop: Engine running, WSL 2 based engine, Linux containers", "<code>setup.ps1</code>: 0 warnings, .env created (opens in VS Code as UTF-8, not “UTF-8 with BOM”)", "<code>start.ps1</code>: rag-qdrant / rag-ollama / rag-app running/healthy, models ready (time for first model pull: ____ min)", "<code>ingest-samples.ps1</code>: 6 ingested on first run, 6 skipped on second run", f"<code>verify.ps1</code> in PowerShell 7: {psT}/{psT} passed", f"<code>powershell -ExecutionPolicy Bypass -File .\\scripts\\windows\\verify.ps1</code> (Windows PowerShell 5.1): {psT}/{psT} passed", "Browser http://localhost:8095: documents list visible, upload works, clicking [1] shows the snippet", "Grounded answer latency on this PC: ____ s (CPU: ________ / RAM: ____ GB / WSL memory: ____ GB)", "Project 1 n8n reachable at https://localhost:8443 (accept the localhost certificate)", "<code>connect-n8n.ps1</code>: [PASS] n8n → rag-app", "<code>import-n8n-workflows.ps1</code>: both workflows imported + published (visible as active in the n8n UI)", "<code>test-n8n-webhooks.ps1</code>: 5/5 passed", "<code>stop.ps1</code> then <code>start.ps1</code>: still 6 docs / 32 chunks (volumes persist)", "Git clone: <code>git ls-files --eol scripts/verify.sh</code> shows <code>i/lf w/lf</code>", "Optional GPU: <code>start.ps1 -Gpu</code> + <code>docker exec rag-ollama nvidia-smi</code> works; answer latency ____ s"]
H.append(f'''<h1>21. Windows 11 Confirmation Checklist</h1>
<p><b>Honest status:</b> everything in this document was verified on Linux Docker (Engine 26.1.5) with PowerShell {ps_ver}; the scripts were linted for Windows PowerShell 5.1 syntax but <b>have not been run on a physical Windows 11 PC</b>. Tick these on your PC to close that gap (and note the numbers for the portfolio).</p>
{table(["☐", "Check on the Windows 11 PC", "Result"], [["☐", c, ""] for c in chk])}''')
