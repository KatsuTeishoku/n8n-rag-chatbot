#!/usr/bin/env python3
"""Records the portfolio demo (1280x720) of the live web UI with Playwright + system Chrome, then builds
demo/demo.mp4 (H.264) and demo/demo.gif with ffmpeg. Usage (box): /workspace/rag-v2-tools/venv/bin/python scripts/record-demo.py
Requires: pip install playwright (no browser download needed when Google Chrome is installed), ffmpeg."""
import json, os, shutil, subprocess, time, urllib.request, glob
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, 'demo'); RAW = os.path.join(DEMO, 'raw'); os.makedirs(RAW, exist_ok=True)
URL = os.environ.get('RAG_URL', 'http://localhost:8095')
CHROME = os.environ.get('CHROME', shutil.which('google-chrome') or '')
NOTE = os.path.join(RAW, 'office-wifi-guide.md')
open(NOTE, 'w').write('# Office Wi-Fi Guide (sample)\n\n## Guest network\n\nVisitors connect to the guest network **NW-GUEST-5G**. The guest password rotates every Monday at 08:00 PHT and is posted at the reception desk. Guest devices are isolated from the internal network.\n')
TITLE = '''<html><body style="margin:0;background:#fff;font-family:Helvetica,Arial;display:flex;align-items:center;justify-content:center;height:100vh">
<div style="border-left:10px solid #111;padding-left:36px"><div style="font-size:18px;color:#555;letter-spacing:2px">PROJECT 3 · v2.0 · DEMO</div>
<div style="font-size:46px;font-weight:700;color:#111;margin:10px 0">RAG Knowledge-Base Chatbot</div>
<div style="font-size:22px;color:#333">Qdrant + Ollama (qwen2.5:3b) · clickable citations · n8n · Windows 11 + Docker Desktop</div>
<div style="font-size:16px;color:#777;margin-top:18px">Upload a doc → ask → cited answer → out-of-scope refusal · 100% free, self-hosted</div></div></body></html>'''
def api(method, path):
    req = urllib.request.Request(URL + path, method=method)
    with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read())
def cleanup():
    for d in api('GET', '/api/documents')['documents']:
        if d['source'] == 'office-wifi-guide.md': api('DELETE', '/api/documents/' + d['doc_id'])
cleanup()
marks = {}
t0 = time.time()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME or None, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 1280, 'height': 720}, record_video_dir=RAW, record_video_size={'width': 1280, 'height': 720})
    pg = ctx.new_page()
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.set_content(TITLE); pg.wait_for_timeout(3000)
    marks['app'] = time.time() - t0
    pg.goto(URL); pg.wait_for_selector('.doc'); pg.wait_for_timeout(2200)
    pg.screenshot(path=os.path.join(DEMO, '01-documents-list.png'))
    pg.set_input_files('#file', NOTE); pg.fill('#cat', 'it'); pg.wait_for_timeout(600)
    pg.click('#up'); pg.wait_for_function("document.querySelector('#upmsg') && /ingested|skipped|updated/.test(document.querySelector('#upmsg').textContent)", timeout=60000)
    pg.wait_for_timeout(2000)
    pg.screenshot(path=os.path.join(DEMO, '02-uploaded-new-doc.png'))
    marks['ask1'] = time.time() - t0
    pg.click('#qin'); pg.type('#qin', 'What is the guest Wi-Fi network name and when does its password rotate?', delay=28)
    pg.click('#send')
    pg.wait_for_selector('.badge', timeout=240000); pg.wait_for_timeout(1500)
    pg.click('.badge >> nth=0'); pg.wait_for_timeout(3000)
    pg.screenshot(path=os.path.join(DEMO, '03-cited-answer-citation-expanded.png'))
    marks['ask2'] = time.time() - t0
    pg.fill('#qin', ''); pg.type('#qin', 'What is the capital of France?', delay=35)
    pg.click('#send')
    pg.wait_for_function("(()=>{const m=[...document.querySelectorAll('#log .msg')].pop(); return !!(m && m.querySelector('.a.refused'))})()", timeout=120000); pg.wait_for_timeout(3200)
    pg.screenshot(path=os.path.join(DEMO, '04-out-of-scope-refusal.png'))
    marks['end'] = time.time() - t0
    vpath = pg.video.path(); ctx.close(); b.close()
    assert not errors, f'JavaScript errors in the UI: {errors}'
cleanup()
src = os.path.join(RAW, 'demo-raw.webm'); shutil.move(vpath, src)
mp4 = os.path.join(DEMO, 'demo.mp4'); gif = os.path.join(DEMO, 'demo.gif')
dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src]).decode().strip() or 0)
speed = max(1.0, dur / 58.0)  # keep the MP4 <= 60 s
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-vf', f'setpts=PTS/{speed:.3f},fps=30,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '23', '-movflags', '+faststart', '-an', mp4], check=True)
mdur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp4]).decode().strip())
gspeed = max(1.0, mdur / 14.5)
pal = os.path.join(RAW, 'palette.png')
vf = f'setpts=PTS/{gspeed:.3f},fps=8,scale=880:-1:flags=lanczos'
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp4, '-vf', vf + ',palettegen=max_colors=64:stats_mode=diff', pal], check=True)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', mp4, '-i', pal, '-lavfi', vf + ' [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle', gif], check=True)
print(json.dumps({'raw_s': round(dur, 1), 'marks_s': {k: round(v, 1) for k, v in marks.items()}, 'mp4_speedup': round(speed, 2), 'gif_speedup': round(gspeed, 2)}))
