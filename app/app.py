"""RAG Knowledge-Base Chatbot - FastAPI backend (100% free stack: Qdrant + Ollama, optional Gemini free tier).

Pipeline: upload (.md/.txt/.pdf) -> sanitize + SHA-256 dedup -> heading-aware chunking -> nomic-embed-text (768-d)
-> Qdrant (cosine HNSW, payload indexes) -> Semantic or Hybrid (cosine + BM25) retrieval -> min_score refusal gate
-> grounded generation (qwen2.5:3b) -> deterministic citation post-check -> answer + citations[].
"""
import asyncio, hashlib, io, math, os, re, time, uuid, unicodedata
from collections import Counter
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

def env(k, d=None): return os.environ.get(k, d)
QDRANT_URL = env("QDRANT_URL", "http://rag-qdrant:6333")
QDRANT_API_KEY = env("QDRANT_API_KEY", "")
COLLECTION = env("QDRANT_COLLECTION", "rag_docs")
OLLAMA_URL = env("OLLAMA_BASE_URL", "http://rag-ollama:11434")
EMBED_MODEL = env("EMBED_MODEL", "nomic-embed-text")
EMBED_DIM = int(env("EMBED_DIM", "768"))
LLM_PROVIDER = env("LLM_PROVIDER", "ollama")
OLLAMA_MODEL = env("OLLAMA_MODEL", "qwen2.5:3b")
GEMINI_API_KEY = env("GEMINI_API_KEY", "")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")
API_KEY = env("RAG_API_KEY", "")
CHUNK_SIZE = int(env("CHUNK_SIZE", "900"))
CHUNK_OVERLAP = int(env("CHUNK_OVERLAP", "150"))
DEFAULT_TOP_K = int(env("TOP_K", "4"))
DEFAULT_MIN_SCORE = float(env("MIN_SCORE", "0.55"))
HYBRID_ALPHA = float(env("HYBRID_ALPHA", "0.7"))
MAX_UPLOAD_MB = float(env("MAX_UPLOAD_MB", "5"))
MAX_UPLOAD = int(MAX_UPLOAD_MB * 1024 * 1024)
LLM_TIMEOUT = float(env("LLM_TIMEOUT_S", "240"))
ALLOWED_EXT = {".md", ".txt", ".pdf"}
REFUSAL = "I couldn't find enough information in the knowledge base to answer that."
VERSION = "1.0.0"

app = FastAPI(title="RAG Knowledge-Base Chatbot", version=VERSION)
client: httpx.AsyncClient = None  # type: ignore
BM25 = {"docs": [], "df": Counter(), "avgdl": 1.0, "n": 0}
bm25_lock = asyncio.Lock()

# ---------------- helpers ----------------
STOP = set("a an the and or of to in on for is are was were be by with at as it its this that from what which who how when where do does can i my we our you your me about there their than then into per any all".split())
def tokenize(t: str):
    out = []
    for w in re.findall(r"[a-z0-9][a-z0-9\-\.]*[a-z0-9]|[a-z0-9]", t.lower()):
        if w in STOP: continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"): w = w[:-1]
        out.append(w)
    return out

def qh(): return {"api-key": QDRANT_API_KEY} if QDRANT_API_KEY else {}

async def qd(method, path, **kw):
    r = await client.request(method, f"{QDRANT_URL}{path}", headers=qh(), **kw)
    if r.status_code >= 400:
        raise HTTPException(502, f"qdrant {path}: {r.status_code} {r.text[:200]}")
    return r.json()

def check_key(x_api_key: Optional[str]):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(401, "missing or invalid X-API-Key")

async def embed(texts, kind="document"):
    prefix = "search_document: " if kind == "document" else "search_query: "
    r = await client.post(f"{OLLAMA_URL}/api/embed", json={"model": EMBED_MODEL, "input": [prefix + t for t in texts], "keep_alive": "24h"}, timeout=180)
    if r.status_code >= 400: raise HTTPException(502, f"embedding failed: {r.text[:200]}")
    vecs = r.json()["embeddings"]
    if any(len(v) != EMBED_DIM for v in vecs): raise HTTPException(500, "embedding dimension mismatch")
    return vecs

