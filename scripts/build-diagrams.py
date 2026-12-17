#!/usr/bin/env python3
"""Generates the monochrome n8n workflow + Windows 11 architecture diagrams (SVG) and renders PNGs with headless Chrome.
Output: docs/diagrams/*.svg|*.png  (white #FFFFFF background, black/charcoal/gray only)."""
import os, subprocess, html, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'diagrams'); os.makedirs(OUT, exist_ok=True)
E = html.escape
INK, CHAR, MID, LIGHT, FILL, FILL2 = '#111111', '#333333', '#666666', '#9a9a9a', '#f2f2f2', '#e2e2e2'

class S:
    def __init__(s, w=1920, h=1080): s.w, s.h, s.p = w, h, []
    def add(s, x): s.p.append(x); return s
    def box(s, x, y, w, h, title, lines=(), fill='#ffffff', bold=True, stroke=INK, sw=2, dash=None, tsize=22, lsize=17, rx=10, tag=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')
        if tag:
            s.add(f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="{rx}" fill="{INK}"/><rect x="{x}" y="{y+18}" width="{w}" height="12" fill="{INK}"/>'
                  f'<text x="{x+w/2}" y="{y+21}" text-anchor="middle" font-size="15" fill="#ffffff" font-weight="700" letter-spacing="1">{E(tag)}</text>')
            y += 26
        n = len(lines); ty = y + h/2 - (n * (lsize + 6)) / 2 + (8 if not tag else -4)
        s.add(f'<text x="{x+w/2}" y="{ty}" text-anchor="middle" font-size="{tsize}" font-weight="{700 if bold else 400}" fill="{INK}">{E(title)}</text>')
        for i, l in enumerate(lines):
            s.add(f'<text x="{x+w/2}" y="{ty + (i+1)*(lsize+7)}" text-anchor="middle" font-size="{lsize}" fill="{CHAR}">{E(l)}</text>')
        return s
    def group(s, x, y, w, h, label, fill='#ffffff', dash='10 6', stroke=MID, lsize=18):
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="2" stroke-dasharray="{dash}"/>')
        s.add(f'<text x="{x+16}" y="{y+28}" font-size="{lsize}" font-weight="700" fill="{CHAR}">{E(label)}</text>'); return s
    def arrow(s, pts, label=None, lx=None, ly=None, dash=None, color=INK, sw=2.5, anchor='middle', lsize=16, head=True):
        d = ' '.join(f'{"M" if i == 0 else "L"}{x},{y}' for i, (x, y) in enumerate(pts))
        da = f' stroke-dasharray="{dash}"' if dash else ''
        mk = ' marker-end="url(#ah)"' if head else ''
        s.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{mk}/>')
        if label:
            if lx is None: (x1, y1), (x2, y2) = pts[0], pts[1]; lx, ly = (x1+x2)/2, (y1+y2)/2 - 10
            for i, part in enumerate(label.split('\n')):
                s.add(f'<text x="{lx}" y="{ly + i*(lsize+4)}" text-anchor="{anchor}" font-size="{lsize}" fill="{CHAR}" paint-order="stroke" stroke="#ffffff" stroke-width="6">{E(part)}</text>')
        return s
    def text(s, x, y, t, size=18, weight=400, color=INK, anchor='start'):
        s.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{E(t)}</text>'); return s
    def diamond(s, cx, cy, w, h, title, lines=()):
        s.add(f'<polygon points="{cx},{cy-h/2} {cx+w/2},{cy} {cx},{cy+h/2} {cx-w/2},{cy}" fill="{FILL2}" stroke="{INK}" stroke-width="2.5"/>')
        s.add(f'<text x="{cx}" y="{cy-4}" text-anchor="middle" font-size="20" font-weight="700" fill="{INK}">{E(title)}</text>')
        for i, l in enumerate(lines): s.add(f'<text x="{cx}" y="{cy+20+i*20}" text-anchor="middle" font-size="15" fill="{CHAR}">{E(l)}</text>')
        return s
    def inner(s):
        return ''.join(s.p)
    def svg(s):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}" font-family="Helvetica, Arial, sans-serif">'
                f'<defs><marker id="ah" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L12,6 L0,12 z" fill="{INK}"/></marker></defs>'
                f'<rect width="100%" height="100%" fill="#ffffff"/>{s.inner()}</svg>')

def header(s, title, sub):
    s.add(f'<rect x="0" y="0" width="{s.w}" height="8" fill="{INK}"/>')
    s.text(60, 66, title, 38, 700).text(60, 102, sub, 20, 400, MID)

