"""第 3 题：监听器节点，每 1 s 打印 base_link -> laser 的平移和旋转。

前置条件：第 1 题的静态广播节点已经在跑（`ros2 launch tf_homework static_tf.launch.py`）。

用法：
  ros2 launch tf_homework tf_listener.launch.py
  ros2 launch tf_homework tf_listener.launch.py target_frame:=base_link source_frame:=laser
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument("target_frame", default_value="base_link",
                              description="参考坐标系（边的父 frame）"),
        DeclareLaunchArgument("source_frame", default_value="laser",
                              description="被查询的坐标系（边的子 frame）"),
        DeclareLaunchArgument("period", default_value="1.0", description="打印周期 (s)"),
    ]

    listener = Node(
        package="tf_homework",
        executable="tf_listener",
        name="tf_listener",
        output="screen",
        parameters=[{
            "target_frame": LaunchConfiguration("target_frame"),
            "source_frame": LaunchConfiguration("source_frame"),
            "period": LaunchConfiguration("period"),
        }],
    )

    return LaunchDescription(args + [listener])
