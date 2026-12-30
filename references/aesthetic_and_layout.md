# Aesthetic, Layout & Geometry Recipes

Reference recipes for `tikz-paper-diagram`. Load only when designing a new schematic.

## 1. Typography & Flat Semantic Palette

| Role | Font Stack | Size Range | Purpose |
| :--- | :--- | :--- | :--- |
| Figure Headers & Caption | `FONTS["serif"]` (`Songti SC` / `Noto Serif` / `Times New Roman`) | `10.0–10.8 px` | Sub-figure `(a)`/`(b)` & bottom `\caption{}` |
| Node Titles | `FONTS["sans"]` (`PingFang SC` / `Noto Sans CJK` / `Helvetica`) | `8.6–10.2 px` | 2–6 word module names |
| Math Symbols | `FONTS["math"]` (`Times New Roman` italic) | `7.8–9.5 px` | Losses ($\mathcal{L}_{\text{crop}}$), angles ($\theta$), estimates ($\hat{Z}$) |
| Wire Shapes & Metrics | `FONTS["mono"]` (`Menlo` / `SF Mono` / `DejaVu Sans Mono`) | `7.0–8.2 px` | `[1,3,288,512]`, `0.01 ms`, `200 Hz`, `INT8` |

Limit node fills to **at most 4 domain semantics** per figure (`PALETTE`):
- **Offline / Frozen Teachers**: `offline_fill` `#F1F5F9`, stroke `#334155`
- **Accelerator / NPU / Model**: `tpu_fill` `#EFF6FF`, stroke `#1E3A8A`
- **SIMD / Assembly / Critical Fast Kernel**: `rvv_fill` `#FEF3C7`, stroke `#92400E`
- **Host Control / Runtime / Fusion**: `rust_fill` `#ECFDF5`, stroke `#166534`
- **Hardware DMA / Zero-Copy Path**: `dma_fill` `#FFFBEB`, wire `#B45309` (`sw=1.4–1.7`)
- **Distillation / Offline Deploy Wires**: `#1E40AF`, `dash="3,2.5"` or `"4,3"`

## 2. Standard Coordinate Grids

### Template A: Two-Panel Systems + ML Paper Figure (`1640 × 980`)
- **Panel `(a)` Offline Training / Control (`x=24..1616, y=22..234`)**
  - Two side-by-side distillation sub-graphs split by a vertical hairline (`x=726`).
  - Teachers stacked vertically above/below the student feed arrow; dashed blue loss arrows into student trapezoid; compile block (`INT8`) at right edge.
- **Deployment Wire Gutter (`y=234..270`)**
  - Clean `36 px` corridor carrying dashed deployment wires down to the exact runtime engines in `(b)`.
- **Panel `(b)` On-Device / Runtime Pipeline (`x=24..1616, y=270..916`)**
  - 4 dashed vertical hardware swimlanes separated by `22–28 px` vertical corridors:
    1. `x=36..362` (Sensor / Ingress / DMA)
    2. `x=384..768` (NPU / Compute Engines / Tensor Heads)
    3. `x=774..790` (`ipc_bus` vertical process boundary bar)
    4. `x=796..1216` (Fusion / State / Control Plane)
    5. `x=1238..1604` (Rendering / Output / Egress)
  - Dedicated **top bypass lane** (`y=302..312`) for dense mask/feature skip connections.
  - Dedicated **bottom DMA bus** (`y=886..896`) for zero-CPU hardware display/bypass paths.
- **Legend & Caption (`y=928..972`)**
  - Hairline rule at `y=928`, inline legend key at `y=944`, serif `\caption{}` centered at `y=966`.

### Template B: Single-Panel Pipeline (`1520 × 620`)
- Outer dashed frame `x=24..1496, y=24..548`.
- 4 swimlanes (`340 px` wide, `26 px` corridors), `legend_bar(572)`, `figure_caption(598)`.

### Template C: Compiler / Protocol Stack (`1280 × 760`)
- Horizontal tiers (`h=110..130 px`, `28 px` vertical wire gutters) with vertical downward lowering arrows and side-channel ABI/metadata specifications.

## 3. Hand-Coded SVG Geometry Recipes (No AI Art)

### Pinhole Camera + Gravity Pitch $\theta$ + Ground 3D Ellipse (with Occluded Back Arc)
```python
ox, oy, floor_y, target_cx = 100, 120, 182, 210
# Floor line + technical hatch ticks
canvas.add_raw(f'<line x1="80" y1="{floor_y}" x2="260" y2="{floor_y}" stroke="#111827" stroke-width="1.0"/>')
for hx in range(84, 256, 10):
    canvas.add_raw(f'<line x1="{hx}" y1="{floor_y}" x2="{hx-4}" y2="{floor_y+5}" stroke="#94A3B8" stroke-width="0.7"/>')
# Pinhole wedge + gravity vector
canvas.add_raw(f'<polygon points="{ox},{oy} {ox-10},{oy-6} {ox-10},{oy+6}" fill="#E2E8F0" stroke="#111827" stroke-width="0.9"/>')
canvas.add_raw(f'<line x1="{ox}" y1="{oy}" x2="{ox}" y2="{oy+32}" stroke="#B45309" stroke-width="0.9" marker-end="url(#arr-dma-s)"/>')
# Back half dashed (occluded), front half solid (visible)
canvas.add_raw(f'<path d="M {target_cx-30} {floor_y} A 30 8.5 0 0 1 {target_cx+30} {floor_y}" fill="none" stroke="#166534" stroke-width="1.05" stroke-dasharray="3,2"/>')
canvas.add_raw(f'<path d="M {target_cx-30} {floor_y} A 30 8.5 0 0 0 {target_cx+30} {floor_y}" fill="none" stroke="#166534" stroke-width="1.35"/>')
```

### Dimension Line (Metric Height / Latency Bracket)
Draw a vertical hairline with crisp `6 px` horizontal end-ticks and place the mono value (`24.0 cm` / `16.5 cm`) directly above or beside it — zero cartoons needed.

### Zero-Copy / Memory Ring Buffer Strip
Represent `N` ring slots as adjacent raw `<rect>` cells sharing `1px` borders, shading active producer/consumer indices in `#FEF3C7` / `#EFF6FF` and pointing `paddr` arrows directly to the slot edge.

## 4. Redacting Private HUD Pixels Before Embedding

```python
from PIL import Image
from tikz_svg import redact_rect_pil

img = Image.open("live_fb0.png")
clean = redact_rect_pil(img, box=(175, 22, 278, 32), replacement_text="TS-VPN", bg_sample_xy=(10, 26), scale=1)
clean.save("live_fb0_redacted.png")
```

Verify the saved redacted image visually before embedding it into the SVG.

## 5. Final Quality Checklist
- [ ] Pure `#FFFFFF` canvas — no dark mode cards, no CSS gradients, no shadows.
- [ ] `canvas.lint()` returns `0` warnings (`PROSE`, `BOUNDS`, `OVERLAP`, `LABEL_*`, `WIRE_CROSS`).
- [ ] Sub-figure labels `(a)`, `(b)` and bottom `图 1` / `Fig. 1` use serif typography.
- [ ] Zero AI-generated illustrations or clip-art icons.
- [ ] Visual inspection of `@2x` PNG confirms crisp CJK/English text and zero wire collisions.
