"""挑战任务 6：把 basic.launch.py 作为子 launch 复用进一个总 launch。

演示 launch 文件的组合式设计：
  * IncludeLaunchDescription + PythonLaunchDescriptionSource 引入 basic.launch.py；
  * 通过 launch_arguments 把 topic / talker_name / namespace 透传给子 launch；
  * 总 launch 额外加一个 TimerAction，演示若干秒后关闭整个系统（避免一直挂着）。
"""
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    IncludeLaunchDescription,
    LogInfo,
    TimerAction,
)
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')
    namespace = LaunchConfiguration('namespace')
    duration = LaunchConfiguration('duration')

    basic_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            FindPackageShare('demo_bringup'),
            '/launch/basic.launch.py',
        ]),
        launch_arguments={
            'topic': topic,
            'talker_name': talker_name,
            'namespace': namespace,
        }.items(),
    )

    stop_after = TimerAction(
        period=duration,
        actions=[
            LogInfo(msg=['[include-demo] 已运行 ', duration, ' s，关闭总 launch']),
            EmitEvent(event=Shutdown(reason='include demo duration reached')),
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'topic',
            default_value='chatter',
            description='透传给 basic.launch.py 的 topic 名',
        ),
        DeclareLaunchArgument(
            'talker_name',
            default_value='talker',
            description='透传给 basic.launch.py 的 talker 节点名',
        ),
        DeclareLaunchArgument(
            'namespace',
            default_value='',
            description='透传给 basic.launch.py 的命名空间',
        ),
        DeclareLaunchArgument(
            'duration',
            default_value='15.0',
            description='总 launch 运行多少秒后自动关闭（默认 15.0）',
        ),
        basic_launch,
        stop_after,
    ])
