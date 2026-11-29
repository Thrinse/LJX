#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""方块识别核心算法（与 ROS 解耦，方便单元测试）。

思路：
  1. BGR -> HSV，按红/绿/蓝各自的 HSV 区间做阈值分割；
  2. 开运算去掉噪点、闭运算补洞；
  3. 提取外轮廓，按面积 / 长宽比 / 填充率过滤，得到方块包围框。
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

# 支持的颜色（顺序用于输出排序 / 状态展示）
COLOR_NAMES: Tuple[str, ...] = ("red", "green", "blue")

# HSV 阈值。OpenCV 中 H ∈ [0, 180], S/V ∈ [0, 255]。
# 红色跨越 0 度，需要两段。
COLOR_RANGES: Dict[str, List[Tuple[Tuple[int, int, int], Tuple[int, int, int]]]] = {
    "red": [
        ((0, 110, 70), (12, 255, 255)),
        ((168, 110, 70), (180, 255, 255)),
    ],
    "green": [
        ((38, 80, 50), (80, 255, 255)),
    ],
    "blue": [
        ((88, 110, 60), (128, 255, 255)),
    ],
}

# 绘制时使用的 BGR 颜色
COLOR_BGR: Dict[str, Tuple[int, int, int]] = {
    "red": (0, 0, 255),
    "green": (0, 200, 0),
    "blue": (255, 120, 0),
}

# 控制台输入的别名（大小写不敏感，中文也可以）
COLOR_ALIASES: Dict[str, str] = {
    "r": "red", "red": "red", "红": "red", "红色": "red",
    "g": "green", "green": "green", "绿": "green", "绿色": "green",
    "b": "blue", "blue": "blue", "蓝": "blue", "蓝色": "blue",
    "a": "all", "all": "all", "全部": "all", "所有": "all", "*": "all",
}


def normalize_color(text: Optional[str]) -> Optional[str]:
    """把用户输入规范化成 red/green/blue/all；无法识别时返回 None。"""
    if text is None:
        return None
    return COLOR_ALIASES.get(str(text).strip().lower())


@dataclass
class Cube:
    """一个方块的检测结果（像素坐标）。"""

    color: str
    x: int
    y: int
    width: int
    height: int
    area: float
    fill_ratio: float

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2.0

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2.0


class ColorCubeDetector:
    """基于 HSV 阈值 + 轮廓分析的彩色方块检测器。"""

    def __init__(
        self,
        min_area_ratio: float = 0.002,
        kernel_size: int = 5,
        max_aspect_ratio: float = 3.0,
        min_fill_ratio: float = 0.45,
    ) -> None:
        self.min_area_ratio = float(min_area_ratio)
        self.kernel_size = int(kernel_size)
        self.max_aspect_ratio = float(max_aspect_ratio)
        self.min_fill_ratio = float(min_fill_ratio)
        self._kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (self.kernel_size, self.kernel_size)
        )

    def build_mask(self, hsv: np.ndarray, color: str) -> np.ndarray:
        """返回某种颜色的二值掩码。"""
        mask = np.zeros(hsv.shape[:2], dtype=np.uint8)
        for lower, upper in COLOR_RANGES[color]:
            mask |= cv2.inRange(hsv, np.array(lower, np.uint8), np.array(upper, np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self._kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self._kernel)
        return mask

    def detect(self, bgr: np.ndarray) -> List[Cube]:
        """检测图中所有红/绿/蓝方块，按从左到右排序。"""
        if bgr is None or bgr.size == 0:
            return []

        height, width = bgr.shape[:2]
        frame_area = float(width * height)
        min_area = self.min_area_ratio * frame_area
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

        cubes: List[Cube] = []
        for color in COLOR_NAMES:
            mask = self.build_mask(hsv, color)
            contours, _ = cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            for contour in contours:
                area = float(cv2.contourArea(contour))
                if area < min_area:
                    continue

                x, y, w, h = cv2.boundingRect(contour)
                if w == 0 or h == 0:
                    continue
                aspect = max(w / h, h / w)
                fill_ratio = area / float(w * h)
                if aspect > self.max_aspect_ratio or fill_ratio < self.min_fill_ratio:
                    continue

                cubes.append(
                    Cube(
                        color=color,
                        x=int(x),
                        y=int(y),
                        width=int(w),
                        height=int(h),
                        area=area,
                        fill_ratio=round(fill_ratio, 3),
                    )
                )

        cubes.sort(key=lambda cube: cube.x)
        return cubes


def count_by_color(cubes: List[Cube]) -> Dict[str, int]:
    """统计每种颜色的数量。"""
    counts = {name: 0 for name in COLOR_NAMES}
    for cube in cubes:
        counts[cube.color] = counts.get(cube.color, 0) + 1
    return counts


def draw_annotations(
    bgr: np.ndarray,
    cubes: List[Cube],
    target_color: str,
    counts: Optional[Dict[str, int]] = None,
) -> np.ndarray:
    """把目标颜色的方块框、中心点和状态栏画到图像上，返回新图像。"""
    annotated = bgr.copy()
    height, width = annotated.shape[:2]
    counts = counts or count_by_color(cubes)

    targets = [c for c in cubes if target_color == "all" or c.color == target_color]
    for cube in targets:
        color = COLOR_BGR[cube.color]
        cv2.rectangle(
            annotated,
            (cube.x, cube.y),
            (cube.x + cube.width, cube.y + cube.height),
            color,
            2,
            cv2.LINE_AA,
        )
        center = (int(cube.center_x), int(cube.center_y))
        cv2.circle(annotated, center, 3, color, -1, cv2.LINE_AA)
        cv2.drawMarker(
            annotated, center, color, cv2.MARKER_CROSS, 10, 1, cv2.LINE_AA
        )

        label = f"{cube.color.upper()} {cube.fill_ratio * 100:.0f}%"
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale, thickness = 0.5, 1
        (text_w, text_h), baseline = cv2.getTextSize(label, font, scale, thickness)
        label_x = max(0, min(cube.x, width - text_w - 8))
        label_y = max(text_h + 6, cube.y)
        cv2.rectangle(
            annotated,
            (label_x, label_y - text_h - baseline - 4),
            (label_x + text_w + 8, label_y),
            color,
            -1,
        )
        cv2.putText(
            annotated,
            label,
            (label_x + 4, label_y - baseline - 1),
            font,
            scale,
            (255, 255, 255),
            thickness,
            cv2.LINE_AA,
        )

    # 顶部状态栏：当前目标颜色 + 三种颜色各自的数量
    bar_height = 32
    overlay = annotated.copy()
    cv2.rectangle(overlay, (0, 0), (width, bar_height), (25, 25, 25), -1)
    cv2.addWeighted(overlay, 0.6, annotated, 0.4, 0.0, annotated)

    status = (
        f"TARGET: {target_color.upper()}   "
        f"RED: {counts.get('red', 0)}  GREEN: {counts.get('green', 0)}  "
        f"BLUE: {counts.get('blue', 0)}   ({width}x{height})"
    )
    cv2.putText(
        annotated,
        status,
        (10, 22),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (240, 240, 240),
        1,
        cv2.LINE_AA,
    )

    if not targets:
        message = f"No {target_color} cube detected"
        cv2.putText(
            annotated,
            message,
            (10, bar_height + 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )

    return annotated
