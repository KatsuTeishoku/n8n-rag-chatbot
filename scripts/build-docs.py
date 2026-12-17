#!/usr/bin/env python3
"""Builds docs/RAG-Knowledge-Base-Chatbot-Documentation.pdf (A4) from live test evidence via headless Chrome."""
import json, os, re, subprocess, html
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = json.load(open(f"{ROOT}/test-evidence/benchmark-results.json"))
B1 = json.load(open(f"{ROOT}/test-evidence/benchmark-results-run1-before-refusal-strip-fix.json"))
V = open(f"{ROOT}/test-evidence/verify-output.txt").read()
vm = re.search(r"RESULT: (\d+)/(\d+) passed, (\d+) failed \((\d+) s\)", V); VP, VT, VF, VS = vm.groups()
mem = {m.group(1): m.group(2) for m in re.finditer(r"^\s+(rag-\w+)\s+[\d.]+%\s+([\d.]+\w+) /", V, re.M)}
vers = re.search(r"qdrant=(\S+)\s+ollama=(\S+)\s+app=(\S+)", V).groups()
I, L, Q, E = B["ingestion"], B["retrieval_latency"], B["retrieval_quality"], B["end_to_end"]; K = Q["keyword_identifier_subset"]; E1 = B1["end_to_end"]
pc = lambda x: f"{x*100:.1f}%"
esc = html.escape

def hbar(rows, unit="", maxv=None, w=620, label_w=210):
    maxv = maxv or max(v for _, v in rows) or 1; h = 26 * len(rows) + 10; out = [f'<svg width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica,Arial" font-size="11">']
    shades = ["#111", "#555", "#888", "#aaa"]
    for i, (lab, v) in enumerate(rows):
        y = 6 + i * 26; bw = (w - label_w - 90) * v / maxv
        out.append(f'<text x="{label_w-8}" y="{y+13}" text-anchor="end" fill="#222">{esc(lab)}</text><rect x="{label_w}" y="{y}" width="{max(bw,1.5):.1f}" height="17" fill="{shades[i % 2]}"/>'
                   f'<text x="{label_w+bw+6:.1f}" y="{y+13}" fill="#111">{v:g}{unit}</text>')
    return "".join(out) + "</svg>"

def gbar(groups, series, w=620, h=210):
    out = [f'<svg width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica,Arial" font-size="11">']
    left, base, top = 40, h - 40, 14; gw = (w - left - 10) / len(groups); bw = gw / (len(series) + 1)
    for t in (0, .25, .5, .75, 1):
        y = base - (base - top) * t; out.append(f'<line x1="{left}" x2="{w-10}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e2e2e2"/><text x="{left-6}" y="{y+4:.1f}" text-anchor="end" fill="#555">{t:.2f}</text>')
    fills = ["#bbb", "#111"]
    for gi, (g, vals) in enumerate(groups):
        for si, v in enumerate(vals):
            x = left + gi * gw + bw * (si + .5); y = base - (base - top) * v
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw*.9:.1f}" height="{base-y:.1f}" fill="{fills[si]}" stroke="#111" stroke-width=".6"/><text x="{x+bw*.45:.1f}" y="{y-3:.1f}" text-anchor="middle" font-size="9.5">{v:.3f}</text>')
        out.append(f'<text x="{left+gi*gw+gw/2:.1f}" y="{base+16}" text-anchor="middle" fill="#222">{esc(g)}</text>')
    for si, s in enumerate(series):
        out.append(f'<rect x="{left+10+si*150}" y="{h-14}" width="12" height="10" fill="{fills[si]}" stroke="#111" stroke-width=".6"/><text x="{left+26+si*150}" y="{h-5}">{esc(s)}</text>')
    return "".join(out) + "</svg>"

ARCH = '''<svg width="660" height="300" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica,Arial" font-size="11">
<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#111"/></marker></defs>
<rect x="5" y="20" width="120" height="58" fill="#fff" stroke="#111"/><text x="65" y="44" text-anchor="middle" font-weight="bold">User / Browser</text><text x="65" y="60" text-anchor="middle">Web UI :8095</text>
<rect x="5" y="200" width="120" height="58" fill="#fff" stroke="#111"/><text x="65" y="224" text-anchor="middle" font-weight="bold">n8n workflows</text><text x="65" y="240" text-anchor="middle">Webhook → HTTP</text>
<rect x="200" y="70" width="200" height="160" fill="#f3f3f3" stroke="#111" stroke-width="1.5"/><text x="300" y="92" text-anchor="middle" font-weight="bold">rag-app (FastAPI)</text>
<text x="300" y="114" text-anchor="middle">1 sanitize + SHA-256 dedup</text><text x="300" y="132" text-anchor="middle">2 heading-aware chunking</text>
<text x="300" y="150" text-anchor="middle">3 Semantic | Hybrid (BM25) retrieval</text><text x="300" y="168" text-anchor="middle">4 min_score refusal gate</text>
<text x="300" y="186" text-anchor="middle">5 grounded generation</text><text x="300" y="204" text-anchor="middle">6 citation post-check → citations[]</text>
<rect x="480" y="30" width="170" height="70" fill="#fff" stroke="#111"/><text x="565" y="54" text-anchor="middle" font-weight="bold">rag-qdrant</text><text x="565" y="70" text-anchor="middle">768-d cosine HNSW</text><text x="565" y="86" text-anchor="middle">payload idx · API key</text>
<rect x="480" y="170" width="170" height="78" fill="#fff" stroke="#111"/><text x="565" y="194" text-anchor="middle" font-weight="bold">rag-ollama</text><text x="565" y="210" text-anchor="middle">nomic-embed-text (768-d)</text><text x="565" y="226" text-anchor="middle">qwen2.5:3b (answers)</text><text x="565" y="241" text-anchor="middle" fill="#555">opt. Gemini free tier</text>
<line x1="125" y1="49" x2="198" y2="110" stroke="#111" marker-end="url(#a)"/><line x1="125" y1="229" x2="198" y2="190" stroke="#111" marker-end="url(#a)"/>
<line x1="400" y1="120" x2="478" y2="70" stroke="#111" marker-end="url(#a)"/><line x1="400" y1="180" x2="478" y2="205" stroke="#111" marker-end="url(#a)"/>
<rect x="190" y="255" width="470" height="36" fill="none" stroke="#777" stroke-dasharray="4 3"/><text x="425" y="277" text-anchor="middle" fill="#444">rag_internal_net (internal: true) — app ↔ Qdrant ↔ Ollama; host ports bound to 127.0.0.1</text>
</svg>'''

