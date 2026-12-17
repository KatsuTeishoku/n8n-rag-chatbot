#!/usr/bin/env python3
"""Builds docs/RAG-Knowledge-Base-Chatbot-Documentation-v2.pdf: every v1 section/number (from scripts/build-docs.py) +
the v2 sections (Windows 11, n8n live integration, diagrams, security, hardware & cost, demo, troubleshooting, changelog).
v1 PDF is left untouched. Usage: python3 scripts/build-docs-v2.py"""
import os, re, json, html
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'scripts', 'build-docs.py')).read()
head, tail = src.split("doc = f'<!doctype html>", 1)
tail = "doc = f'<!doctype html>" + tail
def rep(s, old, new, count=1):
    assert old in s, old[:80]
    return s.replace(old, new, count)
# ---------- patches to v1 content ----------
head = rep(head, 'Formal engineering documentation · Version 1.0 · 13 December 2026 (Asia/Manila, PHT) · All numbers measured live on the build box (8 vCPU, 15 GiB RAM, CPU-only inference).',
 'Formal engineering documentation · <b>Version 2.0.0 · 14 December 2026</b> (v1.0.0: 13 December 2026) · Asia/Manila (PHT) · All numbers measured live on the build box (8 vCPU, 15 GiB RAM, CPU-only inference). v2 adds Windows 11 + Docker Desktop replication, live self-hosted n8n integration, workflow diagrams, security checklist, hardware &amp; cost, demo and troubleshooting.')
head = rep(head, 'PROJECT 3 · AI AUTOMATION PORTFOLIO · Jhaycee Anthony P. Acain', 'PROJECT 3 · v2.0 · AI AUTOMATION PORTFOLIO · Jhaycee Anthony P. Acain')
head = rep(head, 'kp(f"{VP}/{VT}", "live verify.sh checks passed")', 'kp(f"{V2P}/{V2T}", "live verify.sh checks (v2)")')
head = rep(head, 'V = open(f"{ROOT}/test-evidence/verify-output.txt").read()', 'V = open(f"{ROOT}/test-evidence/verify-output.txt").read()\nV2 = open(f"{ROOT}/test-evidence/verify-output-v2.txt").read()\nV2P, V2T, V2F, V2S = re.search(r"RESULT: (\\d+)/(\\d+) passed, (\\d+) failed \\((\\d+) s\\)", V2).groups()')
toc = ['Executive Summary', 'Prerequisites, Dependencies &amp; Tools to Install/Download First (incl. Windows 11)', 'System Architecture, Chunking &amp; Citation Pipeline', 'Security, Guardrails &amp; Deduplication', 'Live Verification Results (v1 baseline)', 'Quantified Benchmarks', 'Findings &amp; Interpretation', 'Practical Usage &amp; n8n Workflow Integration', 'Pros, Cons &amp; Limitations', 'Project Potential &amp; Next Steps', 'Quick Start &amp; Reproduction Guide (Linux)',
       'How to Start on Windows 11 (step by step)', 'How It Works on Windows 11', 'n8n Workflow Diagrams', 'Live Verification v2 (bash, PowerShell, n8n)', 'Security &amp; Secrets Checklist', 'Hardware &amp; Cost', 'Portfolio Demo', 'Troubleshooting &amp; FAQ', 'Version &amp; Changelog', 'Windows 11 Confirmation Checklist']
