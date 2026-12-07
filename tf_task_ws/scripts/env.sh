# 供各脚本 source：ROS 2 环境 + 本工作区安装目录
# shellcheck shell=bash

# /opt/ros/*/setup.bash 里引用了未定义的 AMENT_TRACE_SETUP_FILES 等变量，
# 调用方若开了 set -u 会报错，这里临时关掉 nounset。
_nounset_was_set=0
case "$-" in
  *u*) _nounset_was_set=1; set +u ;;
esac

source /opt/ros/lyrical/setup.bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/install/setup.bash"

if [ "$_nounset_was_set" = "1" ]; then set -u; fi
unset _nounset_was_set

export ROS_LOG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.ros_log"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}"
export RCUTILS_COLORIZED_OUTPUT=0
# 沙箱里 /run/user/1000 只读，dconf 会刷一堆 CRITICAL；用内存后端避免污染日志
export GSETTINGS_BACKEND="${GSETTINGS_BACKEND:-memory}"
mkdir -p "$ROS_LOG_DIR"