def chat():
    s = S(); header(s, 'n8n workflow: RAG-KB-Chat-Webhook-v2  (workflows/rag-chat-n8n-workflow.json)', 'POST https://localhost:8443/webhook/rag-chat  {"question": "..."}  ->  grounded answer + citations, or refusal  |  6 n8n nodes')
    s.box(40, 190, 200, 110, 'Client', ['curl / Slack / UI', 'Postman, n8n'], fill=FILL)
    s.box(300, 190, 210, 110, 'Caddy 2', ['TLS :8443', 'reverse proxy'], fill=FILL)
    s.arrow([(240, 245), (298, 245)])
    s.group(560, 140, 1320, 400, 'Self-hosted n8n 3.5.6 (Project 1 stack)  -  workflow nodes', fill='#ffffff')
    s.box(590, 190, 220, 120, '1 Webhook', ['POST /webhook/rag-chat', 'respond: via node'], tag='TRIGGER')
    s.box(860, 190, 230, 120, '2 HTTP Request', ['POST rag-app:8095', '/api/chat  (3 tries)'], tag='HTTP')
    s.box(1140, 190, 220, 120, '3 Code', ['format answer', '+ "Sources:" list'], tag='CODE')
    s.diamond(1500, 250, 220, 130, '4 Switch', ['grounded?'])
    s.box(1650, 160, 210, 100, '5 Respond', ['status: answered', 'answer + citations'], tag='RESPOND', tsize=19, lsize=15)
    s.box(1650, 300, 210, 100, '6 Respond', ['status: refused', 'citations: []'], tag='RESPOND', tsize=19, lsize=15, fill=FILL)
    s.arrow([(510, 245), (588, 245)]); s.arrow([(810, 250), (858, 250)]); s.arrow([(1090, 250), (1138, 250)]); s.arrow([(1360, 250), (1388, 250)])
    s.arrow([(1500, 185), (1500, 168), (1648, 210)], 'grounded = true', 1575, 160, lsize=15)
    s.arrow([(1500, 315), (1500, 350), (1648, 350)], 'grounded = false', 1575, 372, lsize=15)
    s.arrow([(1755, 410), (1755, 470), (430, 470), (430, 302)], 'HTTP 200 JSON response back to the client (through Caddy)', 1100, 462, dash='8 6', lsize=16)
    # rag-app lane
    s.group(40, 590, 1840, 420, 'rag-app (FastAPI, read-only, UID 10001) - what node 2 triggers inside the RAG stack  [rag_internal_net, internal: true]', fill='#fafafa')
    s.box(70, 650, 230, 120, 'Validate', ['question 1-2000 chars', 'mode, top_k, min_score'])
    s.box(350, 650, 250, 120, 'Ollama embeddings', ['nomic-embed-text', '768-d query vector'], fill=FILL, tag='rag-ollama')
    s.box(650, 650, 260, 120, 'Qdrant search', ['cosine HNSW top_k', '+ BM25 hybrid rerank'], fill=FILL, tag='rag-qdrant')
    s.diamond(1050, 710, 200, 130, 'min_score', ['gate (0.55)'])
    s.box(1200, 650, 270, 120, 'Ollama generation', ['qwen2.5:3b, numbered', 'context [1]..[k]'], fill=FILL, tag='rag-ollama')
    s.box(1520, 650, 330, 120, 'Citation post-check', ['drop invalid [n], strip', 'trailing refusal -> citations[]'])
    s.box(950, 850, 280, 110, 'Deterministic refusal', ['grounded:false, refused:true', 'LLM not called (<1 s)'], fill=FILL2)
    s.box(1520, 850, 330, 110, 'JSON result', ['answer, grounded, refused,', 'citations[], sources[], timings'])
    s.arrow([(300, 710), (348, 710)]); s.arrow([(600, 710), (648, 710)]); s.arrow([(910, 710), (948, 710)])
    s.arrow([(1150, 710), (1198, 710)], 'score >= 0.55', 1172, 690, lsize=14)
    s.arrow([(1050, 775), (1050, 848)], 'score < 0.55', 1060, 815, anchor='start', lsize=14)
    s.arrow([(1470, 710), (1518, 710)]); s.arrow([(1685, 770), (1685, 848)])
    s.arrow([(1230, 905), (1518, 905)], 'refusal JSON', 1375, 895, lsize=14)
    s.arrow([(975, 310), (975, 560), (185, 560), (185, 648)], 'request', 600, 552, lsize=15)
    s.arrow([(1850, 905), (1870, 905), (1870, 560), (1010, 560), (1010, 312)], 'response -> node 3', 1440, 552, lsize=15)
    s.text(60, 1050, 'Measured live (14 Dec 2026 PHT, via Caddy): grounded answers 2.3-3.9 s, out-of-scope refusal 0.15-0.25 s, n8n execution status = success (5/5).  Monochrome diagram, CPU-only inference.', 16, 400, MID)
    return s

