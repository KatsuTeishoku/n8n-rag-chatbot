#!/bin/bash
# Live end-to-end verification of the RAG Knowledge-Base Chatbot stack. Exit 0 only if every check passes.
# Usage: bash scripts/verify.sh   (temp test docs are deleted again; sample docs are left indexed)
set -u
cd "$(dirname "$0")/.."
URL="${RAG_URL:-http://localhost:8095}"; QURL="${QDRANT_URL:-http://localhost:6333}"
QKEY=$(grep -E '^QDRANT_API_KEY=' .env | cut -d= -f2-)
APPKEY=$(grep -E '^RAG_API_KEY=' .env | cut -d= -f2- || true)
AH=(); [ -n "$APPKEY" ] && AH=(-H "X-API-Key: $APPKEY")
SUDO=""; docker info >/dev/null 2>&1 || SUDO=sudo
PASS=0; FAIL=0; T0=$(date +%s)
ok(){ PASS=$((PASS+1)); printf '  [PASS] %s\n' "$1"; }
bad(){ FAIL=$((FAIL+1)); printf '  [FAIL] %s\n' "$1"; }
chk(){ if [ "$2" = "1" ]; then ok "$1"; else bad "$1 (got: ${3:-})"; fi; }
py(){ python3 -c "import json,sys;j=json.load(sys.stdin);print($1)" 2>/dev/null; }
api(){ curl -s "${AH[@]}" "$@"; }
code(){ curl -s -o /tmp/rag-verify-body -w '%{http_code}' "${AH[@]}" "$@"; }
post(){ api -H 'Content-Type: application/json' -X POST "$URL$1" -d "$2"; }
qcount(){ curl -s -H "api-key: $QKEY" -X POST $QURL/collections/rag_docs/points/count -H 'Content-Type: application/json' -d '{"exact":true}' | py "j['result']['count']"; }
echo "== RAG Knowledge-Base Chatbot - live verification $(date '+%Y-%m-%d %H:%M:%S %Z') =="

echo "-- 1. Containers & isolation"
for c in rag-qdrant rag-ollama rag-app; do
  st=$($SUDO docker inspect -f '{{.State.Status}}/{{if .State.Health}}{{.State.Health.Status}}{{end}}' $c 2>/dev/null)
  chk "$c running & healthy" "$([ "$st" = running/healthy ] && echo 1)" "$st"
done
echo "   versions: qdrant=$(curl -s -H "api-key: $QKEY" $QURL/ | py "j['version']")  ollama=$(curl -s localhost:11435/api/version | py "j['version']")  app=$(curl -s $URL/api/health | py "j['app']")"
$SUDO docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}' rag-qdrant rag-ollama rag-app | sed 's/^/   /'
net=$($SUDO docker network inspect rag-chatbot_rag_internal_net -f '{{.Internal}}' 2>/dev/null)
chk "rag_internal_net is internal (no internet)" "$([ "$net" = true ] && echo 1)" "$net"
ro=$($SUDO docker inspect -f '{{.HostConfig.ReadonlyRootfs}} {{.Config.User}}' rag-app)
chk "rag-app read-only rootfs + non-root user (10001)" "$([ "$ro" = "true 10001" ] && echo 1)" "$ro"

echo "-- 2. Health & UI"
h=$(curl -s $URL/api/health)
chk "/api/health status=ok, both models ready" "$(echo "$h" | py "int(j['status']=='ok' and j['models_ready'])")" "$h"
c=$(curl -s -o /tmp/rag-ui -w '%{http_code}' $URL/); chk "Web UI / returns 200 with app title" "$([ "$c" = 200 ] && grep -q 'RAG Knowledge-Base Chatbot' /tmp/rag-ui && echo 1)" "$c"
chk "Web UI <script> block is closed (UI JavaScript can run)" "$(grep -q '<\/script></body>' /tmp/rag-ui && ! grep -q '<\\/script>' /tmp/rag-ui && echo 1)"
hd=$(curl -sI $URL/ | tr -d '\r'); chk "security headers (nosniff, X-Frame-Options DENY)" "$(echo "$hd" | grep -qi 'x-content-type-options: nosniff' && echo "$hd" | grep -qi 'x-frame-options: deny' && echo 1)"
c=$(code $URL/api/documents); chk "/api/documents 200" "$([ "$c" = 200 ] && echo 1)" "$c"
c=$(code $URL/api/stats); chk "/api/stats 200" "$([ "$c" = 200 ] && echo 1)" "$c"

