#!/usr/bin/env python3
"""Print a stage deck to PDF: the slides alone, and the slides with their speaker notes.

  build_pdf.py <deck-dir> [--out-dir build] [--brand brand.json] [--core PATH] [--only slides|notes]

Output:
  deck.pdf         one 16:9 page per slide, every click step open.
  deck-notes.pdf   landscape letter pages: the slide on top and, under it, the spoken text from talk.md,
                   written to be read without the talk. Appendix slides go two per page. The sources the
                   slides cite close the document, with their links.

The slides are screenshots of the live deck (build_stage.py) taken with every step open. Building needs
playwright and a Chromium (`playwright install chromium` if Chrome is missing):
  uv run --with playwright python build_pdf.py <deck-dir>
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
STRINGS = {
    "en": {"next": "What the next page answers", "sources": "Sources", "of": "of", "live": "Live deck"},
    "es": {"next": "Lo que responde la página siguiente", "sources": "Fuentes", "of": "de", "live": "Deck en vivo"},
}

BASE_CSS = """
* { box-sizing: border-box; }
body { margin: 0; font-family: var(--ks-font-body, sans-serif); color: var(--ks-ink, #111); background: #fff; }
.pag { page-break-after: always; position: relative; overflow: hidden; }
.pag:last-child { page-break-after: auto; }
img { display: block; width: 100%; }
a { color: var(--ks-accent, #1652E0); text-decoration: none; }
.refs h2 { font-family: var(--ks-font-display, inherit); font-size: 20pt; color: var(--ks-accent, #1652E0); margin: 0 0 10pt; }
.refs p.live { font-size: 10pt; margin: 0 0 12pt; color: var(--ks-muted, #555); }
.refs ol { margin: 0; padding-left: 22pt; font-size: 9pt; line-height: 1.35; columns: 2; column-gap: 26pt; }
.refs li { break-inside: avoid; margin-bottom: 5pt; overflow-wrap: anywhere; }
"""
SLIDES_CSS = """
@page { size: 13.333in 7.5in; margin: 0; }
.pag { width: 13.333in; height: 7.5in; }
.refs { padding: 0.6in 0.7in; page-break-before: always; }
"""
NOTES_CSS = """
@page { size: 11in 8.5in; margin: 0; }
.pag { width: 11in; height: 8.5in; padding: 0.45in 0.6in 0.4in; }
.pag img { width: 8.6in; margin: 0 auto; border: 1px solid var(--ks-border, #ddd); border-radius: 6pt; }
.note { width: 8.6in; margin: 12pt auto 0; font-size: 10.5pt; line-height: 1.45; }
.note p { margin: 0 0 6pt; }
.note .next { color: var(--ks-accent, #1652E0); font-weight: 600; margin-top: 8pt; }
.foot { position: absolute; bottom: 0.25in; left: 0.6in; right: 0.6in; display: flex; justify-content: space-between;
        font-size: 8pt; color: var(--ks-muted, #777); }
.pag.two { display: grid; grid-template-columns: 1fr 1fr; gap: 0.35in; align-content: start; }
.pag.two img { width: 100%; }
.pag.two .note { width: 100%; font-size: 8.6pt; line-height: 1.4; margin-top: 8pt; }
.refs { page-break-before: always; padding: 0.5in 0.6in; }
.refs ol { font-size: 7.6pt; line-height: 1.3; }
"""


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd[:3]))} …")


def serve(directory):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(directory))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def readable(text):
    """Spoken text as paragraphs to read: drops click markers and markdown emphasis."""
    out = []
    for line in (text or "").splitlines():
        line = re.sub(r"\*\*(Clic|Click)( \d+)?:\*\*\s*", "", line.strip())
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        if line:
            out.append(line)
    return out


def note_html(slide, lang):
    t = slide.get("_talk") or {}
    body = "".join(f"<p>{html.escape(p)}</p>" for p in readable(t.get("spoken")))
    if t.get("leads_to"):
        body += f'<p class="next">{STRINGS[lang]["next"]}: {html.escape(t["leads_to"])}</p>'
    return f'<div class="note">{body}</div>'


def link(text):
    esc = html.escape(text)
    return re.sub(r"(https?://[^\s<;]+)", lambda m: f'<a href="{m.group(1)}">{m.group(1)}</a>', esc)


def sources(slides, lang, live_url):
    seen = {}
    for s in slides:
        for n, text in s.get("_sources", []):
            seen.setdefault(int(n), text)
    if not seen:
        return ""
    items = "".join(f'<li value="{n}">{link(seen[n])}</li>' for n in sorted(seen))
    live = f'<p class="live">{STRINGS[lang]["live"]}: <a href="{live_url}">{live_url}</a></p>' if live_url else ""
    return f'<div class="refs"><h2>{STRINGS[lang]["sources"]}</h2>{live}<ol>{items}</ol></div>'


def capture(url, ids, png_dir):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("missing dependency: pip install playwright")
    png_dir.mkdir(parents=True, exist_ok=True)
    shots = {}
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome")
        except Exception:
            b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(url + "#1")
        page.wait_for_timeout(2000)
        all_ids = page.evaluate("window.__deck.ids")
        for sid in ids:
            n = all_ids.index(sid)
            page.evaluate(f"window.__deck.ir({n}, true)")
            page.wait_for_timeout(1800)
            for _ in range(40):   # wait for scene scripts that drive the app to finish
                if not page.evaluate("window.__deck.ocupado?.() || false"):
                    break
                page.wait_for_timeout(250)
            # Scenes keep moving after their steps open (people walking, bars growing): wait until two
            # screenshots in a row are the same, up to 10 s.
            prev = page.screenshot()
            for _ in range(20):
                page.wait_for_timeout(500)
                cur = page.screenshot()
                if cur == prev:
                    break
                prev = cur
            f = png_dir / f"{n + 1:02d}-{sid}.png"
            f.write_bytes(cur)
            shots[sid] = f
        b.close()
    return shots


def print_pdf(doc_html, html_path, pdf_path, size):
    from playwright.sync_api import sync_playwright
    html_path.write_text(doc_html, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(html_path.resolve().as_uri())
        page.wait_for_load_state("networkidle")
        page.pdf(path=str(pdf_path), width=size[0], height=size[1], print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        b.close()


def document(title, lang, brand_css, css, pages):
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<link rel="stylesheet" href="{brand_css.resolve().as_uri()}">'
            f'<style>{BASE_CSS}{css}</style></head><body>{"".join(pages)}</body></html>')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck")
    ap.add_argument("--out-dir", help="folder for deck.pdf and deck-notes.pdf (default: <deck>/build)")
    ap.add_argument("--brand")
    ap.add_argument("--core")
    ap.add_argument("--only", choices=["slides", "notes"])
    ap.add_argument("--url", help="public URL of the live deck, listed with the sources")
    a = ap.parse_args(argv)

    deck_dir = Path(a.deck).resolve()
    stage = deck_dir / "build" / "stage-pdf"
    args = [sys.executable, HERE / "build_stage.py", deck_dir, "--out", stage, "--no-check"]
    if a.core:
        args += ["--core", a.core]
    if a.brand:
        args += ["--brand", a.brand]
    run(*args)

    resolved = json.loads((deck_dir / "build" / "deck.resolved.json").read_text(encoding="utf-8"))
    meta = resolved.get("meta", {})
    lang = meta.get("lang") if meta.get("lang") in STRINGS else "en"
    slides = resolved["slides"]
    srv, url = serve(stage.parent)
    try:
        shots = capture(f"{url}/{stage.name}/index.html", [s["id"] for s in slides], deck_dir / "build" / "pdf")
    finally:
        srv.shutdown()

    out_dir = Path(a.out_dir).resolve() if a.out_dir else deck_dir / "build"
    out_dir.mkdir(parents=True, exist_ok=True)
    work = deck_dir / "build" / "pdf"
    brand_css = stage / "brand.css"
    title = meta.get("title", "deck")
    img = lambda s: f'<img src="{shots[s["id"]].resolve().as_uri()}" alt="">'
    refs = sources(slides, lang, a.url)
    done = []

    if a.only != "notes":
        pages = [f'<div class="pag">{img(s)}</div>' for s in slides] + ([refs] if refs else [])
        pdf = out_dir / "deck.pdf"
        print_pdf(document(title, lang, brand_css, SLIDES_CSS, pages), work / "deck.html", pdf, ("13.333in", "7.5in"))
        done.append(pdf)

    if a.only != "slides":
        is_app = lambda s: s.get("appendix") or (s.get("_talk") or {}).get("appendix")
        main_s = [s for s in slides if not is_app(s)]
        app_s = [s for s in slides if is_app(s)]
        pages = [f'<div class="pag">{img(s)}{note_html(s, lang)}' for s in main_s]
        for k in range(0, len(app_s), 2):
            pair = "".join(f"<div>{img(s)}{note_html(s, lang)}</div>" for s in app_s[k:k + 2])
            pages.append(f'<div class="pag two">{pair}')
        left = html.escape(" · ".join(x for x in (title, meta.get("signature", "").strip("· ")) if x))
        total = len(pages)
        pages = [p + f'<div class="foot"><span>{left}</span><span>{k} {STRINGS[lang]["of"]} {total}</span></div></div>'
                 for k, p in enumerate(pages, 1)]
        if refs:
            pages.append(refs)
        pdf = out_dir / "deck-notes.pdf"
        print_pdf(document(title, lang, brand_css, NOTES_CSS, pages), work / "deck-notes.html", pdf, ("11in", "8.5in"))
        done.append(pdf)

    for pdf in done:
        print(f"wrote {pdf} ({pdf.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
