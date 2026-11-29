#!/usr/bin/env bash
# 编译工作区。会识别“路径含中文”导致的 rosidl 构建问题并自动改用 ASCII 构建目录。
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$SCRIPT_DIR/ros2_ws"

if [ -f /opt/ros/lyrical/setup.bash ]; then
  # shellcheck disable=SC1091
  source /opt/ros/lyrical/setup.bash
elif [ -n "${ROS_DISTRO:-}" ] && [ -f "/opt/ros/${ROS_DISTRO}/setup.bash" ]; then
  # shellcheck disable=SC1090
  source "/opt/ros/${ROS_DISTRO}/setup.bash"
else
  echo "未找到 ROS 2，请先安装并 source /opt/ros/lyrical/setup.bash" >&2
  exit 1
fi

export ROS_LOG_DIR="${ROS_LOG_DIR:-$WS/.ros_log}"
mkdir -p "$ROS_LOG_DIR"
cd "$WS"

if printf '%s' "$WS" | LC_ALL=C grep -q '[^ -~]'; then
  BUILD_BASE="${BUILD_BASE:-/tmp/cube_ros2_build_$(id -u)}"
  echo "提示：工作区路径包含非 ASCII 字符（$WS）"
  echo "      ROS 2 的 rosidl 生成器在中文路径下会报错，改用构建目录：$BUILD_BASE"
  colcon build \
    --build-base "$BUILD_BASE" \
    --install-base "$WS/install" \
    "$@"
else
  colcon build "$@"
fi

echo
echo "构建完成。接下来："
echo "  source $WS/install/setup.bash"
echo "  ros2 launch cube_detector demo.launch.py"