echo "-- 3. Qdrant collection"
col=$(curl -s -H "api-key: $QKEY" $QURL/collections/rag_docs)
chk "collection green, 768-dim, Cosine" "$(echo "$col" | py "int(j['result']['status']=='green' and j['result']['config']['params']['vectors']['size']==768 and j['result']['config']['params']['vectors']['distance']=='Cosine')")" "$col"
chk "payload indexes doc_id/source/category/sha256 (keyword)" "$(echo "$col" | py "int(all(j['result']['payload_schema'][k]['data_type']=='keyword' for k in ['doc_id','source','category','sha256']))")"
c=$(curl -s -o /dev/null -w '%{http_code}' $QURL/collections); chk "Qdrant rejects requests without API key (401)" "$([ "$c" = 401 ] && echo 1)" "$c"
pt=$(curl -s -H "api-key: $QKEY" -X POST $QURL/collections/rag_docs/points/scroll -H 'Content-Type: application/json' -d '{"limit":1,"with_payload":true}')
chk "point payload has source/section/chunk_index/sha256/ingested_at/category" "$(echo "$pt" | py "int(all(k in j['result']['points'][0]['payload'] for k in ['source','section','chunk_index','sha256','ingested_at','category','doc_id','text']))")"

echo "-- 4. Ingestion (.md + .pdf) and SHA-256 dedup"
docs=$(api $URL/api/documents)
ND=$(echo "$docs" | py "j['total_documents']"); NC=$(echo "$docs" | py "j['total_chunks']"); VC=$(qcount)
chk "6 sample docs indexed ($ND docs, $NC chunks)" "$([ "$ND" = 6 ] && echo 1)" "$ND"
chk "Qdrant vector count ($VC) == sum of document chunks ($NC)" "$([ "$VC" = "$NC" ] && echo 1)"
chk "PDF ingested via pypdf (quarterly-ops-brief.pdf, pages>=1, chunks>0)" "$(echo "$docs" | py "int(any(d['source']=='quarterly-ops-brief.pdf' and d.get('pages',0)>=1 and d['chunks']>0 for d in j['documents']))")"
chk "5 Markdown docs ingested" "$(echo "$docs" | py "int(sum(d['source'].endswith('.md') for d in j['documents'])==5)")"
re=$(RAG_API_KEY="$APPKEY" bash scripts/ingest-samples.sh)
chk "re-uploading all 6 sample files -> 6x skipped (unchanged)" "$([ "$(echo "$re" | grep -c '^skipped')" = 6 ] && echo 1)" "$re"
VC2=$(qcount); chk "zero duplicate vectors after re-upload ($VC -> $VC2)" "$([ "$VC" = "$VC2" ] && echo 1)"
r=$(post /api/ingest-text '{"filename":"verify-temp-note.md","text":"# Verify Note\n\nThe verification passphrase for the lighthouse drill is ORCHID-7731.","category":"test"}')
chk "/api/ingest-text new doc -> ingested" "$(echo "$r" | py "int(j['status']=='ingested' and j['chunks']>=1)")" "$r"
TID=$(echo "$r" | py "j['doc_id']")
r=$(post /api/ingest-text '{"filename":"verify-temp-note.md","text":"# Verify Note\n\nThe verification passphrase for the lighthouse drill is ORCHID-7731.","category":"test"}')
chk "same text again -> skipped (SHA-256 unchanged)" "$(echo "$r" | py "int(j['status']=='skipped')")" "$r"
r=$(post /api/ingest-text '{"filename":"verify-temp-note.md","text":"# Verify Note\n\nThe verification passphrase for the lighthouse drill is TULIP-4410.","category":"test"}')
chk "changed content, same filename -> updated (old chunks replaced)" "$(echo "$r" | py "int(j['status']=='updated' and j['replaced_chunks']>=1)")" "$r"
r=$(post /api/retrieve '{"question":"lighthouse drill passphrase","mode":"hybrid","top_k":1}')
chk "updated doc retrievable, old version gone (TULIP-4410)" "$(echo "$r" | py "int('TULIP-4410' in j['results'][0]['text'])")"
r=$(api -X DELETE $URL/api/documents/$TID); chk "DELETE /api/documents/{id} removes temp doc" "$(echo "$r" | py "int(j['chunks_removed']>=1)")" "$r"
VC3=$(qcount); chk "vector count back to baseline ($VC3)" "$([ "$VC3" = "$VC" ] && echo 1)"

echo "-- 5. Upload security"
printf '# hi\n\nsafe text\n' > /tmp/rag-ok.md
c=$(code -F 'file=@/tmp/rag-ok.md;filename=../../etc/passwd.md' $URL/api/upload); chk "path traversal filename ../../etc/passwd.md rejected (400)" "$([ "$c" = 400 ] && echo 1)" "$c"
c=$(code -F 'file=@/tmp/rag-ok.md;filename=..\\..\\win.md' $URL/api/upload); chk "backslash traversal filename rejected (400)" "$([ "$c" = 400 ] && echo 1)" "$c"
c=$(code -F 'file=@/tmp/rag-ok.md;filename=payload.exe' $URL/api/upload); chk ".exe extension rejected (415)" "$([ "$c" = 415 ] && echo 1)" "$c"
c=$(code -F 'file=@/tmp/rag-ok.md;filename=install.sh' $URL/api/upload); chk ".sh extension rejected (415)" "$([ "$c" = 415 ] && echo 1)" "$c"
head -c 6291456 /dev/zero | tr '\0' 'a' > /tmp/rag-big.txt
c=$(code -F 'file=@/tmp/rag-big.txt;filename=big.txt' $URL/api/upload); chk "6 MB payload rejected (413, limit 5 MB)" "$([ "$c" = 413 ] && echo 1)" "$c"
c=$(code -F 'file=@/tmp/rag-ok.md;filename=fake.pdf' $URL/api/upload); chk "fake PDF (bad magic bytes) rejected (400)" "$([ "$c" = 400 ] && echo 1)" "$c"
c=$(code -H 'Content-Type: application/json' -X POST $URL/api/ingest-text -d '{"filename":"../escape.md","text":"x"}'); chk "/api/ingest-text traversal filename rejected (400)" "$([ "$c" = 400 ] && echo 1)" "$c"
rm -f /tmp/rag-big.txt /tmp/rag-ok.md
chk "no rejected file leaked into the index" "$(api $URL/api/documents | py "int(j['total_documents']==6)")"

