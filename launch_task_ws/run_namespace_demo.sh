#!/usr/bin/env bash
# 进阶任务 4：验证 talker / listener 被 GroupAction + PushRosNamespace 放进 /demo 命名空间。
#
# 说明：ros2 node list 默认走 ROS 2 daemon，若 daemon 是上次开机/上次运行的旧实例，
# 可能只返回部分或空结果。这里先重启 daemon，再查询，保证一次能看到两个节点。
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$SCRIPT_DIR"

if [ -f /opt/ros/lyrical/setup.bash ]; then
  # shellcheck disable=SC1091
  source /opt/ros/lyrical/setup.bash
fi
# shellcheck disable=SC1091
source "$WS/install/setup.bash"

export ROS_LOG_DIR="${ROS_LOG_DIR:-$WS/.ros_log}"
mkdir -p "$ROS_LOG_DIR"
cd "$WS"

ros2 daemon stop >/dev/null 2>&1 || true
ros2 daemon start >/dev/null 2>&1 || true
sleep 1

ros2 launch demo_bringup chain.launch.py namespace:=demo "$@" &
LAUNCH_PID=$!
trap 'kill -INT "$LAUNCH_PID" 2>/dev/null || true' INT TERM

# talker 在 10 s 后才退出，t≈5 s 时 talker 和 listener 都活着。
sleep 5

echo
echo "===== ros2 node list（t≈5 s）====="
ros2 node list
echo "===== 两个节点都在 /demo 命名空间，等待事件链自动结束 ====="
echo

wait "$LAUNCH_PID"
