"""一键演示：三题一起跑。

  ros2 launch tf_homework all_demo.launch.py               # 静态 + 监听器 + 小乌龟 + 动态广播
  ros2 launch tf_homework all_demo.launch.py rviz:=true    # 再打开 RViz 看坐标轴
  ros2 launch tf_homework all_demo.launch.py turtlesim:=false  # 只要静态边和监听器

键盘操控请另开终端：ros2 run turtlesim turtle_teleop_key
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    share = get_package_share_directory("tf_homework")
    rviz_config = os.path.join(share, "rviz", "tf_demo.rviz")

    args = [
        DeclareLaunchArgument("static_tf", default_value="true", description="第 1 题：静态边"),
        DeclareLaunchArgument("listener", default_value="true", description="第 3 题：监听器"),
        DeclareLaunchArgument("turtlesim", default_value="true", description="第 2 题：小乌龟"),
        DeclareLaunchArgument("rviz", default_value="false", description="是否打开 RViz"),
        DeclareLaunchArgument("world_frame", default_value="world"),
        DeclareLaunchArgument("turtle_frame", default_value="turtle1"),
    ]

    static_broadcaster = Node(
        package="tf_homework",
        executable="static_tf_broadcaster",
        name="static_tf_broadcaster",
        output="screen",
        condition=IfCondition(LaunchConfiguration("static_tf")),
    )

    listener = Node(
        package="tf_homework",
        executable="tf_listener",
        name="tf_listener",
        output="screen",
        condition=IfCondition(LaunchConfiguration("listener")),
    )

    turtlesim = Node(
        package="turtlesim",
        executable="turtlesim_node",
        name="turtlesim",
        output="screen",
        condition=IfCondition(LaunchConfiguration("turtlesim")),
    )

    turtle_broadcaster = Node(
        package="tf_homework",
        executable="turtle_tf_broadcaster",
        name="turtle_tf_broadcaster",
        output="screen",
        parameters=[{
            "world_frame": LaunchConfiguration("world_frame"),
            "turtle_frame": LaunchConfiguration("turtle_frame"),
        }],
        condition=IfCondition(LaunchConfiguration("turtlesim")),
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        arguments=["-d", rviz_config],
        output="screen",
        condition=IfCondition(LaunchConfiguration("rviz")),
    )

    return LaunchDescription(
        args + [static_broadcaster, listener, turtlesim, turtle_broadcaster, rviz])
