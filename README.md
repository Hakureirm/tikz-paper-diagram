# tikz-paper-diagram

An Agent Skill and zero-dependency Python 3 SVG engine for **publication-grade CVPR / OSDI / SIGGRAPH systems & ML architecture schematics** — engineered to look hand-drawn in LaTeX-TikZ or Adobe Illustrator, with zero "AI slop".

[中文文档 (README_zh.md)](./README_zh.md)

![Chinese heterogeneous edge SoC schematic rendered by tikz-paper-diagram](./assets/showcase_heterog_zh.png)

![English CVPR/OSDI systems schematic rendered by tikz-paper-diagram](./assets/showcase_cvpr_en.png)

## Why AI-Generated Diagrams Look Bad (and How This Skill Fixes It)

Typical AI architecture diagrams fall into the same Tailwind/SaaS trap: rounded card walls stuffed with bullet paragraphs, floating KPI scorecards, pill badges, single stub arrows between text columns, and cartoon clip-art.

`tikz-paper-diagram` enforces **7 strict LaTeX-TikZ rules** directly in the prompt and in a static geometry linter (`canvas.lint()`):

1. **Pure `#FFFFFF` Single `<svg>` Canvas** — no CSS Flexbox cards, gradients, shadows, or colored top bars.
2. **No Banners, KPI Boxes, or Pill Badges** — tensor shapes, protocols, and latencies sit directly on wires; context lives in the bottom serif `\caption{}`.
3. **Strict Node Text Diet** — max 2–6 word title + 1–2 short mono spec lines (`<= 30` chars, lint-checked).
4. **Port-to-Port Orthogonal Wiring** — Manhattan `90°` routing between exact `.N/.S/.E/.W` ports, hardware `mux_splitter` pins, split dots, bypass buses, and circular math operators (`⊕`, `⊗`, `Σ`, `∫`).
5. **Zero AI-Generated Clip-Art** — optical/geometric diagrams are hand-coded `0.9px` SVG vectors; embedded images must be real captures or mathematically plotted tensors.
6. **Opaque White Wire-Label Cutouts** — `label_pill()` matches TikZ `node[fill=white]`, never blurry SVG text halos.
7. **Built-in Capture Redaction** — `redact_rect_pil()` pixel-redacts private IPs/tokens on real screenshots with a crisp `5×7` bitmap font before base64 embedding.

## Installation

### One-command Agent Skill install
```bash
npx skills add Hakureirm/tikz-paper-diagram
```

### Manual install (by agent)
```bash
# Google Antigravity (global)
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.gemini/config/skills/tikz-paper-diagram

# Claude Code (global)
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.claude/skills/tikz-paper-diagram

# Codex (global)
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.codex/skills/tikz-paper-diagram

# Single workspace (.agents/skills/)
git clone https://github.com/Hakureirm/tikz-paper-diagram.git .agents/skills/tikz-paper-diagram
```

## Standalone Python Engine (`scripts/tikz_svg.py`)

Zero third-party runtime dependencies (Python 3.9+ stdlib only; `Pillow` is imported lazily only if you call `redact_rect_pil`).

Rasterization auto-detects **headless Chrome / Chromium / Edge** (recommended for exact CJK + HTML font shaping), with seamless fallback to **`resvg`** or **`rsvg-convert`** (PNG & vector PDF).

```bash
# Run all bundled examples (exits non-zero if any lint warning is raised)
PYTHONDONTWRITEBYTECODE=1 python3 examples/minimal_pipeline_demo.py --out /tmp/demo.png
PYTHONDONTWRITEBYTECODE=1 python3 examples/heterog_edge_system_zh.py --out /tmp/heterog_zh.png
PYTHONDONTWRITEBYTECODE=1 python3 examples/cvpr_vision_pipeline_en.py --out /tmp/cvpr_en.png

# Standalone CLI for rendering any SVG to @2x/@3x Retina PNG or vector PDF
python3 scripts/tikz_svg.py render diagram.svg -o diagram.png --pdf diagram.pdf --scale 2
```

### Static Geometry & Anti-Slop Linter (`canvas.lint()`)
`canvas.render()` runs `lint()` automatically and reports:
- `PROSE` — node exceeds 3 lines or 30 chars on a single line.
- `BOUNDS` — node or label protrudes outside the canvas.
- `OVERLAP` — two solid blocks overlap.
- `LABEL_OVERLAP` / `LABEL_HIT_NODE` — wire label collides with another label or block.
- `WIRE_CROSS` — an orthogonal wire slices through an unrelated solid block (crossable `ipc_bus` bars are exempt).

## Repository Layout

- `SKILL.md` — Agent Skill manifest & 5-step authoring/audit runbook
- `scripts/tikz_svg.py` — Pure-stdlib SVG primitive engine, linter, pixel redactor & renderer CLI
- `references/aesthetic_and_layout.md` — Typography, semantic flat palette, standard grids, and SVG geometry recipes
- `examples/` — Runnable Chinese & English templates (0 lint warnings)
- `assets/` — `@2x` rendered showcases generated directly by `examples/`

## License

MIT © 2026 Hakureirm