def sanitize_filename(name: str) -> str:
    if not name or len(name) > 120: raise HTTPException(400, "invalid filename")
    raw = unicodedata.normalize("NFKC", name)
    if "/" in raw or "\\" in raw or ".." in raw or "\x00" in raw or raw.startswith(".") or ":" in raw:
        raise HTTPException(400, "rejected filename (path traversal / unsafe characters)")
    clean = re.sub(r"[^A-Za-z0-9._ -]", "_", raw).strip().replace(" ", "-")
    ext = os.path.splitext(clean)[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, f"extension '{ext or '(none)'}' not allowed; allowed: {sorted(ALLOWED_EXT)}")
    return clean

# ---------------- chunking ----------------
def split_sections_md(text: str):
    sections, path, buf = [], [], []
    def flush():
        body = "\n".join(buf).strip()
        if body: sections.append((" > ".join(path) or "Document", body))
    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            flush(); buf.clear()
            lvl = len(m.group(1)); path[:] = path[:lvl - 1] + [m.group(2).strip()]
        else: buf.append(line)
    flush()
    return sections

def split_sections_pdf(pages):
    sections = []
    for i, ptxt in enumerate(pages, 1):
        heading, buf = f"Page {i}", []
        for line in ptxt.splitlines():
            s = line.strip()
            if re.match(r"^\d+(\.\d+)?\s+[A-Z][A-Za-z0-9&/,\- ]{2,60}$", s) and not s.endswith("."):
                if buf: sections.append((heading, "\n".join(buf).strip())); buf = []
                heading = f"Page {i} > {s}"
            elif s: buf.append(s)
        if buf: sections.append((heading, "\n".join(buf).strip()))
    return [s for s in sections if s[1]]

