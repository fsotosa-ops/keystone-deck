#!/usr/bin/env python3
"""Build a PowerPoint that keeps the motion of the live HTML deck.

  build_pptx.py <deck-dir> [--out build/deck.pptx] [--brand brand.json] [--only id,id] [--core PATH]
  build_pptx.py <file.pptx> --fix [--brand brand.json]

How it works:
  1. keystone-html builds the live deck (build/html/index.html).
  2. Each slide, and each click step, is recorded in a headless browser while it animates
     (Chrome DevTools screencast), with the headline text hidden.
  3. The frames become one MP4 clip per step (30 fps, H.264).
  4. Every clip goes on its own PowerPoint slide, full-bleed, playing automatically. The kicker,
     title and text are measured in the browser and re-created on top as native PowerPoint text,
     so they stay editable. Speaker notes come from talk.md.

Per-slide options, in a "pptx" block of the slide in deck.json:
  "native_text": false   keep the headline inside the video (for a slide whose title changes by click)
  "static": true         a still image of the finished slide instead of a video
  "video": "x.mp4", "step": 1   use an existing video for that click step (the recording stops at 9 s)
A brand can map fonts PowerPoint on the web lacks to ones it has: $extensions.keystone.pptxFontMap.
--fix repairs autoplay, text fitting and fonts in an exported .pptx without recording again.

Opening the .pptx needs nothing but PowerPoint (or Keynote). Building it needs:
  python-pptx, playwright (+ a Chromium: `playwright install chromium`), and ffmpeg
  (on PATH, in $FFMPEG, or from the imageio-ffmpeg package).
"""

from __future__ import annotations

import argparse
import base64
import functools
import glob
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
PX = 6350  # EMU per CSS px when the 1920 px stage is a 13.333 in slide
TEXT_SEL = ".kick, .tit, .bajada"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
FADE = ('<p:transition xmlns:p="%s" spd="med"><p:fade/></p:transition>' % P_NS)


# ------------------------------------------------------------------ dependencies

def need(mod, pip):
    try:
        return __import__(mod)
    except ImportError:
        raise SystemExit(f"missing dependency: pip install {pip}")


def ffmpeg_bin():
    for c in (os.environ.get("FFMPEG"), shutil.which("ffmpeg")):
        if c and Path(c).exists():
            return c
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("ffmpeg not found: install it, set $FFMPEG, or pip install imageio-ffmpeg")


def sibling_script(plugin, rel, env):
    cands = [os.environ.get(env), str(PLUGIN.parent / plugin / rel)]
    cands += sorted(glob.glob(os.path.expanduser(f"~/.claude/plugins/cache/*/{plugin}/*/{rel}")), reverse=True)
    for c in cands:
        if c and Path(c).exists():
            return Path(c)
    raise SystemExit(f"{plugin} not found: install it or set ${env}")


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    if r.returncode:
        sys.stderr.write(r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd[:3]))} …")
    return r


# ------------------------------------------------------------------ local server

def serve(directory):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


# ------------------------------------------------------------------ recording

MEASURE_JS = """([id, sel]) => {
  const s = document.getElementById(id)
  return [...s.querySelectorAll(sel)].filter(e => e.innerText.trim()).map(e => {
    const r = e.getBoundingClientRect(), st = getComputedStyle(e), runs = []
    const walk = (n, color, weight) => { for (const c of n.childNodes) {
      if (c.nodeType === 3) { if (c.textContent) runs.push({ t: c.textContent, color, weight }) }
      else if (c.nodeType === 1) { const cs = getComputedStyle(c)
        if (c.tagName === 'BR') runs.push({ t: '\\n', color, weight }); else walk(c, cs.color, cs.fontWeight) } } }
    walk(e, st.color, st.fontWeight)
    // the stage (body) is scaled to the window; convert back to 1920x1080 stage pixels
    const stage = document.body.getBoundingClientRect(), k = 1920 / stage.width
    return { x: (r.x - stage.x) * k, y: (r.y - stage.y) * k, w: r.width * k, h: r.height * k,
             font: st.fontFamily, size: parseFloat(st.fontSize), weight: st.fontWeight, color: st.color,
             lh: parseFloat(st.lineHeight) || null, transform: st.textTransform, align: st.textAlign, runs }
  })
}"""


