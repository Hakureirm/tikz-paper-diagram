#!/usr/bin/env python3
"""Zero-dependency pure-stdlib SVG schematic engine in authentic LaTeX-TikZ / Adobe Illustrator
CVPR/OSDI systems-paper style, with built-in geometric overlap & wire-crossing linter and
cross-platform rasterization (headless Chrome/Chromium/Edge, resvg, or rsvg-convert).

CLI:
    python3 scripts/tikz_svg.py render input.svg -o output.png [--pdf output.pdf] [--scale 2]
"""
from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

FONTS = {
    "serif": '"Songti SC", "STSong", "Noto Serif CJK SC", "Noto Serif", "Times New Roman", serif',
    "sans": '"PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Helvetica Neue", Arial, sans-serif',
    "math": '"Times New Roman", Georgia, "STIX Two Math", "DejaVu Serif", serif',
    "mono": '"Menlo", "SF Mono", "JetBrains Mono", "DejaVu Sans Mono", monospace',
}

PALETTE = {
    "ink": "#111827",
    "slate": "#475569",
    "muted": "#64748B",
    "hairline": "#CBD5E1",
    "white": "#FFFFFF",
    "dash": "#64748B",
    # Restrained semantic flat fill / stroke pairs (TikZ academic domains)
    "offline_fill": "#F1F5F9",
    "offline_stroke": "#334155",
    "tpu_fill": "#EFF6FF",
    "tpu_stroke": "#1E3A8A",
    "tpu_lip": "#DBEAFE",
    "tpu_side": "#BFDBFE",
    "rvv_fill": "#FEF3C7",
    "rvv_stroke": "#92400E",
    "rust_fill": "#ECFDF5",
    "rust_stroke": "#166534",
    "rust_top": "#DCFCE7",
    "dma_fill": "#FFFBEB",
    "dma_stroke": "#B45309",
    # Wire semantic colors
    "wire_dma": "#B45309",
    "wire_dist": "#1E40AF",
    "wire_ctrl": "#334155",
    "wire_green": "#166534",
}

_CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "msedge",
)

# 5x7 crisp bitmap font for optional pixel-level redaction on captured HUD screenshots
_FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "01010", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}


def estimate_text_width(
    txt: str,
    size: float,
    weight: str = "400",
    family: str = "",
) -> float:
    """Estimate rendered pixel width for mixed CJK/ASCII/monospace/math SVG labels."""
    is_mono = any(k in family for k in ("Menlo", "Mono", "JetBrains", "Courier"))
    w = 0.0
    for ch in txt:
        cp = ord(ch)
        if cp > 127:
            w += size * (0.76 if ch in "·×⊕⊗≤≥≠→←−±µ°θφωτΔαβγ" else 1.04)
        elif is_mono:
            w += size * (0.45 if ch == " " else 0.62)
        elif ch in "ijl.,:;|!()[] ":
            w += size * 0.38
        elif ch.isupper() or ch in "+=*/#%&@MW":
            w += size * 0.68
        else:
            w += size * 0.57
    try:
        wt = int(weight)
    except ValueError:
        wt = 700 if weight in ("bold", "bolder") else 400
    if wt >= 600:
        w *= 1.08
    return w


def find_chrome() -> str | None:
    """Locate a local Chrome/Chromium/Edge executable, or None if unavailable."""
    for cand in _CHROME_CANDIDATES:
        p = Path(cand)
        if p.is_file():
            return str(p)
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    return None