def chunk_section(body: str, size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        while len(p) > size:  # hard split very long paragraphs
            cut = p.rfind(" ", 0, size); cut = cut if cut > size // 2 else size
            if cur: chunks.append(cur); cur = ""
            chunks.append(p[:cut]); p = p[max(0, cut - overlap):]
        if len(cur) + len(p) + 2 <= size: cur = (cur + "\n\n" + p) if cur else p
        else:
            if cur: chunks.append(cur)
            tail = cur[-overlap:] if cur and overlap else ""
            tail = tail[tail.find(" ") + 1:] if " " in tail else tail
            cur = (tail + " … " + p) if tail and len(tail) + len(p) < size else p
    if cur: chunks.append(cur)
    return chunks

def extract_text(filename: str, data: bytes):
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"): raise HTTPException(400, "file is not a valid PDF")
        from pypdf import PdfReader
        try: pages = [(p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages]
        except Exception as e: raise HTTPException(400, f"PDF parse error: {e}")
        return split_sections_pdf(pages), len(pages)
    try: text = data.decode("utf-8")
    except UnicodeDecodeError: raise HTTPException(400, "text files must be UTF-8")
    return split_sections_md(text), None

# ---------------- ingestion ----------------
def doc_id_for(filename): return hashlib.sha256(filename.lower().encode()).hexdigest()[:16]

async def ensure_collection():
    r = await client.get(f"{QDRANT_URL}/collections/{COLLECTION}", headers=qh())
    if r.status_code == 404:
        await qd("PUT", f"/collections/{COLLECTION}", json={
            "vectors": {"size": EMBED_DIM, "distance": "Cosine"},
            "hnsw_config": {"m": 16, "ef_construct": 100}, "on_disk_payload": False})
        for f in ("doc_id", "source", "category", "sha256"):
            await qd("PUT", f"/collections/{COLLECTION}/index?wait=true", json={"field_name": f, "field_schema": "keyword"})

async def scroll_all(with_text=True):
    pts, offset = [], None
    while True:
        body = {"limit": 256, "with_payload": True if with_text else ["doc_id", "source", "category", "sha256", "ingested_at", "chunk_index", "pages"], "with_vector": False}
        if offset is not None: body["offset"] = offset
        res = (await qd("POST", f"/collections/{COLLECTION}/points/scroll", json=body))["result"]
        pts += res["points"]; offset = res.get("next_page_offset")
        if offset is None: return pts

async def rebuild_bm25():
    async with bm25_lock:
        pts = await scroll_all(True)
        docs = []
        for p in pts:
            pl = p["payload"]; toks = tokenize(f"{pl.get('section','')} {pl.get('text','')}")
            docs.append({"id": p["id"], "tf": Counter(toks), "len": len(toks), "payload": pl})
        df = Counter()
        for d in docs: df.update(d["tf"].keys())
        BM25.update(docs=docs, df=df, n=len(docs), avgdl=(sum(d["len"] for d in docs) / len(docs)) if docs else 1.0)

def bm25_scores(query, k1=1.5, b=0.75):
    q = tokenize(query); out = {}
    N = BM25["n"] or 1
    for d in BM25["docs"]:
        s = 0.0
        for t in q:
            f = d["tf"].get(t, 0)
            if not f: continue
            idf = math.log(1 + (N - BM25["df"][t] + 0.5) / (BM25["df"][t] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * d["len"] / BM25["avgdl"]))
        if s > 0: out[d["id"]] = s
    return out

async def ingest_bytes(filename: str, data: bytes, category: str = "general"):
    t0 = time.perf_counter()
    filename = sanitize_filename(filename)
    if len(data) > MAX_UPLOAD: raise HTTPException(413, f"file exceeds {MAX_UPLOAD_MB} MB limit")
    if not data.strip(): raise HTTPException(400, "empty document")
    category = re.sub(r"[^a-z0-9\-]", "", (category or "general").lower())[:32] or "general"
    sha = hashlib.sha256(data).hexdigest(); did = doc_id_for(filename)
    existing = (await qd("POST", f"/collections/{COLLECTION}/points/scroll", json={
        "filter": {"should": [{"key": "doc_id", "match": {"value": did}}, {"key": "sha256", "match": {"value": sha}}]},
        "limit": 1000, "with_payload": ["doc_id", "sha256", "source"], "with_vector": False}))["result"]["points"]
    if any(p["payload"]["sha256"] == sha for p in existing):
        same = [p for p in existing if p["payload"]["sha256"] == sha]
        return {"status": "skipped", "reason": "unchanged (identical SHA-256 already indexed)", "doc_id": same[0]["payload"]["doc_id"],
                "source": same[0]["payload"]["source"], "sha256": sha, "chunks": len(same), "ms": round((time.perf_counter() - t0) * 1000, 1)}
    sections, pages = extract_text(filename, data)
    items = []
    for sec, body in sections:
        for c in chunk_section(body): items.append((sec, c))
    if not items: raise HTTPException(400, "no extractable text")
    te = time.perf_counter()
    vecs = []
    for i in range(0, len(items), 16):
        vecs += await embed([f"{filename} — {s}\n{c}" for s, c in items[i:i + 16]], "document")
    embed_ms = (time.perf_counter() - te) * 1000
    replaced = 0
    if existing:  # same filename, new content -> replace old version
        replaced = len(existing)
        await qd("POST", f"/collections/{COLLECTION}/points/delete?wait=true", json={"filter": {"must": [{"key": "doc_id", "match": {"value": did}}]}})
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    points = [{"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{did}:{sha}:{i}")), "vector": v,
               "payload": {"doc_id": did, "source": filename, "section": s, "chunk_index": i, "text": c, "sha256": sha,
                           "category": category, "ingested_at": now, "chars": len(c), **({"pages": pages} if pages else {})}}
              for i, ((s, c), v) in enumerate(zip(items, vecs))]
    tq = time.perf_counter()
    await qd("PUT", f"/collections/{COLLECTION}/points?wait=true", json={"points": points})
    upsert_ms = (time.perf_counter() - tq) * 1000
    await rebuild_bm25()
    return {"status": "updated" if replaced else "ingested", "doc_id": did, "source": filename, "sha256": sha, "category": category,
            "chunks": len(points), "replaced_chunks": replaced, "pages": pages, "embed_ms": round(embed_ms, 1),
            "embed_ms_per_chunk": round(embed_ms / len(points), 2), "upsert_ms": round(upsert_ms, 1), "ms": round((time.perf_counter() - t0) * 1000, 1)}

