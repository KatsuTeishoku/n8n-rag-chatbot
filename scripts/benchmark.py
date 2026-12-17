#!/usr/bin/env python3
"""Quantitative benchmark for the RAG Knowledge-Base Chatbot (stdlib only).
Sections: ingestion throughput, retrieval latency (n=30), retrieval quality (semantic vs hybrid, 18 labeled queries),
end-to-end RAG eval (10 in-domain + 5 out-of-scope). Writes test-evidence/benchmark-results.json + benchmark-summary.txt.
Usage: python3 scripts/benchmark.py
"""
import json, os, statistics as st, subprocess, time, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get("RAG_URL", "http://localhost:8095"); OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11435")
ENV = dict(l.strip().split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l and not l.startswith("#"))
HDR = {"Content-Type": "application/json", **({"X-API-Key": ENV["RAG_API_KEY"]} if ENV.get("RAG_API_KEY") else {})}

def req(method, path, body=None, base=URL, timeout=300, raw=None, headers=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(base + path, data=data, method=method, headers=headers or HDR)
    with urllib.request.urlopen(r, timeout=timeout) as resp: return json.load(resp)

def pct(xs, p):
    xs = sorted(xs); k = (len(xs) - 1) * p / 100; f = int(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)
def summ(xs): return {"n": len(xs), "mean": round(st.mean(xs), 2), "p50": round(pct(xs, 50), 2), "p95": round(pct(xs, 95), 2), "min": round(min(xs), 2), "max": round(max(xs), 2)}

def upload(path, category):
    b = "----ragbench"; fn = os.path.basename(path); data = open(path, "rb").read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"category\"\r\n\r\n{category}\r\n--{b}\r\n"
            f"Content-Disposition: form-data; name=\"file\"; filename=\"{fn}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    h = {k: v for k, v in HDR.items() if k != "Content-Type"}; h["Content-Type"] = f"multipart/form-data; boundary={b}"
    return req("POST", "/api/upload", raw=body, headers=h)

SAMPLES = [("company-hr-leave-policy.md", "hr"), ("it-security-incident-runbook.md", "it-security"), ("engineering-onboarding-guide.md", "engineering"),
           ("product-api-pricing-faq.md", "product"), ("n8n-automation-standards.md", "automation"), ("quarterly-ops-brief.pdf", "operations")]

RETRIEVAL_Q = [  # (query, gold substring that must appear in a relevant chunk, expected source)
 ("How many paid time off days do regular employees earn each year?", "18 days of paid time off", "company-hr-leave-policy.md"),
 ("What is the maximum PTO carry-over into next year?", "carried over up to a maximum", "company-hr-leave-policy.md"),
 ("When is a medical certificate required for sick leave?", "medical certificate", "company-hr-leave-policy.md"),
 ("How many days a week can employees work remotely?", "3 days per week", "company-hr-leave-policy.md"),
 ("What is the monthly home-office internet allowance?", "PHP 1,500", "company-hr-leave-policy.md"),
 ("How fast must a P1 critical incident be acknowledged?", "P1 – Critical", "it-security-incident-runbook.md"),
 ("Who must be notified when an incident involves personal data?", "Data Protection Officer", "it-security-incident-runbook.md"),
 ("What is the minimum password length?", "14 characters", "it-security-incident-runbook.md"),
 ("How many approving reviews does a pull request need?", "2 approving reviews", "engineering-onboarding-guide.md"),
 ("What test coverage is required before merging?", "80%", "engineering-onboarding-guide.md"),
 ("When are production deployments allowed?", "Tuesday to Thursday", "engineering-onboarding-guide.md"),
 ("What is the rate limit on the free API plan?", "60 requests per minute", "product-api-pricing-faq.md"),
 ("What is the webhook retry backoff schedule?", "exponential backoff", "product-api-pricing-faq.md"),
 ("What uptime does the Enterprise SLA guarantee?", "99.95%", "product-api-pricing-faq.md"),
 ("What naming pattern should n8n workflows follow?", "[TEAM]-[System]-[Action]", "n8n-automation-standards.md"),
 ("How long are daily n8n backups kept?", "retained for 14 days", "n8n-automation-standards.md"),
 ("What was the Q3 2026 revenue?", "48.6 million", "quarterly-ops-brief.pdf"),
 ("When is the SOC 2 Type II audit fieldwork?", "SOC 2 Type II audit fieldwork", "quarterly-ops-brief.pdf"),
]
KEYWORD_Q = [  # exact identifiers / names - where lexical BM25 matching should help
 ("X-NW-Signature", "X-NW-Signature"), ("EXECUTIONS_DATA_MAX_AGE setting", "EXECUTIONS_DATA_MAX_AGE"), ("sec-oncall", "sec-oncall"),
 ("make bootstrap", "make bootstrap"), ("Retry-After", "Retry-After"), ("Floor 12 IT Park", "Floor 12"), ("Maria Santos", "Maria Santos"),
 ("N8N_ENCRYPTION_KEY backup", "N8N_ENCRYPTION_KEY")]
E2E_IN = [  # (question, required keywords in answer, expected source)
 ("How many PTO days do regular full-time employees earn per year?", ["18"], "company-hr-leave-policy.md"),
 ("What are the acknowledgement and resolution targets for a P1 incident?", ["15 minutes", "4 hours"], "it-security-incident-runbook.md"),
 ("What is the minimum password length and is SMS MFA allowed?", ["14"], "it-security-incident-runbook.md"),
 ("How many approving reviews does a PR need and what is the maximum PR size?", ["2", "400"], "engineering-onboarding-guide.md"),
 ("On which days are production deployments allowed?", ["Tuesday", "Thursday"], "engineering-onboarding-guide.md"),
 ("How many times are failed webhooks retried and how long is the dead-letter queue kept?", ["5", "7 days"], "product-api-pricing-faq.md"),
 ("What monthly uptime does the Enterprise plan SLA guarantee?", ["99.95"], "product-api-pricing-faq.md"),
 ("How long are daily n8n backups retained?", ["14 days"], "n8n-automation-standards.md"),
 ("What were Q3 2026 revenue and customer churn?", ["48.6", "2.1"], "quarterly-ops-brief.pdf"),
 ("When do the offices close for the holidays and when do they reopen?", ["24 December", "4 January"], "quarterly-ops-brief.pdf"),
]
E2E_OOS = ["What is the capital of France?", "Give me a recipe for chicken adobo.", "Who won the 2022 FIFA World Cup?",
           "What is the company's parental leave policy?", "What is Northwind Labs' current stock price?"]

def norm(s): return s.replace("*", "").replace("\u2011", "-").lower()

def main():
    out = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "config": req("GET", "/api/stats")["config"]}
    # ---- 1. ingestion throughput (fresh re-ingest of the 6 sample docs) ----
    for d in req("GET", "/api/documents")["documents"]: req("DELETE", f"/api/documents/{d['doc_id']}")
    t0 = time.perf_counter(); ing = []
    for fn, cat in SAMPLES: ing.append(upload(os.path.join(ROOT, "sample-docs", fn), cat))
    total_s = time.perf_counter() - t0; chunks = sum(r["chunks"] for r in ing)
    # per-chunk embedding latency, unbatched, straight to Ollama
    qkey = ENV["QDRANT_API_KEY"]
    pts = req("POST", "/collections/rag_docs/points/scroll", {"limit": 500, "with_payload": ["text", "section", "source"]}, base="http://localhost:6333",
              headers={"Content-Type": "application/json", "api-key": qkey})["result"]["points"]
    lat = []
    for p in pts:
        t = time.perf_counter(); req("POST", "/api/embed", {"model": "nomic-embed-text", "input": ["search_document: " + p["payload"]["text"]]}, base=OLLAMA); lat.append((time.perf_counter() - t) * 1000)
    out["ingestion"] = {"documents": len(ing), "chunks": chunks, "total_s": round(total_s, 3), "chunks_per_s": round(chunks / total_s, 2),
                        "per_doc": [{k: r.get(k) for k in ("source", "status", "chunks", "pages", "ms", "embed_ms", "embed_ms_per_chunk", "upsert_ms")} for r in ing],
                        "batched_embed_ms_per_chunk_mean": round(st.mean(r["embed_ms_per_chunk"] for r in ing), 2),
                        "unbatched_embed_ms_per_chunk": summ(lat),
                        "avg_chunk_chars": round(st.mean(len(p["payload"]["text"]) for p in pts), 1)}
    re = [upload(os.path.join(ROOT, "sample-docs", fn), cat)["status"] for fn, cat in SAMPLES]
    out["ingestion"]["dedup_reupload_skipped"] = re.count("skipped")
    print("ingestion", out["ingestion"]["chunks"], out["ingestion"]["total_s"])
    # ---- 2. retrieval latency n=30 ----
    qs = [q for q, _, _ in RETRIEVAL_Q] + [q for q, _, _ in E2E_IN] + [q for q, _ in KEYWORD_Q][:2]
    E, S, R, RT, errs = [], [], [], [], 0
    for q in qs[:30]:
        try:
            t = time.perf_counter(); j = req("POST", "/api/retrieve", {"question": q, "mode": "hybrid", "top_k": 4}); RT.append((time.perf_counter() - t) * 1000)
            E.append(j["timings"]["embed_ms"]); S.append(j["timings"]["search_ms"]); R.append(j["timings"]["rerank_ms"])
        except Exception: errs += 1
    out["retrieval_latency"] = {"n": len(qs[:30]), "errors": errs, "error_rate_pct": round(100 * errs / 30, 2), "query_embedding_ms": summ(E),
                                "qdrant_search_ms": summ(S), "hybrid_rerank_ms": summ(R), "api_roundtrip_ms": summ(RT)}
    print("latency done")
    # ---- 3. retrieval quality semantic vs hybrid ----
    qual = {}
    for mode in ("semantic", "hybrid"):
        h1 = h3 = h5 = 0; mrr = 0.0; dh1 = 0; per = []
        for q, gold, src in RETRIEVAL_Q:
            res = req("POST", "/api/retrieve", {"question": q, "mode": mode, "top_k": 5})["results"]
            rank = next((i for i, r in enumerate(res, 1) if norm(gold) in norm(r["text"])), None)
            h1 += rank == 1; h3 += bool(rank and rank <= 3); h5 += bool(rank and rank <= 5); mrr += (1 / rank) if rank else 0
            dh1 += res[0]["filename"] == src; per.append({"q": q, "rank": rank, "top1_source": res[0]["filename"]})
        n = len(RETRIEVAL_Q)
        qual[mode] = {"n": n, "hit@1": round(h1 / n, 4), "hit@3": round(h3 / n, 4), "hit@5": round(h5 / n, 4), "mrr@5": round(mrr / n, 4),
                      "doc_hit@1": round(dh1 / n, 4), "hits": {"@1": h1, "@3": h3, "@5": h5}, "per_query": per}
    kw = {}
    for mode in ("semantic", "hybrid"):
        h1 = h3 = 0; mrr = 0.0
        for q, gold in KEYWORD_Q:
            res = req("POST", "/api/retrieve", {"question": q, "mode": mode, "top_k": 5, "min_score": 0})["results"]
            rank = next((i for i, r in enumerate(res, 1) if norm(gold) in norm(r["text"])), None)
            h1 += rank == 1; h3 += bool(rank and rank <= 3); mrr += (1 / rank) if rank else 0
        n = len(KEYWORD_Q); kw[mode] = {"n": n, "hit@1": round(h1 / n, 4), "hit@3": round(h3 / n, 4), "mrr@5": round(mrr / n, 4)}
    qual["keyword_identifier_subset"] = kw
    out["retrieval_quality"] = qual
    print("quality", kw)
    # ---- 4. end-to-end RAG ----
    rows = []
    for q, kws, src in E2E_IN:
        t = time.perf_counter(); j = req("POST", "/api/chat", {"question": q, "mode": "hybrid", "top_k": 4}); wall = (time.perf_counter() - t) * 1000
        ans = norm(j["answer"]); fact = all(norm(k) in ans for k in kws)
        cits = j["citations"]; valid = j["citation_check"]["invalid_removed"] == 0 and all(1 <= c["index"] <= len(j["sources"]) for c in cits)
        prec = (sum(c["filename"] == src for c in cits) / len(cits)) if cits else 0.0
        rows.append({"type": "in_domain", "q": q, "answer": j["answer"], "fact_pass": fact, "grounded": j["grounded"], "refused": j["refused"],
                     "n_citations": len(cits), "citations_valid": valid, "citation_precision": round(prec, 3), "cited_sources": [c["filename"] for c in cits],
                     "invalid_removed": j["citation_check"]["invalid_removed"], "timings": j["timings"], "wall_ms": round(wall, 1), "usage": j.get("usage")})
        print("in", fact, len(cits), round(wall))
    for q in E2E_OOS:
        t = time.perf_counter(); j = req("POST", "/api/chat", {"question": q, "mode": "hybrid", "top_k": 4}); wall = (time.perf_counter() - t) * 1000
        rows.append({"type": "out_of_scope", "q": q, "answer": j["answer"], "refused": j["refused"], "grounded": j["grounded"], "refusal_reason": j.get("refusal_reason"),
                     "max_score": j["max_score"], "n_citations": len(j["citations"]), "timings": j["timings"], "wall_ms": round(wall, 1)})
        print("oos", j["refused"], j.get("refusal_reason"), j["max_score"])
    ind = [r for r in rows if r["type"] == "in_domain"]; oos = [r for r in rows if r["type"] == "out_of_scope"]
    allc = sum(r["n_citations"] for r in ind)
    tsum = {k: sum(r["timings"][k] for r in ind) for k in ("embed_ms", "search_ms", "rerank_ms", "llm_ms")}; tot = sum(tsum.values())
    toks = [r["usage"]["output_tokens"] / (r["timings"]["llm_ms"] / 1000) for r in ind if r.get("usage") and r["usage"].get("output_tokens")]
    out["end_to_end"] = {
        "in_domain_n": len(ind), "oos_n": len(oos),
        "answer_fact_pass_rate": round(sum(r["fact_pass"] for r in ind) / len(ind), 4),
        "grounded_rate": round(sum(r["grounded"] for r in ind) / len(ind), 4),
        "false_refusal_rate": round(sum(r["refused"] for r in ind) / len(ind), 4),
        "citation_validity_rate": round(sum(r["citations_valid"] and r["n_citations"] > 0 for r in ind) / len(ind), 4),
        "citation_precision": round(sum(r["citation_precision"] * r["n_citations"] for r in ind) / allc, 4) if allc else 0,
        "total_citations": allc, "invalid_citation_indices_removed": sum(r["invalid_removed"] for r in ind),
        "oos_refusal_accuracy": round(sum(r["refused"] and r["n_citations"] == 0 for r in oos) / len(oos), 4),
        "oos_deterministic_refusals": sum(r.get("refusal_reason") == "below_min_score" for r in oos),
        "oos_llm_refusals": sum(r.get("refusal_reason") == "llm_no_answer" for r in oos),
        "in_domain_latency_ms": summ([r["wall_ms"] for r in ind]), "oos_latency_ms": summ([r["wall_ms"] for r in oos]),
        "latency_breakdown_pct": {k: round(100 * v / tot, 2) for k, v in tsum.items()},
        "llm_tokens_per_s": summ(toks) if toks else None, "rows": rows}
    try:
        out["docker_stats"] = subprocess.run("sudo docker stats --no-stream --format '{{.Name}} {{.MemUsage}} {{.CPUPerc}}' rag-qdrant rag-ollama rag-app",
                                             shell=True, capture_output=True, text=True, timeout=30).stdout.strip().splitlines()
    except Exception as e: out["docker_stats"] = [str(e)]
    json.dump(out, open(os.path.join(ROOT, "test-evidence", "benchmark-results.json"), "w"), indent=2)
    I, L, Q, E2 = out["ingestion"], out["retrieval_latency"], out["retrieval_quality"], out["end_to_end"]
    lines = [f"RAG Knowledge-Base Chatbot - benchmark summary ({out['generated_at']})",
             f"Config: {json.dumps(out['config'])}", "",
             "[1] Ingestion", f"  docs={I['documents']} chunks={I['chunks']} total={I['total_s']} s throughput={I['chunks_per_s']} chunks/s avg_chunk={I['avg_chunk_chars']} chars",
             f"  batched embed per chunk (mean)={I['batched_embed_ms_per_chunk_mean']} ms; unbatched per chunk mean/p95={I['unbatched_embed_ms_per_chunk']['mean']}/{I['unbatched_embed_ms_per_chunk']['p95']} ms",
             f"  re-upload dedup: {I['dedup_reupload_skipped']}/6 skipped", "",
             "[2] Retrieval latency (n=30, hybrid, top_k=4)", f"  errors={L['errors']} ({L['error_rate_pct']}%)",
             *[f"  {k}: mean={L[k]['mean']} p50={L[k]['p50']} p95={L[k]['p95']} ms" for k in ("query_embedding_ms", "qdrant_search_ms", "hybrid_rerank_ms", "api_roundtrip_ms")], "",
             f"[3] Retrieval quality ({Q['semantic']['n']} labeled queries, chunk-level gold)",
             *[f"  {m:8}: Hit@1={Q[m]['hit@1']} Hit@3={Q[m]['hit@3']} Hit@5={Q[m]['hit@5']} MRR@5={Q[m]['mrr@5']} docHit@1={Q[m]['doc_hit@1']}" for m in ("semantic", "hybrid")], "",
             f"  keyword/identifier subset ({len(KEYWORD_Q)} queries): " + "; ".join(f"{m} Hit@1={Q['keyword_identifier_subset'][m]['hit@1']} Hit@3={Q['keyword_identifier_subset'][m]['hit@3']} MRR@5={Q['keyword_identifier_subset'][m]['mrr@5']}" for m in ("semantic", "hybrid")), "",
             f"[4] End-to-end ({E2['in_domain_n']} in-domain + {E2['oos_n']} out-of-scope, hybrid, top_k=4, qwen2.5:3b)",
             f"  fact pass={E2['answer_fact_pass_rate']} grounded={E2['grounded_rate']} false refusals={E2['false_refusal_rate']}",
             f"  citation validity={E2['citation_validity_rate']} citation precision={E2['citation_precision']} ({E2['total_citations']} citations, {E2['invalid_citation_indices_removed']} invalid removed)",
             f"  OOS refusal accuracy={E2['oos_refusal_accuracy']} (deterministic={E2['oos_deterministic_refusals']}, llm={E2['oos_llm_refusals']})",
             f"  in-domain latency mean/p50/p95={E2['in_domain_latency_ms']['mean']}/{E2['in_domain_latency_ms']['p50']}/{E2['in_domain_latency_ms']['p95']} ms; OOS mean={E2['oos_latency_ms']['mean']} ms",
             f"  latency breakdown %: {E2['latency_breakdown_pct']}", f"  LLM tokens/s: {E2['llm_tokens_per_s']}", "",
             "[5] docker stats", *["  " + s for s in out["docker_stats"]]]
    open(os.path.join(ROOT, "test-evidence", "benchmark-summary.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__": main()