def rasterize_svg_file(
    svg_path: str | Path,
    png_path: str | Path | None = None,
    pdf_path: str | Path | None = None,
    width: int | None = None,
    height: int | None = None,
    scale: int = 2,
    bg: str = "#FFFFFF",
    html_path: str | Path | None = None,
) -> str:
    """Rasterize an SVG file using headless Chrome/Chromium, falling back to resvg / rsvg-convert."""
    svg_p = Path(svg_path)
    chrome = find_chrome()
    if chrome:
        svg_str = svg_p.read_text(encoding="utf-8")
        if width is None or height is None:
            import re

            mw = re.search(r'viewBox="[^"]*?\s+([\d.]+)\s+([\d.]+)"', svg_str)
            if mw:
                width = width or int(float(mw.group(1)))
                height = height or int(float(mw.group(2)))
        w = width or 1640
        h = height or 980
        target_html = Path(html_path) if html_path else Path(png_path or pdf_path or svg_p).with_suffix(".render.html")
        target_html.parent.mkdir(parents=True, exist_ok=True)
        doc = (
            f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"/>'
            f'<style>@page{{size:{w}px {h}px;margin:0;}}'
            f'html,body{{margin:0;padding:0;width:{w}px;height:{h}px;'
            f'background:{bg};overflow:hidden;}}'
            f'svg{{display:block;width:{w}px;height:{h}px;}}</style>'
            f'</head><body>{svg_str}</body></html>'
        )
        target_html.write_text(doc, encoding="utf-8")
        try:
            if png_path:
                out_png = Path(png_path)
                out_png.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [
                        chrome,
                        "--headless=new",
                        "--disable-gpu",
                        "--no-sandbox",
                        "--hide-scrollbars",
                        f"--window-size={w},{h}",
                        f"--force-device-scale-factor={scale}",
                        f"--screenshot={out_png}",
                        target_html.as_uri(),
                    ],
                    check=True,
                )
            if pdf_path:
                out_pdf = Path(pdf_path)
                out_pdf.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [
                        chrome,
                        "--headless=new",
                        "--disable-gpu",
                        "--no-sandbox",
                        "--no-pdf-header-footer",
                        f"--print-to-pdf={out_pdf}",
                        target_html.as_uri(),
                    ],
                    check=True,
                )
        finally:
            if html_path is None and target_html.exists():
                target_html.unlink()
        return f"chrome:{chrome}"

    resvg = shutil.which("resvg")
    if resvg and png_path and not pdf_path:
        out_png = Path(png_path)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([resvg, "-z", str(scale), str(svg_p), str(out_png)], check=True)
        return f"resvg:{resvg}"

    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        if png_path:
            out_png = Path(png_path)
            out_png.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [rsvg, "-z", str(scale), "-b", bg, str(svg_p), "-o", str(out_png)],
                check=True,
            )
        if pdf_path:
            out_pdf = Path(pdf_path)
            out_pdf.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [rsvg, "-f", "pdf", "-b", bg, str(svg_p), "-o", str(out_pdf)],
                check=True,
            )
        return f"rsvg-convert:{rsvg}"

    if resvg and pdf_path:
        raise RuntimeError(
            "Found resvg (PNG only) but PDF export requires headless Chrome/Chromium or rsvg-convert."
        )

    raise FileNotFoundError(
        "No SVG renderer found. Install Google Chrome / Chromium (recommended for exact CJK + "
        "HTML font shaping), resvg, or librsvg (rsvg-convert)."
    )


