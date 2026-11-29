#!/usr/bin/env bash
# 一键启动：模拟相机 + 识别节点 + foxglove_bridge
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$SCRIPT_DIR/ros2_ws"

if [ -f /opt/ros/lyrical/setup.bash ]; then
  # shellcheck disable=SC1091
  source /opt/ros/lyrical/setup.bash
fi

if [ ! -f "$WS/install/setup.bash" ]; then
  echo "尚未编译，请先运行：$SCRIPT_DIR/build.sh" >&2
  exit 1
fi
# shellcheck disable=SC1091
source "$WS/install/setup.bash"

export ROS_LOG_DIR="${ROS_LOG_DIR:-$WS/.ros_log}"
mkdir -p "$ROS_LOG_DIR"

exec ros2 launch cube_detector demo.launch.py "$@"
