"""monitor 录制验证 launch（补充验收用）。

为什么单独写这个文件？
  chain.launch.py 按任务书的事件顺序执行：talker 先退出，随后 listener 被关闭，
  最后才启动 monitor。等 monitor 真正启动时，talker 已经退出，所以它不会再收到
  chatter 消息。为了证明 monitor 的“收消息 → 追加写文件”功能确实工作，这里让
  monitor 与 talker 同时启动，talker 发满 10 条退出后再优雅关闭 monitor。
"""
import os

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.events.process import ShutdownProcess, matches_executable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    log_file = LaunchConfiguration('log_file')
    default_log_file = os.path.join(os.getcwd(), 'monitor_log.txt')

    talker = Node(
        package='demo_nodes_cpp',
        executable='talker',
        name='talker',
        output='screen',
        emulate_tty=True,
        remappings=[('chatter', topic)],
    )

    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        output='screen',
        emulate_tty=True,
        parameters=[{'log_file': log_file}],
        remappings=[('chatter', topic)],
    )

    talker_exit_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=talker,
            on_exit=[
                LogInfo(msg='[monitor-demo] talker 已退出，1 秒后关闭 monitor ...'),
                TimerAction(
                    period=1.0,
                    actions=[
                        EmitEvent(
                            event=ShutdownProcess(
                                process_matcher=matches_executable('monitor'))),
                    ],
                ),
            ],
        ))

    monitor_exit_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[monitor-demo] monitor 已退出，结束 launch'),
                EmitEvent(event=Shutdown(reason='monitor demo finished')),
            ],
        ))

    return LaunchDescription([
        DeclareLaunchArgument('topic', default_value='chatter'),
        DeclareLaunchArgument('log_file', default_value=default_log_file),
        talker_exit_handler,
        monitor_exit_handler,
        talker,
        monitor,
    ])
