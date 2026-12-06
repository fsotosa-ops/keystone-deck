# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [0.2.5] - 2026-12-05

### Added
- `examples/demo-keystone-en`: the narrated demo in English (script, the Cosecha Cerca deck in English, three terminal sessions recorded in English and the voice scene). The claude.ai clip is still the Spanish one as a placeholder.

### Fixed
- `keystone-video`: each recorded frame is stamped with the time Chrome painted it, not when Python received it. With several browsers recording at once, late frames from the previous slide fell into the next clip. Clips cached before this fix should be recorded again (delete `build/video/`).
- `examples/demo-keystone` and `demo-keystone-en`: the inner deck loads on the blank page's load event instead of after a fixed 30 ms, so the window no longer stays blank.

## [0.2.4] - 2026-12-04

### Added
- `examples/propuesta-rural-en`: the rural initiative example in English (talk, ledger, slides and the mock app), with the same figures and sources as the Spanish one and the fictitious label on the slides.

## [0.2.3] - 2026-11-30

### Added
- `keystone-html`: `build_pdf.py` prints a stage deck to `deck.pdf` (one 16:9 page per slide, every step open) and `deck-notes.pdf` (each slide with its spoken text from talk.md, appendix two per page, sources at the end). Each slide is captured once its motion has settled.

## [0.2.2] - 2026-11-30

### Added
- `keystone-pptx`: per-slide options in a `pptx` block of deck.json: `native_text: false` keeps the headline inside the video, `static: true` places a still image, `video` with `step` uses an existing video for one click step. `keystone.py check` validates the block.
- `keystone-pptx`: `--fix` repairs an exported .pptx (autoplay, text fitting, fonts) without recording again.
- `keystone-pptx`: `$extensions.keystone.pptxFontMap` in brand.json swaps fonts PowerPoint on the web does not have.
- `build_morph.py`: a slide with `image` gets the figure (wide under the title, tall to its right) and its `source_note` at the foot.

### Fixed
- Videos start with their slide in PowerPoint on the web too: the slide gets the timing PowerPoint writes for "Start: Automatically".
- The poster of each clip is its first frame, so a slide no longer shows the finished state and then jumps back.
- The first frame of a slide's entry, an empty stage, is dropped, and the slide's own fade is not recorded (it showed as a flash on light slides).
- Native text boxes are narrower and shrink to fit instead of spilling over the figure.
- Stage scenes: the proof line sits higher so it clears the source line (shipped in the repo after 0.2.1 without a version bump).

## [0.2.1] - 2026-11-20

### Added
- `map` scene: a territory from public boundaries (`scripts/geo.py`, geoBoundaries) with points that light up click by click.
- Figures cite their source on the slide (superscript reference and a readable numbered source line).
- `examples/propuesta-rural`: a rural initiative built by Claude from one request, with public Chilean sources.

### Added
- `keystone-video`: `--captions` burns the talk in as subtitles; `--max-gap` fails the build on silences longer than 0.8 s.
- Scenes read `window.KS_DUR` to fit their motion to the spoken line.
- Narrated demo (`docs/assets/demo.mp4`) with a real terminal session recorded as asciicast.

### Changed
- The voice take plays whole under the video and slides cross-fade in the pauses between lines, so no word is cut.

### Fixed
- Recorded clips no longer lose their first second when Chrome sends the first frame late.

## [0.2.0] - 2026-11-20

### Added
- `keystone-html` stage engine: 1920×1080 stage, click steps, presenter view, the product running in phones and laptops, scene scripts with callouts that read live numbers.
- 15 stage scenes (cover, persona, journey, mirror, product, why-now, matrix, model, funnel, timeline, projection, team, ask, closing, html) and the `stage-deck` skill.
- Presentation types in `narrative-arc`: pitch, keynote, class and report.
- `keystone-pptx`: PowerPoint export that records each scene to video and keeps titles as native text; `pptx-export` skill. Morph-based export kept as `build_morph.py`.
- `examples/pitch-asisto`: a full pitch for a fictitious startup.
- `keystone-video`: narrated video from the talk with ElevenLabs voice, one-take narration cut per slide by character timestamps, clicks on spoken cues; `narrated-video` skill.

## [0.1.0] - 2026-11-19

### Added
- `keystone` core plugin with five skills: `narrative-arc`, `evidence-ledger`, `visual-grammar`, `brand-kit` and `render-review`.
- Commands `/keystone:new`, `/keystone:brand` and `/keystone:review`, and the read-only `deck-critic` agent.
- `keystone.py` CLI (Python stdlib only), with subcommands `new`, `check`, `resolve`, `brand list|check|compile`, `talk check` and `evidence check`.
- Brand as W3C Design Tokens, compiled to CSS, Apps Script, TypeScript and Python. WCAG 2.2 contrast checks over declared text pairs.
- Four presets: `neutral`, `ink`, `ocean` and `warm`.
- JSON Schemas for brand, deck and evidence files.
