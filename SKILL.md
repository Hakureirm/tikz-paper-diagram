---
name: tikz-paper-diagram
description: >-
  Creates authentic CVPR/OSDI/SIGGRAPH LaTeX-TikZ and Adobe Illustrator style vector architecture
  and dataflow schematics using pure coordinate-engineered SVG (rendered via headless Chrome,
  resvg, or rsvg-convert to @2x/@3x Retina PNG or vector PDF), with port-to-port orthogonal wiring,
  tapered CNN/ViT pyramids, 3D stacked tensor heads, circular math operators, real captured
  image/tensor insets, and an automatic geometry/overlap/wire-crossing linter. Use whenever the
  user asks for paper-grade or publication-quality architecture diagrams, system dataflow
  schematics, algorithm pipeline figures, 论文级架构图, 工程原理图, or complains that a previous
  diagram looks AI-generated ("AI味").
---

# TikZ / Paper-Grade Vector Architecture Schematic

Builds publication-grade **systems & ML architecture diagrams** that look hand-drawn in LaTeX-TikZ or Adobe Illustrator — never like SaaS web dashboards, Tailwind card walls, or AI-generated clip-art.

## 消除“AI味”七条铁律 (Hard Anti-AI-Slop Rules)

1. **Pure `#FFFFFF` Single `<svg>` Canvas**: Never build architecture figures with HTML/CSS Flexbox/Tailwind rounded cards, drop shadows, gradients, or `4px` colored top borders. Every block, wire, operator, and legend lives in one coordinate-engineered `<svg>`.
2. **No Banners, KPI Scorecards, or Pill Badges**: Do not put a giant title header, top-right KPI metric boxes, or floating pill tags inside the schematic. Put tensor shapes, protocols, and latencies directly on the wires (`[4,3024]`, `paddr 0.01 ms`, `-74% KB`), and put figure framing in the bottom serif LaTeX `\caption{}`.
3. **Strict Node Text Diet**: Max **2–6 words** title + **1–2 short mono spec/formula lines** (`<= 30` chars, enforced by `lint()`). Zero bullet lists or prose paragraphs inside blocks.
4. **True Port-to-Port Orthogonal Wiring**: Route Manhattan `90°` wires between exact pin coordinates (`node.E`, `node.W`, `mux_splitter` pins, `op_circle` ports), using split dots `•`, bypass buses, and circular math operators (`⊕`, `⊗`, `Σ`, `∫`). Never draw one vague stub arrow between text columns.
5. **Zero AI-Generated Clip-Art**: Never insert `image-generator` icons, robots, cameras, or cartoon animals inside a schematic. Draw optical/geometric concepts as crisp `0.9px` mathematical SVG vectors (angles, axes, dashed occluded arcs, dimension ticks), and embed **only real captured data** (sensor frames, depth/mask tensors, framebuffer screenshots) or mathematically plotted tensors.
6. **Opaque White Wire-Label Cutouts**: Always use `label_pill()` (opaque `#FFFFFF` background rectangle behind text, matching TikZ `node[fill=white]`). Never rely on blurry SVG `paint-order: stroke` text halos over lines.
7. **Mandatory Desensitization of Real Captures**: Before embedding any real screenshot or frame, pixel-redact private IPs (`100.x`, `10.x`, `172.16.x`, RFC1918 LAN addresses), hostnames, API keys, or usernames using `redact_rect_pil()`.

## Workflow

### Step 1: Plan Sub-Panels & Routing Corridors
Read [aesthetic_and_layout.md](./references/aesthetic_and_layout.md) for standard canvas grids (`1640×980` two-panel `(a)+(b)` systems figure, `1520×620` single-panel pipeline, color/font pairings, and hand-coded geometry recipes).
- Reserve **24–36 px** horizontal gutters between `(a)` and `(b)` and for bottom hardware DMA buses.
- Reserve **20–28 px** vertical routing corridors between dashed hardware/process swimlanes so vertical bypass wires never hug block borders.

### Step 2: Prepare Authentic Insets (Optional)
If embedding real frames, feature/depth maps, or live UI screenshots:
- Crop tightly with pure `PIL` (`Image.open(...).crop(...).resize(...)`), using `Image.NEAREST` for coarse tensor grids (e.g., `32×18` depth) so discrete grid structure stays honest.
- Redact sensitive HUD regions in-place with `redact_rect_pil()` from [tikz_svg.py](./scripts/tikz_svg.py) before passing the path to `canvas.embed_image(...)`.