# ---------------- retrieval ----------------
async def retrieve(query: str, mode="hybrid", top_k=DEFAULT_TOP_K, min_score=DEFAULT_MIN_SCORE):
    t0 = time.perf_counter(); qv = (await embed([query], "query"))[0]; t1 = time.perf_counter()
    pool = max(20, top_k * 5)
    res = (await qd("POST", f"/collections/{COLLECTION}/points/query", json={"query": qv, "limit": pool, "with_payload": True,
                                                                                 "params": {"hnsw_ef": 128}}))["result"]["points"]
    t2 = time.perf_counter()
    hits = [{"id": p["id"], "score": p["score"], "payload": p["payload"]} for p in res]
    max_cos = hits[0]["score"] if hits else 0.0
    rerank_ms = 0.0
    if mode == "hybrid" and hits:
        tr = time.perf_counter()
        bm = bm25_scores(query); mx = max(bm.values()) if bm else 0.0
        for h in hits:
            h["bm25"] = bm.get(h["id"], 0.0)
            h["hybrid_score"] = HYBRID_ALPHA * h["score"] + (1 - HYBRID_ALPHA) * ((h["bm25"] / mx) if mx else 0.0)
        hits.sort(key=lambda h: h["hybrid_score"], reverse=True)
        rerank_ms = (time.perf_counter() - tr) * 1000
    hits = hits[:top_k]
    return {"hits": hits, "max_score": max_cos, "below_threshold": max_cos < min_score,
            "timings": {"embed_ms": round((t1 - t0) * 1000, 2), "search_ms": round((t2 - t1) * 1000, 2), "rerank_ms": round(rerank_ms, 3)}}

def fmt_hit(i, h, n=280):
    p = h["payload"]
    return {"index": i, "doc_id": p["doc_id"], "filename": p["source"], "section": p["section"], "chunk_index": p["chunk_index"],
            "category": p.get("category"), "score": round(h["score"], 4), **({"hybrid_score": round(h["hybrid_score"], 4), "bm25": round(h.get("bm25", 0), 3)} if "hybrid_score" in h else {}),
            "snippet": p["text"][:n] + ("…" if len(p["text"]) > n else ""), "text": p["text"]}

# ---------------- generation ----------------
SYSTEM = ("You are a careful company knowledge-base assistant. Answer ONLY with facts found in the numbered context passages. "
          "Cite every sentence with the passage number in square brackets, e.g. [1] or [2]; only use numbers that exist in the context. "
          "Quote exact figures (numbers, days, percentages, dates) as written. Be concise: at most 4 sentences. "
          f"If the passages do not contain the answer, reply exactly: {REFUSAL}")

