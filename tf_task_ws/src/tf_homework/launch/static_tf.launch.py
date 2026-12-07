"""第 1 题：启动静态广播节点（base_link -> laser）。

用法：
  ros2 launch tf_homework static_tf.launch.py
  ros2 launch tf_homework static_tf.launch.py z:=0.20 pitch_deg:=-10.0   # 参数可覆盖

默认值和任务书一致：前 0.35 m、高 0.18 m、向下倾斜 10°。
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument("parent_frame", default_value="base_link"),
        DeclareLaunchArgument("child_frame", default_value="laser"),
        DeclareLaunchArgument("x", default_value="0.35", description="雷达相对中心的前向偏移 (m)"),
        DeclareLaunchArgument("y", default_value="0.0", description="左右偏移 (m)"),
        DeclareLaunchArgument("z", default_value="0.18", description="安装高度 (m)"),
        DeclareLaunchArgument("roll_deg", default_value="0.0"),
        DeclareLaunchArgument("pitch_deg", default_value="10.0", description="向下倾斜角 (°)"),
        DeclareLaunchArgument("yaw_deg", default_value="0.0"),
    ]

    static_broadcaster = Node(
        package="tf_homework",
        executable="static_tf_broadcaster",
        name="static_tf_broadcaster",
        output="screen",
        parameters=[{
            "parent_frame": LaunchConfiguration("parent_frame"),
            "child_frame": LaunchConfiguration("child_frame"),
            "x": LaunchConfiguration("x"),
            "y": LaunchConfiguration("y"),
            "z": LaunchConfiguration("z"),
            "roll_deg": LaunchConfiguration("roll_deg"),
            "pitch_deg": LaunchConfiguration("pitch_deg"),
            "yaw_deg": LaunchConfiguration("yaw_deg"),
        }],
    )

    return LaunchDescription(args + [static_broadcaster])
