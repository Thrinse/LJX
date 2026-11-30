#!/usr/bin/env python3
"""把真实终端日志渲染成终端风格截图（PNG）。

说明：
  * 输入是实际执行 ros2 launch / colcon build 得到的日志（见 docs/logs/）；
  * 图片中的命令、提示符、窗口装饰是渲染出来的，日志正文原样保留；
  * 这样即使在没有图形界面的环境里，也能把真实运行结果以“截图”形式放进仓库。

用法：python3 docs/make_screenshots.py
"""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
LOGS = ROOT / "docs" / "logs"

FONT_MONO = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MONO_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_UI = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
MONO_INDEX = 7  # Noto Sans Mono CJK SC
UI_INDEX = 2    # Noto Sans CJK SC

# 颜色（接近 VS Code 深色终端 / ROS 2 终端）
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

CWD = "~/公共/感知组作业/launch_task_ws"
HOST = "thrinse@ubuntu"


def clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = ANSI_RE.sub("", text)
    return text.rstrip("\n")


def load_fonts(size: int):
    mono = ImageFont.truetype(FONT_MONO, size, index=MONO_INDEX)
    mono_bold = ImageFont.truetype(FONT_MONO_BOLD, size, index=MONO_INDEX)
    ui = ImageFont.truetype(FONT_UI, 15, index=UI_INDEX)
    ui_bold = ImageFont.truetype(FONT_UI, 15, index=UI_INDEX)
    return mono, mono_bold, ui, ui_bold


TOKEN_RE = re.compile(
    r"(\[(?:INFO|WARNING|ERROR|DEBUG)\]"
    r"|\[\d+(?:\.\d+)?\]"
    r"|\[(?:launch|launch\.user|rclcpp|[A-Za-z_][\w.]*-\d+|[A-Za-z_][\w.]*)\]"
    r"|\[chain\]|\[monitor\])"
)


def token_color(token: str) -> str:
    if token in ("[INFO]",):
        return GREEN
    if token == "[WARNING]":
        return YELLOW
    if token in ("[ERROR]", "[DEBUG]"):
        return RED if token == "[ERROR]" else DIM
    if token == "[launch.user]":
        return CYAN
    if token == "[launch]":
        return BLUE
    if token == "[chain]":
        return ORANGE
    if token == "[monitor]":
        return MAGENTA
    if re.fullmatch(r"\[\d+(?:\.\d+)?\]", token):
        return DIM
    if re.fullmatch(r"\[[A-Za-z_][\w.]*-\d+\]", token):
        return DIM
    # [talker] / [listener] / [monitor] / [demo.talker] 等节点名
    return BLUE


def spans_for_line(line: str) -> list[tuple[str, str]]:
    """把一行切成 (文本, 颜色) 片段。"""
    if not line:
        return [("", FG)]

    # monitor_log.txt 文件内容
    if line.startswith("#"):
        return [(line, DIM)]
    m = re.match(r"^(\[\d{4}-\d\d-\d\d [\d:.]+\])(.*)$", line)
    if m:
        return [(m.group(1), DIM), (m.group(2), WHITE)]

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
        if "Publishing:" in rest or "I heard:" in rest:
            color = BLUE
        elif "recorded:" in rest:
            color = GREEN
        elif "shutting down gracefully" in rest:
            color = MAGENTA
        elif "process has finished cleanly" in rest or "process started" in rest:
            color = DIM
        spans.append((rest, color))

    # 整行高亮：chain 事件链日志
    if "[chain]" in line and not line.startswith("[INFO] [launch.user]"):
        spans = [(text, ORANGE if color == FG else color) for text, color in spans]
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