async def generate(question, ctx):
    context = "\n\n".join(f"[{c['index']}] Source: {c['filename']} — {c['section']}\n{c['text']}" for c in ctx)
    user = f"Context passages:\n{context}\n\nQuestion: {question}\nAnswer (with [n] citations):"
    if LLM_PROVIDER == "gemini" and GEMINI_API_KEY:
        r = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                              headers={"x-goog-api-key": GEMINI_API_KEY}, timeout=LLM_TIMEOUT,
                              json={"systemInstruction": {"parts": [{"text": SYSTEM}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
                                    "generationConfig": {"temperature": 0, "maxOutputTokens": 400}})
        r.raise_for_status(); return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip(), f"gemini:{GEMINI_MODEL}", {}
    r = await client.post(f"{OLLAMA_URL}/api/chat", timeout=LLM_TIMEOUT, json={
        "model": OLLAMA_MODEL, "stream": False, "keep_alive": "24h",
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "options": {"temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 300}})
    if r.status_code >= 400: raise HTTPException(502, f"LLM failed: {r.text[:200]}")
    j = r.json()
    return j["message"]["content"].strip(), f"ollama:{OLLAMA_MODEL}", {"prompt_tokens": j.get("prompt_eval_count"), "output_tokens": j.get("eval_count")}

REFUSAL_RE = re.compile(r"(?:\s*\[\d+\])*\s*I (?:couldn't|could not|cannot|can't) find enough information in the knowledge base to answer (?:that|this)\.?", re.I)
CITE_RE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
def post_check(answer, n_ctx):
    used, invalid = [], []
    def repl(m):
        nums = [int(x) for x in re.split(r"\s*,\s*", m.group(1))]
        ok = [x for x in nums if 1 <= x <= n_ctx]; invalid.extend(x for x in nums if not 1 <= x <= n_ctx)
        for x in ok:
            if x not in used: used.append(x)
        return "".join(f"[{x}]" for x in ok)
    cleaned = CITE_RE.sub(repl, answer)
    return cleaned, used, invalid

# ---------------- API ----------------
class ChatReq(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    mode: str = Field("hybrid", pattern="^(semantic|hybrid)$")
    top_k: int = Field(DEFAULT_TOP_K, ge=1, le=10)
    min_score: float = Field(DEFAULT_MIN_SCORE, ge=0, le=1)

class RetrieveReq(ChatReq):
    pass

class IngestText(BaseModel):
    filename: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1)
    category: str = "general"

@app.on_event("startup")
async def startup():
    global client
    client = httpx.AsyncClient(timeout=30)
    for _ in range(60):
        try:
            await ensure_collection(); await rebuild_bm25(); return
        except Exception:
            await asyncio.sleep(2)

@app.middleware("http")
async def limit_body(request: Request, call_next):
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > MAX_UPLOAD + 64 * 1024:
        return JSONResponse({"detail": f"payload exceeds {MAX_UPLOAD_MB} MB limit"}, status_code=413)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"; resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

@app.get("/livez")
async def livez(): return {"ok": True}

@app.get("/api/health")
async def health():
    out = {"app": VERSION, "llm_provider": LLM_PROVIDER, "chat_model": OLLAMA_MODEL, "embed_model": EMBED_MODEL, "auth_required": bool(API_KEY)}
    try:
        qr = await client.get(f"{QDRANT_URL}/", headers=qh()); out["qdrant"] = qr.json().get("version")
        c = (await qd("GET", f"/collections/{COLLECTION}"))["result"]; out["collection_status"] = c["status"]
    except Exception as e: out["qdrant_error"] = str(e)[:120]
    try:
        tags = (await client.get(f"{OLLAMA_URL}/api/tags")).json()["models"]; names = [m["name"] for m in tags]
        out["ollama_models"] = names
        out["models_ready"] = any(n.startswith(EMBED_MODEL) for n in names) and any(n == OLLAMA_MODEL for n in names)
        out["ollama"] = (await client.get(f"{OLLAMA_URL}/api/version")).json().get("version")
    except Exception as e: out["ollama_error"] = str(e)[:120]
    out["status"] = "ok" if out.get("collection_status") == "green" and out.get("models_ready") else "degraded"
    return JSONResponse(out, status_code=200 if out["status"] == "ok" else 503)

@app.get("/api/documents")
async def documents(x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    agg = {}
    for p in await scroll_all(False):
        pl = p["payload"]; d = agg.setdefault(pl["doc_id"], {"doc_id": pl["doc_id"], "source": pl["source"], "category": pl.get("category"),
                                                               "sha256": pl["sha256"], "ingested_at": pl.get("ingested_at"), "chunks": 0, **({"pages": pl["pages"]} if pl.get("pages") else {})})
        d["chunks"] += 1
    docs = sorted(agg.values(), key=lambda d: d["source"])
    return {"documents": docs, "total_documents": len(docs), "total_chunks": sum(d["chunks"] for d in docs)}

@app.delete("/api/documents/{doc_id}")
async def delete_doc(doc_id: str, x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    if not re.fullmatch(r"[0-9a-f]{16}", doc_id): raise HTTPException(400, "invalid doc_id")
    n = (await qd("POST", f"/collections/{COLLECTION}/points/count", json={"filter": {"must": [{"key": "doc_id", "match": {"value": doc_id}}]}, "exact": True}))["result"]["count"]
    if not n: raise HTTPException(404, "document not found")
    await qd("POST", f"/collections/{COLLECTION}/points/delete?wait=true", json={"filter": {"must": [{"key": "doc_id", "match": {"value": doc_id}}]}})
    await rebuild_bm25()
    return {"deleted": doc_id, "chunks_removed": n}

@app.get("/api/stats")
async def stats(x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    c = (await qd("GET", f"/collections/{COLLECTION}"))["result"]
    cnt = (await qd("POST", f"/collections/{COLLECTION}/points/count", json={"exact": True}))["result"]["count"]
    docs = {d["payload"]["doc_id"] for d in await scroll_all(False)}
    return {"collection": COLLECTION, "status": c["status"], "points": cnt, "documents": len(docs),
            "vector_size": c["config"]["params"]["vectors"]["size"], "distance": c["config"]["params"]["vectors"]["distance"],
            "hnsw": c["config"]["hnsw_config"], "payload_indexes": sorted((c.get("payload_schema") or {}).keys()),
            "indexed_vectors": c.get("indexed_vectors_count"), "bm25_docs": BM25["n"],
            "config": {"chunk_size": CHUNK_SIZE, "chunk_overlap": CHUNK_OVERLAP, "top_k": DEFAULT_TOP_K, "min_score": DEFAULT_MIN_SCORE,
                       "hybrid_alpha": HYBRID_ALPHA, "max_upload_mb": MAX_UPLOAD_MB, "allowed_ext": sorted(ALLOWED_EXT),
                       "embed_model": EMBED_MODEL, "chat_model": OLLAMA_MODEL, "llm_provider": LLM_PROVIDER}}

@app.post("/api/upload")
async def upload(file: UploadFile = File(...), category: str = Form("general"), x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    name = file.filename or ""
    sanitize_filename(name)  # reject before reading the body
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD: raise HTTPException(413, f"file exceeds {MAX_UPLOAD_MB} MB limit")
    return await ingest_bytes(name, data, category)

@app.post("/api/ingest-text")
async def ingest_text(req: IngestText, x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    if os.path.splitext(req.filename)[1].lower() == ".pdf": raise HTTPException(415, "use /api/upload for PDFs")
    return await ingest_bytes(req.filename, req.text.encode("utf-8"), req.category)

@app.post("/api/retrieve")
async def api_retrieve(req: RetrieveReq, x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    r = await retrieve(req.question, req.mode, req.top_k, req.min_score)
    return {"mode": req.mode, "max_score": round(r["max_score"], 4), "below_threshold": r["below_threshold"], "timings": r["timings"],
            "results": [fmt_hit(i, h) for i, h in enumerate(r["hits"], 1)]}

@app.post("/api/chat")
async def chat(req: ChatReq, x_api_key: Optional[str] = Header(None)):
    check_key(x_api_key)
    t0 = time.perf_counter()
    r = await retrieve(req.question, req.mode, req.top_k, req.min_score)
    ctx = [fmt_hit(i, h, 400) for i, h in enumerate(r["hits"], 1)]
    timings = dict(r["timings"])
    base = {"question": req.question, "mode": req.mode, "top_k": req.top_k, "min_score": req.min_score, "max_score": round(r["max_score"], 4)}
    if r["below_threshold"] or not ctx:
        timings["llm_ms"] = 0.0; timings["total_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return {**base, "answer": REFUSAL + f" (best match similarity {r['max_score']:.2f} is below the {req.min_score:.2f} threshold)",
                "grounded": False, "refused": True, "refusal_reason": "below_min_score", "citations": [], "sources": [], "timings": timings}
    tl = time.perf_counter()
    raw, model, usage = await generate(req.question, ctx)
    timings["llm_ms"] = round((time.perf_counter() - tl) * 1000, 2)
    answer, used, invalid = post_check(raw, len(ctx))
    stripped = False
    if used and REFUSAL_RE.search(answer):  # small models sometimes append the refusal line after a cited answer
        answer = REFUSAL_RE.sub("", answer).strip(); stripped = True
        answer, used, _ = post_check(answer, len(ctx))
    llm_refused = bool(REFUSAL_RE.search(answer)) or not answer
    citations = [{k: v for k, v in ctx[i - 1].items() if k != "text"} for i in used]
    timings["total_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return {**base, "answer": answer, "grounded": bool(used) and not llm_refused, "refused": llm_refused and not used,
            "refusal_reason": "llm_no_answer" if (llm_refused and not used) else None,
            "citations": citations, "citation_check": {"valid": len(used), "invalid_removed": len(invalid), "invalid_indices": invalid, "trailing_refusal_stripped": stripped},
            "sources": [{k: v for k, v in c.items() if k != "text"} for c in ctx], "model": model, "usage": usage, "timings": timings}

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def index(): return FileResponse("static/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(env("APP_PORT", "8095")), proxy_headers=False, server_header=False)
