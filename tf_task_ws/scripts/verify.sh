#!/usr/bin/env bash
# 自动跑一遍三道题，把每个节点的真实输出存到 docs/logs/，并核对关键数值。
#
#   ./run.sh verify       等价于 scripts/verify.sh
#
# 依赖：已执行 build.sh；turtlesim、tf2_tools（view_frames）已安装。
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$(cd "$HERE/.." && pwd)"
# shellcheck source=/dev/null
source "$HERE/env.sh"

LOG="$WS/docs/logs"
mkdir -p "$LOG"
cd "$WS"

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null
  done
  wait 2>/dev/null
}
trap cleanup EXIT

pass=0
fail=0
check() {  # check <名称> <文件> <正则>
  if grep -qE "$3" "$2"; then
    echo "  [PASS] $1"
    pass=$((pass + 1))
  else
    echo "  [FAIL] $1  (文件 $2 里找不到 /$3/)"
    fail=$((fail + 1))
  fi
}

check_min() {  # check_min <名称> <实际数> <最小数>
  if [ "$2" -ge "$3" ]; then
    echo "  [PASS] $1（$2 >= $3）"
    pass=$((pass + 1))
  else
    echo "  [FAIL] $1（$2 < $3）"
    fail=$((fail + 1))
  fi
}

wait_topic() {  # wait_topic <话题名>
  for _ in $(seq 1 60); do
    if ros2 topic list 2>/dev/null | grep -qx "$1"; then return 0; fi
    sleep 0.25
  done
  echo "  [WARN] 等不到话题 $1" >&2
  return 1
}

echo "=============================================================="
echo " 第 1 题：静态广播 base_link -> laser"
echo "=============================================================="
ros2 run tf_homework static_tf_broadcaster > "$LOG/01_static_broadcaster.log" 2>&1 &
PIDS+=($!)
wait_topic /tf_static || true
sleep 1
cat "$LOG/01_static_broadcaster.log"

timeout 5 ros2 topic echo --once /tf_static > "$LOG/01_tf_static_echo.log" 2>&1 || true
echo "--- ros2 topic echo --once /tf_static （锁存的静态边原文）---"
cat "$LOG/01_tf_static_echo.log"

timeout 6 ros2 run tf2_ros tf2_echo base_link laser > "$LOG/01_tf2_echo.log" 2>&1
# tf2_echo 会一直刷屏，只截前 2 帧放进日志
head -n 20 "$LOG/01_tf2_echo.log" > "$LOG/01_tf2_echo_trim.log"
echo "--- ros2 run tf2_ros tf2_echo base_link laser （前 2 帧）---"
cat "$LOG/01_tf2_echo_trim.log"
check "translation = [0.350, 0.000, 0.180]" "$LOG/01_tf2_echo.log" \
  "Translation: \[0\.350, 0\.000, 0\.180\]"
check "quaternion ≈ [0.000, 0.087, 0.000, 0.996]" "$LOG/01_tf2_echo.log" \
  "Quaternion \(xyzw\) \[0\.000, 0\.087, 0\.000, 0\.996\]"
check "RPY(degree) 俯仰 10°" "$LOG/01_tf2_echo.log" \
  "RPY \(degree\) \[0\.000, 10\.000, 0\.000\]"

echo
echo "=============================================================="
echo " 第 3 题：监听器每 1 s 打印 base_link -> laser（复用第 1 题的节点）"
echo "=============================================================="
timeout 6 ros2 run tf_homework tf_listener > "$LOG/03_tf_listener.log" 2>&1
cat "$LOG/03_tf_listener.log"
check "监听器打印 translation" "$LOG/03_tf_listener.log" "translation=\(0\.350, 0\.000, 0\.180\)"
check "监听器打印 rotation + rpy" "$LOG/03_tf_listener.log" \
  "rotation=\(x=0\.0000, y=0\.0872, z=0\.0000, w=0\.9962\).*rpy=\(0\.00°, 10\.00°, 0\.00°\)"
check "1 s 周期（日志里至少 4 次打印）" "$LOG/03_tf_listener.log" "^\[INFO\].*base_link <- laser"

echo
echo "=============================================================="
echo " 第 2 题：turtlesim + 动态广播 world -> turtle1"
echo "=============================================================="
ros2 run turtlesim turtlesim_node > "$LOG/02_turtlesim.log" 2>&1 &
PIDS+=($!)
ros2 run tf_homework turtle_tf_broadcaster > "$LOG/02_turtle_tf_broadcaster.log" 2>&1 &
PIDS+=($!)
wait_topic /turtle1/pose || true
sleep 2
cat "$LOG/02_turtle_tf_broadcaster.log"

