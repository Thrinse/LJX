#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模拟相机：把一张样图循环发布成 /camera/compressed。

没有真实相机/rosbag 时，用它就能完整演示“图像话题 -> 识别 -> Foxglove”的链路。
"""

import os

import cv2
import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage


class FakeCamera(Node):
    def __init__(self) -> None:
        super().__init__("fake_camera")

        self.declare_parameter("image_path", "")
        self.declare_parameter("topic", "/camera/compressed")
        self.declare_parameter("frame_id", "camera")
        self.declare_parameter("fps", 5.0)
        self.declare_parameter("jpeg_quality", 90)

        topic = self.get_parameter("topic").value
        self.frame_id = self.get_parameter("frame_id").value
        fps = float(self.get_parameter("fps").value)
        quality = int(self.get_parameter("jpeg_quality").value)
        fps = max(fps, 0.1)

        image_path = self._resolve_image_path(self.get_parameter("image_path").value)
        self.frame = cv2.imread(image_path)
        if self.frame is None:
            raise RuntimeError(f"无法读取样图: {image_path}")

        success, buffer = cv2.imencode(
            ".jpg", self.frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality]
        )
        if not success:
            raise RuntimeError("JPEG 编码失败")
        self.jpeg_bytes = buffer.tobytes()

        self.publisher = self.create_publisher(CompressedImage, topic, 10)
        self.timer = self.create_timer(1.0 / fps, self.publish)

        self.get_logger().info(
            f"模拟相机已启动 | 图片: {image_path} ({self.frame.shape[1]}x"
            f"{self.frame.shape[0]}) | 话题: {topic} | {fps:g} FPS"
        )

    def _resolve_image_path(self, value) -> str:
        path = os.path.expanduser(str(value).strip()) if value else ""
        if not path:
            share = get_package_share_directory("cube_detector")
            path = os.path.join(share, "sample", "cubes.jpg")
        return os.path.abspath(path)

    def publish(self) -> None:
        msg = CompressedImage()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.format = "jpeg"
        msg.data = self.jpeg_bytes
        self.publisher.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = FakeCamera()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