### Step 3: Write the Schematic Script Using `tikz_svg.py`
Import the zero-dependency stdlib engine using portable skill-path discovery (see [minimal_pipeline_demo.py](./examples/minimal_pipeline_demo.py), [heterog_edge_system_zh.py](./examples/heterog_edge_system_zh.py), and [cvpr_vision_pipeline_en.py](./examples/cvpr_vision_pipeline_en.py)):

```python
import sys
from pathlib import Path

for p in (
    Path(".agents/skills/tikz-paper-diagram/scripts"),
    Path.home() / ".gemini/config/skills/tikz-paper-diagram/scripts",
    Path.home() / ".claude/skills/tikz-paper-diagram/scripts",
    Path.home() / ".codex/skills/tikz-paper-diagram/scripts",
):
    if p.is_dir():
        sys.path.insert(0, str(p))
        break

from tikz_svg import TikzCanvas, PALETTE, FONTS, redact_rect_pil
```

Key primitives on `TikzCanvas`:
- `zone_box(x, y, w, h, title, ...)` — dashed domain/hardware swimlane with exact white title cutout.
- `rect_node(x, y, w, h, lines, ...)` — sharp-cornered block returning `NodeBox` (`.N`, `.S`, `.E`, `.W`, `.pin(side, t)`).
- `trapezoid_pyramid(x, y, w, h_in, h_out, title, sub, stages=3, ...)` — tapered CNN/ViT encoder pyramid.
- `tensor_stack(x, y, w, slice_h, heads, ...)` — 3D stacked multi-head tensor slices.
- `dataset_stack(x, y, w, h, lines, ...)` — 3-sheet stacked dataset card.
- `cylinder_db(x, y, w, h, lines, ...)` — vector store / DB cylinder.
- `mux_splitter(x, y, w, title, sub, ports, ...)` — multi-channel DMA/bus splitter returning `{ch: (px, py)}`.
- `ipc_bus(x, y, w, h, label, vertical=True)` — process/pipe boundary bar (intentionally wire-crossable).
- `op_circle(cx, cy, r, sym, ...)` — circular math operator (`⊕`, `⊗`, `Σ`, `∫`).
- `ortho_wire(pts, color=..., sw=..., dash=..., arrow=True, start_dot=False, marker=...)` — sharp-arrowhead Manhattan wire.
- `label_pill(x, y, txt, ...)` — opaque cutout wire label.
- `embed_image(path_or_uri, x, y, w, h, caption=...)` — framed real-data thumbnail.
- `legend_bar(y, items, right_note=...)` & `figure_caption(y, text)` — hairline legend and bottom serif `\caption{}`.

### Step 4: Lint to Zero Warnings & Render `@2x` / PDF
Run your script with `PYTHONDONTWRITEBYTECODE=1` and call:
```python
warnings = canvas.render(
    svg_path="out.svg",
    png_path="out.png",   # 3280×1960 when canvas is 1640×980 at scale=2
    pdf_path="out.pdf",   # optional vector PDF for LaTeX \includegraphics
    scale=2,
)
for w in warnings:
    print("[LINT]", w)
```
Automatically uses headless Chrome/Chromium/Edge (recommended for exact CJK font shaping), with seamless fallback to `resvg` or `rsvg-convert`. Fix every `PROSE`, `BOUNDS`, `OVERLAP`, `LABEL_OVERLAP`, `LABEL_HIT_NODE`, and `WIRE_CROSS` warning before finishing.

### Step 5: Mandatory High-Res Visual Self-Audit
Always inspect the rendered PNG at high resolution and verify:
- Zero clipped CJK/ASCII glyphs in `zone_box` titles, `rect_node` walls, or `label_pill` masks.
- Zero crowded parallel wires or arrows entering from awkward corners.
- Consistent whitespace balance across all swimlanes.
- All real captures are redacted and free of any private IP, secret, or AI-generated illustration.

## Verify Engine Installation
Run the bundled demo script anytime to confirm the engine and renderer work cleanly:
```bash
PYTHONDONTWRITEBYTECODE=1 python3 ~/.gemini/config/skills/tikz-paper-diagram/examples/minimal_pipeline_demo.py --out /tmp/tikz_demo.png
```
Expect `lint warnings: 0` and a crisp `@2x` PNG output.
