#!/usr/bin/env python3
"""Minimal runnable example demonstrating tikz_svg.py: a two-panel (a)+(b) systems schematic
with zero AI-art, strict orthogonal port wiring, automatic lint(), and @2x PNG rendering."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from tikz_svg import PALETTE, FONTS, TikzCanvas


def build_demo(out_png: Path, out_svg: Path | None = None) -> int:
    c = TikzCanvas(width=1280, height=620, bg="#FFFFFF")

    # (a) Offline distillation & compilation
    c.zone_box(24, 24, 1232, 168, "(a) 离线蒸馏与量化编译  (Cloud GPU → INT8 Compiler)",
               color="#475569", sw=1.0, dash="6,3", title_fill=PALETTE["ink"])

    ds = c.dataset_stack(46, 82, 140, 56, ["训练语料库", "多域增强 · 按天切分"])
    t1 = c.trapezoid_pyramid(232, 48, 138, 36, 26, title="Teacher-A", sub="ViT-L · 冻结",
                             stages=2, fill=PALETTE["offline_fill"], stroke=PALETTE["offline_stroke"])
    t2 = c.trapezoid_pyramid(232, 124, 138, 36, 26, title="Teacher-B", sub="ArcFace r50",
                             stages=2, fill=PALETTE["offline_fill"], stroke=PALETTE["offline_stroke"])
    stu = c.trapezoid_pyramid(456, 76, 152, 62, 42, title="Student Net", sub="MobileNet / O2O",
                              stages=3, fill=PALETTE["tpu_fill"], stroke=PALETTE["tpu_stroke"])
    comp = c.rect_node(666, 82, 150, 50, ["量化编译器", "INT8_sym · 3.4 MiB"],
                       fill=PALETTE["tpu_fill"], stroke=PALETTE["tpu_stroke"], title_size=9.5, sub_size=7.9)
    gate = c.rect_node(874, 82, 152, 50, ["精度与延迟门控", "acc ≥ baseline"],
                       fill=PALETTE["rust_fill"], stroke=PALETTE["rust_stroke"], title_size=9.5, sub_size=7.9)
    pkg = c.rect_node(1084, 82, 144, 50, ["模型产物包", "model.int8.bin"],
                      fill=PALETTE["white"], stroke=PALETTE["ink"], title_size=9.5, sub_size=7.9)

    c.ortho_wire([ds.pin("E", 0.35), (212, ds.pin("E", 0.35)[1]), (212, t1.W[1]), t1.W],
                 color=PALETTE["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([ds.pin("E", 0.65), (212, ds.pin("E", 0.65)[1]), (212, t2.W[1]), t2.W],
                 color=PALETTE["wire_ctrl"], sw=0.95, marker="arr-ctrl")
    c.ortho_wire([t1.E, (504, t1.E[1]), (504, stu.y)],
                 color=PALETTE["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.label_pill(436, t1.E[1] - 10, "L_distill", size=7.8, fill=PALETTE["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([t2.E, (504, t2.E[1]), (504, stu.y + stu.h)],
                 color=PALETTE["wire_dist"], sw=1.0, dash="3,2.5", marker="arr-blue")
    c.label_pill(436, t2.E[1] + 10, "L_supcon", size=7.8, fill=PALETTE["wire_dist"], family=FONTS["math"], style="italic")
    c.ortho_wire([ds.S, (ds.cx, 174), (532, 174), (532, stu.y + stu.h)],
                 color=PALETTE["ink"], sw=0.9, marker="arr-k")
    c.label_pill(340, 174, "224×224 RGB · QAT", size=7.6, fill=PALETTE["slate"], family=FONTS["mono"])
    c.ortho_wire([stu.E, comp.W], color=PALETTE["ink"], sw=1.05)
    c.ortho_wire([comp.E, gate.W], color=PALETTE["ink"], sw=1.05)
    c.ortho_wire([gate.E, pkg.W], color=PALETTE["ink"], sw=1.05)

    # (b) On-device heterogeneous runtime pipeline
    c.zone_box(24, 232, 1232, 316, "(b) 端侧零拷贝实时推理流水线",
               color="#475569", sw=1.0, dash="6,3", title_fill=PALETTE["ink"])
    c.zone_box(40, 260, 290, 272, "采集与硬件 DMA", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(358, 260, 326, 272, "INT8 加速器与向量核", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(734, 260, 274, 272, "状态融合与检索", color="#94A3B8", sw=0.85, dash="4,3")
    c.zone_box(1032, 260, 208, 272, "合成与输出", color="#94A3B8", sw=0.85, dash="4,3")

    sensor = c.rect_node(56, 290, 108, 48, ["Sensor CMOS", "2560×1440@30"])
    _, pins = c.mux_splitter(
        186, 290, 130, "VPSS Mux", "多通道 DMA 分发",
        [("Chn 2", "512×288", "零拷贝 NPU"), ("Chn 1", "1280×720", "高清裁剪"), ("Chn 0", "640×360", "直推显示")],
    )
    c.ortho_wire([sensor.E, (186, sensor.cy)], color=PALETTE["wire_dma"], sw=1.35, marker="arr-dma")

    npu = c.trapezoid_pyramid(378, 304, 136, 62, 42, title="INT8 Engine", sub="3.8 ms · 0.01 ms输入",
                              stages=3, fill=PALETTE["tpu_fill"], stroke=PALETTE["tpu_stroke"])
    c.ortho_wire([pkg.S, (pkg.cx, 212), (446, 212), (446, npu.y)],
                 color=PALETTE["wire_dist"], sw=1.1, dash="4,3", marker="arr-blue")
    c.label_pill(800, 212, "部署 model.int8.bin (零改动 ABI)", size=7.6, fill=PALETTE["wire_dist"], family=FONTS["mono"])

    c.ortho_wire([pins["Chn 2"], (344, pins["Chn 2"][1]), (344, npu.W[1]), npu.W],
                 color=PALETTE["wire_dma"], sw=1.55, marker="arr-dma")

    t_box, _ = c.tensor_stack(
        536, 296, 132, 18,
        [("boxes", "[4,3024]", PALETTE["tpu_fill"], PALETTE["tpu_stroke"]),
         ("embed", "[384]", PALETTE["tpu_fill"], PALETTE["tpu_stroke"]),
         ("mask", "[36,64]", PALETTE["tpu_fill"], PALETTE["tpu_stroke"])],
    )
    c.ortho_wire([npu.E, (536, npu.cy)], color=PALETTE["ink"], sw=1.05)

    simd = c.rect_node(410, 412, 224, 48, ["SIMD 向量后处理", "RVV 0.7.1 · 0.02 ms"],
                       fill=PALETTE["rvv_fill"], stroke=PALETTE["rvv_stroke"])
    c.ortho_wire([(t_box.cx, t_box.y + t_box.h), (t_box.cx, 390), (simd.cx, 390), simd.N],
                 color=PALETTE["ink"], sw=1.0)
    c.ortho_wire([pins["Chn 1"], (344, pins["Chn 1"][1]), (344, simd.W[1]), simd.W],
                 color=PALETTE["wire_dma"], sw=1.15, marker="arr-dma")

    c.ipc_bus(700, 286, 18, 224, "IPC 二进制管道 (18B帧头)")

    db = c.cylinder_db(756, 290, 110, 50, ["特征库", "JSON · L2"])
    op = c.op_circle(811, 436, r=14, sym="⊕", fill=PALETTE["white"], stroke=PALETTE["rust_stroke"])
    trk = c.rect_node(858, 412, 136, 48, ["60 Hz 融合追踪", "EMA + 阈值防抖"],
                      fill=PALETTE["rust_fill"], stroke=PALETTE["rust_stroke"])
    c.ortho_wire([simd.E, (700, simd.E[1])], color=PALETTE["ink"], sw=1.05)
    c.ortho_wire([(718, simd.E[1]), op.W], color=PALETTE["ink"], sw=1.05)
    c.ortho_wire([db.S, op.N], color=PALETTE["wire_green"], sw=1.0, marker="arr-green")
    c.ortho_wire([op.E, trk.W], color=PALETTE["ink"], sw=1.05)

    blend = c.op_circle(1136, 436, r=15, sym="⊗", fill=PALETTE["rust_fill"], stroke=PALETTE["rust_stroke"])
    disp = c.rect_node(1062, 296, 148, 52, ["硬件图层合成与输出", "MIPI-DSI / RTSP"],
                       fill=PALETTE["white"], stroke=PALETTE["ink"])
    c.ortho_wire([trk.E, blend.W], color=PALETTE["wire_green"], sw=1.15, marker="arr-green")
    c.ortho_wire([blend.N, disp.S], color=PALETTE["ink"], sw=1.1)

    c.ortho_wire([pins["Chn 0"], (338, pins["Chn 0"][1]), (338, 512), (1136, 512), blend.S],
                 color=PALETTE["wire_dma"], sw=1.45, marker="arr-dma")
    c.label_pill(640, 512, "VPSS Chn0 (640×360) → 0% CPU 硬件直推",
                 size=7.6, fill=PALETTE["rvv_stroke"], family=FONTS["mono"], weight="600")

    c.legend_bar(
        578,
        [
            {"type": "line", "color": PALETTE["ink"], "sw": 1.1, "label": "张量 / 数据流"},
            {"type": "line", "color": PALETTE["wire_dma"], "sw": 1.45, "marker": "arr-dma-s", "label": "零拷贝 / 硬件 DMA"},
            {"type": "line", "color": PALETTE["wire_dist"], "sw": 1.1, "dash": "4,2.5", "marker": "arr-blue", "label": "蒸馏损失 / 部署"},
            {"type": "swatch", "fill": PALETTE["tpu_fill"], "stroke": PALETTE["tpu_stroke"], "label": "INT8 加速器"},
            {"type": "swatch", "fill": PALETTE["rvv_fill"], "stroke": PALETTE["rvv_stroke"], "label": "向量汇编"},
            {"type": "swatch", "fill": PALETTE["rust_fill"], "stroke": PALETTE["rust_stroke"], "label": "状态融合"},
        ],
        right_note="pure SVG · zero AI clip-art",
    )
    c.figure_caption(600, "图 1  两栏论文风格系统架构与异构数据流示例：(a) 离线蒸馏与量化；(b) 端侧零拷贝实时推理。")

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
    raise SystemExit(build_demo(args.out, args.svg))


if __name__ == "__main__":
    main()
