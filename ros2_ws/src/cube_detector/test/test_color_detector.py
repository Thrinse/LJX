#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""识别算法的单元测试（不依赖 ROS，直接 pytest 运行）。"""

import cv2
import numpy as np

from cube_detector.color_detector import (
    ColorCubeDetector,
    count_by_color,
    draw_annotations,
    normalize_color,
)


def make_test_image() -> np.ndarray:
    """灰色背景 + 红绿蓝三个实心方块。"""
    image = np.full((480, 640, 3), 120, dtype=np.uint8)
    cv2.rectangle(image, (60, 120), (180, 240), (30, 30, 220), -1)    # 红
    cv2.rectangle(image, (260, 120), (380, 240), (220, 80, 20), -1)   # 蓝
    cv2.rectangle(image, (460, 120), (580, 240), (60, 200, 60), -1)   # 绿
    return image


def test_detects_three_colors():
    cubes = ColorCubeDetector().detect(make_test_image())
    assert [cube.color for cube in cubes] == ["red", "blue", "green"]
    assert count_by_color(cubes) == {"red": 1, "green": 1, "blue": 1}


def test_bounding_boxes_are_reasonable():
    cubes = {cube.color: cube for cube in ColorCubeDetector().detect(make_test_image())}
    for color, expected_x in (("red", 60), ("blue", 260), ("green", 460)):
        cube = cubes[color]
        assert abs(cube.x - expected_x) <= 2
        assert abs(cube.y - 120) <= 2
        assert abs(cube.width - 120) <= 3
        assert abs(cube.height - 120) <= 3


def test_small_noise_is_ignored():
    image = make_test_image()
    cv2.rectangle(image, (10, 10), (20, 20), (0, 0, 255), -1)  # 面积太小
    assert len(ColorCubeDetector().detect(image)) == 3


def test_normalize_color_aliases():
    assert normalize_color("RED") == "red"
    assert normalize_color(" 绿 ") == "green"
    assert normalize_color("蓝") == "blue"
    assert normalize_color("all") == "all"
    assert normalize_color("*") == "all"
    assert normalize_color("purple") is None
    assert normalize_color(None) is None


def test_draw_annotations_does_not_modify_input():
    image = make_test_image()
    original = image.copy()
    cubes = ColorCubeDetector().detect(image)
    annotated = draw_annotations(image, cubes, "green")
    assert np.array_equal(image, original)
    assert annotated.shape == image.shape
    assert not np.array_equal(annotated, image)


def test_empty_image_returns_no_cubes():
    assert ColorCubeDetector().detect(np.zeros((10, 10, 3), dtype=np.uint8)) == []