def record(page, cdp, trigger, max_s=8.0, quiet_s=0.7):
    """Screencast until the page stops changing. Returns [(timestamp, jpeg_bytes)]."""
    frames = []

    def on_frame(ev):
        frames.append((ev["metadata"]["timestamp"], base64.b64decode(ev["data"])))
        try:
            cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        except Exception:
            pass

    cdp.on("Page.screencastFrame", on_frame)
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 1920, "maxHeight": 1080})
    page.wait_for_timeout(250)
    t_trig = time.time()
    trigger()
    start = time.time()
    while True:
        page.wait_for_timeout(100)
        last = frames[-1][0] if frames else t_trig
        if time.time() - start > max_s or (time.time() - start > 0.8 and time.time() - max(last, t_trig) > quiet_s):
            break
    cdp.send("Page.stopScreencast")
    cdp.remove_listener("Page.screencastFrame", on_frame)
    frames.sort(key=lambda f: f[0])
    while len(frames) > 1 and frames[1][0] <= t_trig:
        frames.pop(0)
    if not frames:
        frames = [(t_trig, page.screenshot(type="jpeg", quality=92))]
    return [(max(t, t_trig), d) for t, d in frames]


def encode(frames, out_mp4, ff, tail=0.4):
    with tempfile.TemporaryDirectory() as td:
        lines = []
        for i, (t, data) in enumerate(frames):
            fn = f"f{i:05d}.jpg"
            Path(td, fn).write_bytes(data)
            dur = (frames[i + 1][0] - t) if i + 1 < len(frames) else tail
            lines.append(f"file '{fn}'\nduration {max(0.001, dur):.4f}")
        lines.append(f"file 'f{len(frames) - 1:05d}.jpg'")
        Path(td, "list.txt").write_text("\n".join(lines) + "\n")
        run(ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", Path(td, "list.txt"),
            "-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "17", "-preset", "slow",
            "-movflags", "+faststart", out_mp4)


def record_deck(url, ids, out_dir, ff, opts=None):
    """Record every step of every slide in ids. opts maps a slide id to its deck.json "pptx" block."""
    opts = opts or {}
    need("playwright", "playwright")
    from playwright.sync_api import sync_playwright as pw
    clips = []
    with pw() as p:
        try:
            b = p.chromium.launch(channel="chrome", args=["--window-size=1920,1080"])
        except Exception:
            b = p.chromium.launch(args=["--window-size=1920,1080"])
        page = b.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(url + "/stage-rec/index.html#1")
        page.wait_for_timeout(2000)
        cdp = page.context.new_cdp_session(page)
        all_ids = page.evaluate("window.__deck.ids")
        for sid in ids:
            n = all_ids.index(sid)
            steps = page.evaluate(f"""(() => {{ const l = document.getElementById('{sid}');
                const v = [...l.querySelectorAll('[data-paso]')].map(e => +e.dataset.paso);
                const esc = window.ESCENAS?.[l.dataset.escena];
                return Math.max(v.length ? Math.max(...v) : 0, esc?.pasos?.length || 0) }})()""")
            native = opts.get(sid, {}).get("native_text", True)
            # The slide's own fade-in is not recorded: on a light slide it shows as a flash over the dark
            # stage, and PowerPoint adds its own transition.
            hide = f".lam {{ transition: none !important; }} .lam:not(#{sid}) {{ opacity: 0 !important; }}"
            if native:
                hide = f"#{sid} " + f", #{sid} ".join(TEXT_SEL.split(", ")) + " { visibility: hidden !important; } " + hide
            # measure the final text, then record each step
            page.evaluate(f"window.__deck.ir({n}, false)")
            page.wait_for_timeout(2500)
            t0 = page.evaluate(MEASURE_JS, [sid, TEXT_SEL]) if native else []
            texts = [t0] * (steps + 1)   # headline text does not change across steps
            page.evaluate(f"window.__deck.ir({max(0, n - 1)}, true)")
            page.wait_for_timeout(1500)
            style = page.add_style_tag(content=hide)
            for k in range(steps + 1):
                trig = (lambda: page.evaluate(f"window.__deck.ir({n}, false)")) if k == 0 else (lambda: page.keyboard.press("ArrowRight"))
                frames = record(page, cdp, trig, max_s=9.0, quiet_s=1.0)
                if k == 0 and len(frames) > 1:
                    frames = frames[1:]   # the first frame of an entry is the empty stage
                mp4 = out_dir / f"{sid}-{k}.mp4"
                poster = out_dir / f"{sid}-{k}-start.jpg"
                final = out_dir / f"{sid}-{k}.png"
                encode(frames, mp4, ff)
                # The poster is the first frame: with the last one PowerPoint shows the finished slide,
                # then the video jumps back to its start and the animation flickers.
                poster.write_bytes(frames[0][1])
                page.screenshot(path=str(final))
                clips.append({"id": sid, "step": k, "steps": steps, "mp4": mp4, "poster": poster,
                              "final": final, "text": texts[k]})
                print(f"  recorded {sid} step {k}/{steps}: {len(frames)} frames, {frames[-1][0] - frames[0][0]:.1f}s")
            style.evaluate("e => e.remove()")
        b.close()
    return clips


