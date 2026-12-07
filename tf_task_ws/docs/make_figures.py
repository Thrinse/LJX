#!/usr/bin/env python3
"""把本次作业的真实运行日志渲染成终端风格截图，并用实测数据画两张示意图。

说明：
  * 截图里的命令、窗口装饰是渲染出来的，正文是 docs/logs/ 下原样的日志；
  * `02_turtle_path.png` 用 `docs/logs/02_pose_track.csv`（&/turtle1/pose 实录，约 62 Hz）绘制；
  * `03_laser_geometry.png` 是按 tf2_echo 实测值（0.35 m / 0.18 m / 10°）画的示意图。

用法：
  python3 docs/make_figures.py
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
LOGS = ROOT / "docs" / "logs"

FONT_MONO = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MONO_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_UI = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO_INDEX = 7  # Noto Sans Mono CJK SC
UI_INDEX = 2    # Noto Sans CJK SC

BG = "#1e1e1e"
BG_TITLE = "#2d2d2d"
BG_STATUS = "#252526"
FG = "#d4d4d4"
DIM = "#8b8b8b"
GREEN = "#89d185"
YELLOW = "#e5c07b"
RED = "#f48771"
BLUE = "#569cd6"
CYAN = "#4fc1ff"
ORANGE = "#d7ba7d"
MAGENTA = "#c586c0"
WHITE = "#f0f0f0"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

CWD = "~/公共/感知组作业/tf_task_ws"
HOST = "thrinse@ubuntu"

TOKEN_RE = re.compile(
    r"(\[(?:INFO|WARNING|ERROR|DEBUG|PASS|FAIL)\]"
    r"|\[(?:launch|ros2run|rclcpp|turtlesim_node-\d+|turtle_tf_broadcaster-\d+|[A-Za-z_][\w.]*-\d+)\]"
    r"|\[(?:static_tf_broadcaster|turtle_tf_broadcaster|tf_listener|tf2_echo)\]"
    r")"
)


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = ANSI_RE.sub("", text)
    return text.rstrip("\n")


def load_fonts(size: int):
    mono = ImageFont.truetype(FONT_MONO, size, index=MONO_INDEX)
    mono_bold = ImageFont.truetype(FONT_MONO_BOLD, size, index=MONO_INDEX)
    ui = ImageFont.truetype(FONT_UI, 15, index=UI_INDEX)
    return mono, mono_bold, ui


def token_color(token: str) -> str:
    if token == "[INFO]":
        return GREEN
    if token == "[WARNING]":
        return YELLOW
    if token == "[ERROR]":
        return RED
    if token == "[PASS]":
        return GREEN
    if token == "[FAIL]":
        return RED
    if token == "[launch]":
        return CYAN
    if token == "[ros2run]":
        return MAGENTA
    if token == "[rclcpp]":
        return DIM
    if re.fullmatch(r"\[[A-Za-z_][\w.]*-\d+\]", token):
        return DIM
    # 节点名标签
    return BLUE


def spans_for_line(line: str) -> list[tuple[str, str]]:
    if not line:
        return [("", FG)]

    spans: list[tuple[str, str]] = []
    pos = 0
    for match in TOKEN_RE.finditer(line):
        if match.start() > pos:
            spans.append((line[pos:match.start()], FG))
        token = match.group(0)
        spans.append((token, token_color(token)))
        pos = match.end()
    if pos < len(line):
        rest = line[pos:]
        color = FG
        if rest.strip().startswith("- Translation") or rest.strip().startswith("- Rotation"):
            color = CYAN
        elif rest.strip().startswith("At time"):
            color = DIM
        elif rest.strip().startswith(("0.", "-0.", " 0.")) and "Matrix" not in rest:
            color = DIM
        elif "Built target" in rest:
            color = DIM
        elif rest.strip().startswith(("Starting >>>", "Finished <<<", "Summary:")):
            color = GREEN
        spans.append((rest, color))
    return spans or [("", FG)]


def text_width(text: str, font) -> float:
    return font.getlength(text)


def wrap_plain(line: str, max_px: float, font) -> list[str]:
    if text_width(line, font) <= max_px:
        return [line]
    out: list[str] = []
    current = ""
    for ch in line:
        if text_width(current + ch, font) <= max_px:
            current += ch
            continue
        cut = current.rfind(" ")
        if cut > len(current) * 0.55:
            out.append(current[:cut])
            current = current[cut + 1:] + ch
        else:
            out.append(current)
            current = ch
    if current:
        out.append(current)
    return out


def draw_prompt(draw, x, y, font, bold_font, command: str):
    segments = [
        (HOST, "#6cc644"),
        (":", FG),
        (CWD, "#4f9cf9"),
        ("$ ", FG),
        (command, WHITE),
    ]
    cx = x
    for text, color in segments:
        f = bold_font if text == command else font
        draw.text((cx, y), text, font=f, fill=color)
        cx += text_width(text, f)
    return cx


def draw_spans_line(draw, x, y, line, font):
    for text, color in spans_for_line(line):
        if not text:
            continue
        draw.text((x, y), text, font=font, fill=color)
        x += text_width(text, font)


def render(out_name: str, title: str, command: str, body: str,
           font_size: int = 16, width: int = 1680, subtitle: str = "") -> None:
    mono, mono_bold, ui = load_fonts(font_size)
    line_h = int(font_size * 1.55)
    pad_x = 30
    pad_top = 22
    text_w = width - 2 * pad_x

    body_lines: list[str] = []
    for raw in clean(body).split("\n"):
        body_lines.extend(wrap_plain(raw, text_w, mono))

    top_prompt_h = line_h
    content_h = top_prompt_h + len(body_lines) * line_h + line_h * 2
    chrome_h = 54
    status_h = 30
    margin = 34
    img_w = width + 2 * margin
    img_h = margin * 2 + chrome_h + pad_top * 2 + content_h + status_h

    bg = Image.new("RGB", (img_w, img_h), "#dfe4ea")
    bg_draw = ImageDraw.Draw(bg)
    for yy in range(img_h):
        t = yy / max(1, img_h - 1)
        r = int(0xE9 + (0xD3 - 0xE9) * t)
        g = int(0xEE + (0xDA - 0xEE) * t)
        b = int(0xF3 + (0xE2 - 0xF3) * t)
        bg_draw.line([(0, yy), (img_w, yy)], fill=(r, g, b))

    shadow = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        (margin + 4, margin + 14, img_w - margin + 4, img_h - margin + 14),
        radius=18, fill=(0, 0, 0, 85),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    canvas = Image.alpha_composite(bg.convert("RGBA"), shadow).convert("RGB")
    draw = ImageDraw.Draw(canvas)

    left, top = margin, margin
    right, bottom = img_w - margin, img_h - margin
    draw.rounded_rectangle((left, top, right, bottom), radius=18, fill="#202020")
    draw.rounded_rectangle((left, top, right, top + chrome_h), radius=18, fill=BG_TITLE)
    draw.rectangle((left, top + chrome_h - 18, right, top + chrome_h), fill=BG_TITLE)
    for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        cx = left + 24 + i * 24
        draw.ellipse((cx - 7, top + 21, cx + 7, top + 35), fill=color)
    tw = text_width(title, ui)
    draw.text((left + (right - left - tw) / 2, top + 15), title, font=ui, fill="#d0d0d0")

    body_top = top + chrome_h
    draw.rectangle((left, body_top, right, bottom - status_h), fill=BG)
    x = left + pad_x
    y = body_top + pad_top
    draw_prompt(draw, x, y, mono, mono_bold, command)
    y += line_h
    for line in body_lines:
        draw_spans_line(draw, x, y, line, mono)
        y += line_h
    y += line_h // 2
    draw_prompt(draw, x, y, mono, mono_bold, "")

    draw.rectangle((left, bottom - status_h, right, bottom), fill=BG_STATUS)
    draw.text((left + 18, bottom - status_h + 6), "bash", font=ui, fill="#bdbdbd")
    right_text = subtitle or "ROS 2 Lyrical"
    rw = text_width(right_text, ui)
    draw.text((right - 18 - rw, bottom - status_h + 6), right_text, font=ui, fill="#9a9a9a")

    SHOTS.mkdir(parents=True, exist_ok=True)
    out = SHOTS / out_name
    canvas.save(out, "PNG")
    print(f"saved {out}  ({img_w}x{img_h})")


# ------------------------------------------------------------------ 日志裁剪


def frames_of(log_text: str) -> list[list[str]]:
    """把 tf2_echo 的输出按 "At time" 切成帧，丢掉启动时的 Waiting for transform。"""
    frames: list[list[str]] = []
    current: list[str] = []
    for line in clean(log_text).split("\n"):
        if line.startswith("At time"):
            if current:
                frames.append(current)
            current = [line]
        elif current:
            current.append(line)
    if current:
        frames.append(current)
    return frames


def trim_frames(log_text: str, first: int = 2, last: int = 0) -> str:
    frames = frames_of(log_text)
    if not frames:
        return clean(log_text)
    chosen = frames[:first]
    if last:
        chosen = chosen + [["… 中间运动过程省略 …"]] + frames[-last:]
    return "\n".join("\n".join(f) for f in chosen)


def main() -> None:
    specs = [
        dict(out_name="01_build.png", title="colcon build · tf_homework 编译通过",
             command="./build.sh", log="build.log", font_size=15,
             subtitle="Build / ament_cmake"),
        dict(out_name="02_static_broadcaster.png", title="第 1 题 · 静态广播节点启动",
             command="ros2 run tf_homework static_tf_broadcaster",
             log="01_static_broadcaster.log", font_size=17),
        dict(out_name="04_listener.png", title="第 3 题 · 监听器每 1 s 打印一次 base_link <- laser",
             command="ros2 run tf_homework tf_listener",
             log="03_tf_listener.log", font_size=15, trim="lines", n=9),
        dict(out_name="05_turtle_launch.png", title="第 2 题 · turtlesim + 动态广播节点",
             command="ros2 launch tf_homework turtle_tf.launch.py",
             log="02_turtle_launch.log", font_size=16),
        dict(out_name="07_view_frames.png", title="TF 树 · ros2 run tf2_tools view_frames",
             command="ros2 run tf2_tools view_frames",
             log="02_view_frames.log", font_size=15),
        dict(out_name="08_verify.png", title="自动验收 · ./run.sh verify（11 项全部 PASS）",
             command="./run.sh verify", log="verify.log", font_size=14,
             trim="tail", n=24),
    ]

    for spec in specs:
        spec = dict(spec)
        log_name = spec.pop("log")
        body = (LOGS / log_name).read_text(encoding="utf-8")
        mode = spec.pop("trim", None)
        n = spec.pop("n", 0)
        if mode == "lines":
            body = "\n".join(clean(body).split("\n")[:n])
        elif mode == "tail":
            body = "\n".join(clean(body).split("\n")[-n:])
        render(body=body, **spec)

    # tf2_echo 的两张：第 1 题取前 2 帧；第 2 题取运动开始和结束的帧
    render(
        out_name="03_tf2_echo_base_link_laser.png",
        title="第 1 题验收 · tf2_echo base_link laser",
        command="ros2 run tf2_ros tf2_echo base_link laser",
        body=trim_frames((LOGS / "01_tf2_echo.log").read_text(encoding="utf-8"), first=2),
        font_size=15,
    )
    render(
        out_name="06_tf2_echo_world_turtle1.png",
        title="第 2 题验收 · tf2_echo world turtle1（小乌龟运动时）",
        command="ros2 run tf2_ros tf2_echo world turtle1",
        body=trim_frames((LOGS / "02_tf2_echo.log").read_text(encoding="utf-8"),
                         first=2, last=2),
        font_size=15,
    )

    # view_frames 的 dot 图
    if (LOGS / "frames.png").exists():
        shutil.copy(LOGS / "frames.png", SHOTS / "tf_tree.png")
        print(f"saved {SHOTS / 'tf_tree.png'}")

    plot_turtle_path()
    plot_laser_geometry()


# ------------------------------------------------------------------ 数据图


def _cjk_font() -> str:
    try:
        font_manager.fontManager.addfont(
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
    except Exception:  # noqa: BLE001 - 字体缺失时退回默认字体
        pass
    names = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Noto Sans CJK JP", "Noto Sans CJK SC", "WenQuanYi Zen Hei"):
        if name in names:
            return name
    return "DejaVu Sans"


def plot_turtle_path() -> None:
    csv = LOGS / "02_pose_track.csv"
    if not csv.exists():
        return
    data = np.loadtxt(csv, delimiter=",", ndmin=2)
    x, y, theta = data[:, 0], data[:, 1], data[:, 2]

    plt.rcParams["font.family"] = _cjk_font()
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7.2, 6.4), dpi=160)
    fig.patch.set_facecolor("#f7f7fa")
    ax.set_facecolor("#ffffff")

    t = np.arange(len(x))
    ax.scatter(x, y, c=t, cmap="viridis", s=6, alpha=0.55, linewidths=0,
               label="/turtle1/pose（62 Hz 实录）")
    ax.plot(x, y, color="#555555", lw=0.6, alpha=0.5)

    # 每隔一段画一个朝向箭头，直观看到 yaw 的变化
    for idx in np.linspace(0, len(x) - 1, 9).astype(int):
        ax.arrow(x[idx], y[idx], 0.45 * np.cos(theta[idx]), 0.45 * np.sin(theta[idx]),
                 head_width=0.18, head_length=0.16, fc="#d9534f", ec="#d9534f", lw=1.0)

    ax.plot(x[0], y[0], "o", ms=8, mfc="#2e7d32", mec="white", mew=1.2, label="起点")
    ax.plot(x[-1], y[-1], "s", ms=8, mfc="#1565c0", mec="white", mew=1.2, label="终点")
    ax.text(x[0] + 0.2, y[0] + 0.2, f"({x[0]:.2f}, {y[0]:.2f})", fontsize=8, color="#2e7d32")
    ax.text(x[-1] + 0.2, y[-1] - 0.35, f"({x[-1]:.2f}, {y[-1]:.2f})", fontsize=8, color="#1565c0")

    ax.set_xlim(0, 11.09)
    ax.set_ylim(0, 11.09)
    ax.set_aspect("equal")
    ax.set_xlabel("world x [m]")
    ax.set_ylabel("world y [m]")
    ax.set_title("world -> turtle1：小乌龟实际运动轨迹（由 /tf 同源位姿绘制）", fontsize=11)
    ax.grid(True, ls=":", color="#cccccc", lw=0.7)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)
    ax.text(0.985, 0.02,
            "红色箭头 = 该点的 turtle1 朝向（yaw）\n数据：本次运行 docs/logs/02_pose_track.csv",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5, color="#666666")
    fig.tight_layout()
    out = SHOTS / "turtle_path.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"saved {out}")


def plot_laser_geometry() -> None:
    """按实测变换画 base_link -> laser 的侧视示意图（单位 m，比例真实）。"""
    plt.rcParams["font.family"] = _cjk_font()
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(7.2, 4.8), dpi=160)
    fig.patch.set_facecolor("#f7f7fa")
    ax.set_facecolor("#ffffff")

    lx, lz = 0.35, 0.18
    pitch = np.deg2rad(10.0)

    # ---- base_link 坐标系
    ax.annotate("", xy=(0.26, 0), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color="#d9534f", lw=2.2))
    ax.annotate("", xy=(0, 0.26), xytext=(0, 0),
                arrowprops=dict(arrowstyle="-|>", color="#2e7d32", lw=2.2))
    ax.text(0.27, 0.012, "base_link x", color="#d9534f", fontsize=9, va="bottom")
    ax.text(0.012, 0.265, "base_link z", color="#2e7d32", fontsize=9)
    ax.plot(0, 0, "o", ms=7, color="#333333", zorder=5)
    ax.text(-0.03, -0.03, "base_link\n(机器人中心)", fontsize=8, ha="right", va="top",
            color="#333333")

    # ---- laser 坐标系（x 轴低头 10°）
    ax.plot(lx, lz, "o", ms=9, mfc="#1565c0", mec="white", mew=1.2, zorder=5)
    ax.text(lx + 0.02, lz + 0.025, "laser", color="#1565c0", fontsize=9, va="bottom")
    ax.annotate("", xy=(lx + 0.28 * np.cos(pitch), lz - 0.28 * np.sin(pitch)),
                xytext=(lx, lz),
                arrowprops=dict(arrowstyle="-|>", color="#1565c0", lw=2.2))
    ax.annotate("", xy=(lx - 0.24 * np.sin(pitch), lz - 0.24 * np.cos(pitch)),
                xytext=(lx, lz),
                arrowprops=dict(arrowstyle="-|>", color="#f0ad4e", lw=2.2))
    tip_x, tip_z = lx + 0.28 * np.cos(pitch), lz - 0.28 * np.sin(pitch)
    ax.text(tip_x + 0.01, tip_z - 0.03, "laser x", color="#1565c0", fontsize=9, va="top")
    zx, zz = lx - 0.24 * np.sin(pitch), lz - 0.24 * np.cos(pitch)
    ax.text(zx - 0.02, zz - 0.03, "laser z", color="#f0ad4e", fontsize=9,
            ha="right", va="top")

    # ---- 尺寸标注：0.35 m（水平）+ 0.18 m（竖直）
    ax.plot([0.35, 0.35], [0, -0.12], color="#bbbbbb", lw=0.8, ls=":", zorder=1)
    ax.annotate("", xy=(lx, -0.10), xytext=(0, -0.10),
                arrowprops=dict(arrowstyle="<->", color="#777777", lw=1.1,
                                shrinkA=0, shrinkB=0))
    ax.plot([0, 0], [0, -0.12], color="#bbbbbb", lw=0.8, ls=":")
    ax.text(lx / 2, -0.125, "0.35 m", ha="center", va="top", fontsize=9, color="#555555")

    ax.plot([0, lx], [0, 0], color="#bbbbbb", lw=0.8, ls=":", zorder=1)
    ax.plot([lx, lx + 0.09], [lz, lz], color="#bbbbbb", lw=0.8, ls=":", zorder=1)
    ax.annotate("", xy=(lx + 0.08, 0), xytext=(lx + 0.08, lz),
                arrowprops=dict(arrowstyle="<->", color="#777777", lw=1.1,
                                shrinkA=0, shrinkB=0))
    ax.text(lx + 0.10, lz / 2, "0.18 m", va="center", fontsize=9, color="#555555")

    # ---- 俯仰角弧线（从 base_link x 方向量到 laser x 方向）
    arc = np.linspace(0, -pitch, 30)
    ax.plot(lx + 0.11 * np.cos(arc), lz + 0.11 * np.sin(arc),
            color="#d9534f", lw=1.3, zorder=3)
    ax.text(lx + 0.115, lz - 0.035, "10°", color="#d9534f", fontsize=9)

    ax.set_xlim(-0.16, 0.78)
    ax.set_ylim(-0.24, 0.44)
    ax.set_aspect("equal")
    ax.set_xlabel("base_link x [m]")
    ax.set_ylabel("base_link z [m]")
    ax.set_title("base_link -> laser：雷达安装位置与俯仰角（按实测变换绘制）", fontsize=11)
    ax.grid(True, ls=":", color="#cccccc", lw=0.7)
    ax.text(0.985, 0.02,
            "tf2_echo base_link laser\n"
            "translation = [0.350, 0.000, 0.180]\n"
            "rotation RPY(degree) = [0.000, 10.000, 0.000]",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5,
            color="#666666", family="DejaVu Sans")
    fig.tight_layout()
    out = SHOTS / "laser_geometry.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
