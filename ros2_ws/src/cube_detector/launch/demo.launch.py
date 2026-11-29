#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键启动：模拟相机 + 方块识别节点 + Foxglove Bridge（若已安装）。

示例：
  ros2 launch cube_detector demo.launch.py
  ros2 launch cube_detector demo.launch.py use_fake_camera:=false
  ros2 launch cube_detector demo.launch.py target_color:=green foxglove_port:=9090
"""

import os

from ament_index_python.packages import (
    PackageNotFoundError,
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _bool(value: str) -> bool:
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _launch_setup(context, *args, **kwargs):
    image_topic = LaunchConfiguration("image_topic").perform(context)
    target_color = LaunchConfiguration("target_color").perform(context)
    fps = float(LaunchConfiguration("fps").perform(context))
    min_area_ratio = float(LaunchConfiguration("min_area_ratio").perform(context))
    use_fake_camera = _bool(LaunchConfiguration("use_fake_camera").perform(context))
    start_foxglove = _bool(LaunchConfiguration("foxglove").perform(context))
    foxglove_port = int(LaunchConfiguration("foxglove_port").perform(context))
    image_path = LaunchConfiguration("image_path").perform(context)

    nodes = []

    if use_fake_camera:
        nodes.append(
            Node(
                package="cube_detector",
                executable="fake_camera",
                name="fake_camera",
                output="screen",
                parameters=[
                    {
                        "image_path": image_path,
                        "topic": image_topic,
                        "fps": fps,
                    }
                ],
            )
        )

    nodes.append(
        Node(
            package="cube_detector",
            executable="detector_node",
            name="cube_detector",
            output="screen",
            parameters=[
                {
                    "image_topic": image_topic,
                    "target_color": target_color,
                    "min_area_ratio": min_area_ratio,
                }
            ],
        )
    )

    if start_foxglove:
        try:
            get_package_share_directory("foxglove_bridge")
        except PackageNotFoundError:
            nodes.append(
                LogInfo(
                    msg=(
                        "未检测到 foxglove_bridge，跳过启动。安装命令："
                        "sudo apt install ros-lyrical-foxglove-bridge"
                    )
                )
            )
        else:
            nodes.append(
                Node(
                    package="foxglove_bridge",
                    executable="foxglove_bridge",
                    name="foxglove_bridge",
                    output="screen",
                    parameters=[
                        {
                            "port": foxglove_port,
                            "address": "0.0.0.0",
                        }
                    ],
                )
            )

    return nodes


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "image_topic",
                default_value="/camera/compressed",
                description="相机压缩图像话题",
            ),
            DeclareLaunchArgument(
                "image_path",
                default_value="",
                description="模拟相机使用的图片；留空则使用包内 sample/cubes.jpg",
            ),
            DeclareLaunchArgument(
                "fps", default_value="5.0", description="模拟相机帧率"
            ),
            DeclareLaunchArgument(
                "target_color",
                default_value="all",
                description="启动时默认识别的颜色：red/green/blue/all",
            ),
            DeclareLaunchArgument(
                "min_area_ratio",
                default_value="0.002",
                description="方块最小面积占整幅图像的比例",
            ),
            DeclareLaunchArgument(
                "use_fake_camera",
                default_value="true",
                description="是否启动模拟相机（已有真实相机/rosbag 时设为 false）",
            ),
            DeclareLaunchArgument(
                "foxglove",
                default_value="true",
                description="是否同时启动 foxglove_bridge",
            ),
            DeclareLaunchArgument(
                "foxglove_port",
                default_value="9090",
                description="foxglove_bridge 监听端口",
            ),
            OpaqueFunction(function=_launch_setup),
        ]
    )