# ------------------------------------------------------------------ PowerPoint

def css_rgb(c):
    from pptx.dml.color import RGBColor
    n = [int(float(x)) for x in re.findall(r"[\d.]+", c)[:3]]
    return RGBColor(*n)


def font_name(family_css, weight, weights_map, font_map=None):
    """PowerPoint font name for a CSS family. weights_map picks a named weight (pptxFontWeights);
    font_map swaps a family PowerPoint on the web does not have for one it does (pptxFontMap)."""
    fam = family_css.split(",")[0].strip("'\" ")
    m = weights_map.get(fam)
    if m:
        w = min(m, key=lambda k: abs(int(k) - int(float(weight))))
        return (font_map or {}).get(m[w], m[w]), False
    return (font_map or {}).get(fam, fam), int(float(weight)) >= 600


# What PowerPoint writes for a movie set to "Start: Automatically". python-pptx writes click-to-play,
# and flipping its conditions in place is not enough for PowerPoint on the web, which then waits for a click.
AUTOPLAY_XML = (
    '<p:timing xmlns:p="%s"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
    '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
    '<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>'
    '<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
    '<p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="afterEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
    '<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="6" dur="{dur}" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd>'
    '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>'
    '</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
    '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
    '<p:video><p:cMediaNode vol="80000"><p:cTn id="7" fill="hold" display="0"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn>'
    '<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cMediaNode></p:video>'
    '</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>') % P_NS


def video_ms(ff, mp4):
    err = subprocess.run([ff, "-i", str(mp4)], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err).groups()
    return int((int(h) * 3600 + int(m) * 60 + float(s)) * 1000)


def autoplay(slide, movie, dur_ms):
    """Replace the slide's timing so the movie starts with the slide, on desktop and on the web."""
    from lxml import etree
    old = slide._element.find(f"{{{P_NS}}}timing")
    if old is not None:
        old.getparent().remove(old)
    node = etree.fromstring(AUTOPLAY_XML.replace("{dur}", str(int(dur_ms))).replace("{spid}", str(movie.shape_id)))
    ext = slide._element.find(f"{{{P_NS}}}extLst")
    (ext.addprevious(node) if ext is not None else slide._element.append(node))


def fit_text(tb):
    """Shrink text that does not fit instead of letting it spill over the figure."""
    from pptx.enum.text import MSO_AUTO_SIZE
    tb.text_frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE


def add_fade(slide):
    from lxml import etree
    el = slide._element
    node = etree.fromstring(FADE)
    anchor = el.find(f"{{{P_NS}}}clrMapOvr")
    (anchor if anchor is not None else el.find(f"{{{P_NS}}}cSld")).addnext(node)


