#!/bin/bash
# Uploads the 6 sample documents through the public /api/upload endpoint (idempotent: unchanged files are skipped).
set -eu
cd "$(dirname "$0")/../sample-docs"
URL="${RAG_URL:-http://localhost:8095}"; KEY_HDR=()
[ -n "${RAG_API_KEY:-}" ] && KEY_HDR=(-H "X-API-Key: $RAG_API_KEY")
declare -A C=([company-hr-leave-policy.md]=hr [it-security-incident-runbook.md]=it-security [engineering-onboarding-guide.md]=engineering [product-api-pricing-faq.md]=product [n8n-automation-standards.md]=automation [quarterly-ops-brief.pdf]=operations)
for f in company-hr-leave-policy.md it-security-incident-runbook.md engineering-onboarding-guide.md product-api-pricing-faq.md n8n-automation-standards.md quarterly-ops-brief.pdf; do
  curl -s "${KEY_HDR[@]}" -F "file=@$f" -F "category=${C[$f]}" "$URL/api/upload" | python3 -c "import json,sys;j=json.load(sys.stdin);print(f\"{j.get('status','error'):9} {j.get('source','?'):34} chunks={j.get('chunks')} ms={j.get('ms')} {j.get('reason') or j.get('detail') or ''}\")"
done
