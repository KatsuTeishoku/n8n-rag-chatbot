#!/usr/bin/env python3
"""Live end-to-end test of both RAG n8n workflows through the self-hosted n8n (Project 1) behind Caddy.
Usage: python3 scripts/n8n-live-test.py [--n8n https://localhost:8443] [--rag http://localhost:8095]
Writes test-evidence/n8n-live-integration.txt. The test document is deleted again at the end."""
import json, ssl, sys, time, urllib.request, urllib.error, subprocess, datetime, os, argparse
ap = argparse.ArgumentParser(); ap.add_argument('--n8n', default='https://localhost:8443'); ap.add_argument('--rag', default='http://localhost:8095')
a = ap.parse_args()
CTX = ssl._create_unverified_context()   # Caddy uses its internal (self-signed) CA on localhost
OUT = os.path.join(os.path.dirname(__file__), '..', 'test-evidence', 'n8n-live-integration.txt')
lines = []; results = []
def log(s=''): print(s); lines.append(s)
def call(method, url, body=None, timeout=300):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={'Content-Type': 'application/json'})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r: code, txt = r.status, r.read().decode()
    except urllib.error.HTTPError as e: code, txt = e.code, e.read().decode()
    ms = (time.perf_counter() - t) * 1000
    try: j = json.loads(txt)
    except Exception: j = {'raw': txt[:300]}
    return code, j, ms
def check(name, ok, detail=''):
    results.append(ok); log(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ''))
now = datetime.datetime.now().astimezone()
log(f"== RAG n8n live integration test {now:%Y-%m-%d %H:%M:%S} PHT (UTC+8) ==")
ver = subprocess.run(['sudo', 'docker', 'exec', 'n8n', 'n8n', '--version'], capture_output=True, text=True).stdout.strip().splitlines()[-1:]
log(f"n8n version: {ver[0] if ver else '?'}   endpoint: {a.n8n}/webhook/...  (via Caddy 2 TLS, curl -k equivalent)")
NOTE = {'filename': 'n8n-live-test-note.md', 'category': 'test',
        'text': '# n8n Live Test Note\n\nThe n8n integration test codeword for the harbor drill is MARLIN-5520. It was ingested through the self-hosted n8n rag-ingest webhook.'}
steps = [
  ('A1 rag-ingest: new test document', 'rag-ingest', NOTE, lambda c, j: c == 200 and j.get('status') == 'ingested' and (j.get('chunks') or 0) >= 1),
  ('A2 rag-ingest: same document again (SHA-256 dedup)', 'rag-ingest', NOTE, lambda c, j: c == 200 and j.get('status') == 'skipped'),
  ('B1 rag-chat: in-domain question about the n8n-ingested doc', 'rag-chat', {'question': 'What is the n8n integration test codeword for the harbor drill?'},
     lambda c, j: c == 200 and j.get('status') == 'answered' and 'MARLIN-5520' in j.get('answer', '') and any(x.get('filename') == 'n8n-live-test-note.md' for x in j.get('citations', []))),
  ('B2 rag-chat: in-domain question (sample HR policy)', 'rag-chat', {'question': 'How many PTO days do regular employees earn per year?'},
     lambda c, j: c == 200 and j.get('status') == 'answered' and '18' in j.get('answer', '') and any(x.get('filename') == 'company-hr-leave-policy.md' for x in j.get('citations', []))),
  ('B3 rag-chat: out-of-scope question -> refusal', 'rag-chat', {'question': 'What is the capital of France?'},
     lambda c, j: c == 200 and j.get('status') == 'refused' and j.get('citations') == []),
]
doc_id = None
for name, path, body, ok in steps:
    c, j, ms = call('POST', f"{a.n8n}/webhook/{path}", body)
    log(f"\n-- {name}\n   POST {a.n8n}/webhook/{path}\n   request : {json.dumps(body, ensure_ascii=False)[:220]}")
    log(f"   HTTP {c}  latency {ms:,.1f} ms")
    log(f"   response: {json.dumps(j, ensure_ascii=False)[:600]}")
    if path == 'rag-ingest' and j.get('doc_id'): doc_id = j['doc_id']
    check(name, ok(c, j), f"HTTP {c}, {ms:,.0f} ms")
# cleanup through the rag-app API
if doc_id:
    c, j, ms = call('DELETE', f"{a.rag}/api/documents/{doc_id}")
    log(f"\n-- cleanup: DELETE {a.rag}/api/documents/{doc_id} -> HTTP {c} {json.dumps(j)[:200]}")
    check('test document deleted from the knowledge base', c == 200 and (j.get('chunks_removed') or 0) >= 1)
c, j, ms = call('GET', f"{a.rag}/api/documents")
check('knowledge base back to the 6 sample documents', j.get('total_documents') == 6, f"{j.get('total_documents')} docs / {j.get('total_chunks')} chunks")
# execution status straight from n8n's PostgreSQL (execution_entity)
env = dict(l.split('=', 1) for l in open('/workspace/n8n-self-hosted/.env').read().splitlines() if '=' in l and not l.startswith('#'))
q = ('select e.id, w.name, e.status, e.mode, to_char(e."startedAt" at time zone \'Asia/Manila\',\'YYYY-MM-DD HH24:MI:SS\'), '
     'round(extract(epoch from (e."stoppedAt"-e."startedAt"))*1000) from execution_entity e join workflow_entity w on w.id=e."workflowId" '
     f"where w.id in ('ragkbchat0000002','ragkbingest00002') and e.\"startedAt\" >= '{now.astimezone(datetime.timezone.utc):%Y-%m-%d %H:%M:%S}+00' order by e.id")
p = subprocess.run(['sudo', 'docker', 'exec', 'n8n-postgres', 'psql', '-U', env.get('POSTGRES_USER', 'n8n'), '-d', env.get('POSTGRES_DB', 'n8n'), '-At', '-F', ' | ', '-c', q], capture_output=True, text=True)
rows = [r for r in p.stdout.strip().splitlines() if r]
log("\n-- n8n executions recorded for this run (execution_entity; times PHT, UTC+8)\n   id | workflow | status | mode | started | duration_ms")
for r in rows: log('   ' + r)
check(f"{len(steps)} webhook executions recorded with status=success", len(rows) == len(steps) and all(' | success | ' in r for r in rows), f"{len(rows)} rows")
log(f"\n== RESULT: {sum(results)}/{len(results)} passed ==")
open(OUT, 'w').write('\n'.join(lines) + '\n')
sys.exit(0 if all(results) else 1)
