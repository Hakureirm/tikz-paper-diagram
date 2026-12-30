#!/usr/bin/env python3
"""English CVPR/OSDI systems schematic example (1480x620) built with tikz_svg.py."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from tikz_svg import FONTS, PALETTE, TikzCanvas


def build_en_pipeline(out_png: Path, out_svg: Path | None = None) -> int:
    c = TikzCanvas(width=1480, height=620, bg="#FFFFFF")
    p = PALETTE

    # (a) Offline distillation & INT8 compilation
    c.zone_box(
        24, 24, 1432, 168,
        "(a) Offline Multi-Teacher Distillation & INT8 Compilation",
        color="#475569", sw=1.0, dash="6,3", title_fill=p["ink"],
    )
    ds = c.dataset_stack(46, 82, 152, 56, ["Multi-Domain Corpus", "Augment · Day Split"])
    t1 = c.trapezoid_pyramid(254, 48, 154, 36, 26, title="Geometry ViT-L", sub="metric depth",
                             stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    t2 = c.trapezoid_pyramid(254, 124, 154, 36, 26, title="Metric ArcFace r50", sub="5-pt aligned",
                             stages=2, fill=p["offline_fill"], stroke=p["offline_stroke"])
    stu = c.trapezoid_pyramid(502, 76, 168, 62, 42, title="Edge Student", sub="O2O + BNNeck",
                              stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"])
    cmp_n = c.rect_node(738, 82, 162, 50, ["MLIR Quantizer", "INT8_sym · QAT"],
                        fill=p["tpu_fill"], stroke=p["tpu_stroke"], title_size=9.6, sub_size=7.9)
    eval_n = c.rect_node(968, 82, 174, 50, ["Strict Eval Gate", "Δacc ≥ 0 · 0 NaN"],
                         fill=p["rust_fill"], stroke=p["rust_stroke"], title_size=9.6, sub_size=7.9)
    art = c.rect_node(1210, 82, 224, 50, ["Deployed Model Bundle", "det.int8 + embed.int8"],
                      fill=p["white"], stroke=p["ink"], title_size=9.6, sub_size=7.8)

    c.ortho_wire([ds.pin("E", 0.35), (226, ds.pin("E", 0.35)[1]), (226, t1.W[1]), t1.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([ds.pin("E", 0.65), (226, ds.pin("E", 0.65)[1]), (226, t2.W[1]), t2.W],
                 color=p["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([t1.E, (552, t1.E[1]), (552, stu.y)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.label_pill(482, t1.E[1] - 10, "L_geom + L_dice", size=7.6, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([t2.E, (552, t2.E[1]), (552, stu.y + stu.h)],
                 color=p["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.text(482, t2.E[1] + 13, "L_distill + L_supcon", size=7.6, fill=p["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([ds.S, (ds.cx, 174), (586, 174), (586, stu.y + stu.h)],
                 color=p["ink"], sw=0.9)
    c.label_pill(382, 174, "512×288 / 224×224 · Domain-Balanced Batch", size=7.5, fill=p["slate"], family=FONTS["mono"])
    c.ortho_wire([stu.E, cmp_n.W], color=p["ink"], sw=1.05)
    c.ortho_wire([cmp_n.E, eval_n.W], color=p["ink"], sw=1.05)
    c.ortho_wire([eval_n.E, art.W], color=p["ink"], sw=1.05)

    # (b) Heterogeneous Zero-Copy Runtime Dataflow
    c.zone_box(
        24, 232, 1432, 316,
        "(b) Zero-Copy Heterogeneous Runtime Dataflow  (DMA · INT8 NPU · SIMD · Host Fusion)",
        color="#475569", sw=1.0, dash="6,3", title_fill=p["ink"],
    )
    c.zone_box(40, 260, 326, 272, "Ingress & Hardware DMA", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(392, 260, 388, 272, "INT8 NPU & Vector Kernels", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(834, 260, 336, 272, "60 Hz Fusion & Retrieval", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(1196, 260, 244, 272, "Occlusion AR & Display", color="#94A3B8", sw=0.85, dash="4,3")

    sensor = c.rect_node(56, 290, 120, 48, ["CMOS Sensor", "2560×1440@30"])
    _, pins = c.mux_splitter(
        204, 290, 144, "DMA Scaler", "3-Channel Hardware Mux",
        [
            ("Chn 2", "512×288", "zero-copy NPU"),
            ("Chn 1", "1280×720", "HD ROI crop"),
            ("Chn 0", "640×360", "Layer 0 bypass"),
        ],
    )
    imu = c.rect_node(56, 422, 120, 44, ["6-Axis IMU", "200 Hz I2C"])
    c.ortho_wire([sensor.E, (204, sensor.cy)], color=p["wire_dma"], sw=1.35, marker="arr-dma")

    npu = c.trapezoid_pyramid(412, 304, 152, 62, 42, title="NPU Engine", sub="38.5 ms · INT8",
                              stages=3, fill=p["tpu_fill"], stroke=p["tpu_stroke"])
    c.ortho_wire([art.S, (art.cx, 212), (488, 212), (488, npu.y)],
                 color=p["wire_dist"], sw=1.1, dash="4,3", marker="arr-blue")
    c.label_pill(920, 212, "deploy INT8 bundle (zero ABI change)", size=7.5, fill=p["wire_dist"], family=FONTS["mono"])

    c.ortho_wire([pins["Chn 2"], (376, pins["Chn 2"][1]), (376, npu.W[1]), npu.W],
                 color=p["wire_dma"], sw=1.6, marker="arr-dma")
    t_box, _ = c.tensor_stack(
        594, 292, 164, 18,
        [
            ("boxes", "[4,3024]", p["tpu_fill"], p["tpu_stroke"]),
            ("sdepth", "[18,32]", p["tpu_fill"], p["tpu_stroke"]),
            ("fgmask", "[36,64]", p["tpu_fill"], p["tpu_stroke"]),
            ("embed", "[384]", p["tpu_fill"], p["tpu_stroke"]),
        ],
    )
    c.ortho_wire([npu.E, (594, npu.cy)], color=p["ink"], sw=1.05)

    simd = c.rect_node(434, 420, 256, 48, ["SIMD Post-Processing", "RVV 0.7.1 · 0.02 ms · 0 copy"],
                       fill=p["rvv_fill"], stroke=p["rvv_stroke"])
    c.ortho_wire([(t_box.cx, t_box.y + t_box.h), (t_box.cx, 396), (simd.cx, 396), simd.N],
                 color=p["ink"], sw=1.0)
    c.ortho_wire([pins["Chn 1"], (376, pins["Chn 1"][1]), (376, simd.W[1]), simd.W],
                 color=p["wire_dma"], sw=1.15, marker="arr-dma")

    c.ipc_bus(798, 284, 18, 224, "Binary IPC Pipe (18B hdr)")

    db = c.cylinder_db(856, 292, 118, 52, ["Gallery DB", "L2 Vectors"])
    op_f = c.op_circle(915, 444, r=14, sym="⊕", fill=p["white"], stroke=p["rust_stroke"])
    trk = c.rect_node(964, 420, 184, 48, ["60 Hz 3D Fusion", "SO(3) + Track Memory"],
                      fill=p["rust_fill"], stroke=p["rust_stroke"])
    c.ortho_wire([simd.E, (798, simd.E[1])], color=p["ink"], sw=1.05)
    c.ortho_wire([(816, simd.E[1]), op_f.W], color=p["ink"], sw=1.05)
    c.ortho_wire([db.S, op_f.N], color=p["wire_green"], sw=1.0, marker="arr-green")
    c.ortho_wire([op_f.E, trk.W], color=p["ink"], sw=1.05)
    c.ortho_wire([imu.S, (imu.cx, 492), (915, 492), op_f.S], color=p["wire_ctrl"], sw=0.9, dash="3,2", marker="arr-ctrl")
    c.label_pill(560, 492, "200 Hz gyro/gravity SO(3) pitch gate", size=7.2, fill=p["slate"], family=FONTS["mono"])

    occ = c.op_circle(1318, 444, r=15, sym="⊗", fill=p["rust_fill"], stroke=p["rust_stroke"])
    disp = c.rect_node(1224, 296, 188, 52, ["Hardware Alpha Blend", "MIPI-DSI · 55 FPS"],
                       fill=p["white"], stroke=p["ink"])
    c.ortho_wire([trk.E, occ.W], color=p["wire_green"], sw=1.15, marker="arr-green")
    c.ortho_wire([occ.N, disp.S], color=p["ink"], sw=1.1)

    c.ortho_wire([pins["Chn 0"], (370, pins["Chn 0"][1]), (370, 514), (1318, 514), occ.S],
                 color=p["wire_dma"], sw=1.45, marker="arr-dma")
    c.label_pill(716, 514, "DMA Chn0 (640×360) → 0% CPU Display Bypass",
                 size=7.4, fill=p["rvv_stroke"], family=FONTS["mono"], weight="600")

    c.legend_bar(
        578,
        [
            {"type": "line", "color": p["ink"], "sw": 1.1, "label": "Tensor / Control"},
            {"type": "line", "color": p["wire_dma"], "sw": 1.45, "marker": "arr-dma-s", "label": "Zero-Copy / Hardware DMA"},
            {"type": "line", "color": p["wire_dist"], "sw": 1.1, "dash": "4,2.5", "marker": "arr-blue", "label": "Distillation / Deploy"},
            {"type": "swatch", "fill": p["tpu_fill"], "stroke": p["tpu_stroke"], "label": "INT8 NPU"},
            {"type": "swatch", "fill": p["rvv_fill"], "stroke": p["rvv_stroke"], "label": "SIMD Kernel"},
            {"type": "swatch", "fill": p["rust_fill"], "stroke": p["rust_stroke"], "label": "Host Fusion / AR"},
        ],
        right_note="pure stdlib SVG · auto lint() verified",
    )
    c.figure_caption(
        600,
        "Fig. 1. Publication-grade systems & ML dataflow schematic: (a) offline multi-teacher distillation and INT8 compilation; "
        "(b) zero-copy heterogeneous runtime pipeline with hardware DMA bypass and pixel-level occlusion blending.",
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
    raise SystemExit(build_en_pipeline(args.out, args.svg))


if __name__ == "__main__":
    main()