echo "-- 6. Retrieval (semantic + hybrid)"
for m in semantic hybrid; do
  r=$(post /api/retrieve "{\"question\":\"How many PTO days do employees earn per year?\",\"mode\":\"$m\",\"top_k\":4}")
  chk "$m: top-1 = company-hr-leave-policy.md, 4 results, cosine in (0,1]" "$(echo "$r" | py "int(j['results'][0]['filename']=='company-hr-leave-policy.md' and len(j['results'])==4 and 0<j['results'][0]['score']<=1)")"
  chk "$m: result fields index/filename/section/score/snippet" "$(echo "$r" | py "int(all(k in j['results'][0] for k in ['index','filename','section','score','snippet','chunk_index']))")"
done
r=$(post /api/retrieve '{"question":"What was the Q3 2026 revenue?","mode":"hybrid","top_k":3}')
chk "PDF fact retrieved from quarterly-ops-brief.pdf (top-1)" "$(echo "$r" | py "int(j['results'][0]['filename']=='quarterly-ops-brief.pdf')")"
chk "hybrid results carry bm25 + hybrid_score" "$(echo "$r" | py "int('hybrid_score' in j['results'][0] and 'bm25' in j['results'][0])")"

echo "-- 7. Grounded chat with citations (live LLM)"
r=$(post /api/chat '{"question":"How many PTO days do regular employees earn per year?","mode":"hybrid","top_k":4}')
echo "   answer: $(echo "$r" | py "j['answer'][:200]")"
chk "grounded=true, refused=false" "$(echo "$r" | py "int(j['grounded'] and not j['refused'])")"
chk "answer contains the fact (18 days) and a [n] citation" "$(echo "$r" | py "int('18' in j['answer'] and '[' in j['answer'])")"
chk "every citation index maps to a retrieved chunk, 0 invalid" "$(echo "$r" | py "int(len(j['citations'])>=1 and j['citation_check']['invalid_removed']==0 and all(1<=c['index']<=len(j['sources']) for c in j['citations']))")"
chk "citation -> company-hr-leave-policy.md with score + snippet" "$(echo "$r" | py "int(any(c['filename']=='company-hr-leave-policy.md' and c['score']>0 and c['snippet'] for c in j['citations']))")"
r=$(post /api/chat '{"question":"What was Q3 2026 revenue according to the quarterly brief?"}')
chk "PDF-grounded answer cites quarterly-ops-brief.pdf (48.6)" "$(echo "$r" | py "int(j['grounded'] and '48.6' in j['answer'] and any(c['filename']=='quarterly-ops-brief.pdf' for c in j['citations']))")" "$(echo "$r" | py "j['answer'][:160]")"

echo "-- 8. Out-of-scope refusal guardrail"
r=$(post /api/chat '{"question":"What is the capital of France?"}')
echo "   answer: $(echo "$r" | py "j['answer'][:160]")"
chk "out-of-scope -> refused=true, grounded=false, 0 citations" "$(echo "$r" | py "int(j['refused'] and not j['grounded'] and j['citations']==[])")"
chk "deterministic refusal (below min_score, LLM not called)" "$(echo "$r" | py "int(j['refusal_reason']=='below_min_score' and j['timings']['llm_ms']==0)")"
c=$(code -H 'Content-Type: application/json' -X POST $URL/api/chat -d '{"question":"","mode":"hybrid"}'); chk "empty question rejected (422)" "$([ "$c" = 422 ] && echo 1)" "$c"
c=$(code -H 'Content-Type: application/json' -X POST $URL/api/chat -d '{"question":"x","mode":"drop table"}'); chk "invalid retrieval mode rejected (422)" "$([ "$c" = 422 ] && echo 1)" "$c"

echo "-- 9. n8n workflows"
for w in workflows/rag-chat-n8n-workflow.json workflows/rag-ingest-n8n-workflow.json; do
  if python3 -m json.tool "$w" >/dev/null 2>&1; then ok "$w valid JSON"; else bad "$w valid JSON"; fi
done

T1=$(date +%s); TOTAL=$((PASS+FAIL))
echo "== RESULT: $PASS/$TOTAL passed, $FAIL failed ($((T1-T0)) s) =="
[ "$FAIL" = 0 ]
