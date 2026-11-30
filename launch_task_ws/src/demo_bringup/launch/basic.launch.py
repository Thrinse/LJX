"""基础 launch：同时启动 talker 和 listener。

演示要点：
  * DeclareLaunchArgument 声明 topic / talker_name（以及可选的 listener_name、namespace）；
  * Node 中用 LaunchConfiguration 读取参数；
  * remappings 把节点的相对话题 "chatter" 重映射到 launch 参数 topic；
  * GroupAction + PushRosNamespace 统一给两个节点设置命名空间（默认根命名空间）。
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')
    listener_name = LaunchConfiguration('listener_name')
    namespace = LaunchConfiguration('namespace')

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name=talker_name,
        output='screen',
        emulate_tty=True,
        remappings=[('chatter', topic)],
    )

    listener = Node(
        package='demo_nodes_cpp',
        executable='listener',
        name=listener_name,
        output='screen',
        emulate_tty=True,
        remappings=[('chatter', topic)],
    )

    nodes = GroupAction(
        actions=[
            PushRosNamespace(namespace),
            talker,
            listener,
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'topic',
            default_value='chatter',
            description='talker 发布 / listener 订阅的 topic 名（默认 chatter）',
        ),
        DeclareLaunchArgument(
            'talker_name',
            default_value='talker',
            description='talker 的 ROS 节点名（默认 talker）',
        ),
        DeclareLaunchArgument(
            'listener_name',
            default_value='listener',
            description='listener 的 ROS 节点名（默认 listener）',
        ),
        DeclareLaunchArgument(
            'namespace',
            default_value='',
            description='两个节点共用的命名空间（默认为根命名空间）',
        ),
        nodes,
    ])