def redact_rect_pil(
    image,
    box: tuple[int, int, int, int],
    replacement_text: str = "REDACTED",
    bg_sample_xy: tuple[int, int] = (4, 4),
    fg_color: tuple[int, int, int] = (49, 211, 156),
    scale: int = 1,
):
    """Overwrite a private IP/token pixel box on a PIL Image using a crisp 5x7 bitmap font."""
    from PIL import ImageDraw  # optional import only when redacting raster captures

    out = image.copy().convert("RGB")
    bg = out.getpixel(bg_sample_xy)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(out).rectangle([x0, y0, x1, y1], fill=bg)
    px = out.load()
    w, h = out.size
    cx = x0 + 2
    cy = y0 + max(0, ((y1 - y0 + 1) - 7 * scale) // 2)
    for ch in replacement_text.upper():
        glyph = _FONT_5X7.get(ch)
        if glyph:
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "1":
                        for dy in range(scale):
                            for dx in range(scale):
                                xx, yy = cx + c * scale + dx, cy + r * scale + dy
                                if 0 <= xx < w and 0 <= yy < h:
                                    px[xx, yy] = fg_color
        cx += 6 * scale
    return out


def _data_uri(path_or_uri: str | Path) -> str:
    s = str(path_or_uri)
    if s.startswith("data:"):
        return s
    p = Path(s)
    mime, _ = mimetypes.guess_type(p.name)
    mime = mime or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")


@dataclass(frozen=True)
class NodeBox:
    """Bounding box with orthogonal port anchor helpers."""

    node_id: str
    x: float
    y: float
    w: float
    h: float
    kind: str = "node"

    @property
    def cx(self) -> float:
        return self.x + self.w * 0.5

    @property
    def cy(self) -> float:
        return self.y + self.h * 0.5

    @property
    def N(self) -> tuple[float, float]:
        return (self.cx, self.y)

    @property
    def S(self) -> tuple[float, float]:
        return (self.cx, self.y + self.h)

    @property
    def E(self) -> tuple[float, float]:
        return (self.x + self.w, self.cy)

    @property
    def W(self) -> tuple[float, float]:
        return (self.x, self.cy)

    def pin(self, side: str, t: float = 0.5) -> tuple[float, float]:
        """Return fractional port coordinate along N/S/E/W edge (t in [0, 1])."""
        if side == "N":
            return (self.x + self.w * t, self.y)
        if side == "S":
            return (self.x + self.w * t, self.y + self.h)
        if side == "E":
            return (self.x + self.w, self.y + self.h * t)
        if side == "W":
            return (self.x, self.y + self.h * t)
        raise ValueError(f"Unknown side {side!r}; expected 'N', 'S', 'E', or 'W'.")


def _rect_overlap(a: NodeBox, b: NodeBox, tol: float = 1.0) -> bool:
    ix0 = max(a.x, b.x)
    iy0 = max(a.y, b.y)
    ix1 = min(a.x + a.w, b.x + b.w)
    iy1 = min(a.y + a.h, b.y + b.h)
    return (ix1 - ix0) > tol and (iy1 - iy0) > tol


def _seg_hits_box(
    p0: tuple[float, float],
    p1: tuple[float, float],
    box: NodeBox,
    inset: float = 2.0,
) -> bool:
    x0, y0 = p0
    x1, y1 = p1
    bx0 = box.x + inset
    by0 = box.y + inset
    bx1 = box.x + box.w - inset
    by1 = box.y + box.h - inset
    if bx1 <= bx0 or by1 <= by0:
        return False
    if abs(y0 - y1) < 1e-3:
        if by0 < y0 < by1:
            sx0, sx1 = min(x0, x1), max(x0, x1)
            return min(sx1, bx1) - max(sx0, bx0) > 1.0
        return False
    if abs(x0 - x1) < 1e-3:
        if bx0 < x0 < bx1:
            sy0, sy1 = min(y0, y1), max(y0, y1)
            return min(sy1, by1) - max(sy0, by0) > 1.0
        return False
    return False


class TikzCanvas:
    """Coordinate-engineered pure SVG builder with TikZ aesthetics & geometry linting."""

    def __init__(self, width: int = 1640, height: int = 980, bg: str = "#FFFFFF"):
        self.width = width
        self.height = height
        self.bg = bg
        self._elems: list[str] = []
        self._obstacles: list[NodeBox] = []
        self._labels: list[NodeBox] = []
        self._wires: list[tuple[list[tuple[float, float]], set[str]]] = []
        self._prose_warnings: list[str] = []
        self._seq = 0
        self._emit_preamble()

    def _next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}_{self._seq}"

    def add_raw(self, svg_fragment: str) -> None:
        self._elems.append(svg_fragment)

    def _emit_preamble(self) -> None:
        p = PALETTE
        self._elems.append(
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.width}" height="{self.height}" viewBox="0 0 {self.width} {self.height}">'
        )
        self._elems.append(f"""<defs>
  <marker id="arr-k" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="6.2" markerHeight="4.8" orient="auto">
    <path d="M 0,0.4 L 7.6,3 L 0,5.6 z" fill="{p['ink']}"/>
  </marker>
  <marker id="arr-k-s" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="5.0" markerHeight="4.0" orient="auto">
    <path d="M 0,0.5 L 7.6,3 L 0,5.5 z" fill="{p['ink']}"/>
  </marker>
  <marker id="arr-dma" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="6.5" markerHeight="5.0" orient="auto">
    <path d="M 0,0.4 L 7.6,3 L 0,5.6 z" fill="{p['wire_dma']}"/>
  </marker>
  <marker id="arr-dma-s" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="5.0" markerHeight="4.0" orient="auto">
    <path d="M 0,0.5 L 7.6,3 L 0,5.5 z" fill="{p['wire_dma']}"/>
  </marker>
  <marker id="arr-blue" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="6.2" markerHeight="4.8" orient="auto">
    <path d="M 0,0.4 L 7.6,3 L 0,5.6 z" fill="{p['wire_dist']}"/>
  </marker>
  <marker id="arr-green" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="6.0" markerHeight="4.6" orient="auto">
    <path d="M 0,0.4 L 7.6,3 L 0,5.6 z" fill="{p['wire_green']}"/>
  </marker>
  <marker id="arr-ctrl" viewBox="0 0 8 6" refX="7.2" refY="3" markerWidth="5.6" markerHeight="4.4" orient="auto">
    <path d="M 0,0.4 L 7.6,3 L 0,5.6 z" fill="{p['wire_ctrl']}"/>
  </marker>
</defs>""")
        self._elems.append(f'<rect x="0" y="0" width="{self.width}" height="{self.height}" fill="{self.bg}"/>')

    def text(
        self,
        x: float,
        y: float,
        txt: str,
        size: float = 10.5,
        fill: str | None = None,
        anchor: str = "middle",
        weight: str = "400",
        family: str | None = None,
        style: str = "normal",
        baseline: str = "auto",
    ) -> None:
        fill = fill or PALETTE["ink"]
        family = family or FONTS["sans"]
        extra = f' dominant-baseline="{baseline}"' if baseline != "auto" else ""
        self._elems.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family=\'{family}\' '
            f'font-size="{size}" font-weight="{weight}" font-style="{style}" '
            f'fill="{fill}" text-anchor="{anchor}"{extra}>{html.escape(txt)}</text>'
        )

    def zone_box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        color: str | None = None,
        bg: str = "none",
        sw: float = 0.9,
        dash: str = "5,3",
        title_fill: str | None = None,
        title_size: float = 10.0,
    ) -> NodeBox:
        """Dashed domain/hardware swimlane with exact TikZ white title cutout on top edge."""
        color = color or PALETTE["dash"]
        title_fill = title_fill or PALETTE["slate"]
        self._elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="0" fill="{bg}" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{dash}"/>'
        )
        tw = estimate_text_width(title, title_size, weight="600", family=FONTS["sans"]) + 24.0
        if len(title) > 38:
            tw += max(26.0, len(title) * 0.45)
        # Guarantee trailing `)` / bold ASCII never overlaps top dashed border
        if ")" in title and len(title) > 55:
            tw += 30.0
        self._elems.append(
            f'<rect x="{x+10:.1f}" y="{y-8.5:.1f}" width="{tw:.1f}" height="15.5" fill="{self.bg}"/>'
        )
        self.text(
            x + 17.0,
            y - 0.8,
            title,
            size=title_size,
            fill=title_fill,
            anchor="start",
            weight="600",
            family=FONTS["sans"],
            baseline="central",
        )
        return NodeBox(self._next_id("zone"), x, y, w, h, kind="zone")

    def rect_node(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        lines: Sequence[str],
        node_id: str | None = None,
        fill: str | None = None,
        stroke: str | None = None,
        sw: float = 1.1,
        rx: float = 1.2,
        dash: str | None = None,
        text_color: str | None = None,
        title_size: float = 10.0,
        sub_size: float = 8.0,
        sub_family: str | None = None,
    ) -> NodeBox:
        """Sharp-cornered technical block holding 1–3 concise lines (enforces text diet)."""
        nid = node_id or self._next_id(lines[0][:10] if lines else "rect")
        fill = fill or PALETTE["white"]
        stroke = stroke or PALETTE["ink"]
        text_color = text_color or PALETTE["ink"]
        sub_family = sub_family or FONTS["mono"]
        if len(lines) > 3:
            self._prose_warnings.append(f"PROSE: node '{nid}' has {len(lines)} lines (>3 max for schematic nodes)")
        for idx, line in enumerate(lines):
            if len(line) > 30:
                self._prose_warnings.append(
                    f"PROSE: node '{nid}' line {idx+1} has {len(line)} chars (>30): {line!r}"
                )
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self._elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>'
        )
        cx, cy = x + w * 0.5, y + h * 0.5
        if len(lines) == 1:
            self.text(cx, cy + 0.3, lines[0], size=title_size, fill=text_color, weight="600", baseline="central")
        elif len(lines) == 2:
            self.text(cx, cy - 6.0, lines[0], size=title_size, fill=text_color, weight="600", baseline="central")
            self.text(cx, cy + 7.2, lines[1], size=sub_size, fill=PALETTE["slate"], family=sub_family, baseline="central")
        elif len(lines) >= 3:
            self.text(cx, cy - 11.8, lines[0], size=title_size, fill=text_color, weight="600", baseline="central")
            self.text(cx, cy + 1.0, lines[1], size=sub_size, fill=PALETTE["slate"], family=sub_family, baseline="central")
            self.text(
                cx,
                cy + 12.6,
                lines[2],
                size=max(6.8, sub_size - 0.3),
                fill=PALETTE["muted"],
                family=FONTS["sans"],
                baseline="central",
            )
        box = NodeBox(nid, x, y, w, h)
        self._obstacles.append(box)
        return box

    def trapezoid_pyramid(
        self,
        x: float,
        y: float,
        w: float,
        h_in: float,
        h_out: float,
        title: str | None = None,
        sub: str | None = None,
        stages: int = 3,
        fill: str | None = None,
        stroke: str | None = None,
        sw: float = 1.15,
        node_id: str | None = None,
    ) -> NodeBox:
        """Tapered CNN/ViT encoder pyramid with vertical feature-stage dividers."""
        fill = fill or PALETTE["tpu_fill"]
        stroke = stroke or PALETTE["tpu_stroke"]
        nid = node_id or self._next_id(title or "pyr")
        cy = y + h_in * 0.5
        y_l0, y_l1 = cy - h_in * 0.5, cy + h_in * 0.5
        y_r0, y_r1 = cy - h_out * 0.5, cy + h_out * 0.5
        pts = f"{x:.1f},{y_l0:.1f} {x+w:.1f},{y_r0:.1f} {x+w:.1f},{y_r1:.1f} {x:.1f},{y_l1:.1f}"
        self._elems.append(
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="miter"/>'
        )
        for i in range(1, stages):
            t = i / stages
            xx = x + w * t
            yt = y_l0 + (y_r0 - y_l0) * t
            yb = y_l1 + (y_r1 - y_l1) * t
            self._elems.append(
                f'<line x1="{xx:.1f}" y1="{yt:.1f}" x2="{xx:.1f}" y2="{yb:.1f}" '
                f'stroke="{stroke}" stroke-width="0.65" stroke-opacity="0.55"/>'
            )
        tx = x + w * 0.48
        if title and sub:
            self.text(tx, cy - 6.0, title, size=9.6, fill=PALETTE["ink"], weight="600", baseline="central")
            self.text(tx, cy + 7.0, sub, size=8.0, fill=PALETTE["slate"], family=FONTS["mono"], baseline="central")
        elif title:
            self.text(tx, cy, title, size=9.6, fill=PALETTE["ink"], weight="600", baseline="central")
        box = NodeBox(nid, x, y, w, h_in)
        self._obstacles.append(box)
        return box

    def dataset_stack(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        lines: Sequence[str],
        sheets: int = 3,
        fill: str | None = None,
        stroke: str | None = None,
        node_id: str | None = None,
    ) -> NodeBox:
        """Classic multi-sheet stacked corpus/dataset icon."""
        fill = fill or PALETTE["offline_fill"]
        stroke = stroke or PALETTE["offline_stroke"]
        for i in range(sheets - 1, 0, -1):
            off = i * 4.0
            self._elems.append(
                f'<rect x="{x+off:.1f}" y="{y-off:.1f}" width="{w:.1f}" height="{h:.1f}" '
                f'rx="0.8" fill="{self.bg}" stroke="{stroke}" stroke-width="0.9"/>'
            )
        return self.rect_node(
            x, y, w, h, lines, node_id=node_id, fill=fill, stroke=stroke, sw=1.1, rx=0.8, title_size=9.5, sub_size=7.9
        )

    def cylinder_db(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        lines: Sequence[str],
        fill: str | None = None,
        top_fill: str | None = None,
        stroke: str | None = None,
        node_id: str | None = None,
    ) -> NodeBox:
        """Compact storage cylinder for vector galleries, KV stores, or databases."""
        fill = fill or PALETTE["rust_fill"]
        top_fill = top_fill or PALETTE["rust_top"]
        stroke = stroke or PALETTE["rust_stroke"]
        nid = node_id or self._next_id(lines[0] if lines else "db")
        ry = min(7.0, h * 0.14)
        self._elems.append(
            f'<path d="M {x:.1f} {y+ry:.1f} L {x:.1f} {y+h-ry:.1f} '
            f'A {w/2:.1f} {ry:.1f} 0 0 0 {x+w:.1f} {y+h-ry:.1f} '
            f'L {x+w:.1f} {y+ry:.1f} Z" fill="{fill}" stroke="{stroke}" stroke-width="1.05"/>'
        )
        self._elems.append(
            f'<ellipse cx="{x+w/2:.1f}" cy="{y+ry:.1f}" rx="{w/2:.1f}" ry="{ry:.1f}" '
            f'fill="{top_fill}" stroke="{stroke}" stroke-width="1.05"/>'
        )
        self.text(x + w * 0.5, y + h * 0.5 - 2.0, lines[0], size=9.2, weight="600", baseline="central")
        if len(lines) > 1:
            self.text(
                x + w * 0.5,
                y + h * 0.5 + 9.5,
                lines[1],
                size=7.8,
                fill=PALETTE["slate"],
                family=FONTS["mono"],
                baseline="central",
            )
        box = NodeBox(nid, x, y, w, h)
        self._obstacles.append(box)
        return box

    def mux_splitter(
        self,
        x: float,
        y: float,
        w: float,
        title: str,
        sub: str,
        ports: Sequence[tuple[str, str, str]],
        fill: str | None = None,
        stroke: str | None = None,
        title_fill: str | None = None,
        row_h: float = 30.0,
        row_gap: float = 18.0,
        node_id: str | None = None,
    ) -> tuple[NodeBox, dict[str, tuple[float, float]]]:
        """Multi-channel hardware DMA / bus splitter returning exact right-side pin coordinates."""
        fill = fill or PALETTE["dma_fill"]
        stroke = stroke or PALETTE["dma_stroke"]
        title_fill = title_fill or PALETTE["rvv_stroke"]
        nid = node_id or self._next_id(title)
        header_h = 38.0
        total_h = header_h + len(ports) * row_h + max(0, len(ports) - 1) * row_gap + 14.0
        self._elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{total_h:.1f}" '
            f'rx="1.2" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
        )
        self.text(x + w * 0.5, y + 17.0, title, size=10.0, fill=title_fill, weight="700", baseline="central")
        self.text(x + w * 0.5, y + 30.0, sub, size=8.1, fill=PALETTE["slate"], baseline="central")
        pins: dict[str, tuple[float, float]] = {}
        cy = y + header_h + 4.0
        for ch, fmt, note in ports:
            self._elems.append(
                f'<rect x="{x+8:.1f}" y="{cy:.1f}" width="{w-16:.1f}" height="{row_h:.1f}" '
                f'fill="{self.bg}" stroke="{stroke}" stroke-width="0.8"/>'
            )
            self.text(
                x + 14.0,
                cy + row_h * 0.34,
                ch,
                size=8.2,
                fill=title_fill,
                anchor="start",
                weight="700",
                family=FONTS["mono"],
                baseline="central",
            )
            self.text(
                x + w - 14.0,
                cy + row_h * 0.34,
                fmt,
                size=7.0,
                fill=PALETTE["slate"],
                anchor="end",
                family=FONTS["mono"],
                baseline="central",
            )
            self.text(x + w * 0.5, cy + row_h * 0.74, note, size=7.2, fill=PALETTE["muted"], baseline="central")
            py = cy + row_h * 0.5
            self._elems.append(f'<circle cx="{x+w:.1f}" cy="{py:.1f}" r="2.4" fill="{stroke}"/>')
            pins[ch] = (x + w, py)
            cy += row_h + row_gap
        box = NodeBox(nid, x, y, w, total_h)
        self._obstacles.append(box)
        return box, pins

    def tensor_stack(
        self,
        x: float,
        y: float,
        w: float,
        slice_h: float,
        heads: Sequence[tuple[str, str, str, str]],
        gap: float = 5.5,
        node_id: str | None = None,
    ) -> tuple[NodeBox, list[NodeBox]]:
        """3D stacked multi-head tensor slices returning overall box and per-slice boxes."""
        nid = node_id or self._next_id("tensors")
        slices: list[NodeBox] = []
        dy = 0.0
        for name, shape, fill, stroke in heads:
            self._elems.append(
                f'<polygon points="{x+3:.1f},{y+dy-3:.1f} {x+w+3:.1f},{y+dy-3:.1f} '
                f'{x+w:.1f},{y+dy:.1f} {x:.1f},{y+dy:.1f}" '
                f'fill="{PALETTE["tpu_lip"]}" stroke="{stroke}" stroke-width="0.65"/>'
            )
            self._elems.append(
                f'<polygon points="{x+w:.1f},{y+dy:.1f} {x+w+3:.1f},{y+dy-3:.1f} '
                f'{x+w+3:.1f},{y+dy+slice_h-3:.1f} {x+w:.1f},{y+dy+slice_h:.1f}" '
                f'fill="{PALETTE["tpu_side"]}" stroke="{stroke}" stroke-width="0.65"/>'
            )
            self._elems.append(
                f'<rect x="{x:.1f}" y="{y+dy:.1f}" width="{w:.1f}" height="{slice_h:.1f}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="0.85"/>'
            )
            self.text(
                x + 5.5,
                y + dy + slice_h * 0.5 + 0.3,
                name,
                size=8.2,
                fill=PALETTE["ink"],
                anchor="start",
                weight="600",
                family=FONTS["mono"],
                baseline="central",
            )
            self.text(
                x + w - 4.5,
                y + dy + slice_h * 0.5 + 0.3,
                shape,
                size=7.6,
                fill=PALETTE["slate"],
                anchor="end",
                family=FONTS["mono"],
                baseline="central",
            )
            slices.append(NodeBox(f"{nid}_{name}", x, y + dy, w, slice_h))
            dy += slice_h + gap
        total_h = dy - gap if heads else 0.0
        outer = NodeBox(nid, x, y - 3.0, w + 3.0, total_h + 3.0)
        self._obstacles.append(outer)
        return outer, slices

    def ipc_bus(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        vertical: bool = True,
        fill: str = "#E2E8F0",
        stroke: str = "#334155",
        font_size: float = 8.0,
    ) -> NodeBox:
        """Process boundary / binary IPC pipe / bus bar (intentionally crossable by data wires)."""
        self._elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="0.9"/>'
        )
        cx, cy = x + w * 0.5, y + h * 0.5
        if vertical:
            self._elems.append(
                f'<text transform="translate({cx:.1f},{cy:.1f}) rotate(-90)" '
                f'font-family=\'{FONTS["mono"]}\' font-size="{font_size}" font-weight="600" '
                f'fill="{PALETTE["ink"]}" text-anchor="middle" dominant-baseline="central">'
                f'{html.escape(label)}</text>'
            )
        else:
            self.text(cx, cy, label, size=font_size, fill=PALETTE["ink"], weight="600", family=FONTS["mono"], baseline="central")
        return NodeBox(self._next_id("bus"), x, y, w, h, kind="bus")

    def op_circle(
        self,
        cx: float,
        cy: float,
        r: float = 13.5,
        sym: str = "⊕",
        fill: str | None = None,
        stroke: str | None = None,
        sw: float = 1.15,
        sym_size: float = 13.5,
        node_id: str | None = None,
    ) -> NodeBox:
        """Circular math operator node (⊕, ⊗, Σ, ∫) returning N/S/E/W ports."""
        fill = fill or PALETTE["white"]
        stroke = stroke or PALETTE["ink"]
        nid = node_id or self._next_id(f"op_{sym}")
        self._elems.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )
        self.text(cx, cy + 0.5, sym, size=sym_size, fill=stroke, weight="700", family=FONTS["math"], baseline="central")
        box = NodeBox(nid, cx - r, cy - r, r * 2.0, r * 2.0, kind="op")
        self._obstacles.append(box)
        return box

    def ortho_wire(
        self,
        pts: Sequence[tuple[float, float]],
        color: str | None = None,
        sw: float = 1.05,
        dash: str | None = None,
        arrow: bool = True,
        start_dot: bool = False,
        marker: str = "arr-k",
        allow_cross: Iterable[str] = (),
    ) -> None:
        """Orthogonal Manhattan wire with optional dashed line, split dot, and sharp arrowhead."""
        color = color or PALETTE["ink"]
        d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker})"' if arrow else ""
        self._elems.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="miter"{da}{me}/>'
        )
        if start_dot and pts:
            self._elems.append(f'<circle cx="{pts[0][0]:.1f}" cy="{pts[0][1]:.1f}" r="2.2" fill="{color}"/>')
        self._wires.append((list(pts), set(allow_cross)))

    def label_pill(
        self,
        x: float,
        y: float,
        txt: str,
        size: float = 7.6,
        fill: str | None = None,
        family: str | None = None,
        weight: str = "400",
        anchor: str = "middle",
        style: str = "normal",
        pad_x: float = 3.5,
    ) -> NodeBox:
        """Opaque background cutout behind a wire label (replaces blurry SVG text halos)."""
        fill = fill or PALETTE["slate"]
        family = family or FONTS["mono"]
        cw = estimate_text_width(txt, size, weight=weight, family=family)
        rh = size + 3.4
        if anchor == "middle":
            rx = x - cw * 0.5 - pad_x
        elif anchor == "start":
            rx = x - pad_x
        else:
            rx = x - cw - pad_x
        self._elems.append(
            f'<rect x="{rx:.1f}" y="{y - rh*0.5:.1f}" width="{cw + 2*pad_x:.1f}" height="{rh:.1f}" fill="{self.bg}"/>'
        )
        self.text(
            x,
            y + 0.3,
            txt,
            size=size,
            fill=fill,
            anchor=anchor,
            weight=weight,
            family=family,
            style=style,
            baseline="central",
        )
        box = NodeBox(self._next_id(f"lbl_{txt[:8]}"), rx, y - rh * 0.5, cw + 2 * pad_x, rh, kind="label")
        self._labels.append(box)
        return box

    def embed_image(
        self,
        path_or_uri: str | Path,
        x: float,
        y: float,
        w: float,
        h: float,
        stroke: str | None = None,
        sw: float = 0.9,
        caption: str | None = None,
        cap_dy: float = 10.5,
        node_id: str | None = None,
    ) -> NodeBox:
        """Embed an authentic real captured frame/tensor/screenshot (NO AI clip-art!)."""
        stroke = stroke or PALETTE["ink"]
        uri = _data_uri(path_or_uri)
        nid = node_id or self._next_id("img")
        self._elems.append(
            f'<image x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'href="{uri}" xlink:href="{uri}" preserveAspectRatio="none"/>'
        )
        self._elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-width="{sw}"/>'
        )
        total_h = h
        if caption:
            self.text(x + w * 0.5, y + h + cap_dy, caption, size=7.8, fill=PALETTE["slate"], family=FONTS["mono"])
            total_h = h + cap_dy + 4.0
        box = NodeBox(nid, x, y, w, total_h, kind="img")
        self._obstacles.append(box)
        return box

    def legend_bar(
        self,
        y: float,
        items: Sequence[dict],
        right_note: str | None = None,
        margin_x: float = 24.0,
        font_size: float = 8.6,
    ) -> None:
        """Compact hairline rule + inline TikZ legend key."""
        self._elems.append(
            f'<line x1="{margin_x:.1f}" y1="{y-16:.1f}" x2="{self.width-margin_x:.1f}" y2="{y-16:.1f}" '
            f'stroke="{PALETTE["hairline"]}" stroke-width="0.8"/>'
        )
        lx = margin_x + 10.0
        for item in items:
            kind = item.get("type", "swatch")
            label = item["label"]
            if kind == "line":
                da = f' stroke-dasharray="{item["dash"]}"' if item.get("dash") else ""
                mk = item.get("marker", "arr-k-s")
                self._elems.append(
                    f'<line x1="{lx:.1f}" y1="{y:.1f}" x2="{lx+26:.1f}" y2="{y:.1f}" '
                    f'stroke="{item["color"]}" stroke-width="{item.get("sw", 1.1)}"{da} marker-end="url(#{mk})"/>'
                )
                tx = lx + 32.0
            else:
                self._elems.append(
                    f'<rect x="{lx:.1f}" y="{y-5:.1f}" width="18" height="10" '
                    f'fill="{item["fill"]}" stroke="{item["stroke"]}" stroke-width="0.9"/>'
                )
                tx = lx + 24.0
            self.text(tx, y + 0.5, label, size=font_size, fill=PALETTE["slate"], anchor="start", baseline="central")
            lx = tx + estimate_text_width(label, font_size, family=FONTS["sans"]) + 20.0
        if right_note:
            self.text(
                self.width - margin_x - 6.0,
                y + 0.5,
                right_note,
                size=font_size - 0.3,
                fill=PALETTE["muted"],
                anchor="end",
                baseline="central",
            )

    def figure_caption(self, y: float, text: str, size: float = 10.4) -> None:
        """Bottom academic serif LaTeX-style \\caption{} line."""
        self.text(
            self.width * 0.5,
            y,
            text,
            size=size,
            fill=PALETTE["ink"],
            weight="400",
            family=FONTS["serif"],
            baseline="central",
        )

    def lint(self) -> list[str]:
        """Static geometric & anti-AI-slop linter returning actionable warnings."""
        warnings: list[str] = list(self._prose_warnings)
        for box in self._obstacles + self._labels:
            if box.x < -0.5 or box.y < -0.5 or box.x + box.w > self.width + 0.5 or box.y + box.h > self.height + 0.5:
                warnings.append(
                    f"BOUNDS: '{box.node_id}' ({box.x:.1f},{box.y:.1f},{box.w:.1f}x{box.h:.1f}) exceeds "
                    f"{self.width}x{self.height}"
                )
        n = len(self._obstacles)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = self._obstacles[i], self._obstacles[j]
                if _rect_overlap(a, b, tol=1.5):
                    warnings.append(f"OVERLAP: '{a.node_id}' overlaps '{b.node_id}'")
        m = len(self._labels)
        for i in range(m):
            for j in range(i + 1, m):
                if _rect_overlap(self._labels[i], self._labels[j], tol=0.5):
                    warnings.append(
                        f"LABEL_OVERLAP: '{self._labels[i].node_id}' overlaps '{self._labels[j].node_id}'"
                    )
            lbl = self._labels[i]
            for obs in self._obstacles:
                if _rect_overlap(lbl, obs, tol=1.0):
                    warnings.append(f"LABEL_HIT_NODE: '{lbl.node_id}' touches '{obs.node_id}'")
        for pts, allowed in self._wires:
            for k in range(len(pts) - 1):
                p0, p1 = pts[k], pts[k + 1]
                for obs in self._obstacles:
                    if obs.node_id in allowed:
                        continue
                    if _seg_hits_box(p0, p1, obs, inset=3.0):
                        warnings.append(
                            f"WIRE_CROSS: segment ({p0[0]:.0f},{p0[1]:.0f})->({p1[0]:.0f},{p1[1]:.0f}) "
                            f"crosses '{obs.node_id}'"
                        )
        return warnings

    def to_svg(self) -> str:
        return "\n".join(self._elems) + "\n</svg>\n"

    def render(
        self,
        png_path: str | Path | None = None,
        svg_path: str | Path | None = None,
        pdf_path: str | Path | None = None,
        scale: int = 2,
        html_path: str | Path | None = None,
        run_lint: bool = True,
    ) -> list[str]:
        """Emit vector SVG and rasterize @2x/@3x Retina PNG (and optional PDF)."""
        warnings = self.lint() if run_lint else []
        svg_str = self.to_svg()
        tmp_svg: Path | None = None
        if svg_path:
            target_svg = Path(svg_path)
            target_svg.parent.mkdir(parents=True, exist_ok=True)
            target_svg.write_text(svg_str, encoding="utf-8")
        elif png_path or pdf_path:
            target_svg = Path(png_path or pdf_path).with_suffix(".tmp.svg")
            target_svg.parent.mkdir(parents=True, exist_ok=True)
            target_svg.write_text(svg_str, encoding="utf-8")
            tmp_svg = target_svg

        try:
            if png_path or pdf_path:
                rasterize_svg_file(
                    target_svg,
                    png_path=png_path,
                    pdf_path=pdf_path,
                    width=self.width,
                    height=self.height,
                    scale=scale,
                    bg=self.bg,
                    html_path=html_path,
                )
        finally:
            if tmp_svg and tmp_svg.exists():
                tmp_svg.unlink()

        return warnings


def _cli() -> None:
    parser = argparse.ArgumentParser(description="Render an SVG schematic to Retina PNG / vector PDF.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("render", help="Rasterize an existing SVG file")
    rp.add_argument("svg", type=Path, help="Input SVG file path")
    rp.add_argument("-o", "--out", type=Path, default=None, help="Output PNG path")
    rp.add_argument("--pdf", type=Path, default=None, help="Optional output PDF path")
    rp.add_argument("--scale", type=int, default=2, help="Device scale factor (default: 2)")
    rp.add_argument("--bg", type=str, default="#FFFFFF", help="Background color (default: #FFFFFF)")
    args = parser.parse_args()
    if args.cmd == "render":
        if not args.out and not args.pdf:
            parser.error("Provide -o <out.png> and/or --pdf <out.pdf>.")
        backend = rasterize_svg_file(args.svg, png_path=args.out, pdf_path=args.pdf, scale=args.scale, bg=args.bg)
        print(f"Rendered via {backend}")


if __name__ == "__main__":
    _cli()