def assemble(clips, notes, out, weights_map, ff, font_map=None):
    need("pptx", "python-pptx")
    from pptx import Presentation
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Emu, Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(1920 * PX), Emu(1080 * PX)
    for c in clips:
        s = prs.slides.add_slide(prs.slide_layouts[6])
        if c.get("static"):
            pic = s.shapes.add_picture(str(c["final"]), 0, 0, prs.slide_width, prs.slide_height)
            pic.name = f"scene {c['id']} step {c['step']}"
        else:
            mv = s.shapes.add_movie(str(c["mp4"]), 0, 0, prs.slide_width, prs.slide_height,
                                    poster_frame_image=str(c["poster"]), mime_type="video/mp4")
            mv.name = f"scene {c['id']} step {c['step']}"
            autoplay(s, mv, video_ms(ff, c["mp4"]))
        if c["step"] == 0:
            add_fade(s)
        for i, t in enumerate(c["text"]):
            tb = s.shapes.add_textbox(Emu(int(t["x"] * PX)), Emu(int(t["y"] * PX)),
                                      Emu(int((t["w"] * 1.04 + 12) * PX)), Emu(int(t["h"] * 1.05 * PX)))
            tb.name = f"{c['id']} text {i}"
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.vertical_anchor = MSO_ANCHOR.TOP
            fit_text(tb)
            align = {"center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}.get(t.get("align"), PP_ALIGN.LEFT)
            p = tf.paragraphs[0]
            p.alignment = align
            if t.get("lh"):
                p.line_spacing = Pt(t["lh"] * 0.5)
            for run_ in t["runs"]:
                for j, part in enumerate(run_["t"].split("\n")):
                    if j > 0:
                        p = tf.add_paragraph()
                        p.alignment = align
                        if t.get("lh"):
                            p.line_spacing = Pt(t["lh"] * 0.5)
                    if not part:
                        continue
                    r = p.add_run()
                    r.text = part.upper() if t.get("transform") == "uppercase" else part
                    r.font.size = Pt(t["size"] * 0.5)
                    name, bold = font_name(t["font"], run_["weight"], weights_map, font_map)
                    r.font.name = name
                    r.font.bold = bold or None
                    r.font.color.rgb = css_rgb(run_["color"])
        s.notes_slide.notes_text_frame.text = (notes.get(c["id"], "") if c["step"] == 0
                                               else f"(clic {c['step']} de {c['steps']})")
    prs.save(out)


def fix(path, ff, font_map=None):
    """Re-apply autoplay, text fitting and the font map to a .pptx this script already wrote."""
    need("pptx", "python-pptx")
    from pptx import Presentation
    A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    prs = Presentation(path)
    n = 0
    for slide in prs.slides:
        for sh in slide.shapes:
            if sh.name.startswith("scene ") and sh._element.find(f".//{A}videoFile") is not None:
                rid = sh._element.find(f".//{A}videoFile").get(f"{R}link")
                with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
                    tmp.write(slide.part.related_part(rid).blob)
                    tmp.flush()
                    autoplay(slide, sh, video_ms(ff, tmp.name))
                n += 1
            elif sh.has_text_frame and " text " in sh.name:
                fit_text(sh)
                for par in sh.text_frame.paragraphs:
                    for r in par.runs:
                        if font_map and r.font.name in font_map:
                            r.font.name = font_map[r.font.name]
    prs.save(path)
    print(f"fixed {path}: {n} videos start with their slide")


def brand_ext(path):
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8")).get("$extensions", {}).get("keystone", {})
    return {}


def apply_options(clips, opts, deck_dir, ff):
    """Per-slide "pptx" options from deck.json: a still image, or an existing video for one step."""
    for c in clips:
        o = opts.get(c["id"], {})
        if o.get("static"):
            c["static"] = True
        if o.get("video") and c["step"] == o.get("step", 0):
            src = (deck_dir / o["video"]).resolve()
            if not src.exists():
                raise SystemExit(f"{c['id']}: pptx.video {o['video']} not found")
            c["mp4"] = src
            poster = c["poster"].with_name(f"{c['id']}-{c['step']}-video.jpg")
            run(ff, "-v", "error", "-y", "-i", src, "-frames:v", "1", poster)
            c["poster"] = poster
    return clips


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck", help="deck folder, or a .pptx with --fix")
    ap.add_argument("--out")
    ap.add_argument("--brand", help="render with this brand.json instead of meta.brand")
    ap.add_argument("--only", help="comma-separated slide ids")
    ap.add_argument("--core")
    ap.add_argument("--fix", action="store_true",
                    help="only repair autoplay, text fitting and fonts in an exported .pptx, without recording")
    a = ap.parse_args(argv)

    ff = ffmpeg_bin()
    if a.fix:
        fix(Path(a.deck), ff, brand_ext(a.brand).get("pptxFontMap"))
        return 0

    deck_dir = Path(a.deck).resolve()
    html_build = sibling_script("keystone-html", "scripts/build_stage.py", "KEYSTONE_HTML")
    html_dir = deck_dir / "build" / "stage-rec"
    args = [sys.executable, html_build, deck_dir, "--out", html_dir, "--no-check"]
    if a.core:
        args += ["--core", a.core]
    if a.brand:
        args += ["--brand", a.brand]
    run(*args)

    resolved = json.loads((deck_dir / "build" / "deck.resolved.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in resolved["slides"]]
    if a.only:
        ids = [i for i in ids if i in a.only.split(",")]
    opts = {s["id"]: s.get("pptx") or {} for s in resolved["slides"]}
    notes = {}
    for s in resolved["slides"]:
        t = s.get("_talk") or {}
        notes[s["id"]] = "\n\n".join(x for x in (t.get("on_slide"), t.get("spoken"),
                                                  ("→ " + t["leads_to"]) if t.get("leads_to") else "") if x)

    bref = a.brand or resolved.get("meta", {}).get("brand", "")
    ext = brand_ext(a.brand if a.brand else (deck_dir / bref if bref and not bref.startswith("preset:") else None))

    clips_dir = deck_dir / "build" / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    srv, url = serve(html_dir.parent)
    try:
        clips = record_deck(url, ids, clips_dir, ff, opts)
    finally:
        srv.shutdown()
    clips = apply_options(clips, opts, deck_dir, ff)
    out = Path(a.out) if a.out else deck_dir / "build" / "deck.pptx"
    assemble(clips, notes, out, ext.get("pptxFontWeights", {}), ff, ext.get("pptxFontMap"))
    print(f"wrote {out}: {len(clips)} slides ({len(ids)} scenes + click steps), video autoplay, native text")
    return 0


if __name__ == "__main__":
    sys.exit(main())
