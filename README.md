<div align="center">

<img src="docs/assets/logo.svg" width="96" alt="keystone-deck">

# keystone-deck

**Presentations that say what you mean, the way you mean it.**<br>
A Claude Code plugin that turns your argument, your numbers and your brand into a live deck with motion, exports it to PowerPoint, and narrates it as a video with your own voice via ElevenLabs.

[![Version](https://img.shields.io/badge/version-0.2.3-1652E0)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-1652E0)](LICENSE)
[![Status: alpha](https://img.shields.io/badge/status-alpha-F4A93C)](#faq)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-F4A93C)](https://docs.claude.com/en/docs/claude-code/plugins)
[![Voice: ElevenLabs](https://img.shields.io/badge/voice-ElevenLabs-1E293B)](#narrated-video-with-your-voice)

[English](README.md) · [Español](README.es.md)

[Why](#why) · [Install](#install) · [Scenes](#scenes) · [How it works](#how-it-works) · [Narrated video](#narrated-video-with-your-voice) · [Examples](#examples) · [Compared](#how-it-compares) · [FAQ](#faq)

<img src="docs/assets/hero.png" width="900" alt="Three slides of a rural initiative built with keystone-deck: of every hundred family producers only six sell direct, a real map of the area with producers lighting up around a school, and the app working in a laptop and a phone">

</div>

## Why

A presentation is an attempt to make someone else understand what you already know: a class, a talk, a pitch, a report. Slide tools get in the way of that. They decide what you can say. You pick a template, then bend the story to fit its boxes: a bullet list where a person should be, a stock chart where your numbers should move, an animation menu instead of the moment you need to show.

keystone-deck turns it around. You describe the argument; Claude writes the talk, checks every figure, and composes each slide as a scene built for that point: the people who drop out, the product running in someone's hands, the gap in the projection. The result runs in a browser, opens in PowerPoint, and wears your brand.

<div align="center">
<img src="docs/assets/demo.gif" width="760" alt="A slide where a patient taps 'I can't make it' on her phone and the clinic's agenda reassigns the slot by itself">
<br><sub>The product slide of the example pitch: the phone and the laptop are a live mock, driven click by click.</sub>
<br><br>
<a href="docs/assets/demo.mp4"><b>▶ Watch the narrated demo</b></a> <sub>(45 s, Spanish with subtitles; real sessions in the terminal and the Claude app)</sub>
</div>

## What you get

- **A talk before slides.** `talk.md` holds the audience, the one-sentence thread and what you say on each slide. Every slide answers the question the previous one left open.
- **Numbers you can defend.** Figures live in an evidence ledger with a tier (verified, own data, assumption, target) and a source. Slides reference them; nothing is typed by hand.
- **Scenes, not templates.** Sixteen scenes for high-impact decks: a person on a concrete day, a population that drops out, a real map where places light up, problem and solution in mirror, the product working in devices, competition on two axes, the market as the payer's budget, traction, projections with the gap labelled, the ask with use of funds. When none fits, Claude composes the slide.
- **Your brand, everywhere.** One `brand.json` (W3C design tokens), checked for contrast, drives the live deck, the PowerPoint and the figures.
- **Your talk, narrated.** The same talk becomes a video with your cloned voice (ElevenLabs): each scene lasts as long as its line and clicks fire on the spoken cue.
- **PowerPoint that keeps the motion.** Each scene is recorded to video and placed in PowerPoint with the titles as native, editable text and the speaker notes from your talk. People who never touch HTML just open it and present.
- **A PDF to send.** The slides alone, or each slide with its spoken text underneath and the sources at the end, for whoever reads the deck without hearing the talk.

## Scenes

Every slide is a scene composed for its point. The map comes from the rural example and the rest from the example pitch, all built by the plugin; `html` lets Claude compose anything else.

| | | |
|---|---|---|
| <img src="docs/assets/scenes/cover.png" width="260" alt="Cover"> | <img src="docs/assets/scenes/persona.png" width="260" alt="Persona"> | <img src="docs/assets/scenes/journey.png" width="260" alt="Journey"> |
| `cover` · Cover | `persona` · Persona | `journey` · Journey |
| <img src="docs/assets/scenes/mirror.png" width="260" alt="Mirror"> | <img src="docs/assets/scenes/product.png" width="260" alt="Product, live"> | <img src="docs/assets/scenes/why-now.png" width="260" alt="Why now"> |
| `mirror` · Mirror | `product` · Product, live | `why-now` · Why now |
| <img src="docs/assets/scenes/matrix.png" width="260" alt="Matrix"> | <img src="docs/assets/scenes/model.png" width="260" alt="Model"> | <img src="docs/assets/scenes/funnel.png" width="260" alt="Funnel"> |
| `matrix` · Matrix | `model` · Model | `funnel` · Funnel |
| <img src="docs/assets/scenes/timeline.png" width="260" alt="Timeline"> | <img src="docs/assets/scenes/projection.png" width="260" alt="Projection"> | <img src="docs/assets/scenes/team.png" width="260" alt="Team"> |
| `timeline` · Timeline | `projection` · Projection | `team` · Team |
| <img src="docs/assets/scenes/ask.png" width="260" alt="Ask"> | <img src="docs/assets/scenes/closing.png" width="260" alt="Closing"> | <img src="docs/assets/scenes/map.png" width="260" alt="Map"> |
| `ask` · Ask | `closing` · Closing | `map` · Map |

Full reference: [`stage-deck` skill](plugins/keystone-html/skills/stage-deck/SKILL.md).

## Install

In Claude Code:

```text
/plugin marketplace add fsotosa-ops/keystone-deck
/plugin install keystone@keystone-deck
/plugin install keystone-html@keystone-deck
/plugin install keystone-pptx@keystone-deck
/plugin install keystone-video@keystone-deck
```

| Plugin | What it adds | Needs |
|---|---|---|
| `keystone` | The method: narrative, evidence, visual grammar, brand kit, checks | Python 3.10+ |
| `keystone-html` | The stage engine and its scenes | Python, Chrome |
| `keystone-pptx` | PowerPoint export with motion | Python, Chrome; `python-pptx`, `playwright`, `imageio-ffmpeg` via `uv run --with …` |
| `keystone-video` | A narrated video from your talk, with your voice via ElevenLabs | Python, Chrome, `imageio-ffmpeg`; optional `ELEVENLABS_API_KEY` |

## Quickstart

```text
/keystone:new my-pitch          # Claude asks who decides and what, then proposes the slide sequence
/keystone:brand path/to/guide.pdf   # or a website, or preset:ocean
/keystone:review my-pitch       # every check, plus an independent critic
```

Then ask: *"build it as a live deck"* or *"export it to PowerPoint"*.

## Presentation types

Pick the type and the method adapts its order and rules:

| Type | Order |
|---|---|
| **Pitch** | person → problem with your own evidence → solution in mirror → product in context → why now → competition → model → market → traction → numbers → team → ask |
| **Keynote** | a lived moment → the tension → the turn → three ideas with a story each → what to do on Monday → the line people repeat |
| **Class** | intuition → worked example with numbers → formal version → check question → traps |
| **Report** | the decision needed → what changed → evidence → options → recommendation → next steps |

## Narrated video with your voice

`keystone-video` turns the same talk into a narrated video, integrated with [ElevenLabs](https://elevenlabs.io):

1. Add your voice to ElevenLabs (a cloned or a library voice) and set the tone in `deck.json`:
   ```json
   "voice": { "model": "eleven_v4", "direction": "warm, confident, conference talk" }
   ```
2. Export your key and your voice id: `export ELEVENLABS_API_KEY=… ELEVENLABS_VOICE_ID=…`. Both are read from the environment and never written to the deck, so you can share it.
3. Ask Claude: *"make a narrated video of the deck"*.

The whole talk is generated in one take and cut per slide by word timestamps. Each scene lasts as long as its line: scenes read the line's length and fit their motion to it, and clicks fire on the spoken cue. Each cut is transcribed and checked against the talk, and the build fails if the finished video has a silence longer than 0.8 s. Add `--captions` to burn the talk in as subtitles, since social feeds play video muted. Without a key, the video comes out silent. Re-runs only re-record the slides that changed.

> Disclose synthetic voices. Videos made this way should say the voice was generated with AI; the demo above does.

## How it works

```text
   talk.md        evidence.json        brand.json
  (argument)       (figures)        (design tokens)
       └───────────── keystone check ─────────────┘
                           │
                 deck.json  →  scenes
                           │
          ┌────────────────┴────────────────┐
   live deck (browser)              PowerPoint (.pptx)
   steps · presenter view · product   video per scene · native text · notes
```

Three contracts keep content, evidence and brand apart, so you can change the brand or the output without rewriting the story. Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Examples

[`examples/propuesta-rural`](examples/propuesta-rural) is a 12-slide proposal for a fictitious rural initiative, built by Claude from one request: small producers selling directly to nearby schools and restaurants. Every figure comes from a public Chilean source cited on the slide (ODEPA, INDAP, INE, SUBTEL), the map uses real municipal boundaries, and what is invented is marked as such.

The same deck in English: [`examples/propuesta-rural-en`](examples/propuesta-rural-en).

[`examples/pitch-asisto`](examples/pitch-asisto) is a complete 14-slide investor pitch for a fictitious startup: the talk, the ledger, the slides, a mock product with a phone and a clinic dashboard, and the click scripts. Build it, present it, export it:

```bash
python3 plugins/keystone-html/scripts/build_stage.py examples/pitch-asisto
python3 -m http.server 8770 --directory examples/pitch-asisto/build   # open /stage/
uv run --with playwright --with python-pptx --with imageio-ffmpeg \
  python plugins/keystone-pptx/scripts/build_pptx.py examples/pitch-asisto
```

## How it compares

| | keystone-deck | AI slide generators (Gamma, Beautiful.ai, StarryKit) | Slides as code (Slidev, reveal.js) | PowerPoint / Keynote |
|---|---|---|---|---|
| Starts from | your argument and numbers | a prompt or a document | Markdown you write | a blank slide |
| Narrative checks (thread, sources, words per slide) | yes, the build fails | no | no | no |
| Product shown working inside the slide | yes, live and scripted | screenshots | possible, by hand | video or screenshots |
| Your brand | one token file, contrast-checked | theme or brand kit | CSS | template |
| Runs locally | yes | cloud service | yes | yes |
| Output | live deck, PowerPoint with motion, narrated video | their editor, PPTX, PDF | web, PDF | PPTX, PDF, video |

Use an AI slide generator when you need many good-looking pieces fast. Use keystone-deck when the presentation must hold up in front of an investor, a committee or an audience that will question the numbers.

## FAQ

**Does it work in the Claude app?** Yes. Add the marketplace from *Customize › Plugins › Add marketplace* with `fsotosa-ops/keystone-deck`, enable Keystone and Keystone html, and ask for a presentation in the chat: Claude builds the live deck as an artifact. PowerPoint export and the narrated video run local tools, so they need Claude Code.

**Do I need to know code?** No. You talk to Claude; it writes the files. The output is a link to open in a browser, a `.pptx` to present and a PDF to send.

**Can I edit the PowerPoint?** Titles, text and notes are native and editable. The animated part of each slide is a video; to change it, ask Claude and export again. Per slide, a `pptx` block in deck.json can keep the title inside the video, place a still image or use a video you already have.

**How mature is it?** Alpha. Tested on macOS with Chrome and Claude Code; Linux and Windows are untested. The three contracts (talk, evidence, brand) are stable; scene fields may still change before 1.0.

**Is my data sent anywhere?** The plugins run locally. Fonts load from Google Fonts; nothing else leaves your machine unless you opt into an integration.

## Contributing

Issues and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). New scenes keep the three contracts intact and come with a rendered example.

## License

[MIT](LICENSE) · Built by [Felipe Soto Santibáñez](https://github.com/fsotosa-ops).
