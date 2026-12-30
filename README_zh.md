# tikz-paper-diagram

面向 AI Agent 与工程作者的 **CVPR / OSDI / SIGGRAPH 论文级 LaTeX-TikZ 风格矢量架构图技能** 与 **零依赖 Python 3 纯 SVG 绘图引擎**。告别网页卡片墙和 AI 插画，画出像手工精排 TikZ / Adobe Illustrator 一样的硬核工程原理图。

[English README](./README.md)

![中文异构边缘视觉系统架构图示例](./assets/showcase_heterog_zh.png)

![英文 CVPR/OSDI 系统流水线示例](./assets/showcase_cvpr_en.png)

## 为什么大多数 AI 画的架构图“AI 味很重”？

常见问题很固定：Tailwind 圆角卡片堆砌大段文字、右上角塞 KPI 数字卡、到处贴胶囊标签、列与列之间只画一根粗箭头、再夹几张 AI 生成的卡通相机/动物插画。

`tikz-paper-diagram` 把 **消除“AI味”七条铁律** 直接写进规范和静态几何检查器（`canvas.lint()`）：

1. **纯白单 `<svg>` 坐标画布**：禁止用 HTML/CSS 卡片、阴影、渐变和彩色顶边拼图。
2. **去掉标题栏、KPI 卡片和胶囊角标**：张量维度、协议和延迟直接标在连线上；整图说明放在底部衬线体 `\caption{}`。
3. **节点文字极简瘦身**：每个方块最多 2–6 字标题 + 1–2 行等宽规格（`<= 30` 字符，自动检查）。
4. **真正的端口对端口正交布线**：按 `.N/.S/.E/.W` 精确坐标、`mux_splitter` 多口引脚、`•` 分支点、旁路总线以及 `⊕`/`⊗` 圆形算子走 `90°` 曼哈顿连线。
5. **零 AI 生成插画**：光路/几何/结构图全部用 `0.9px` 数学矢量线条绘制；嵌入图像只允许真实实拍帧、设备截屏或数学绘制的张量热图。
6. **不透明白底连线文字遮罩**：使用 `label_pill()`（等价于 TikZ `node[fill=white]`），不用发糊的 SVG 描边光晕。
7. **嵌入截图前强制脱敏**：内置 `redact_rect_pil()`，用 `5×7` 点阵字像素级覆盖内网 IP / 密钥 / 主机名。

## 安装

### 一行命令安装（支持 `skills` CLI）
```bash
npx skills add Hakureirm/tikz-paper-diagram
```

### 按 Agent 手动安装
```bash
# Google Antigravity（全局）
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.gemini/config/skills/tikz-paper-diagram

# Claude Code（全局）
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.claude/skills/tikz-paper-diagram

# Codex（全局）
git clone https://github.com/Hakureirm/tikz-paper-diagram.git ~/.codex/skills/tikz-paper-diagram

# 单项目工作区（.agents/skills/）
git clone https://github.com/Hakureirm/tikz-paper-diagram.git .agents/skills/tikz-paper-diagram
```

装好后，直接对 Agent 说：“画一张论文级的系统架构/数据流图，不要 AI 味”，它就会自动按这套规范出图并自查。

## 独立使用 Python 引擎（`scripts/tikz_svg.py`）

零第三方运行依赖（仅 Python 3.9+ 标准库；仅在调用 `redact_rect_pil` 打码图片时按需加载 `Pillow`）。导出时自动优先调用 **headless Chrome / Chromium / Edge**（中英文混排最准），无浏览器环境自动回退到 **`resvg`** 或 **`rsvg-convert`**（支持 PNG 与矢量 PDF）。

```bash
PYTHONDONTWRITEBYTECODE=1 python3 examples/minimal_pipeline_demo.py --out /tmp/demo.png
PYTHONDONTWRITEBYTECODE=1 python3 examples/heterog_edge_system_zh.py --out /tmp/heterog_zh.png
PYTHONDONTWRITEBYTECODE=1 python3 examples/cvpr_vision_pipeline_en.py --out /tmp/cvpr_en.png

# 直接把任意 SVG 渲染成 @2x/@3x 高清 PNG 或矢量 PDF
python3 scripts/tikz_svg.py render diagram.svg -o diagram.png --pdf diagram.pdf --scale 2
```

### 自动几何与防 AI 味检查（`canvas.lint()`）
每次 `canvas.render()` 都会自动检查并报告：
- `PROSE`：节点超过 3 行或单行超过 30 字符
- `BOUNDS`：节点或文字标签越出画布边界
- `OVERLAP`：任意两个实心模块重叠
- `LABEL_OVERLAP` / `LABEL_HIT_NODE`：连线标签互相遮挡或撞框
- `WIRE_CROSS`：正交连线穿过无关模块（`ipc_bus` 进程管道边界允许合法穿越）

## 许可

MIT © 2026 Hakureirm
