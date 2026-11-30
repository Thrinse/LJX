#!/usr/bin/env bash
# 编译 launch_task_ws（三个 ament_cmake 包：demo_nodes_cpp / demo_monitor / demo_bringup）。
# 说明：colcon 默认追加的 make -lN 会在高负载机器上卡死编译，这里显式覆盖 MAKEFLAGS。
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

# 关键：colcon 会根据 CPU 数给 make 追加 -jN -lN。本机宿主负载长期大于 N，
# 导致 make 的 -lN 判定“系统太忙”而永不启动编译任务（表现为 build 卡住）。
# 这里显式覆盖 MAKEFLAGS，只保留 -j，不再按 load average 限流。
export MAKEFLAGS="${MAKEFLAGS:--j$(nproc)}"

# 本工作区只有 C++ 包，没有 rosidl 接口生成，中文路径可以正常编译，
# 因此默认使用工作区内的 build/install（支持增量编译）。
# 如需把构建目录放到别处，可传入 BUILD_BASE 环境变量。
if [ -n "${BUILD_BASE:-}" ]; then
  echo "使用自定义构建目录：$BUILD_BASE"
  colcon build \
    --build-base "$BUILD_BASE" \
    --install-base "$WS/install" \
    --event-handlers console_cohesion+ \
    --allow-overriding demo_nodes_cpp \
    --cmake-args -DCMAKE_INSTALL_MESSAGE=NEVER \
    "$@"
else
  colcon build --event-handlers console_cohesion+ \
    --allow-overriding demo_nodes_cpp \
    --cmake-args -DCMAKE_INSTALL_MESSAGE=NEVER \
    "$@"
fi

echo
echo "构建完成。接下来："
echo "  source $WS/install/setup.bash"
echo "  ./run.sh basic      # 基础 launch"
echo "  ./run.sh chain      # 事件链（自动结束）"
