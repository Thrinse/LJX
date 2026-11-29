#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""方块识别节点。

话题通信（订阅/发布）：
  /camera/compressed            sensor_msgs/CompressedImage  输入：相机图像（可重映射）
  /detector/annotated/compressed sensor_msgs/CompressedImage  输出：画好框的标注图（给 Foxglove）
  /detector/annotated           sensor_msgs/Image             输出：原始标注图（可选，给 RViz/rqt）
  /detector/objects             cube_interfaces/CubeDetectionArray  输出：结构化检测结果
  /detector/status              std_msgs/String               输出：一行状态文本

服务通信：
  /detector/set_target_color    cube_interfaces/SetTargetColor  在控制台指定要识别的颜色
"""

import time
from typing import List

import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import String

from cube_interfaces.msg import CubeDetection, CubeDetectionArray
from cube_interfaces.srv import SetTargetColor

from .color_detector import (
    COLOR_NAMES,
    ColorCubeDetector,
    Cube,
    count_by_color,
    draw_annotations,
    normalize_color,
)


class CubeDetectorNode(Node):
    """订阅相机图像，检测红/绿/蓝方块，并通过服务切换识别目标颜色。"""

    def __init__(self) -> None:
        super().__init__("cube_detector")

        # ---------------- 参数 ----------------
        self.declare_parameter("image_topic", "/camera/compressed")
        self.declare_parameter("annotated_topic", "/detector/annotated/compressed")
        self.declare_parameter("raw_topic", "/detector/annotated")
        self.declare_parameter("detections_topic", "/detector/objects")
        self.declare_parameter("status_topic", "/detector/status")
        self.declare_parameter("service_name", "/detector/set_target_color")
        self.declare_parameter("target_color", "all")
        self.declare_parameter("min_area_ratio", 0.002)
        self.declare_parameter("publish_raw", False)

        image_topic = self.get_parameter("image_topic").value
        annotated_topic = self.get_parameter("annotated_topic").value
        raw_topic = self.get_parameter("raw_topic").value
        detections_topic = self.get_parameter("detections_topic").value
        status_topic = self.get_parameter("status_topic").value
        service_name = self.get_parameter("service_name").value
        self.publish_raw = bool(self.get_parameter("publish_raw").value)

        requested = self.get_parameter("target_color").value
        self.target_color = normalize_color(requested) or "all"

        # ---------------- 状态 ----------------
        self.bridge = CvBridge()
        self.detector = ColorCubeDetector(
            min_area_ratio=float(self.get_parameter("min_area_ratio").value)
        )
        self.last_cubes: List[Cube] = []
        self.last_frame_size = (0, 0)
        self.frames_received = 0
        self._fps = 0.0
        self._last_frame_time = None

        # ---------------- 话题通信 ----------------
        self.image_sub = self.create_subscription(
            CompressedImage, image_topic, self.on_image, qos_profile_sensor_data
        )
        self.annotated_pub = self.create_publisher(
            CompressedImage, annotated_topic, 5
        )
        self.detections_pub = self.create_publisher(
            CubeDetectionArray, detections_topic, 10
        )
        self.status_pub = self.create_publisher(String, status_topic, 10)
        self.raw_pub = (
            self.create_publisher(Image, raw_topic, 5) if self.publish_raw else None
        )

        # ---------------- 服务通信 ----------------
        self.set_color_srv = self.create_service(
            SetTargetColor, service_name, self.on_set_target_color
        )

        self.get_logger().info(
            f"方块识别节点已启动 | 图像话题: {image_topic} | "
            f"标注图: {annotated_topic} | 服务: {service_name} | "
            f"当前目标颜色: {self.target_color}"
        )

    # ------------------------------------------------------------------
    # 话题回调：每来一帧图像就做一次识别
    # ------------------------------------------------------------------
    def on_image(self, msg: CompressedImage) -> None:
        try:
            frame = self.bridge.compressed_imgmsg_to_cv2(msg, desired_encoding="bgr8")
        except Exception as exc:  # cv_bridge 可能抛 CvBridgeError / ValueError
            self.get_logger().error(
                f"图像解码失败（format={msg.format}）: {exc}",
                throttle_duration_sec=2.0,
            )
            return

        cubes = self.detector.detect(frame)
        counts = count_by_color(cubes)
        targets = [
            c for c in cubes if self.target_color == "all" or c.color == self.target_color
        ]

        annotated = draw_annotations(frame, cubes, self.target_color, counts)
        self.publish_annotated(annotated, msg.header)
        self.publish_detections(cubes, frame.shape, msg.header, counts, len(targets))
        self.publish_status(counts, len(targets))

        self.last_cubes = cubes
        self.last_frame_size = (frame.shape[1], frame.shape[0])
        self.frames_received += 1

        now = time.monotonic()
        if self._last_frame_time is not None:
            dt = now - self._last_frame_time
            if dt > 1e-6:
                instant = 1.0 / dt
                self._fps = instant if self._fps == 0.0 else 0.9 * self._fps + 0.1 * instant
        self._last_frame_time = now

        if self.publish_raw:
            self.publish_raw_image(annotated, msg.header)

    # ------------------------------------------------------------------
    # 发布辅助函数
    # ------------------------------------------------------------------
    def publish_annotated(self, frame, header) -> None:
        msg = self.bridge.cv2_to_compressed_imgmsg(frame, dst_format="jpg")
        msg.header.stamp = header.stamp
        msg.header.frame_id = header.frame_id
        self.annotated_pub.publish(msg)

    def publish_raw_image(self, frame, header) -> None:
        if self.raw_pub is None:
            return
        msg = self.bridge.cv2_to_imgmsg(frame, encoding="bgr8")
        msg.header.stamp = header.stamp
        msg.header.frame_id = header.frame_id
        self.raw_pub.publish(msg)

    def publish_detections(self, cubes, shape, header, counts, target_count) -> None:
        array = CubeDetectionArray()
        array.header.stamp = header.stamp
        array.header.frame_id = header.frame_id
        array.target_color = self.target_color
        array.image_width = int(shape[1])
        array.image_height = int(shape[0])

        for cube in cubes:
            detection = CubeDetection()
            detection.color = cube.color
            detection.x = float(cube.x)
            detection.y = float(cube.y)
            detection.width = float(cube.width)
            detection.height = float(cube.height)
            detection.center_x = float(cube.center_x)
            detection.center_y = float(cube.center_y)
            detection.area = float(cube.area)
            detection.fill_ratio = float(cube.fill_ratio)
            detection.is_target = (
                self.target_color == "all" or cube.color == self.target_color
            )
            array.detections.append(detection)

        self.detections_pub.publish(array)

    def publish_status(self, counts, target_count) -> None:
        status = String()
        status.data = (
            f"target={self.target_color} visible={target_count} "
            f"red={counts.get('red', 0)} green={counts.get('green', 0)} "
            f"blue={counts.get('blue', 0)} fps={self._fps:.1f}"
        )
        self.status_pub.publish(status)

    # ------------------------------------------------------------------
    # 服务回调：控制台指定颜色后在这里切换识别目标
    # ------------------------------------------------------------------
    def on_set_target_color(self, request, response):
        requested = request.color
        normalized = normalize_color(requested)
        response.available_colors = list(COLOR_NAMES) + ["all"]

        if normalized is None:
            response.success = False
            response.visible_count = 0
            response.message = (
                f"不支持的颜色 '{requested}'，可选: red / green / blue / all"
            )
            self.get_logger().warning(response.message)
            return response

        previous = self.target_color
        self.target_color = normalized

        if self.frames_received == 0:
            visible = 0
            note = "（尚未收到图像，无法统计数量）"
        elif normalized == "all":
            visible = len(self.last_cubes)
            note = ""
        else:
            visible = sum(1 for cube in self.last_cubes if cube.color == normalized)
            note = ""

        response.success = True
        response.visible_count = int(visible)
        response.message = (
            f"识别颜色已从 {previous} 切换为 {normalized}，"
            f"当前画面中可见 {visible} 个{note}"
        )
        self.get_logger().info(response.message)
        return response


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CubeDetectorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