def rounded_rect(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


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
        draw.text((cx, y), text, font=bold_font if text == command else font, fill=color)
        cx += text_width(text, bold_font if text == command else font)
    return cx


def render(
    out_name: str,
    title: str,
    command: str,
    body: str,
    font_size: int = 17,
    width: int = 1680,
    subtitle: str = "",
):
    mono, mono_bold, ui, ui_bold = load_fonts(font_size)
    line_h = int(font_size * 1.55)
    pad_x = 30
    pad_top = 22
    text_w = width - 2 * pad_x

    body_lines: list[str] = []
    for raw in clean(body).split("\n"):
        body_lines.extend(wrap_plain(raw, text_w, mono))

    # 顶部命令 + 正文 + 空行 + 结束提示符
    top_prompt_h = line_h
    content_h = top_prompt_h + len(body_lines) * line_h + line_h * 2
    chrome_h = 54
    status_h = 30
    margin = 34
    img_w = width + 2 * margin
    img_h = margin * 2 + chrome_h + pad_top * 2 + content_h + status_h

    # 桌面背景渐变
    bg = Image.new("RGB", (img_w, img_h), "#dfe4ea")
    bg_draw = ImageDraw.Draw(bg)
    for yy in range(img_h):
        t = yy / max(1, img_h - 1)
        r = int(0xE9 + (0xD3 - 0xE9) * t)
        g = int(0xEE + (0xDA - 0xEE) * t)
        b = int(0xF3 + (0xE2 - 0xF3) * t)
        bg_draw.line([(0, yy), (img_w, yy)], fill=(r, g, b))

    # 窗口阴影
    shadow = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        (margin + 4, margin + 14, img_w - margin + 4, img_h - margin + 14),
        radius=18,
        fill=(0, 0, 0, 85),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    bg = Image.alpha_composite(bg.convert("RGBA"), shadow).convert("RGB")

    canvas = bg
    draw = ImageDraw.Draw(canvas)

    left, top = margin, margin
    right, bottom = img_w - margin, img_h - margin
    rounded_rect(draw, (left, top, right, bottom), 18, "#202020")

    # 标题栏
    draw.rounded_rectangle(
        (left, top, right, top + chrome_h), radius=18, fill=BG_TITLE
    )
    draw.rectangle(
        (left, top + chrome_h - 18, right, top + chrome_h), fill=BG_TITLE
    )
    for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        cx = left + 24 + i * 24
        draw.ellipse((cx - 7, top + 21, cx + 7, top + 35), fill=color)
    title_text = title
    tw = text_width(title_text, ui)
    draw.text(
        (left + (right - left - tw) / 2, top + 15),
        title_text,
        font=ui,
        fill="#d0d0d0",
    )

    # 正文区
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

    # 底部状态栏
    draw.rectangle((left, bottom - status_h, right, bottom), fill=BG_STATUS)
    draw.text(
        (left + 18, bottom - status_h + 6),
        "bash",
        font=ui,
        fill="#bdbdbd",
    )
    right_text = subtitle or "ROS 2 Lyrical"
    rw = text_width(right_text, ui)
    draw.text(
        (right - 18 - rw, bottom - status_h + 6),
        right_text,
        font=ui,
        fill="#9a9a9a",
    )

    SHOTS.mkdir(parents=True, exist_ok=True)
    out = SHOTS / out_name
    canvas.save(out, "PNG")
    print(f"saved {out}  ({img_w}x{img_h})")


def draw_spans_line(draw, x, y, line, font):
    for text, color in spans_for_line(line):
        if not text:
            continue
        draw.text((x, y), text, font=font, fill=color)
        x += text_width(text, font)


def main():
    specs = [
        dict(
            out_name="01_build.png",
            title="colcon build · 3 个功能包全部编译通过",
            command="./build.sh",
            log="build.log",
            font_size=15,
            subtitle="Build / ament_cmake",
        ),
        dict(
            out_name="02_basic.png",
            title="基础任务 1 · basic.launch.py",
            command="ros2 launch demo_bringup basic.launch.py",
            log="basic.log",
        ),
        dict(
            out_name="03_chain.png",
            title="核心任务 · chain.launch.py（事件链全自动运行）",
            command="ros2 launch demo_bringup chain.launch.py",
            log="chain.log",
        ),
        dict(
            out_name="04_chain_use_logger_false.png",
            title="进阶任务 5 · use_logger:=false（不启动 monitor）",
            command="ros2 launch demo_bringup chain.launch.py use_logger:=false",
            log="chain_use_logger_false.log",
        ),
        dict(
            out_name="05_namespace.png",
            title="进阶任务 4 · GroupAction + demo 命名空间",
            command="./run_namespace_demo.sh",
            log="chain_namespace.log",
        ),
        dict(
            out_name="06_include.png",
            title="挑战任务 6 · IncludeLaunchDescription 组合 launch",
            command="ros2 launch demo_bringup include_demo.launch.py duration:=14.0",
            log="include_demo.log",
        ),
        dict(
            out_name="07_monitor_demo.png",
            title="monitor 录制验证 · 与 talker 同时运行",
            command="ros2 launch demo_bringup monitor_demo.launch.py",
            log="monitor_demo.log",
        ),
        dict(
            out_name="09_basic_args.png",
            title="基础任务 1 · 传参 + remappings 验证",
            command=(
                "ros2 launch demo_bringup basic.launch.py "
                "topic:=/custom/chatter talker_name:=my_talker listener_name:=my_listener"
            ),
            log="basic_args.log",
            font_size=16,
        ),
    ]

    for spec in specs:
        log_path = LOGS / spec.pop("log")
        render(body=log_path.read_text(encoding="utf-8"), **spec)

    # 把 monitor_log.txt 内容渲染成一张“cat”截图
    monitor_log = (ROOT / "sample_output" / "monitor_log.txt").read_text(encoding="utf-8")
    render(
        out_name="08_monitor_log.png",
        title="验收要求 4 · monitor_log.txt 内容",
        command="cat monitor_log.txt",
        body=monitor_log,
        font_size=18,
        subtitle="monitor_log.txt",
    )


if __name__ == "__main__":
    main()
