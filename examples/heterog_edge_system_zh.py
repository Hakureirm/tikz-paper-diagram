#!/usr/bin/env python3
"""Flagship Chinese systems-paper schematic (1640x980) built purely with Python stdlib + tikz_svg.py.

Demonstrates:
  - Panel (a): Offline multi-teacher distillation + MLIR INT8 quantization
  - Panel (b): Heterogeneous edge SoC zero-copy DMA / NPU / SIMD / sensor-fusion / occlusion AR
  - Pure-stdlib procedurally plotted depth heatmap & silhouette matte tensor PNG data URIs (no PIL)
  - Hand-coded SVG pinhole-camera, IMU gravity pitch, 3D ground ellipse, & height-bracket geometry
  - Strict lint() check returning 0 warnings
"""
from __future__ import annotations

import argparse
import base64
import math
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from tikz_svg import FONTS, PALETTE, TikzCanvas


def _png_data_uri(width: int, height: int, rgb_bytes: bytes) -> str:
    """Encode raw packed RGB bytes to a PNG data URI using only Python stdlib."""
    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    stride = width * 3
    raw = b"".join(b"\x00" + rgb_bytes[y * stride : (y + 1) * stride] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _lerp_stops(z: float, stops: list[tuple[float, int, int, int]]) -> tuple[int, int, int]:
    if z <= stops[0][0]:
        return stops[0][1:]
    if z >= stops[-1][0]:
        return stops[-1][1:]
    for i in range(len(stops) - 1):
        z0, r0, g0, b0 = stops[i]
        z1, r1, g1, b1 = stops[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return (
                int(round(r0 + (r1 - r0) * t)),
                int(round(g0 + (g1 - g0) * t)),
                int(round(b0 + (b1 - b0) * t)),
            )
    return stops[-1][1:]


def _synthetic_matte_and_depth() -> tuple[str, str]:
    """Generate clean mathematical foreground matte [64x36] and coarse depth grid [32x18] insets."""
    # Silhouette of a generic standing subject (ellipse torso + head + two legs)
    def matte_val(u: float, v: float) -> float:
        torso = math.exp(-(((u - 0.50) / 0.16) ** 2 + ((v - 0.58) / 0.22) ** 2) * 1.9)
        head = math.exp(-(((u - 0.58) / 0.085) ** 2 + ((v - 0.36) / 0.11) ** 2) * 2.4)
        leg_l = math.exp(-(((u - 0.43) / 0.042) ** 2 + ((v - 0.80) / 0.14) ** 2) * 3.0)
        leg_r = math.exp(-(((u - 0.55) / 0.042) ** 2 + ((v - 0.80) / 0.14) ** 2) * 3.0)
        return max(0.0, min(1.0, max(torso, head, leg_l, leg_r)))

    # 128x72 smooth visual of the 64x36 soft matte tensor
    mw, mh = 128, 72
    m_buf = bytearray(mw * mh * 3)
    for y in range(mh):
        v = y / (mh - 1)
        for x in range(mw):
            u = x / (mw - 1)
            fv = matte_val(u, v)
            r = 18.0 * (1.0 - fv) + 241.0 * fv
            g = 27.0 * (1.0 - fv) + 245.0 * fv
            b = 44.0 * (1.0 - fv) + 249.0 * fv
            band = max(0.0, 1.0 - abs(fv - 0.38) / 0.16)
            r = r * (1.0 - 0.62 * band) + 16.0 * (0.62 * band)
            g = g * (1.0 - 0.62 * band) + 185.0 * (0.62 * band)
            b = b * (1.0 - 0.62 * band) + 129.0 * (0.62 * band)
            i = (y * mw + x) * 3
            m_buf[i] = max(0, min(255, int(round(r))))
            m_buf[i + 1] = max(0, min(255, int(round(g))))
            m_buf[i + 2] = max(0, min(255, int(round(b))))

    # Nearest-neighbor upscaled 32x18 discrete depth grid (block size 4x4 => 128x72)
    stops = [
        (0.00, 240, 188, 76),
        (0.28, 92, 188, 138),
        (0.56, 40, 128, 148),
        (0.82, 50, 82, 132),
        (1.00, 28, 38, 78),
    ]
    dw, dh = 128, 72
    d_buf = bytearray(dw * dh * 3)
    for gy in range(18):
        v = (gy + 0.5) / 18.0
        z_bg = max(0.08, min(1.0, 1.0 - v * 0.84))
        for gx in range(32):
            u = (gx + 0.5) / 32.0
            fv = matte_val(u, v)
            z = max(0.0, min(1.0, z_bg * (1.0 - 0.72 * fv) + 0.15 * fv))
            r, g, b = _lerp_stops(z, stops)
            for dy in range(4):
                for dx in range(4):
                    i = ((gy * 4 + dy) * dw + (gx * 4 + dx)) * 3
                    d_buf[i] = r
                    d_buf[i + 1] = g
                    d_buf[i + 2] = b

    return _png_data_uri(mw, mh, bytes(m_buf)), _png_data_uri(dw, dh, bytes(d_buf))


def _draw_pinhole_and_height_plate(c: TikzCanvas, bx: float, by: float, bw: float, bh: float) -> None:
    """Hand-coded SVG geometric optics + IMU gravity pitch + metric height comparison."""
    ink = PALETTE["ink"]
    slate = PALETTE["slate"]
    tpu_s = PALETTE["tpu_stroke"]
    rvv_s = PALETTE["rvv_stroke"]
    rust_s = PALETTE["rust_stroke"]
    dma = PALETTE["wire_dma"]

    c.add_raw(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
              'fill="#FAFCFF" stroke="#94A3B8" stroke-width="0.85"/>')
    c.text(bx + bw * 0.27, by + 12.0, "几何测距与地面椭圆投影", size=8.6, fill=slate, weight="600")
    c.text(bx + bw * 0.76, by + 12.0, "平视高度先验 (|θ| ≤ 22°)", size=8.6, fill=slate, weight="600")
    div_x = bx + bw * 0.54
    c.add_raw(f'<line x1="{div_x:.1f}" y1="{by+18:.1f}" x2="{div_x:.1f}" y2="{by+bh-8:.1f}" '
              'stroke="#CBD5E1" stroke-width="0.8" stroke-dasharray="3,2"/>')

    # Left: pinhole optical center O, gravity g, pitch θ, ray to ground contact, 3D ellipse
    ox, oy = bx + 28, by + 44
    floor_y = by + 106
    c.add_raw(f'<line x1="{bx+14:.1f}" y1="{floor_y:.1f}" x2="{div_x-12:.1f}" y2="{floor_y:.1f}" '
              f'stroke="{ink}" stroke-width="1.0"/>')
    for hx in range(int(bx + 18), int(div_x - 14), 10):
        c.add_raw(f'<line x1="{hx}" y1="{floor_y:.1f}" x2="{hx-4}" y2="{floor_y+5:.1f}" '
                  'stroke="#94A3B8" stroke-width="0.7"/>')
    c.add_raw(f'<polygon points="{ox:.1f},{oy:.1f} {ox-10:.1f},{oy-6:.1f} {ox-10:.1f},{oy+6:.1f}" '
              f'fill="#E2E8F0" stroke="{ink}" stroke-width="0.9"/>')
    c.add_raw(f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="1.9" fill="{ink}"/>')
    c.text(ox - 2, oy - 11, "O", size=9.0, family=FONTS["math"], style="italic", weight="700")
    c.add_raw(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{ox:.1f}" y2="{oy+32:.1f}" '
              f'stroke="{dma}" stroke-width="0.9" marker-end="url(#arr-dma-s)"/>')
    c.text(ox - 8, oy + 26, "g", size=8.4, fill=dma, family=FONTS["math"], style="italic", weight="700")
    c.add_raw(f'<line x1="{ox-12:.1f}" y1="{oy:.1f}" x2="{ox-12:.1f}" y2="{floor_y:.1f}" '
              'stroke="#64748B" stroke-width="0.65" stroke-dasharray="2,2"/>')
    c.text(ox - 17, (oy + floor_y) * 0.5 + 12, "h", size=8.1, fill=slate, family=FONTS["math"], style="italic")

    c.add_raw(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{ox+66:.1f}" y2="{oy:.1f}" '
              'stroke="#94A3B8" stroke-width="0.75" stroke-dasharray="2,2"/>')
    c.add_raw(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{ox+78:.1f}" y2="{oy+28:.1f}" '
              f'stroke="{tpu_s}" stroke-width="0.85" stroke-dasharray="4,2"/>')
    c.add_raw(f'<path d="M {ox+30:.1f} {oy:.1f} A 30 30 0 0 1 {ox+28.2:.1f} {oy+10.1:.1f}" '
              f'fill="none" stroke="{tpu_s}" stroke-width="0.85"/>')
    c.text(ox + 38, oy + 9, "θ", size=9.0, fill=tpu_s, family=FONTS["math"], style="italic", weight="700")

    cx, cy = bx + 138, floor_y
    c.add_raw(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{cx:.1f}" y2="{cy-26:.1f}" '
              'stroke="#64748B" stroke-width="0.7" stroke-dasharray="2,2"/>')
    c.add_raw(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{cx:.1f}" y2="{cy:.1f}" '
              f'stroke="{ink}" stroke-width="1.05" marker-end="url(#arr-k-s)"/>')
    c.add_raw(f'<path d="M {cx-30:.1f} {cy:.1f} A 30 8.5 0 0 1 {cx+30:.1f} {cy:.1f}" '
              f'fill="none" stroke="{rust_s}" stroke-width="1.05" stroke-dasharray="3,2"/>')
    c.add_raw(f'<path d="M {cx-30:.1f} {cy:.1f} A 30 8.5 0 0 0 {cx+30:.1f} {cy:.1f}" '
              f'fill="none" stroke="{rust_s}" stroke-width="1.35"/>')
    c.add_raw(f'<rect x="{cx-14:.1f}" y="{cy-28:.1f}" width="28" height="28" '
              f'fill="#E2E8F0" fill-opacity="0.72" stroke="{ink}" stroke-width="0.85"/>')
    c.text(cx, cy - 34, "bbox", size=7.4, fill=slate, family=FONTS["mono"])
    c.text(cx + 35, cy - 26, "Ẑ", size=9.0, fill=ink, family=FONTS["math"], style="italic", weight="700")
    c.text(cx, cy + 16.5, "(X̂, Ŷ, Ẑ) · k1 去畸变", size=7.6, fill=slate, family=FONTS["mono"])

    # Right: metric standing-height geometry comparison (Class A vs Class B)
    base_y = by + 106
    c.add_raw(f'<line x1="{div_x+12:.1f}" y1="{base_y:.1f}" x2="{bx+bw-12:.1f}" y2="{base_y:.1f}" '
              f'stroke="{ink}" stroke-width="1.0"/>')
    c.text(div_x + (bw * 0.46) * 0.5, by + 29, "H_stand = Ẑ·Δv / f_y  ⊕  fgmask 空隙比",
           size=7.4, fill=slate, family=FONTS["mono"])

    s1x = div_x + 26
    c.add_raw(f'<rect x="{s1x:.1f}" y="{base_y-46:.1f}" width="40" height="20" '
              f'fill="#DBEAFE" stroke="{tpu_s}" stroke-width="0.9"/>')
    c.add_raw(f'<line x1="{s1x+7:.1f}" y1="{base_y-26:.1f}" x2="{s1x+7:.1f}" y2="{base_y:.1f}" stroke="{tpu_s}" stroke-width="1.4"/>')
    c.add_raw(f'<line x1="{s1x+33:.1f}" y1="{base_y-26:.1f}" x2="{s1x+33:.1f}" y2="{base_y:.1f}" stroke="{tpu_s}" stroke-width="1.4"/>')
    c.add_raw(f'<line x1="{s1x-7:.1f}" y1="{base_y-46:.1f}" x2="{s1x-7:.1f}" y2="{base_y:.1f}" stroke="{tpu_s}" stroke-width="0.8"/>')
    c.add_raw(f'<line x1="{s1x-10:.1f}" y1="{base_y-46:.1f}" x2="{s1x-4:.1f}" y2="{base_y-46:.1f}" stroke="{tpu_s}" stroke-width="0.8"/>')
    c.add_raw(f'<line x1="{s1x-10:.1f}" y1="{base_y:.1f}" x2="{s1x-4:.1f}" y2="{base_y:.1f}" stroke="{tpu_s}" stroke-width="0.8"/>')
    c.text(s1x + 20, base_y - 54, "24.0 cm", size=7.8, fill=tpu_s, family=FONTS["mono"], weight="600")
    c.text(s1x + 20, base_y - 36, "标准型", size=7.5, fill=ink, weight="600", baseline="central")
    c.text(s1x + 20, base_y + 13, "先验 +0.055", size=7.4, fill=slate)

    s2x = div_x + 100
    c.add_raw(f'<rect x="{s2x:.1f}" y="{base_y-33:.1f}" width="40" height="20" '
              f'fill="#FEF3C7" stroke="{rvv_s}" stroke-width="0.9"/>')
    c.add_raw(f'<line x1="{s2x+7:.1f}" y1="{base_y-13:.1f}" x2="{s2x+7:.1f}" y2="{base_y:.1f}" stroke="{rvv_s}" stroke-width="1.4"/>')
    c.add_raw(f'<line x1="{s2x+33:.1f}" y1="{base_y-13:.1f}" x2="{s2x+33:.1f}" y2="{base_y:.1f}" stroke="{rvv_s}" stroke-width="1.4"/>')
    c.add_raw(f'<line x1="{s2x+47:.1f}" y1="{base_y-33:.1f}" x2="{s2x+47:.1f}" y2="{base_y:.1f}" stroke="{rvv_s}" stroke-width="0.8"/>')
    c.add_raw(f'<line x1="{s2x+44:.1f}" y1="{base_y-33:.1f}" x2="{s2x+50:.1f}" y2="{base_y-33:.1f}" stroke="{rvv_s}" stroke-width="0.8"/>')
    c.add_raw(f'<line x1="{s2x+44:.1f}" y1="{base_y:.1f}" x2="{s2x+50:.1f}" y2="{base_y:.1f}" stroke="{rvv_s}" stroke-width="0.8"/>')
    c.text(s2x + 20, base_y - 42, "16.5 cm", size=7.8, fill=rvv_s, family=FONTS["mono"], weight="600")
    c.text(s2x + 20, base_y - 23, "低底盘", size=7.5, fill=ink, weight="600", baseline="central")
    c.text(s2x + 20, base_y + 13, "先验 −0.055", size=7.4, fill=slate)


def build_schematic(out_png: Path, out_svg: Path | None = None) -> int:
    matte_uri, depth_uri = _synthetic_matte_and_depth()
    c = TikzCanvas(width=1640, height=980, bg="#FFFFFF")
    p = PALETTE

    # =========================================================================
    # PANEL (a) — Offline Multi-Teacher Distillation & INT8 Compilation
    # =========================================================================
    c.zone_box(
        24, 22, 1592, 212,
        "(a) 离线多教师跨域蒸馏与 INT8 量化编译  (Cloud GPU Cluster → MLIR INT8 Compiler)",
        color="#475569", sw=1.0, dash="6,3", title_fill=p["ink"],
    )
    c.add_raw('<line x1="726" y1="38" x2="726" y2="220" stroke="#CBD5E1" stroke-width="0.9" stroke-dasharray="3,3"/>')

    # (a)-Left: Multi-head 3D detector distillation
    ds_det = c.dataset_stack(42, 92, 134, 62, ["多域检测语料", "公开集 + 场景微调", "2–4.5 m 缩放增强"])
    t_geo = c.trapezoid_pyramid(208, 48, 138, 36, 26, title="ViT-L 几何教师", sub="焦距归一化测距",
                                stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    t_seg = c.trapezoid_pyramid(208, 100, 138, 36, 26, title="分割教师网络", sub="前景软遮罩伪标",
                                stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    t_att = c.trapezoid_pyramid(208, 162, 138, 36, 26, title="姿态/属性教师", sub="去偏 4 类别标签",
                                stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    stu_det = c.trapezoid_pyramid(410, 90, 144, 66, 44, title="O2O Detector", sub="DW-Sep/SE · 8头",
                                  stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"])
    cmp_det = c.rect_node(576, 98, 130, 50, ["MLIR 量化器", "INT8_sym · 9.9 MiB", "QAT 校准编译"],
                          fill=p["tpu_fill"], stroke=p["tpu_stroke"], title_size=9.4, sub_size=7.7)

    c.ortho_wire([ds_det.pin("E", 0.25), (192, ds_det.pin("E", 0.25)[1]), (192, t_geo.W[1]), t_geo.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([ds_det.pin("E", 0.42), t_seg.W], color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([ds_det.pin("E", 0.62), (192, ds_det.pin("E", 0.62)[1]), (192, t_att.W[1]), t_att.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([t_geo.E, (446, t_geo.E[1]), (446, stu_det.y)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(394, 57, "L_geom", size=8.1, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([t_seg.E, stu_det.W], color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(378, 108, "L_BCE+Dice", size=7.8, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([t_att.E, (446, t_att.E[1]), (446, stu_det.y + stu_det.h)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(394, 191, "L_CE+posBCE", size=7.8, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([ds_det.S, (ds_det.cx, 212), (482, 212), (482, stu_det.y + stu_det.h)],
                 color=p["ink"], sw=0.9)
    c.label_pill(296, 212, "RGB 512×288 · QAT 量化感知微调", size=7.6, fill=p["slate"], family=FONTS["mono"])
    c.ortho_wire([stu_det.E, cmp_det.W], color=p["ink"], sw=1.05)

    # (a)-Right: Dual-teacher metric Re-ID distillation
    ds_id = c.dataset_stack(748, 92, 148, 62, ["多域重识别库", "180k+ 跨镜头切片", "按天严格隔离验证"])
    aug = c.rect_node(918, 94, 126, 58, ["跨域泛化增强", "MixStyle · FFT频谱", "夜视NIR · 模糊缩放"],
                      fill=p["offline_fill"], stroke=p["offline_stroke"], title_size=9.3, sub_size=7.6)
    t_dino = c.trapezoid_pyramid(1080, 54, 144, 40, 28, title="Foundation ViT-L", sub="300M · 局部注意力",
                                 stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    t_arc = c.trapezoid_pyramid(1080, 154, 144, 40, 28, title="ArcFace Metric r50", sub="5点仿射关键点对齐",
                                stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    stu_id = c.trapezoid_pyramid(1292, 92, 148, 62, 42, title="MobileNetV2-100", sub="BNNeck · ArcFace",
                                 stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"])
    cmp_id = c.rect_node(1464, 98, 134, 50, ["MLIR 量化器", "INT8_sym · 3.4 MiB", "零改动 ABI 导出"],
                         fill=p["tpu_fill"], stroke=p["tpu_stroke"], title_size=9.4, sub_size=7.6)

    c.ortho_wire([ds_id.E, aug.W], color=p["ink"], sw=0.95)
    c.ortho_wire([aug.pin("E", 0.28), (1062, aug.pin("E", 0.28)[1]), (1062, t_dino.W[1]), t_dino.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([aug.pin("E", 0.72), (1062, aug.pin("E", 0.72)[1]), (1062, t_arc.W[1]), t_arc.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([t_dino.E, (1328, t_dino.E[1]), (1328, stu_id.y)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(1276, 63, "L_distill + L_supcon", size=7.8, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([t_arc.E, (1328, t_arc.E[1]), (1328, stu_id.y + stu_id.h)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(1276, 186, "L_dist_consist + L_dg", size=7.8, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([aug.S, (aug.cx, 212), (1366, 212), (1366, stu_id.y + stu_id.h)],
                 color=p["ink"], sw=0.9)
    c.label_pill(1174, 212, "224×224 · 难样本均衡批 · SubCenter K=2", size=7.6, fill=p["slate"], family=FONTS["mono"])
    c.ortho_wire([stu_id.E, cmp_id.W], color=p["ink"], sw=1.05)

    # =========================================================================
    # PANEL (b) — Heterogeneous Edge SoC Zero-Copy Pipeline
    # =========================================================================
    c.zone_box(
        24, 270, 1592, 646,
        "(b) 异构边缘 SoC 零拷贝实时流水线  (1.0 GHz RISC-V RVV 0.7.1  +  1.0 TOPS INT8 NPU  +  105 MiB DMA)",
        color="#475569", sw=1.0, dash="6,3", title_fill=p["ink"],
    )
    c.zone_box(36, 294, 326, 606, "传感器与硬件 DMA · C11", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(384, 294, 384, 606, "INT8 NPU · SIMD 向量核", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(796, 294, 420, 606, "60 Hz 几何融合与重识别 · Rust", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(1238, 294, 366, 606, "真遮挡 AR 与硬件合成输出", color="#94A3B8", sw=0.85, dash="4,3")

    # Zone 1: Sensor -> ISP -> 4-Port DMA Mux -> Encoders + Crop + IMU
    cam = c.rect_node(50, 324, 114, 48, ["CMOS 图像传感器", "2560×1440@30", "MIPI-CSI · FOV 81°"],
                      title_size=9.5, sub_size=7.6)
    isp = c.rect_node(186, 324, 158, 48, ["VI ISP 流水线", "AE/AWB · 3D降噪"],
                      title_size=9.6, sub_size=7.9)
    c.ortho_wire([cam.E, isp.W], color=p["wire_dma"], sw=1.35, marker="arr-dma")

    _, pins = c.mux_splitter(
        218, 404, 130, "VPSS Grp 0", "4路硬件缩放 DMA",
        [
            ("Chn 3", "512×288 RGBP", "零拷贝 NPU"),
            ("Chn 0", "1280×720 NV21", "池=6 · 高清裁"),
            ("Chn 2", "640×360 NV21", "JPEG q=80"),
            ("Chn 1", "640×360 NV21", "Layer 0 直推"),
        ],
    )
    c.ortho_wire([(283, isp.y + isp.h), (283, 404)], color=p["wire_dma"], sw=1.4, marker="arr-dma")

    venc0 = c.rect_node(52, 470, 144, 42, ["VENC0 · H.264", "低延迟码流输出"], title_size=9.0, sub_size=7.5)
    venc1 = c.rect_node(52, 536, 144, 42, ["VENC1 · JPEG", "Web 预览 / 头像"], title_size=9.0, sub_size=7.5)
    crop = c.rect_node(52, 626, 148, 48, ["BT.601 双视图直裁", "6.25× 高清像素", "全身 1.14× + 紧脸"],
                       title_size=9.0, sub_size=7.5)
    imu = c.rect_node(52, 794, 152, 44, ["6轴 MEMS IMU", "200 Hz I2C · 角速度"], title_size=9.1, sub_size=7.4)
    pcm = c.rect_node(52, 846, 152, 34, ["PCM 音频 16 kHz", "按需启停 · 零驻留"],
                      fill="#F8FAFC", stroke=p["muted"], sw=0.9, dash="3,2", title_size=8.6, sub_size=7.2)

    # Note under mux inside Zone 1
    c.text(283, 660, "mmap 16帧缓存 · 0 泄漏", size=7.6, fill=p["rust_stroke"], family=FONTS["mono"], weight="600")

    c.ortho_wire([pins["Chn 0"], (356, pins["Chn 0"][1]), (356, 650), crop.E],
                 color=p["wire_dma"], sw=1.15, marker="arr-dma")
    # Clean split wires from VPSS Chn 0 / Chn 2 left face -> VENC0 / VENC1
    c.ortho_wire([(218, 491), venc0.E], color=p["wire_ctrl"], sw=0.9, marker="arr-ctrl")
    c.ortho_wire([(218, 557), venc1.E], color=p["wire_ctrl"], sw=0.9, marker="arr-ctrl")

    # Zone 2: NPU Engines + Tensor Stack + RVV/SIMD Kernels + Procedural Tensor Insets
    det = c.trapezoid_pyramid(402, 342, 146, 76, 52, title="O2O Detector", sub="38.5 ms · 25 Hz",
                              stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"], sw=1.25)
    c.text(475, 428, "P3/8 · P4/16 · P5/32 (INT8)", size=7.5, fill=p["slate"], family=FONTS["mono"])
    # Place zero-copy label cleanly above the Chn 3 elbow at x=475 y=456 (no dashed-line overlap)
    c.ortho_wire([cmp_det.S, (cmp_det.cx, 251), (475, 251), (475, det.y)],
                 color=p["wire_dist"], sw=1.1, dash="4,3", marker="arr-blue")
    c.label_pill(558, 251, "detector_int8.bin", size=7.5, fill=p["wire_dist"], family=FONTS["mono"])
    # Also draw `reid` cleanly!
    reid = c.trapezoid_pyramid(546, 646, 134, 68, 44, title="Embedder MNv2", sub="3.8 ms · 8 Hz",
                               stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"], sw=1.25)
    c.ortho_wire([cmp_id.S, (cmp_id.cx, 251), (758, 251), (758, 636), (613, 636), (613, reid.y)],
                 color=p["wire_dist"], sw=1.05, dash="4,3", marker="arr-blue")
    c.label_pill(1140, 251, "reid_embed_int8.bin (零改动 ABI)", size=7.5, fill=p["wire_dist"], family=FONTS["mono"])

    # Zero-copy Chn 3 -> Detector
    c.ortho_wire([pins["Chn 3"], (373, pins["Chn 3"][1]), (373, det.W[1]), det.W],
                 color=p["wire_dma"], sw=1.7, marker="arr-dma")
    c.label_pill(475, 456, "SetTensorPhysicalAddr (0.01 ms)", size=7.0,
                 fill=p["rvv_stroke"], family=FONTS["mono"], weight="600")
    # Small callout tick from label to Chn 3 amber line
    c.add_raw('<line x1="373" y1="449" x2="392" y2="456" stroke="#B45309" stroke-width="0.6" stroke-dasharray="2,1.5"/>')

    heads = [
        ("boxes", "[4,3024]", p["tpu_fill"], p["tpu_stroke"]),
        ("scores", "[2,3024]", p["tpu_fill"], p["tpu_stroke"]),
        ("hbox", "[4,3024]", p["tpu_fill"], p["tpu_stroke"]),
        ("box3d", "[8,3024]", p["tpu_fill"], p["tpu_stroke"]),
        ("mdepth", "[2,3024]", p["tpu_fill"], p["tpu_stroke"]),
        ("posture", "[4,3024]", p["tpu_fill"], p["tpu_stroke"]),
    ]
    t_outer, _ = c.tensor_stack(576, 326, 152, 16.5, heads)
    c.ortho_wire([det.E, (576, det.cy)], color=p["ink"], sw=1.1)

    rvv_flt = c.rect_node(568, 476, 170, 42, ["RVV filter_anchors", "e32,m8 · 3024锚点 0.02 ms"],
                          fill=p["rvv_fill"], stroke=p["rvv_stroke"], title_size=8.9, sub_size=7.3)
    c.ortho_wire([(t_outer.cx, t_outer.y + t_outer.h), (t_outer.cx, rvv_flt.y)], color=p["ink"], sw=1.0)

    # Procedural mathematical tensor maps (pure stdlib PNGs)
    img_sd = c.embed_image(depth_uri, 412, 538, 108, 60, stroke=p["tpu_stroke"], sw=0.9,
                           caption="sdepth [18,32] 网格", cap_dy=9.5)
    img_fg = c.embed_image(matte_uri, 574, 538, 108, 60, stroke=p["rust_stroke"], sw=0.95,
                           caption="fgmask [36,64] 遮罩", cap_dy=9.5)
    c.ortho_wire([(det.E[0], det.E[1] + 18), (558, det.E[1] + 18), (558, 568), (574, 568)],
                 color=p["ink"], sw=0.95)
    c.ortho_wire([(558, 568), (520, 568)], color=p["ink"], sw=0.95, marker="arr-k-s")

    # Crop -> RVV bilinear -> Embedder -> L2 vector
    rvv_bi = c.rect_node(402, 658, 126, 44, ["RVV bilinear_row", "Q8.8 定点向量缩放"],
                         fill=p["rvv_fill"], stroke=p["rvv_stroke"], title_size=8.8, sub_size=7.3)
    vec = c.rect_node(698, 661, 56, 38, ["e ∈ R³⁸⁴", "f32 L2"],
                      fill=p["white"], stroke=p["tpu_stroke"], sw=0.95, title_size=8.5, sub_size=7.1)
    c.ortho_wire([crop.S, (crop.cx, 690), (366, 690), (366, rvv_bi.W[1]), rvv_bi.W],
                 color=p["wire_dma"], sw=1.25, marker="arr-dma")
    c.ortho_wire([rvv_bi.E, reid.W], color=p["ink"], sw=1.0)
    c.ortho_wire([reid.E, vec.W], color=p["ink"], sw=1.0)
    c.text(613, 729, "全身/紧脸交替 · 224×224", size=7.6, fill=p["slate"], family=FONTS["mono"])
    c.text(576, 774, "动态符号绑定 + RVV 0.7.1 (.word)", size=7.5, fill=p["slate"], family=FONTS["mono"])

    # IPC boundary bar
    c.ipc_bus(774, 320, 16, 456, "MXC2 二进制管道 (18B帧头 · stdout fd · 0拷屏)")

    # Zone 3: Pure-Rust 60 Hz geometric fusion, pinhole plate, & dual-view Re-ID
    _draw_pinhole_and_height_plate(c, 812, 320, 388, 130)

    k1 = c.rect_node(812, 476, 90, 44, ["k₁ 去畸变", "反投影射线"],
                     fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.0, sub_size=7.5)
    op_z = c.op_circle(938, 498, r=13.5, sym="⊕", fill=p["white"], stroke=p["rust_stroke"])
    trk = c.rect_node(976, 472, 224, 52, ["60 Hz 弹簧阻尼追踪器", "低阈值远距维持 + 轨迹记忆", "3D 状态平滑滤波"],
                      fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.2, sub_size=7.3)
    c.ortho_wire([rvv_flt.E, (774, rvv_flt.E[1])], color=p["ink"], sw=1.05)
    c.ortho_wire([(790, rvv_flt.E[1]), k1.W], color=p["ink"], sw=1.05)
    c.ortho_wire([k1.E, op_z.W], color=p["ink"], sw=1.05)
    c.ortho_wire([op_z.E, trk.W], color=p["ink"], sw=1.05)
    c.ortho_wire([(img_sd.cx, img_sd.y), (img_sd.cx, 526), (774, 526)],
                 color=p["wire_dist"], sw=0.85, dash="3,2", marker="arr-blue")
    c.ortho_wire([(790, 526), (938, 526), op_z.S],
                 color=p["wire_dist"], sw=0.85, dash="3,2", marker="arr-blue")
    c.label_pill(862, 533, "Z_neural", size=7.2, fill=p["wire_dist"], family=FONTS["math"], style="italic")

    ema = c.rect_node(812, 656, 114, 48, ["双视图 L2-EMA", "0.68体 + 0.32脸"],
                      fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.0, sub_size=7.5)
    rvv_dot = c.rect_node(944, 656, 108, 48, ["RVV dot_f32", "e32,m8 · 40 µs"],
                          fill=p["rvv_fill"], stroke=p["rvv_stroke"], title_size=9.0, sub_size=7.5)
    db = c.cylinder_db(942, 574, 112, 52, ["特征底库", "JSON · L2"])
    op_id = c.op_circle(1086, 680, r=13.5, sym="⊕", fill=p["white"], stroke=p["rvv_stroke"])
    gate_id = c.rect_node(1112, 654, 84, 52, ["阈值与投票", "τ=0.58/0.53", "2/3帧防抖"],
                          fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=8.6, sub_size=6.8)
    prior = c.rect_node(1070, 576, 126, 48, ["高度先验 Δ_h", "±0.055 (|θ|≤22°)"],
                        fill=p["dma_fill"], stroke=p["rvv_stroke"], sw=0.95, title_size=8.6, sub_size=7.3)
    imu_int = c.rect_node(812, 794, 152, 48, ["SO(3) 陀螺积分", "重力俯仰角 (θ, φ)"],
                          fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.0, sub_size=7.5)
    aux = c.rect_node(988, 846, 212, 34, ["属性 EMA · 速度 · 声学", "RVV 自相关 (0 ms NPU)"],
                      fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=8.4, sub_size=7.0)

    c.ortho_wire([vec.E, (774, vec.E[1])], color=p["ink"], sw=1.05)
    c.ortho_wire([(790, vec.E[1]), ema.W], color=p["ink"], sw=1.05)
    c.ortho_wire([ema.E, rvv_dot.W], color=p["ink"], sw=1.05)
    c.ortho_wire([db.S, rvv_dot.N], color=p["wire_green"], sw=0.95, marker="arr-green")
    c.ortho_wire([rvv_dot.E, op_id.W], color=p["ink"], sw=1.05)
    c.ortho_wire([op_id.E, gate_id.W], color=p["ink"], sw=1.05)
    c.ortho_wire([(1086, prior.y + prior.h), op_id.N], color=p["wire_dma"], sw=0.95, marker="arr-dma-s")

    # fgmask lower branch -> height prior
    c.ortho_wire([(682, 566), (774, 566)], color=p["wire_green"], sw=0.9, dash="3,2", marker="arr-green")
    c.ortho_wire([(790, 566), (1133, 566), (1133, prior.y)], color=p["wire_green"], sw=0.9, dash="3,2", marker="arr-green")
    c.label_pill(862, 556, "fgmask 下半空隙比", size=7.2, fill=p["wire_green"], family=FONTS["sans"])

    # IMU + Audio wires
    c.ortho_wire([imu.E, (774, imu.E[1])], color=p["wire_ctrl"], sw=1.05, marker="arr-ctrl")
    c.ortho_wire([(790, imu.E[1]), imu_int.W], color=p["wire_ctrl"], sw=1.05, marker="arr-ctrl")
    c.label_pill(480, 807, "IMU 200 Hz (ω, a) · I2C", size=7.4, fill=p["slate"], family=FONTS["mono"])
    c.ortho_wire([pcm.E, (774, pcm.E[1])], color=p["muted"], sw=0.85, dash="3,2", marker="arr-ctrl")
    c.ortho_wire([(790, pcm.E[1]), aux.W], color=p["muted"], sw=0.85, dash="3,2", marker="arr-ctrl")

    # SO(3) fan-out control lines
    c.ortho_wire([(888, imu_int.y), (888, 738), (1062, 738), (1062, trk.y + trk.h)],
                 color=p["wire_ctrl"], sw=0.8, dash="3,2", marker="arr-ctrl")
    c.label_pill(974, 730, "60 Hz SO(3) 补偿", size=7.1, fill=p["slate"], family=FONTS["sans"])
    c.ortho_wire([(936, imu_int.y), (936, 760), (1202, 760), (1202, 600), prior.E],
                 color=p["wire_dma"], sw=0.8, dash="3,2", marker="arr-dma-s")
    c.label_pill(1086, 750, "|θ|≤22° 俯仰门控", size=7.1, fill=p["rvv_stroke"], family=FONTS["sans"])

    # Zone 4: True-Occlusion AR Shader & Hardware VO Blender
    halo = c.rect_node(1256, 470, 150, 56, ["程序化光环生成", "地面光池 · 反向双星环", "16×16 内置点阵字模"],
                       fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.0, sub_size=7.3)
    op_occ = c.op_circle(1446, 392, r=16.5, sym="⊗", fill=p["rust_fill"], stroke=p["rust_stroke"], sw=1.3, sym_size=15.0)
    c.text(1528, 386, "1 − smoothstep", size=7.9, fill=p["rust_stroke"], family=FONTS["mono"], weight="600")
    c.text(1528, 399, "(0.22, 0.50, M_fg)", size=7.4, fill=p["slate"], family=FONTS["mono"])

    # Upper fgmask bypass wire -> ⊗
    c.ortho_wire([(682, 548), (748, 548), (748, 308), (1446, 308), op_occ.N],
                 color=p["wire_green"], sw=1.15, marker="arr-green")
    c.label_pill(1090, 308, "M_fg(64×36) 软前景遮罩直连旁路", size=7.4,
                 fill=p["wire_green"], family=FONTS["mono"], weight="600")

    c.ortho_wire([trk.E, halo.W], color=p["wire_green"], sw=1.15, marker="arr-green")
    c.ortho_wire([(1154, gate_id.y), (1154, 636), (1210, 636), (1210, 514), (1256, 514)],
                 color=p["wire_green"], sw=0.95, marker="arr-green")
    c.label_pill(1180, 636, "ID/名", size=7.0, fill=p["wire_green"], family=FONTS["sans"])
    c.ortho_wire([imu_int.E, (1226, imu_int.E[1]), (1226, 392), op_occ.W],
                 color=p["wire_ctrl"], sw=0.85, dash="3,2", marker="arr-ctrl")
    c.label_pill(1108, 808, "(Δx, Δy) 帧间位移", size=7.1, fill=p["slate"], family=FONTS["sans"])
    c.ortho_wire([halo.N, (halo.cx, 418), (1436, 418), (1436, op_occ.y + op_occ.h - 2)],
                 color=p["wire_green"], sw=1.05, marker="arr-green")

    dirty = c.rect_node(1420, 470, 170, 56, ["18段空心弧脏矩形", "贴脸带宽 −74%", "16.3 → 35.9 FPS"],
                        fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=8.9, sub_size=7.4)
    rvv_tr = c.rect_node(1420, 550, 170, 48, ["RVV 8×8 分块转置", "vsw.v 突发写 · 0 残影"],
                         fill=p["rvv_fill"], stroke=p["rvv_stroke"], title_size=8.9, sub_size=7.3)
    hud = c.rect_node(1256, 550, 148, 48, ["1 Hz /proc 监控条", "CPU·RAM·ION·NET"],
                      fill=p["white"], stroke=p["ink"], sw=0.95, title_size=8.7, sub_size=7.2)
    fb0 = c.rect_node(1426, 626, 158, 38, ["/dev/fb0 OSD Layer 1", "ARGB8888 双缓冲"],
                      fill=p["white"], stroke=p["ink"], title_size=8.7, sub_size=7.3)
    op_vo = c.op_circle(1505, 704, r=14.5, sym="⊕", fill=p["dma_fill"], stroke=p["wire_dma"], sw=1.3, sym_size=14.5)
    c.text(1558, 704, "VO 硬件混叠", size=7.8, fill=p["rvv_stroke"], weight="600")

    disp = c.rect_node(1256, 684, 158, 40, ["MIPI-DSI 屏幕输出", "55 FPS 硬件直推"],
                       fill=p["white"], stroke=p["ink"], sw=1.05, title_size=8.8, sub_size=7.4)
    rtsp = c.rect_node(1256, 756, 148, 36, ["RTSP :8554 (H.264)", "低延迟网络流"],
                       fill=p["white"], stroke=p["ink"], sw=0.95, title_size=8.4, sub_size=7.0)
    web = c.rect_node(1256, 804, 148, 36, ["Web 工作台 :7602", "WS + REST 遥测"],
                      fill=p["white"], stroke=p["ink"], sw=0.95, title_size=8.4, sub_size=7.0)
    # Also ensure `disp` -> `rtsp`/`web` arrows do not draw before `disp` exists, and remove duplicate lines
    c.ortho_wire([(disp.cx, disp.y + disp.h), (disp.cx, rtsp.y)], color=p["wire_ctrl"], sw=0.85, marker="arr-ctrl")
    c.ortho_wire([(disp.cx - 48, disp.y + disp.h), (disp.cx - 48, 744), (1246, 744), (1246, web.W[1]), web.W],
                 color=p["wire_ctrl"], sw=0.85, marker="arr-ctrl")

    c.ortho_wire([op_occ.S, (op_occ.cx, dirty.y)], color=p["ink"], sw=1.1)
    c.ortho_wire([dirty.S, rvv_tr.N], color=p["ink"], sw=1.05)
    c.ortho_wire([hud.E, rvv_tr.W], color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([rvv_tr.S, fb0.N], color=p["ink"], sw=1.05)
    c.ortho_wire([fb0.S, op_vo.N], color=p["ink"], sw=1.05)
    c.ortho_wire([op_vo.W, disp.E], color=p["wire_dma"], sw=1.2, marker="arr-dma")

    # Bottom hardware DMA bus: VPSS Chn 1 -> VO hardware alpha blender ⊕
    c.ortho_wire([pins["Chn 1"], (370, pins["Chn 1"][1]), (370, 888), (1505, 888), op_vo.S],
                 color=p["wire_dma"], sw=1.55, marker="arr-dma")
    c.label_pill(640, 888, "VPSS Chn1 (640×360 NV21) → VO Layer 0  ·  0% CPU 硬件直推",
                 size=7.6, fill=p["rvv_stroke"], family=FONTS["mono"], weight="600")

    # =========================================================================
    # Legend & Serif \caption{}
    # =========================================================================
    c.legend_bar(
        944,
        [
            {"type": "line", "color": p["ink"], "sw": 1.1, "label": "张量 / 数据流"},
            {"type": "line", "color": p["wire_dma"], "sw": 1.45, "marker": "arr-dma-s", "label": "零拷贝 / 硬件 DMA"},
            {"type": "line", "color": p["wire_dist"], "sw": 1.1, "dash": "4,2.5", "marker": "arr-blue", "label": "蒸馏损失 / 部署"},
            {"type": "swatch", "fill": p["tpu_fill"], "stroke": p["tpu_stroke"], "label": "INT8 NPU"},
            {"type": "swatch", "fill": p["rvv_fill"], "stroke": p["rvv_stroke"], "label": "RVV 0.7.1 向量汇编"},
            {"type": "swatch", "fill": p["rust_fill"], "stroke": p["rust_stroke"], "label": "Rust 60 Hz 融合 / AR"},
        ],
        right_note="pure stdlib SVG · math-plotted tensors · zero AI clip-art",
    )
    c.figure_caption(
        966,
        "图 1  异构边缘视觉系统架构与张量数据流示例：(a) 离线多教师跨域蒸馏与 INT8 量化编译；"
        "(b) 板端多通道零拷贝 DMA、RVV 向量核、几何先验融合与像素级真遮挡 AR 合成流水线。",
    )

    warnings = c.render(svg_path=out_svg, png_path=out_png, scale=2)
    print(f"Rendered {out_png} ({out_png.stat().st_size // 1024} KB), lint warnings: {len(warnings)}")
    for w in warnings:
        print("  [LINT]", w)
    return 1 if warnings else 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True, help="Output PNG path")
    parser.add_argument("--svg", type=Path, default=None, help="Optional SVG master output path")
    args = parser.parse_args()
    raise SystemExit(build_schematic(args.out, args.svg))


if __name__ == "__main__":
    main()
