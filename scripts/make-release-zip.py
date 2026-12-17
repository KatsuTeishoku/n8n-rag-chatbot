#!/usr/bin/env python3
"""Builds ../n8n-rag-chatbot.zip (portable, no zip CLI needed). Excludes .env, .git, __pycache__, *.pyc, demo/raw, build temp files."""
import os, re, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), 'n8n-rag-chatbot.zip')
EXCL_DIRS = {'.git', '__pycache__', 'raw', '.venv', 'venv'}
def skip(rel):
    b = os.path.basename(rel)
    return b == '.env' or b.endswith('.pyc') or re.match(r'\.build-doc.*\.html$', b) or (rel.startswith('docs/diagrams/.') and b.endswith('.html'))
n = 0
with zipfile.ZipFile(OUT + '.tmp', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d not in EXCL_DIRS)
        for f in sorted(fn):
            full = os.path.join(dp, f); rel = os.path.relpath(full, ROOT).replace(os.sep, '/')
            if skip(rel): continue
            z.write(full, 'n8n-rag-chatbot/' + rel); n += 1
os.replace(OUT + '.tmp', OUT)
print(f'wrote {OUT}: {n} files, {os.path.getsize(OUT)/1e6:.2f} MB')
