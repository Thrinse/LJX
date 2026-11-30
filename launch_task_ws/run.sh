#!/usr/bin/env bash
# 一键运行 launch 作业中的各个场景。
#
# 用法：
#   ./run.sh basic                     # 基础 launch（不会自动退出，Ctrl+C 结束）
#   ./run.sh chain                     # 核心事件链（全自动退出）
#   ./run.sh chain use_logger:=false   # 进阶任务 5：不启动 monitor
#   ./run.sh chain monitor_delay:=5.0  # 进阶任务 3：改延时
#   ./run.sh namespace                 # 进阶任务 4：demo 命名空间 + ros2 node list
#   ./run.sh monitor                   # 验证 monitor 收消息并写 monitor_log.txt
#   ./run.sh include                   # 挑战任务 6：IncludeLaunchDescription 组合
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$SCRIPT_DIR"

if [ -f /opt/ros/lyrical/setup.bash ]; then
  # shellcheck disable=SC1091
  source /opt/ros/lyrical/setup.bash
elif [ -n "${ROS_DISTRO:-}" ] && [ -f "/opt/ros/${ROS_DISTRO}/setup.bash" ]; then
  # shellcheck disable=SC1090
  source "/opt/ros/${ROS_DISTRO}/setup.bash"
fi

if [ ! -f "$WS/install/setup.bash" ]; then
  echo "尚未编译，请先运行：$SCRIPT_DIR/build.sh" >&2
  exit 1
fi
# shellcheck disable=SC1091
source "$WS/install/setup.bash"

export ROS_LOG_DIR="${ROS_LOG_DIR:-$WS/.ros_log}"
mkdir -p "$ROS_LOG_DIR"
cd "$WS"

case "${1:-}" in
  basic)
    shift
    exec ros2 launch demo_bringup basic.launch.py "$@"
    ;;
  chain)
    shift
    exec ros2 launch demo_bringup chain.launch.py "$@"
    ;;
  monitor|monitor-demo)
    shift
    exec ros2 launch demo_bringup monitor_demo.launch.py "$@"
    ;;
  include)
    shift
    exec ros2 launch demo_bringup include_demo.launch.py "$@"
    ;;
  namespace)
    shift
    exec "$SCRIPT_DIR/run_namespace_demo.sh" "$@"
    ;;
  *)
    sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