def table(head, rows, cls=""):
    return f'<table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"

lat = L
bd = E["latency_breakdown_pct"]
e2e_rows = [[esc(r["q"]), "✓" if r["fact_pass"] else "✗", r["n_citations"], ", ".join(sorted(set(c.replace('.md','').replace('.pdf',' (PDF)') for c in r["cited_sources"]))), f'{r["wall_ms"]/1000:.2f}'] for r in E["rows"] if r["type"] == "in_domain"]
oos_rows = [[esc(r["q"]), f'{r["max_score"]:.3f}', "deterministic (score &lt; 0.55)" if r["refusal_reason"] == "below_min_score" else "LLM (context lacks answer)", "✓" if r["refused"] else "✗", f'{r["wall_ms"]/1000:.2f}'] for r in E["rows"] if r["type"] == "out_of_scope"]
ing_rows = [[r["source"], r["status"], r["chunks"], r.get("pages") or "–", f'{r["ms"]:.0f}', f'{r["embed_ms_per_chunk"]:.1f}'] for r in I["per_doc"]]
checks = re.findall(r"\[(PASS|FAIL)\] (.+)", V)
sect = {}
cur = None
for line in V.splitlines():
    m = re.match(r"-- \d+\. (.+)", line)
    if m: cur = m.group(1); sect[cur] = [0, 0]
    elif cur and "[PASS]" in line: sect[cur][0] += 1
    elif cur and "[FAIL]" in line: sect[cur][1] += 1
cfg = B["config"]

CSS = '''@page{size:A4;margin:18mm 17mm 18mm 17mm;@bottom-right{content:counter(page)}}
body{font-family:Helvetica,Arial,sans-serif;color:#111;font-size:10.2pt;line-height:1.48}
h1{font-size:19pt;margin:0 0 6px;border-bottom:2.5px solid #111;padding-bottom:6px;page-break-before:always}
h2{font-size:12.5pt;margin:16px 0 6px}h3{font-size:11pt;margin:12px 0 4px}
table{border-collapse:collapse;width:100%;margin:6px 0 10px;font-size:9.1pt;page-break-inside:avoid}
th{background:#111;color:#fff;text-align:left;padding:4px 6px;font-weight:600}td{border-bottom:1px solid #ccc;padding:4px 6px;vertical-align:top}
tr:nth-child(even) td{background:#f5f5f5}code{font-family:Menlo,Consolas,monospace;font-size:8.8pt;background:#f0f0f0;padding:0 3px}
pre{font-family:Menlo,Consolas,monospace;font-size:8.3pt;background:#f4f4f4;border-left:3px solid #111;padding:8px 10px;white-space:pre-wrap;page-break-inside:avoid}
.cover{height:250mm;display:flex;flex-direction:column;justify-content:center;border-left:8px solid #111;padding-left:28px}
.cover h1{border:none;font-size:30pt;page-break-before:avoid;line-height:1.15}.cover .sub{font-size:13pt;color:#444;margin:10px 0 26px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:10px 0}.kpi{border:1.5px solid #111;padding:8px 10px}.kpi b{font-size:17pt;display:block}.kpi span{font-size:8.5pt;color:#444}
.note{font-size:8.8pt;color:#444}.box{border:1px solid #111;padding:8px 12px;margin:8px 0;page-break-inside:avoid}
.toc li{margin:3px 0}.fig{text-align:center;margin:6px 0;page-break-inside:avoid}.fig .cap{font-size:8.6pt;color:#444}
ul{margin:4px 0 8px 18px;padding:0}li{margin:2px 0}.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}'''