def ingest():
    s = S(); header(s, 'n8n workflow: RAG-KB-Ingest-Webhook-v2  (workflows/rag-ingest-n8n-workflow.json)', 'POST https://localhost:8443/webhook/rag-ingest  {"filename": "note.md", "text": "...", "category": "hr"}  ->  ingested | updated | skipped  |  3 n8n nodes')
    s.box(40, 200, 220, 110, 'Source', ['curl, Google Drive,', 'Gmail, forms (n8n)'], fill=FILL)
    s.box(320, 200, 210, 110, 'Caddy 2', ['TLS :8443', 'reverse proxy'], fill=FILL)
    s.arrow([(260, 255), (318, 255)])
    s.group(590, 150, 1290, 380, 'Self-hosted n8n 3.5.6 (Project 1 stack)  -  workflow nodes')
    s.box(640, 200, 300, 120, '1 Webhook', ['POST /webhook/rag-ingest', 'respond: via node'], tag='TRIGGER')
    s.box(1010, 200, 330, 120, '2 HTTP Request', ['POST rag-app:8095/api/ingest-text', 'timeout 120 s, 3 tries / 5 s'], tag='HTTP')
    s.box(1410, 200, 420, 120, '3 Respond to Webhook', ['status, doc_id, source,', 'chunks, reason'], tag='RESPOND')
    s.arrow([(530, 255), (638, 255)]); s.arrow([(940, 260), (1008, 260)]); s.arrow([(1340, 260), (1408, 260)])
    s.arrow([(1620, 320), (1620, 470), (425, 470), (425, 312)], 'HTTP 200 JSON response back to the caller (through Caddy)', 1020, 462, dash='8 6', lsize=16)
    s.group(40, 580, 1840, 430, 'rag-app (FastAPI) - ingestion pipeline triggered by node 2  [rag_internal_net, internal: true]', fill='#fafafa')
    s.box(70, 650, 250, 130, 'Validate', ['filename sanitized', '(no ../ \\ : NUL)', 'UTF-8, size <= 5 MB'])
    s.diamond(470, 715, 220, 140, 'SHA-256', ['already indexed?'])
    s.box(620, 650, 260, 130, 'Chunking', ['heading-aware', '900 chars / 150 overlap', 'section metadata'])
    s.box(930, 650, 270, 130, 'Ollama embeddings', ['nomic-embed-text', '768-d per chunk (batched)'], fill=FILL, tag='rag-ollama')
    s.box(1250, 650, 280, 130, 'Qdrant upsert', ['UUIDv5 point IDs', 'payload: source, section,', 'sha256, category'], fill=FILL, tag='rag-qdrant')
    s.box(1580, 650, 270, 130, 'Result JSON', ['ingested / updated', '(old chunks replaced)'])
    s.box(370, 860, 330, 110, 'skipped (unchanged)', ['no embedding cost', 'identical SHA-256'], fill=FILL2)
    s.arrow([(320, 715), (358, 715)]); s.arrow([(580, 715), (618, 715)], 'new / changed', 600, 700, lsize=14)
    s.arrow([(880, 715), (928, 715)]); s.arrow([(1200, 715), (1248, 715)]); s.arrow([(1530, 715), (1578, 715)])
    s.arrow([(470, 785), (470, 858)], 'same hash', 480, 828, anchor='start', lsize=14)
    s.arrow([(700, 915), (1715, 915), (1715, 782)], 'skipped JSON', 1200, 905, lsize=14)
    s.arrow([(1175, 320), (1175, 555), (195, 555), (195, 648)], 'request', 680, 547, lsize=15)
    s.arrow([(1850, 715), (1870, 715), (1870, 555), (1290, 555), (1290, 322)], 'response -> node 3', 1580, 547, lsize=15)
    s.text(60, 1050, 'Measured live (14 Dec 2026 PHT, via Caddy): new doc ingested in 0.13-0.28 s, identical re-send skipped in 0.06-0.08 s, n8n execution status = success.', 16, 400, MID)
    return s

