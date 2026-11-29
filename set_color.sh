#!/usr/bin/env bash
# 在控制台指定要识别的颜色（交互模式）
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

exec ros2 run cube_detector set_color "$@"