kp = lambda v, l: f'<div class="kpi"><b>{v}</b><span>{l}</span></div>'
H = []
H.append(f'''<div class="cover"><div class="note">PROJECT 3 · AI AUTOMATION PORTFOLIO · Jhaycee Anthony P. Acain</div>
<h1>RAG Knowledge-Base Chatbot on Company &amp; Personal Docs</h1>
<div class="sub">Vector database + clickable citations — 100% free, self-hosted (Qdrant · Ollama nomic-embed-text + qwen2.5:3b · FastAPI · n8n)</div>
<div class="kpis">{kp(f"{VP}/{VT}", "live verify.sh checks passed")}{kp(pc(E["answer_fact_pass_rate"]), "in-domain answer fact accuracy")}{kp(pc(E["citation_validity_rate"]), "citation validity (0 invalid)")}{kp(pc(E["oos_refusal_accuracy"]), "out-of-scope refusal accuracy")}
{kp(f'{lat["qdrant_search_ms"]["mean"]:.2f} ms', "mean Qdrant search (n=30)")}{kp(f'{Q["semantic"]["mrr@5"]:.2f} / {Q["hybrid"]["mrr@5"]:.2f}', "MRR@5 semantic / hybrid")}{kp(f'+{(K["hybrid"]["hit@1"]-K["semantic"]["hit@1"])*100:.1f} pp', "hybrid Hit@1 gain on identifiers")}{kp("$0", "software cost")}</div>
<p class="note">Formal engineering documentation · Version 1.0 · 13 December 2026 (Asia/Manila, PHT) · All numbers measured live on the build box (8 vCPU, 15 GiB RAM, CPU-only inference).</p></div>''')
H.append('''<h1>Contents</h1><ol class="toc"><li>Executive Summary</li><li>Prerequisites, Dependencies &amp; Tools to Install/Download First</li><li>System Architecture, Chunking &amp; Citation Pipeline</li><li>Security, Guardrails &amp; Deduplication</li><li>Live Verification Results</li><li>Quantified Benchmarks</li><li>Findings &amp; Interpretation</li><li>Practical Usage &amp; n8n Workflow Integration</li><li>Pros, Cons &amp; Limitations</li><li>Project Potential &amp; Next Steps</li><li>Quick Start &amp; Reproduction Guide</li></ol>
<p class="note">Appendix material (raw JSON, verify log) ships in <code>test-evidence/</code> of the project bundle.</p>''')
H.append(f'''<h1>1. Executive Summary</h1>
<p>This project is a production-style <b>Retrieval-Augmented Generation (RAG) chatbot</b> that answers questions from a private knowledge base of company or personal documents and backs every claim with a <b>clickable numbered citation</b> pointing to the exact source chunk, section and similarity score. It runs entirely on free, open-source software in four Docker containers: <b>Qdrant {vers[0]}</b> (vector database), <b>Ollama {vers[1]}</b> serving <code>nomic-embed-text</code> (768-dimension embeddings) and <code>qwen2.5:3b</code> (answer generation), and a <b>FastAPI</b> application with a monochrome web UI. Two importable <b>n8n</b> workflows expose chat and ingestion as webhooks.</p>
<p>The system ingests <code>.md</code>, <code>.txt</code> and <code>.pdf</code> files with heading-aware chunking and SHA-256 idempotent deduplication, retrieves with either pure semantic search or a hybrid semantic + BM25 reranker, refuses deterministically when the best match is below a similarity threshold, and post-checks every <code>[n]</code> citation against the retrieved context.</p>
<div class="box"><b>Headline results (live, 13 Dec 2026 PHT)</b><ul>
<li>Live verification: <b>{VP}/{VT} checks passed</b>, 0 failed, exit 0 in {VS} s (containers, isolation, Qdrant schema, ingestion, dedup, upload security, retrieval, grounded chat, refusal, n8n JSON).</li>
<li>Ingestion: {I["documents"]} documents (5 Markdown + 1 PDF) → <b>{I["chunks"]} chunks in {I["total_s"]} s ({I["chunks_per_s"]} chunks/s)</b>; re-upload of all 6 files → {I["dedup_reupload_skipped"]}/6 skipped, 0 duplicate vectors.</li>
<li>Retrieval latency (n=30, 0% errors): query embedding {lat["query_embedding_ms"]["mean"]} ms mean, <b>Qdrant search {lat["qdrant_search_ms"]["mean"]} ms mean / {lat["qdrant_search_ms"]["p95"]} ms p95</b>, hybrid rerank {lat["hybrid_rerank_ms"]["mean"]} ms.</li>
<li>Retrieval quality (18 labeled queries): semantic Hit@1 {Q["semantic"]["hit@1"]:.3f} / MRR@5 {Q["semantic"]["mrr@5"]:.3f}; hybrid Hit@1 {Q["hybrid"]["hit@1"]:.3f} / MRR@5 {Q["hybrid"]["mrr@5"]:.3f}. On 8 exact-identifier queries hybrid lifts Hit@1 from {K["semantic"]["hit@1"]:.3f} to <b>{K["hybrid"]["hit@1"]:.3f}</b>.</li>
<li>End-to-end (10 in-domain + 5 out-of-scope): <b>{pc(E["answer_fact_pass_rate"])} fact accuracy, {pc(E["citation_validity_rate"])} citation validity, {pc(E["citation_precision"])} citation precision, {pc(E["oos_refusal_accuracy"])} refusal accuracy</b>, 0% false refusals; mean answer latency {E["in_domain_latency_ms"]["mean"]/1000:.2f} s (LLM = {bd["llm_ms"]}% of time).</li>
<li>Footprint: rag-ollama {mem.get("rag-ollama")} RAM with both models loaded, rag-qdrant {mem.get("rag-qdrant")}, rag-app {mem.get("rag-app")}.</li></ul></div>''')
H.append(f'''<h1>2. Prerequisites, Dependencies &amp; Tools to Install/Download First</h1>
<p>Install or download everything in this section <b>before</b> running <code>docker compose up</code>. All items are free. Versions are the exact ones verified on the build box; newer compatible versions are expected to work.</p>
<h2>2.1 Required software</h2>
{table(["Item", "Version verified", "Why it is needed", "Download / size"], [
["Docker Engine", "26.1.5", "Runs all containers", "docs.docker.com/engine/install (Windows/macOS: Docker Desktop)"],
["Docker Compose v2", "2.26.1", "<code>docker compose up -d --build</code>", "bundled with Docker Desktop / compose plugin"],
["Ollama image <code>ollama/ollama:latest</code>", vers[1], "Local LLM + embedding server", "≈5.07 GB image (CPU + GPU runtimes)"],
["Model <code>nomic-embed-text</code>", "latest (137M params)", "768-dim document/query embeddings", "≈274 MB, pulled by rag-ollama-init"],
["Model <code>qwen2.5:3b</code>", "Q4_K_M", "Grounded answer generation", "≈1.9 GB, pulled by rag-ollama-init"],
["Qdrant image <code>qdrant/qdrant:latest</code>", vers[0], "Vector database (cosine HNSW)", "≈196 MB"],
["Base image <code>python:3.12-slim</code>", "Python 3.12.16", "rag-app runtime (built locally, 139 MB)", "≈119 MB"],
["Python packages (in image)", "fastapi 0.115.12, uvicorn 0.34.2, httpx 0.28.1, pypdf 5.4.0, python-multipart 0.0.20, pydantic 2.x", "API, async HTTP, PDF text extraction, uploads", "installed automatically from <code>app/requirements.txt</code>"],
["curl + bash + python3 (host)", "any recent", "<code>scripts/verify.sh</code>, <code>scripts/benchmark.py</code> (stdlib only)", "preinstalled on Linux/macOS; WSL2 on Windows"],
])}
<h2>2.2 Optional</h2>
{table(["Item", "Purpose", "Notes"], [
["n8n (self-hosted, e.g. Project 1 stack)", "Import <code>workflows/*.json</code> to expose chat/ingest as webhooks", "free Community Edition"],
["Google Gemini API key (free tier)", "Cloud fallback LLM (<code>LLM_PROVIDER=gemini</code>)", "aistudio.google.com/apikey — documents leave the machine when enabled"],
["openssl", "Random secrets in <code>scripts/generate-env.sh</code>", "falls back to /dev/urandom"],
["NVIDIA GPU + Container Toolkit", "5–20× faster generation", "not required; all results here are CPU-only"],
])}
<h2>2.3 Hardware, disk &amp; ports</h2>
{table(["Resource", "Minimum", "Recommended / measured"], [
["RAM", "8 GB", f"16 GB; measured: Ollama {mem.get('rag-ollama')} (both models), Qdrant {mem.get('rag-qdrant')}, app {mem.get('rag-app')}"],
["CPU", "4 cores (x86-64 / ARM64)", "8 vCPU (build box): ~15 output tokens/s"],
["Disk", "≈8 GB free", "images ≈5.4 GB + models ≈2.2 GB + Qdrant data (MBs)"],
["Ports (127.0.0.1)", "8095 app/UI · 6333 Qdrant REST · 6334 Qdrant gRPC · 11435 Ollama", "change in <code>.env</code> if busy"],
["Network", "Internet once (image + model pulls)", "fully offline afterwards with Ollama provider"],
])}''')
H.append(f'''<h1>3. System Architecture, Chunking &amp; Citation Pipeline</h1>
<div class="fig">{ARCH}<div class="cap">Figure 1 — Container architecture and request flow (monochrome).</div></div>
<h2>3.1 Components</h2>{table(["Container", "Role", "Key settings"], [
["rag-qdrant", "Vector store", "collection <code>rag_docs</code>, size 768, Cosine, HNSW m=16 / ef_construct=100, keyword payload indexes on doc_id, source, category, sha256; API-key protected; telemetry off"],
["rag-ollama", "Embeddings + LLM", "nomic-embed-text (search_document:/search_query: prefixes), qwen2.5:3b temperature 0, seed 42, num_ctx 4096; MAX_LOADED_MODELS=2"],
["rag-app", "FastAPI API + web UI", "read-only rootfs, non-root UID 10001, cap_drop ALL, no-new-privileges, 512 MB limit"],
["rag-ollama-init", "One-shot model pull", "pulls both models on first start, then exits 0"]])}
<h2>3.2 Ingestion &amp; heading-aware chunking</h2>
<ul><li><b>Markdown/TXT</b>: split on <code>#</code>–<code>####</code> headings; each chunk keeps its breadcrumb section path (e.g. <i>Company HR Leave Policy &gt; 5. Reimbursement Caps</i>).</li>
<li><b>PDF</b>: text extracted per page with <code>pypdf</code>; numbered headings (e.g. “3 Office Schedule”) become sections, so citations read <i>Page 1 &gt; 3 Office Schedule</i>.</li>
<li>Sections are packed paragraph-by-paragraph into chunks of ≤ <code>CHUNK_SIZE={cfg["chunk_size"]}</code> chars with <code>CHUNK_OVERLAP={cfg["chunk_overlap"]}</code> chars carried between chunks; embedding text = <code>filename — section + chunk</code>.</li>
<li>Payload per point: <code>doc_id, source, section, chunk_index, text, sha256, category, ingested_at, chars, pages</code>. Average chunk length on the sample KB: {I["avg_chunk_chars"]} chars.</li></ul>
<h2>3.3 Retrieval modes</h2>
<ul><li><b>Semantic</b>: query embedding → Qdrant cosine search (pool of 20, hnsw_ef 128) → top_k.</li>
<li><b>Hybrid</b>: same pool reranked by <code>0.7·cosine + 0.3·BM25_norm</code> (in-memory BM25, k1=1.5, b=0.75, rebuilt after every ingest/delete). Adds ≈{lat["hybrid_rerank_ms"]["mean"]} ms.</li>
<li><b>Refusal gate</b>: if the best cosine similarity &lt; <code>min_score</code> (default {cfg["min_score"]}), the API refuses without calling the LLM.</li></ul>
<h2>3.4 Grounded generation &amp; citation post-check</h2>
<p>The top_k chunks are numbered <code>[1]..[k]</code> in the prompt; the system prompt requires a citation on every sentence and an exact refusal sentence when the context lacks the answer. A deterministic post-check then (1) parses every <code>[n]</code> / <code>[n, m]</code>, (2) removes indices outside 1..k, (3) strips a trailing refusal sentence that small models sometimes append after an already-cited answer, and (4) returns <code>citations[]</code> (index, filename, section, chunk_index, score, hybrid_score, snippet) plus all <code>sources[]</code>. <code>grounded=true</code> only when ≥1 valid citation survives.</p>
<pre>POST /api/chat {{"question":"How many PTO days do regular employees earn per year?","mode":"hybrid","top_k":4}}
→ {{"answer":"Regular full-time employees earn 18 days of paid time off (PTO) per calendar year [1].",
   "grounded":true,"refused":false,"citations":[{{"index":1,"filename":"company-hr-leave-policy.md",
   "section":"Company HR Leave &amp; Remote Work Policy &gt; 1. Paid Time Off (PTO)","score":0.78,"snippet":"Regular full-time…"}}],
   "timings":{{"embed_ms":…,"search_ms":…,"rerank_ms":…,"llm_ms":…}}}}</pre>
<h2>3.5 API surface</h2>{table(["Endpoint", "Purpose"], [["GET /", "Web chat + document manager UI"], ["GET /api/health", "Qdrant/Ollama versions, models ready"], ["GET /api/documents · DELETE /api/documents/{id}", "List docs with chunk counts · delete a doc and all its vectors"], ["POST /api/upload (multipart) · POST /api/ingest-text (JSON)", "Ingest files / raw text (used by n8n)"], ["POST /api/retrieve", "Retrieval only (semantic|hybrid, top_k, min_score)"], ["POST /api/chat", "Grounded answer + citations + timings"], ["GET /api/stats", "Collection, HNSW, payload indexes, config"]])}''')
H.append(f'''<h1>4. Security, Guardrails &amp; Deduplication</h1>
{table(["Control", "Implementation", "Verified by"], [
["Extension allowlist", "<code>.md .txt .pdf</code> only → HTTP 415 otherwise", ".exe and .sh rejected (415)"],
["Filename sanitization", "reject <code>/ \\ .. : NUL</code>, leading dot, &gt;120 chars → 400; NFKC normalize; safe charset", "<code>../../etc/passwd.md</code> and <code>..\\..\\win.md</code> rejected (400)"],
["Upload size limit", f"MAX_UPLOAD_MB={cfg['max_upload_mb']:g}; Content-Length pre-check middleware + bounded read → 413", "6 MB payload rejected (413)"],
["Content validation", "PDF magic bytes <code>%PDF-</code>, UTF-8 for text, non-empty", "fake PDF rejected (400)"],
["Input validation", "Pydantic: question 1–2000 chars, mode ∈ {{semantic, hybrid}}, top_k 1–10, min_score 0–1", "empty question / invalid mode → 422"],
["Optional API key", "<code>RAG_API_KEY</code> → <code>X-API-Key</code> required on all /api/* except health", "header support in UI, n8n workflows, scripts"],
["Qdrant API key", "random 64-hex key from <code>generate-env.sh</code>", "unauthenticated Qdrant call → 401"],
["Network isolation", "<code>rag_internal_net</code> (internal: true) + <code>rag_egress_net</code>; ports bound to 127.0.0.1", "network Internal=true check"],
["Container hardening", "app: read-only rootfs, UID 10001, cap_drop ALL, no-new-privileges, tmpfs /tmp, mem limits", "ReadonlyRootfs=true, User=10001"],
["HTTP headers", "nosniff, X-Frame-Options DENY, no-referrer, no server header", "header check"],
["Hallucination guard", "min_score refusal gate + LLM refusal instruction + citation post-check", "5/5 out-of-scope traps refused"],
["Secrets hygiene", "<code>.env</code> chmod 600, never committed; <code>.env.example</code> has placeholders only", "zip leak scan"],
])}
<h2>4.1 SHA-256 idempotent deduplication</h2>
<ul><li><code>doc_id</code> = first 16 hex of SHA-256(lower-case filename); point IDs = UUIDv5(doc_id, content-sha256, chunk_index) — deterministic.</li>
<li>Same content already indexed (any filename) → <code>status: skipped</code> “unchanged”, no embedding cost.</li>
<li>Same filename, new content → <code>status: updated</code>; old chunks deleted, new chunks upserted (no stale versions).</li>
<li>Verified: re-uploading all 6 sample files → 6/6 skipped, vector count {I["chunks"]} → {I["chunks"]}; temp doc ingested → skipped → updated → deleted, count returned to baseline.</li></ul>''')
vrows = [[k, f"{p}/{p+f}", "✓" if f == 0 else "✗"] for k, (p, f) in sect.items()]
H.append(f'''<h1>5. Live Verification Results</h1>
<p><code>bash scripts/verify.sh</code> was executed live against the running stack on 13 Dec 2026 (PHT). Result: <b>{VP}/{VT} checks passed, {VF} failed, exit code 0, {VS} s</b>. Full log: <code>test-evidence/verify-output.txt</code>.</p>
{table(["Verification group", "Passed", "Status"], vrows)}
<h2>5.1 Container versions &amp; RAM (docker stats --no-stream)</h2>
{table(["Container", "Image / version", "RAM in use", "Limit"], [["rag-qdrant", f"qdrant/qdrant {vers[0]}", mem.get("rag-qdrant"), "1 GiB"], ["rag-ollama", f"ollama/ollama {vers[1]} (nomic-embed-text + qwen2.5:3b)", mem.get("rag-ollama"), "6 GiB"], ["rag-app", f"rag-chatbot-app:local {vers[2]} (Python 3.12.16, FastAPI 0.115.12)", mem.get("rag-app"), "512 MiB"]])}
<h2>5.2 Sample knowledge base (6 documents)</h2>{table(["Document", "Status", "Chunks", "Pages", "Ingest ms", "Embed ms/chunk"], ing_rows)}
<p class="note">All sample documents describe a fictional company (“Northwind Labs PH”) and are clearly labeled as samples.</p>''')
H.append(f'''<h1>6. Quantified Benchmarks</h1>
<p><code>python3 scripts/benchmark.py</code> (stdlib only) — results in <code>test-evidence/benchmark-results.json</code> / <code>benchmark-summary.txt</code>. CPU-only, 8 vCPU.</p>
<h2>6.1 Ingestion throughput</h2>{table(["Metric", "Value"], [["Documents / chunks", f'{I["documents"]} / {I["chunks"]}'], ["Total ingestion time (upload → parse → embed → upsert)", f'{I["total_s"]} s'], ["Throughput", f'{I["chunks_per_s"]} chunks/s'], ["Embedding latency per chunk, batched (mean)", f'{I["batched_embed_ms_per_chunk_mean"]} ms'], [f'Embedding latency per chunk, unbatched (mean / p95, n={I["unbatched_embed_ms_per_chunk"]["n"]})', f'{I["unbatched_embed_ms_per_chunk"]["mean"]} / {I["unbatched_embed_ms_per_chunk"]["p95"]} ms'], ["Dedup re-upload", f'{I["dedup_reupload_skipped"]}/6 skipped']])}
<h2>6.2 Retrieval latency (n={lat["n"]} queries, hybrid, top_k=4, error rate {lat["error_rate_pct"]}%)</h2>
{table(["Stage", "Mean (ms)", "p50 (ms)", "p95 (ms)"], [[n, lat[k]["mean"], lat[k]["p50"], lat[k]["p95"]] for n, k in [("Query embedding (nomic-embed-text)", "query_embedding_ms"), ("Qdrant vector search", "qdrant_search_ms"), ("Hybrid BM25 rerank", "hybrid_rerank_ms"), ("Full /api/retrieve round trip", "api_roundtrip_ms")]])}
<div class="fig">{hbar([("Query embedding", lat["query_embedding_ms"]["mean"]), ("Qdrant search", lat["qdrant_search_ms"]["mean"]), ("Hybrid rerank", lat["hybrid_rerank_ms"]["mean"]), ("API round trip", lat["api_roundtrip_ms"]["mean"])], " ms")}<div class="cap">Figure 2 — Mean retrieval latency per stage (ms).</div></div>
<h2>6.3 Retrieval quality — Semantic vs Hybrid</h2>
<p>18 labeled in-domain queries across all 6 documents; a hit = a retrieved chunk containing the gold answer string. Plus an 8-query exact-identifier subset (header names, env vars, people, CLI commands).</p>
{table(["Query set", "Mode", "Hit@1", "Hit@3", "Hit@5", "MRR@5"], [["18 natural-language", "Semantic", f'{Q["semantic"]["hit@1"]:.4f}', f'{Q["semantic"]["hit@3"]:.4f}', f'{Q["semantic"]["hit@5"]:.4f}', f'{Q["semantic"]["mrr@5"]:.4f}'], ["18 natural-language", "Hybrid", f'{Q["hybrid"]["hit@1"]:.4f}', f'{Q["hybrid"]["hit@3"]:.4f}', f'{Q["hybrid"]["hit@5"]:.4f}', f'{Q["hybrid"]["mrr@5"]:.4f}'], ["8 exact identifiers", "Semantic", f'{K["semantic"]["hit@1"]:.4f}', f'{K["semantic"]["hit@3"]:.4f}', "–", f'{K["semantic"]["mrr@5"]:.4f}'], ["8 exact identifiers", "Hybrid", f'{K["hybrid"]["hit@1"]:.4f}', f'{K["hybrid"]["hit@3"]:.4f}', "–", f'{K["hybrid"]["mrr@5"]:.4f}']])}
<div class="fig">{gbar([("NL Hit@1", [Q["semantic"]["hit@1"], Q["hybrid"]["hit@1"]]), ("NL MRR@5", [Q["semantic"]["mrr@5"], Q["hybrid"]["mrr@5"]]), ("ID Hit@1", [K["semantic"]["hit@1"], K["hybrid"]["hit@1"]]), ("ID Hit@3", [K["semantic"]["hit@3"], K["hybrid"]["hit@3"]]), ("ID MRR@5", [K["semantic"]["mrr@5"], K["hybrid"]["mrr@5"]])], ["Semantic-only", "Hybrid (cosine + BM25)"])}<div class="cap">Figure 3 — Retrieval quality, natural-language (NL) vs exact-identifier (ID) queries.</div></div>
<h2>6.4 End-to-end RAG evaluation (qwen2.5:3b, hybrid, top_k=4, 1 rep)</h2>
{table(["Metric", "Value"], [["In-domain answer fact accuracy (all required facts present)", f'{pc(E["answer_fact_pass_rate"])} ({int(E["answer_fact_pass_rate"]*10)}/10)'], ["Grounded rate / false-refusal rate", f'{pc(E["grounded_rate"])} / {pc(E["false_refusal_rate"])}'], ["Citation validity (every [n] maps to a retrieved chunk)", f'{pc(E["citation_validity_rate"])} — {E["invalid_citation_indices_removed"]} invalid indices'], ["Citation precision (cited chunk from the expected document)", f'{pc(E["citation_precision"])} ({E["total_citations"]} citations)'], ["Out-of-scope refusal accuracy", f'{pc(E["oos_refusal_accuracy"])} (5/5: {E["oos_deterministic_refusals"]} deterministic, {E["oos_llm_refusals"]} by LLM)'], ["In-domain latency mean / p50 / p95", f'{E["in_domain_latency_ms"]["mean"]/1000:.2f} / {E["in_domain_latency_ms"]["p50"]/1000:.2f} / {E["in_domain_latency_ms"]["p95"]/1000:.2f} s'], ["Out-of-scope latency mean", f'{E["oos_latency_ms"]["mean"]/1000:.2f} s'], ["LLM output speed mean", f'{E["llm_tokens_per_s"]["mean"]} tokens/s']])}
<div class="fig">{hbar([("LLM generation", bd["llm_ms"]), ("Query embedding", bd["embed_ms"]), ("Qdrant search", bd["search_ms"]), ("Hybrid rerank", bd["rerank_ms"])], "%", 100)}<div class="cap">Figure 4 — End-to-end latency breakdown (% of in-domain request time).</div></div>
{table(["In-domain question", "Facts", "Cites", "Cited source(s)", "s"], e2e_rows)}
{table(["Out-of-scope trap", "Max sim.", "Refusal path", "Refused", "s"], oos_rows)}
<h2>6.5 Before/after: trailing-refusal post-check fix</h2>
<p>The first benchmark run exposed a small-model failure mode: for “Q3 revenue and churn”, qwen2.5:3b answered correctly with citations but then appended the refusal sentence and a stray <code>[4]</code> citation to an unrelated document. The post-check now strips a trailing refusal sentence (and its dangling citations) when valid citations already exist.</p>
{table(["Metric", "Run 1 (before)", "Final run (after)"], [["Grounded rate", pc(E1["grounded_rate"]), pc(E["grounded_rate"])], ["Citation precision", pc(E1["citation_precision"]), pc(E["citation_precision"])], ["Fact accuracy", pc(E1["answer_fact_pass_rate"]), pc(E["answer_fact_pass_rate"])], ["OOS refusal accuracy", pc(E1["oos_refusal_accuracy"]), pc(E["oos_refusal_accuracy"])]])}''')
H.append(f'''<h1>7. Findings &amp; Interpretation</h1>
<ol><li><b>Generation dominates latency.</b> LLM generation is {bd["llm_ms"]}% of request time; Qdrant search ({lat["qdrant_search_ms"]["mean"]} ms) is {bd["search_ms"]}%. Optimizing the vector DB is pointless at this scale — speed comes from a GPU, a smaller/faster model, streaming, or Gemini.</li>
<li><b>Semantic search is saturated on clean natural-language questions.</b> nomic-embed-text reached Hit@1 = {Q["semantic"]["hit@1"]:.2f} on 18 questions; hybrid dropped one query to rank 2 (Hit@1 {Q["hybrid"]["hit@1"]:.3f}) because BM25 boosted another chunk sharing the word “incident”. Hybrid is not free accuracy for paraphrased questions.</li>
<li><b>Hybrid wins on exact identifiers.</b> For header names, env vars, people and commands (e.g. <code>X-NW-Signature</code>, <code>sec-oncall</code>) hybrid raised Hit@1 from {K["semantic"]["hit@1"]:.3f} to {K["hybrid"]["hit@1"]:.3f} (+{(K["hybrid"]["hit@1"]-K["semantic"]["hit@1"])*100:.1f} pp) and MRR@5 from {K["semantic"]["mrr@5"]:.3f} to {K["hybrid"]["mrr@5"]:.3f}. That is why the UI defaults to Hybrid but lets users toggle.</li>
<li><b>Two-layer refusal works.</b> Far-off questions (France, World Cup) scored 0.49–0.50 cosine and were refused deterministically in &lt;1 s with zero LLM cost; near-domain traps (parental leave, stock price, adobo recipe) scored 0.57–0.74 — above the gate — and were correctly refused by the grounded prompt. A threshold alone would not be enough.</li>
<li><b>Deterministic post-checks matter with 3B models.</b> The model produced a correct answer plus a contradictory refusal line in run 1; a cheap regex post-check raised grounded rate from {pc(E1["grounded_rate"])} to {pc(E["grounded_rate"])} and citation precision from {pc(E1["citation_precision"])} to {pc(E["citation_precision"])}.</li>
<li><b>Ingestion is cheap.</b> {I["chunks_per_s"]} chunks/s on CPU means a 500-page handbook (~2,000 chunks) indexes in about {2000/I["chunks_per_s"]/60:.1f} minutes; dedup makes nightly re-syncs nearly free.</li>
<li><b>Calibration caveat.</b> The 0.55 threshold was calibrated on this corpus (in-domain min ≈0.64, off-topic max ≈0.53). Other corpora or embedding models need recalibration.</li></ol>''')
H.append(f'''<h1>8. Practical Usage &amp; n8n Workflow Integration</h1>
<h2>8.1 Use cases</h2><ul>
<li><b>HR / policy help desk</b> — employees ask about leave, allowances and approvals and get the exact clause cited.</li>
<li><b>IT / security runbook assistant</b> — on-call engineers query SLAs, rotation steps and escalation contacts during incidents.</li>
<li><b>Engineering onboarding</b> — new hires ask about PR rules, CI gates and deploy windows.</li>
<li><b>Customer-facing product FAQ</b> — rate limits, webhook retries, SLA tiers with citations to the public docs.</li>
<li><b>Personal knowledge base</b> — thesis notes, research PDFs, course handouts, freelancing SOPs (fully offline, private).</li>
<li><b>Small business</b> — e.g. a water-refilling station’s pricing, delivery and supplier SOPs answered for staff.</li></ul>
<h2>8.2 Web UI workflow</h2><ol><li>Open <code>http://localhost:8095</code>; upload <code>.md/.txt/.pdf</code> with an optional category.</li><li>Check documents and chunk counts in the left panel; delete outdated docs with ✕.</li><li>Pick Semantic or Hybrid, top_k and min_score; ask a question.</li><li>Click a <code>[1]</code> badge to see the exact snippet, section, cosine and hybrid score in the right panel.</li></ol>
<h2>8.3 n8n workflows (<code>workflows/</code>)</h2>
{table(["Workflow", "Nodes", "Call"], [["rag-chat-n8n-workflow.json", "Webhook → HTTP Request (/api/chat) → Code (format answer + sources) → Switch (grounded / refused) → Respond to Webhook ×2", "POST /webhook/rag-chat {\"question\":\"…\"}"], ["rag-ingest-n8n-workflow.json", "Webhook → HTTP Request (/api/ingest-text) → Respond to Webhook", "POST /webhook/rag-ingest {\"filename\":\"note.md\",\"text\":\"…\",\"category\":\"hr\"}"]])}
<p>Import via <i>Workflows → Import from File</i>. If n8n is not on the rag-chatbot Docker network, change <code>http://rag-app:8095</code> to <code>http://host.docker.internal:8095</code> (or the host IP). HTTP nodes use 3 retries / 5 s wait, matching the n8n automation standards in the sample KB. Typical extensions: Slack/Telegram/Messenger bot front-ends, Google Drive “new file” → ingest, nightly re-sync.</p>''')
H.append('''<h1>9. Pros, Cons &amp; Limitations</h1><div class="two"><div><h2>Pros</h2><ul>
<li>$0 software cost; runs offline; documents never leave the machine (Ollama mode).</li>
<li>Every answer carries verifiable, clickable citations with scores and snippets.</li>
<li>Two-layer hallucination guard: deterministic threshold + grounded prompt + citation post-check.</li>
<li>Idempotent ingestion (SHA-256) — safe to re-sync folders nightly.</li>
<li>Semantic/Hybrid toggle; hybrid fixes exact-identifier lookups.</li>
<li>Hardened containers, API keys, upload validation, isolated network.</li>
<li>n8n-ready: chat and ingest as webhooks for any front-end.</li>
<li>Small footprint outside the LLM (Qdrant ≈50 MB, app ≈45 MB RAM).</li></ul></div><div><h2>Cons</h2><ul>
<li>CPU generation ≈2–4 s per answer (~15 tokens/s); slower on laptops, faster with GPU.</li>
<li>A 3B model can mis-phrase or over-cite; post-checks catch structure, not every semantic error.</li>
<li>Hybrid weighting (α=0.7) slightly hurt one paraphrased query.</li>
<li>Ollama image is large (≈5 GB).</li></ul></div></div>
<h2>Limitations</h2><ul>
<li>Small evaluation set: 6 documents, 32 chunks, 18 + 8 retrieval queries, 15 end-to-end queries, 1 repetition — numbers show the design works but are not statistically strong; scores on the tiny corpus are near ceiling.</li>
<li>Fact accuracy is keyword-based (required numbers/phrases), not human-graded faithfulness.</li>
<li>PDF support is text-layer only: no OCR for scanned PDFs, tables flattened to text, no images.</li>
<li>BM25 index is in-memory in one app process (rebuilt from Qdrant on start) — fine for thousands of chunks, not millions or multiple replicas.</li>
<li>No per-user document permissions / multi-tenancy; one shared collection. Optional API key is a single shared secret.</li>
<li>No conversation memory (each question is independent); English-tuned prompts.</li>
<li>min_score threshold is corpus-specific and must be recalibrated for new domains or embedding models.</li>
<li>On the build box Ollama’s registry pull is blocked by DNS proxying, so models were installed with the SHA-256-verified <code>scripts/ollama-fetch-model.sh</code>; on a normal host <code>rag-ollama-init</code> pulls them.</li></ul>''')
H.append('''<h1>10. Project Potential &amp; Next Steps</h1>
<p><b>Potential.</b> This is the core pattern behind enterprise “chat with your docs” products (internal help desks, support deflection, compliance Q&amp;A). Because it is free, private and n8n-integrated, it can be offered to SMEs and schools as a low-cost deployment, or extended into a freelance/portfolio product (e.g. Upwork “private RAG chatbot” gigs).</p>
''' + table(["#", "Next step", "Expected impact"], [
["1", "Bigger, harder eval set (100+ questions, multi-hop, human-graded faithfulness, RAGAS-style metrics)", "statistically meaningful accuracy numbers"],
["2", "Cross-encoder reranker (e.g. bge-reranker) and α sweep / reciprocal-rank fusion", "fix paraphrase regressions while keeping identifier gains"],
["3", "Streaming responses (SSE) + GPU or Gemini provider benchmark", "perceived latency &lt;1 s, 5–20× faster generation"],
["4", "Qdrant native sparse vectors (BM25/SPLADE) instead of in-memory BM25", "scale to millions of chunks, multi-replica"],
["5", "OCR (Tesseract) + table-aware PDF parsing; DOCX/HTML/Google Drive connectors via n8n", "real-world document coverage"],
["6", "Per-user auth (OIDC) and per-collection/category ACL filters", "multi-tenant, permission-aware answers"],
["7", "Conversation memory with query rewriting; Filipino/Cebuano support", "natural follow-up questions, local users"],
["8", "Slack/Messenger/Telegram front-end via n8n + feedback (thumbs up/down) logging", "production adoption + continuous evaluation"]]))
H.append(f'''<h1>11. Quick Start &amp; Reproduction Guide</h1>
<pre># 0) prerequisites: Docker Engine + Compose v2 (section 2)
unzip n8n-rag-chatbot.zip &amp;&amp; cd n8n-rag-chatbot
sh scripts/generate-env.sh                # .env with random QDRANT_API_KEY (chmod 600)
docker compose up -d --build              # rag-qdrant, rag-ollama, rag-ollama-init (pulls models), rag-app
docker compose logs -f rag-ollama-init    # wait for "ollama list" (≈2.2 GB download, first run only)
bash scripts/ingest-samples.sh            # index the 6 sample docs (5 .md + 1 .pdf)
open http://localhost:8095                # chat + document manager
bash scripts/verify.sh                    # expect: RESULT: {VT}/{VT} passed, exit 0
python3 scripts/benchmark.py              # writes test-evidence/benchmark-*.json/txt (~1–2 min on 8 vCPU)</pre>
<h2>Useful commands</h2><pre>curl -s localhost:8095/api/chat -H 'Content-Type: application/json' \\
  -d '{{"question":"What is the webhook retry schedule?","mode":"hybrid","top_k":4}}' | python3 -m json.tool
curl -s -F file=@my-handbook.pdf -F category=hr localhost:8095/api/upload
# Gemini free tier instead of local LLM: set LLM_PROVIDER=gemini and GEMINI_API_KEY=... in .env, then
docker compose up -d rag-app
# Model pull blocked on your network? (sandbox workaround)
sh scripts/ollama-fetch-model.sh nomic-embed-text rag-ollama &amp;&amp; sh scripts/ollama-fetch-model.sh qwen2.5:3b rag-ollama</pre>
<h2>Project layout</h2>{table(["Path", "Contents"], [["docker-compose.yml, .env.example", "stack definition, placeholder config (no secrets)"], ["app/app.py, app/static/index.html, app/Dockerfile", "FastAPI backend, monochrome UI, hardened image"], ["sample-docs/", "6 labeled sample docs (5 .md + quarterly-ops-brief.pdf)"], ["workflows/", "rag-chat-n8n-workflow.json, rag-ingest-n8n-workflow.json"], ["scripts/", "generate-env.sh, ingest-samples.sh, verify.sh, benchmark.py, ollama-fetch-model.sh, build-docs.py"], ["test-evidence/", "verify-output.txt, benchmark-results.json, benchmark-summary.txt, run-1 baseline"], ["docs/", "this PDF, deck-brief-data.md"]])}
<p class="note">Configuration knobs (env): CHUNK_SIZE {cfg["chunk_size"]}, CHUNK_OVERLAP {cfg["chunk_overlap"]}, TOP_K {cfg["top_k"]}, MIN_SCORE {cfg["min_score"]}, HYBRID_ALPHA {cfg["hybrid_alpha"]}, MAX_UPLOAD_MB {cfg["max_upload_mb"]:g}, RAG_API_KEY (optional), LLM_PROVIDER ollama|gemini.</p>''')
doc = f'<!doctype html><html><head><meta charset="utf-8"><title>RAG Knowledge-Base Chatbot — Documentation</title><style>{CSS}</style></head><body>{"".join(H)}</body></html>'
open(f"{ROOT}/docs/.build-doc.html", "w").write(doc)
out = f"{ROOT}/docs/RAG-Knowledge-Base-Chatbot-Documentation.pdf"
subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out}", f"file://{ROOT}/docs/.build-doc.html"], check=True, capture_output=True)
print("wrote", out)