def combined(a, b):
    s = S(1920, 1080)
    s.add(f'<rect x="0" y="0" width="1920" height="8" fill="{INK}"/>')
    s.text(60, 62, 'n8n workflow diagrams - RAG Knowledge-Base Chatbot v2.0', 36, 700).text(60, 96, 'Both workflows imported, published and executed live on the self-hosted n8n (Project 1) through Caddy TLS - 8/8 integration checks passed', 19, 400, MID)
    sc = 0.5
    s.add(f'<g transform="translate(0,120) scale({sc})">{a.inner()}</g>')
    s.add(f'<g transform="translate(960,120) scale({sc})">{b.inner()}</g>')
    s.add(f'<line x1="960" y1="130" x2="960" y2="660" stroke="{LIGHT}" stroke-width="2"/>')
    s.text(480, 700, 'Chat: Webhook -> HTTP /api/chat -> Code -> Switch -> Respond (answered | refused)', 20, 700, INK, 'middle')
    s.text(1440, 700, 'Ingest: Webhook -> HTTP /api/ingest-text -> Respond (ingested | updated | skipped)', 20, 700, INK, 'middle')
    rows = [('Workflow', 'Request', 'HTTP', 'Latency', 'n8n status'),
            ('rag-ingest', 'new test doc', '200 ingested', '278 ms', 'success'),
            ('rag-ingest', 'same doc again', '200 skipped', '56 ms', 'success'),
            ('rag-chat', 'in-domain (n8n-ingested doc)', '200 answered [1]', '2,203 ms', 'success'),
            ('rag-chat', 'in-domain (HR policy, 18 days)', '200 answered [1]', '2,327 ms', 'success'),
            ('rag-chat', 'out-of-scope (capital of France)', '200 refused, 0 cites', '193 ms', 'success')]
    xs = [80, 330, 900, 1250, 1500]; y = 760
    s.add(f'<rect x="60" y="{y-34}" width="1800" height="44" fill="{INK}"/>')
    for i, r in enumerate(rows):
        yy = y + i * 46
        if i and i % 2 == 0: s.add(f'<rect x="60" y="{yy-32}" width="1800" height="46" fill="{FILL}"/>')
        for x, c in zip(xs, r): s.text(x, yy, c, 20, 700 if i == 0 else 400, '#ffffff' if i == 0 else INK)
    s.text(60, 1060, 'Source: test-evidence/n8n-live-integration.txt (14 Dec 2026, 23:26 PHT). Test document deleted afterwards; knowledge base back to 6 docs / 32 chunks.', 16, 400, MID)
    return s

