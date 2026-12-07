#!/usr/bin/env bash
# 一键运行 TF 作业的各个场景。
#
# 用法：
#   ./run.sh static      # 第 1 题：静态广播（另开终端跑 tf2_echo base_link laser）
#   ./run.sh listener    # 第 3 题：监听器（先启动第 1 题的节点）
#   ./run.sh turtle      # 第 2 题：turtlesim + 动态广播（另开终端 turtle_teleop_key）
#   ./run.sh demo        # 三题一起跑；加 rviz:=true 打开 RViz
#   ./run.sh verify      # 自动跑三题并核对数值，日志写进 docs/logs/
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=/dev/null
source "$HERE/scripts/env.sh"

cd "$HERE"
case "${1:-}" in
  static)   shift; exec ros2 launch tf_homework static_tf.launch.py "$@" ;;
  listener) shift; exec ros2 launch tf_homework tf_listener.launch.py "$@" ;;
  turtle)   shift; exec ros2 launch tf_homework turtle_tf.launch.py "$@" ;;
  demo|all) shift; exec ros2 launch tf_homework all_demo.launch.py "$@" ;;
  verify)   shift; exec "$HERE/scripts/verify.sh" "$@" ;;
  *)
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
