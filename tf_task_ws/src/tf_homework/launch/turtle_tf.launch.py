"""第 2 题：turtlesim + 动态广播节点（world -> turtle1）。

用法：
  ros2 launch tf_homework turtle_tf.launch.py

启动后另开一个终端用键盘操控小乌龟：
  ros2 run turtlesim turtle_teleop_key
再用 tf2_echo 观察数值随运动变化：
  ros2 run tf2_ros tf2_echo world turtle1
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument("world_frame", default_value="world"),
        DeclareLaunchArgument("turtle_frame", default_value="turtle1"),
        DeclareLaunchArgument("pose_topic", default_value="/turtle1/pose"),
    ]

    turtlesim = Node(
        package="turtlesim",
        executable="turtlesim_node",
        name="turtlesim",
        output="screen",
    )

    broadcaster = Node(
        package="tf_homework",
        executable="turtle_tf_broadcaster",
        name="turtle_tf_broadcaster",
        output="screen",
        parameters=[{
            "world_frame": LaunchConfiguration("world_frame"),
            "turtle_frame": LaunchConfiguration("turtle_frame"),
            "pose_topic": LaunchConfiguration("pose_topic"),
        }],
    )

    return LaunchDescription(args + [turtlesim, broadcaster])