def windows():
    s = S(); header(s, 'How it runs on Windows 11 - Docker Desktop (WSL2 backend) + self-hosted n8n', 'Same docker-compose.yml on Windows and Linux. All host ports bound to 127.0.0.1 - nothing is reachable from the LAN unless you change BIND_ADDR.')
    s.group(30, 130, 1860, 900, 'Windows 11 PC (host)  -  16 GB RAM recommended, virtualization enabled in BIOS/UEFI', fill='#ffffff', dash='none', stroke=INK, lsize=22)
    s.box(60, 190, 330, 170, 'PowerShell 7 / 5.1', ['scripts\\windows\\setup.ps1', 'start.ps1  ingest-samples.ps1', 'verify.ps1  connect-n8n.ps1', 'import / test / stop'], fill=FILL, lsize=16)
    s.box(60, 400, 330, 140, 'Browser (Edge/Chrome)', ['http://localhost:8095  RAG UI', 'https://localhost:8443  n8n'], fill=FILL, lsize=16)
    s.box(60, 580, 330, 150, 'Files & config', ['project folder (git, LF via', '.gitattributes), .env (secrets)', '%USERPROFILE%\\.wslconfig'], fill=FILL, lsize=16)
    s.box(60, 770, 330, 120, 'Docker Desktop', ['GUI + docker / compose CLI', 'Engine running = ready'], fill=FILL, lsize=16)
    s.group(440, 180, 1420, 820, 'WSL2 lightweight VM (docker-desktop)  -  memory capped by .wslconfig  -  Linux containers', fill='#fafafa', dash='10 6', stroke=CHAR, lsize=20)
    s.group(470, 230, 820, 520, 'compose project "rag-chatbot"  (this project)', fill='#ffffff', stroke=MID)
    s.box(500, 280, 240, 130, 'rag-app', ['FastAPI + web UI', '127.0.0.1:8095', 'read-only, UID 10001'], tag='FastAPI 1.0.0', lsize=16)
    s.box(770, 280, 240, 130, 'rag-qdrant', ['vector DB 1.20.3', '127.0.0.1:6333/6334', 'vol: qdrant_storage'], tag='Qdrant', lsize=16)
    s.box(1040, 280, 230, 130, 'rag-ollama', ['0.40.22 (CPU / GPU*)', '127.0.0.1:11435', 'vol: ollama_models'], tag='Ollama', lsize=16)
    s.add(f'<rect x="500" y="440" width="770" height="50" rx="8" fill="{FILL2}" stroke="{INK}" stroke-width="1.5"/>')
    s.text(885, 472, 'rag_internal_net  (internal: true - no internet)', 19, 700, INK, 'middle')
    s.add(f'<rect x="500" y="510" width="770" height="50" rx="8" fill="#ffffff" stroke="{MID}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    s.text(885, 542, 'rag_egress_net  (published ports, model pulls, optional Gemini)', 18, 400, CHAR, 'middle')
    for x in (620, 890, 1155): s.arrow([(x, 410), (x, 440)], head=False, sw=2)
    s.box(500, 590, 510, 90, 'models (volume ollama_models)', ['nomic-embed-text (274 MB) + qwen2.5:3b (1.9 GB)'], fill=FILL, lsize=15, tsize=18)
    s.box(1040, 590, 230, 90, 'rag-ollama-init', ['one-shot model pull'], fill=FILL, lsize=15, tsize=18)
    s.arrow([(1155, 590), (1155, 562)], head=False, sw=2)
    s.group(1320, 230, 510, 520, 'compose project "n8n-selfhosted" (Project 1)', fill='#ffffff', stroke=MID)
    s.box(1350, 280, 450, 100, 'n8n-caddy (Caddy 2)', ['TLS  127.0.0.1:8443  (8080 -> https)'], lsize=16, tsize=19)
    s.box(1350, 410, 450, 100, 'n8n 3.5.6', ['webhooks /webhook/rag-chat, /rag-ingest'], lsize=16, tsize=19)
    s.box(1350, 540, 215, 90, 'n8n-postgres', ['PostgreSQL 16'], fill=FILL, lsize=15, tsize=17)
    s.box(1585, 540, 215, 90, 'n8n-backup', ['pg_dump + archive'], fill=FILL, lsize=15, tsize=17)
    s.text(1350, 668, 'proxy_net (Caddy <-> n8n)  |  db_net (internal)', 16, 400, CHAR)
    s.arrow([(1575, 380), (1575, 408)]); s.arrow([(1575, 510), (1460, 538)])
    s.arrow([(1350, 465), (1272, 465)], dash='8 5')
    s.text(1340, 705, 'connect-n8n.ps1: n8n joins rag_internal_net', 16, 700, INK)
    s.text(1340, 728, '-> HTTP nodes call http://rag-app:8095/api/...', 16, 400, CHAR)
    s.arrow([(740, 330), (768, 330)])
    s.arrow([(390, 470), (498, 330)], '8095', 450, 380, lsize=15)
    s.arrow([(390, 510), (450, 510), (450, 775), (1850, 775), (1850, 330), (1802, 330)], '8443 (TLS)', 1150, 767, lsize=15)
    s.arrow([(390, 275), (470, 275)], 'docker compose', 430, 262, lsize=14)
    s.box(470, 830, 1360, 140, 'What happens on start.ps1', ['1 compose up -d --build  ->  2 Qdrant + Ollama healthy  ->  3 rag-ollama-init pulls both models (first run)  ->  4 rag-app healthy (/livez)', '5 ingest-samples.ps1 uploads docs  ->  6 verify.ps1 (39 checks)  ->  7 connect-n8n.ps1 + import-n8n-workflows.ps1  ->  8 test-n8n-webhooks.ps1', '* GPU: optional docker-compose.gpu.yml (NVIDIA, WSL2) - untested. Verified on Linux Docker 26.1 + pwsh 7.7.1; physical Windows 11 run pending.'], fill='#ffffff', lsize=16, tsize=19, bold=True)
    return s

def render(name, s):
    svg = os.path.join(OUT, name + '.svg'); open(svg, 'w').write(s.svg())
    htmlp = os.path.join(OUT, '.' + name + '.html')
    open(htmlp, 'w').write(f'<html><body style="margin:0;background:#fff">{s.svg()}</body></html>')
    png = os.path.join(OUT, name + '.png')
    subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', f'--window-size={s.w},{s.h}', '--force-device-scale-factor=1.5', f'--screenshot={png}', 'file://' + htmlp], check=True, capture_output=True)
    os.remove(htmlp); print('wrote', svg, png)

a, b = chat(), ingest()
render('n8n-rag-chat-workflow', a); render('n8n-rag-ingest-workflow', b)
render('n8n-workflows-combined', combined(a, b)); render('windows11-architecture', windows())
