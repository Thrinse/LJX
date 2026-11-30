"""事件链 launch（核心任务）。

流程：
  1. 同时启动 talker、listener；
  2. talker 发满 10 条后自动退出 → OnProcessExit(talker)：
       打印日志，并给 listener 发送 SIGINT（ShutdownProcess）把它关闭；
  3. listener 退出 → OnProcessExit(listener)：
       若 use_logger 为 true，等待 monitor_delay 秒后启动 monitor；
       若 use_logger 为 false，直接让整个 launch 退出；
  4. monitor 运行 monitor_lifetime 秒 → 给 monitor 发送 SIGINT；
  5. monitor 退出 → OnProcessExit(monitor) → EmitEvent(Shutdown()) 结束整个 launch。

因此执行 ros2 launch demo_bringup chain.launch.py 后不需要手动 Ctrl+C。
"""
import os

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    GroupAction,
    LogInfo,
    RegisterEventHandler,
    TimerAction,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.events.process import ShutdownProcess, matches_executable
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, PushRosNamespace


def generate_launch_description():
    topic = LaunchConfiguration('topic')
    talker_name = LaunchConfiguration('talker_name')
    listener_name = LaunchConfiguration('listener_name')
    namespace = LaunchConfiguration('namespace')
    use_logger = LaunchConfiguration('use_logger')
    monitor_delay = LaunchConfiguration('monitor_delay')
    monitor_lifetime = LaunchConfiguration('monitor_lifetime')
    log_file = LaunchConfiguration('log_file')

    # 默认把 monitor_log.txt 放在“执行 ros2 launch 时所在的目录”，便于验收时查看。
    default_log_file = os.path.join(os.getcwd(), 'monitor_log.txt')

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

    # monitor 不在 talker/listener 的 GroupAction 里，单独给它设置命名空间，
    # 这样即使 talker/listener 被放进 demo 命名空间，monitor 仍能订阅到同一话题。
    monitor = Node(
        package='demo_monitor',
        executable='monitor',
        name='monitor',
        namespace=namespace,
        output='screen',
        emulate_tty=True,
        parameters=[{'log_file': log_file}],
        remappings=[('chatter', topic)],
    )

    # 监听到达后，延时 monitor_delay 秒启动 monitor；monitor 自身再运行
    # monitor_lifetime 秒后被关闭（“在其启动后延时关闭它”）。
    start_monitor = TimerAction(
        period=monitor_delay,
        actions=[
            LogInfo(msg=['[chain] 延时结束，启动 monitor（monitor_delay=', monitor_delay, ' s）']),
            monitor,
            TimerAction(
                period=monitor_lifetime,
                actions=[
                    LogInfo(
                        msg=[
                            '[chain] monitor 已运行 ',
                            monitor_lifetime,
                            ' s，发送 SIGINT 关闭它 ...',
                        ]),
                    EmitEvent(
                        event=ShutdownProcess(
                            process_matcher=matches_executable('monitor'))),
                ],
            ),
        ],
    )

    talker_exit_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=talker,
            on_exit=[
                LogInfo(msg='[chain] talker 已退出（发满 10 条消息，exit code 0）'),
                LogInfo(msg='[chain] 触发 ShutdownProcess(listener)，关闭 listener ...'),
                EmitEvent(
                    event=ShutdownProcess(
                        process_matcher=matches_executable('listener'))),
            ],
        ))

    listener_exit_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=listener,
            on_exit=[
                LogInfo(msg='[chain] listener 已退出'),
                LogInfo(
                    msg=['[chain] 准备延时 ', monitor_delay, ' s 启动 monitor ...'],
                    condition=IfCondition(use_logger),
                ),
                LogInfo(
                    msg='[chain] use_logger=false：跳过 monitor，直接关闭整个 launch',
                    condition=UnlessCondition(use_logger),
                ),
                GroupAction(
                    actions=[
                        start_monitor,
                    ],
                    condition=IfCondition(use_logger),
                ),
                EmitEvent(
                    event=Shutdown(reason='use_logger=false: 事件链到此结束'),
                    condition=UnlessCondition(use_logger),
                ),
            ],
        ))

    monitor_exit_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=monitor,
            on_exit=[
                LogInfo(msg='[chain] monitor 已退出，触发 EmitEvent(Shutdown())'),
                EmitEvent(event=Shutdown(reason='monitor exited')),
            ],
        ))

    return LaunchDescription([
        DeclareLaunchArgument(
            'topic',
            default_value='chatter',
            description='talker 发布 / listener、monitor 订阅的 topic 名（默认 chatter）',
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
            description='talker/listener 的命名空间（进阶任务 4 用 demo）',
        ),
        DeclareLaunchArgument(
            'use_logger',
            default_value='true',
            choices=['true', 'false'],
            description='布尔参数：是否在事件链中启动 monitor（默认 true）',
        ),
        DeclareLaunchArgument(
            'monitor_delay',
            default_value='3.0',
            description='listener 退出后延时多少秒启动 monitor（默认 3.0，进阶任务 3）',
        ),
        DeclareLaunchArgument(
            'monitor_lifetime',
            default_value='6.0',
            description='monitor 启动后运行多少秒再被关闭（默认 6.0）',
        ),
        DeclareLaunchArgument(
            'log_file',
            default_value=default_log_file,
            description='monitor 追加写入的日志文件路径',
        ),

        talker_exit_handler,
        listener_exit_handler,
        monitor_exit_handler,

        GroupAction(
            actions=[
                PushRosNamespace(namespace),
                talker,
                listener,
            ],
        ),
    ])
