#!/usr/bin/env bash
# 编译 tf_task_ws（ament_cmake 包 tf_homework：3 个 C++ 节点 + 4 个 launch）。
set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$SCRIPT_DIR"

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

# colcon 默认给 make 追加 -lN（按 load average 限流），高负载机器上会卡住；
# 这里只保留 -j，避免“系统太忙 -> 不启动编译任务”。
export MAKEFLAGS="${MAKEFLAGS:--j$(nproc)}"

colcon build --event-handlers console_cohesion+ \
  --cmake-args -DCMAKE_INSTALL_MESSAGE=NEVER \
  "$@"

echo
echo "构建完成。接下来："
echo "  source $WS/install/setup.bash"
echo "  ./run.sh static            # 第 1 题：静态广播 + tf2_echo"
echo "  ./run.sh turtle            # 第 2 题：turtlesim + 动态广播"
echo "  ./run.sh listener          # 第 3 题：监听器"
echo "  ./run.sh verify            # 自动跑一遍三题并核对数值"