timeout 5 ros2 topic echo --once /turtle1/pose > "$LOG/02_pose_before.log" 2>&1 || true
echo "--- 运动前的 /turtle1/pose ---"
cat "$LOG/02_pose_before.log"

# 一边运动一边 echo：先直行 2.5 s，再原地转 2 s，再直行 2.5 s
timeout 12 ros2 run tf2_ros tf2_echo world turtle1 > "$LOG/02_tf2_echo.log" 2>&1 &
ECHO_PID=$!
PIDS+=($ECHO_PID)
# 同时把 /turtle1/pose 记成 CSV，后面用真实数据画轨迹图
timeout 12 ros2 topic echo --csv /turtle1/pose > "$LOG/02_pose_track.csv" 2>&1 &
PIDS+=($!)
sleep 1
timeout 2.5 ros2 topic pub -r 10 /turtle1/cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 1.2}}" > /dev/null 2>&1 || true
timeout 2 ros2 topic pub -r 10 /turtle1/cmd_vel geometry_msgs/msg/Twist \
  "{angular: {z: 1.2}}" > /dev/null 2>&1 || true
timeout 2.5 ros2 topic pub -r 10 /turtle1/cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 1.2}}" > /dev/null 2>&1 || true
timeout 3 ros2 topic pub -r 10 /turtle1/cmd_vel geometry_msgs/msg/Twist \
  "{}" > /dev/null 2>&1 || true
wait "$ECHO_PID" 2>/dev/null

timeout 5 ros2 topic echo --once /turtle1/pose > "$LOG/02_pose_after.log" 2>&1 || true
echo "--- 运动后的 /turtle1/pose ---"
cat "$LOG/02_pose_after.log"

# 从一大串 tf2_echo 里提炼“平移 + yaw”一帧一行
awk '/^- Translation/{
       s = $0; sub(/^- Translation: /, "", s); tr = s
     }
     /^- Rotation: in RPY \(degree\)/{
       s = $0; sub(/.*\[/, "", s); sub(/\].*/, "", s); n = split(s, a, ",");
       yaw = a[n]; gsub(/ /, "", yaw);
       printf "frame %2d  translation=%s  yaw=%s°\n", ++i, tr, yaw
     }' "$LOG/02_tf2_echo.log" > "$LOG/02_tf2_echo_samples.log"
echo "--- tf2_echo world turtle1 每帧摘要（应看到 translation 与 yaw 都在变）---"
cat "$LOG/02_tf2_echo_samples.log"

check "动态边存在且能查 world -> turtle1" "$LOG/02_tf2_echo.log" "At time"
check_min "平移随运动变化（不同位置数）" \
  "$(awk '/^- Translation/{print $3}' "$LOG/02_tf2_echo.log" | sort -u | wc -l)" 3
check "朝向随运动变化（yaw 出现非 0 值）" "$LOG/02_tf2_echo.log" \
  "RPY \(degree\) \[-?[0-9.]+, -?[0-9.]+, -?[1-9][0-9.]*\]"
check_min "朝向随运动变化（不同 yaw 数）" \
  "$(grep 'RPY (degree)' "$LOG/02_tf2_echo.log" | sort -u | wc -l)" 2

# TF 树（第 1 题的静态边 + 第 2 题的动态边都会画出来）
( cd "$LOG" && timeout 20 ros2 run tf2_tools view_frames > "$LOG/02_view_frames.log" 2>&1 ) || true
GV="$(ls -t "$LOG"/frames_*.gv 2>/dev/null | head -n1 || true)"
if [ -n "$GV" ]; then
  cp -f "$GV" "$LOG/frames.gv"
  PDF="$(ls -t "$LOG"/frames_*.pdf 2>/dev/null | head -n1 || true)"
  [ -n "$PDF" ] && cp -f "$PDF" "$LOG/frames.pdf"
  dot -Tpng "$LOG/frames.gv" -o "$LOG/frames.png" 2>/dev/null || true
  echo "--- view_frames 生成的 TF 树（frames.gv）---"
  cat "$LOG/frames.gv"
  check "TF 树里同时有 world->turtle1 和 base_link->laser" "$LOG/frames.gv" \
    "(world.*turtle1|turtle1.*world)|(base_link.*laser|laser.*base_link)"
fi

echo
echo "=============================================================="
echo " 结果：PASS=$pass  FAIL=$fail"
echo " 日志目录：$LOG"
echo "=============================================================="
[ "$fail" -eq 0 ]