i0 = head.index("H.append('''<h1>Contents</h1>"); i1 = head.index("H.append(f'''<h1>1. Executive Summary</h1>")
head = head[:i0] + "H.append('''<h1>Contents</h1><ol class=\"toc\">" + ''.join(f'<li>{t}</li>' for t in toc) + "</ol>\n<p class=\"note\">Sections 1-11 are the v1 content with all v1 numbers unchanged (benchmarks were not re-run). Sections 12-21 are new in v2. Raw evidence ships in <code>test-evidence/</code>.</p>''')\n" + head[i1:]
head = rep(head, '''{mem.get("rag-app")}.</li></ul></div>\'\'\')''', '''{mem.get("rag-app")}.</li></ul></div>
<div class="box"><b>What is new in v2.0.0 (14 Dec 2026 PHT)</b><ul>
<li><b>Windows 11 + Docker Desktop (WSL2)</b>: 8 PowerShell scripts (5.1 and 7+ compatible); <code>verify.ps1</code> <b>39/39</b> passed live with PowerShell 7.7.1; PSScriptAnalyzer 0 findings (project settings incl. PS 5.1 syntax compatibility).</li>
<li><b>Live self-hosted n8n integration</b> (n8n 3.5.6 via Caddy TLS): both workflows imported, published and executed, <b>8/8</b> checks, all n8n executions <code>success</code>; grounded answer in ≈2.2–2.6 s, refusal in ≈0.2 s.</li>
<li><b>Re-verification</b>: <code>verify.sh</code> <b>{V2P}/{V2T}</b> (one new UI regression check); security checklist 24 PASS / 0 FAIL / 2 WARN.</li>
<li><b>Bug found and fixed</b>: the v1 web UI’s script tag was not closed (<code>&lt;\\/script&gt;</code>), so the browser UI’s JavaScript never ran (API, n8n and all benchmarks were unaffected). Fixed, rebuilt and guarded by a new check.</li>
<li>Monochrome n8n workflow + Windows architecture diagrams, demo video/GIF, MIT-licensed GitHub-ready repo, changelog.</li></ul></div>\'\'\')''')
head = rep(head, '''["Network", "Internet once (image + model pulls)", "fully offline afterwards with Ollama provider"],
])}\'\'\')''', '''["Network", "Internet once (image + model pulls)", "fully offline afterwards with Ollama provider"],
])}
<h2>2.4 Windows 11 prerequisites (v2)</h2>
{table(["Item", "Requirement / version", "How to check or install"], [
["Windows 11", "Home or Pro, 22H2 or newer, 64-bit (build ≥ 22000); Windows 10 22H2 likely works (untested)", "<code>winver</code>"],
["Virtualization", "Intel VT-x / AMD-V (SVM) enabled in BIOS/UEFI", "Task Manager → Performance → CPU → Virtualization: Enabled"],
["WSL2", "latest kernel; default version 2", "admin terminal: <code>wsl --install</code>, reboot, <code>wsl --update</code>, <code>wsl --status</code>"],
["Docker Desktop", "4.x, WSL 2 based engine, Linux containers (verified engine 26.1.5 / Compose 2.26.1 on Linux)", "docker.com/products/docker-desktop → wait for “Engine running”"],
["PowerShell", "PowerShell 7.x recommended (verified 7.7.1); Windows PowerShell 5.1 supported", "<code>winget install Microsoft.PowerShell</code>; <code>$PSVersionTable</code>"],
["Git for Windows (optional)", "any; repo’s <code>.gitattributes</code> forces LF for sh/py/yml/Dockerfile", "<code>winget install Git.Git</code>"],
["RAM", "8 GB min / 16 GB recommended; give the WSL VM ≥ 6 GB (8–12 GB ideal)", "<code>%USERPROFILE%\\\\.wslconfig</code>: <code>[wsl2]</code> <code>memory=8GB</code> <code>processors=6</code> <code>swap=4GB</code>, then <code>wsl --shutdown</code>"],
["Disk", "≈12 GB free (RAG ≈8.1 GB measured + n8n stack ≈1.7 GB) on an SSD", "Docker Desktop → Settings → Resources → disk image location"],
["Ports (127.0.0.1)", "8095, 6333, 6334, 11435 (RAG) · 8443/8080 (n8n via Caddy)", "<code>Get-NetTCPConnection -LocalPort 8095</code>"],
["Models", "nomic-embed-text 274 MB + qwen2.5:3b 1.9 GB (auto-pulled by rag-ollama-init)", "<code>docker exec rag-ollama ollama list</code>"],
["Self-hosted n8n", "Project 1 stack running (n8n 3.5.6 + PostgreSQL 16 + Caddy 2 at https://localhost:8443)", "<code>docker ps</code> shows n8n, n8n-caddy healthy"],
["curl.exe", "built into Windows 10 1803+ / 11 (scripts use it in both PowerShell editions)", "<code>curl.exe --version</code>"],
])}\'\'\')''')
head = rep(head, '<h1>5. Live Verification Results</h1>', '<h1>5. Live Verification Results (v1 baseline)</h1><p class="note">v1 run of 13 Dec 2026. The v2 re-verification (verify.sh 52/52, verify.ps1 39/39, n8n live 8/8) is in section 15.</p>')
head = rep(head, 'nightly re-sync.</p>\'\'\')', 'nightly re-sync.</p><div class="box"><b>v2:</b> both workflows are now imported, published and executed live on the self-hosted n8n (Project 1) through Caddy TLS — 8/8 checks, execution status <code>success</code>. The HTTP nodes no longer read environment variables (blocked by <code>N8N_BLOCK_ENV_ACCESS_IN_NODE=true</code>); they pass the caller’s <code>X-API-Key</code> through. Diagrams and node-by-node explanations: section 14.</div>\'\'\')')
head = rep(head, '<code>rag-ollama-init</code> pulls them.</li></ul>\'\'\')', '''<code>rag-ollama-init</code> pulls them (during the v2 run the pull succeeded: init exit 0).</li></ul>
<h2>Windows-specific limitations (v2)</h2><ul>
<li><b>Not yet run on a physical Windows 11 PC.</b> Scripts were executed with PowerShell 7.7.1 against Linux Docker and linted for PS 5.1/7.0 syntax; Docker Desktop specifics (WSL2 memory, file sharing, firewall prompts) still need the confirmation checklist in section 21.</li>
<li>WSL2 VM memory defaults to 50% of RAM; on 8 GB laptops qwen2.5:3b answers can take 10–30 s or the container can be OOM-killed.</li>
<li>CPU inference on typical laptops (4–8 cores) is slower than the 8-vCPU build box; the GPU override (<code>docker-compose.gpu.yml</code>) is untested.</li>
<li>The n8n ↔ RAG network join made by <code>connect-n8n.ps1</code> is lost when the n8n container is re-created; re-run the script (or use <code>host.docker.internal</code>).</li>
<li>Caddy’s self-signed localhost certificate needs <code>-k</code>/browser exception; Project 1’s Caddy listens on all interfaces (security WARN).</li>
<li>Windows Defender / corporate antivirus can slow image pulls and WSL disk I/O.</li></ul>\'\'\')''')
head = rep(head, '["8", "Slack/Messenger/Telegram front-end via n8n + feedback (thumbs up/down) logging", "production adoption + continuous evaluation"]]))', '["8", "Slack/Messenger/Telegram front-end via n8n + feedback (thumbs up/down) logging", "production adoption + continuous evaluation"], ["9", "Run the Windows 11 confirmation checklist on a physical PC; add a GitHub Actions windows-latest job (PSScriptAnalyzer + compose config)", "proven Windows replication"], ["10", "n8n: error branch returning clean 4xx JSON for malformed webhook bodies (today: HTTP 500 “Error in workflow”), Google Drive trigger → ingest", "robust automations"], ["11", "Browser end-to-end test (Playwright) in CI — would have caught the v1 UI script bug", "UI regressions caught automatically"]]))')
head = rep(head, '["docs/", "this PDF, deck-brief-data.md"]', '["scripts/windows/", "setup / start / ingest-samples / verify / connect-n8n / import-n8n-workflows / test-n8n-webhooks / stop .ps1 (v2)"], ["docs/", "v1 + v2 PDFs, diagrams/, TROUBLESHOOTING.md, deck-brief-data(-v2).md"], ["demo/", "demo.mp4, demo.gif, 4 screenshots (v2)"]')
tail = tail.replace('RAG-Knowledge-Base-Chatbot-Documentation.pdf', 'RAG-Knowledge-Base-Chatbot-Documentation-v2.pdf').replace('.build-doc.html', '.build-doc-v2.html').replace('<title>RAG Knowledge-Base Chatbot — Documentation</title>', '<title>RAG Knowledge-Base Chatbot — Documentation v2.0.0</title>')
NEW = open(os.path.join(ROOT, 'scripts', 'docs_v2_sections.py')).read()
exec(compile(head + '\n' + NEW + '\n' + tail, 'build-docs-v2', 'exec'))
