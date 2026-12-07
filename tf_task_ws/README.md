# ROS 2 TF2 作业：静态广播 · 动态广播 · 监听器

> 工作区：`tf_task_ws/`（本目录）
> 环境：Ubuntu 26.04 + ROS 2 Lyrical（`/opt/ros/lyrical`）+ turtlesim 1.10.9
> 任务书原文：`docs/任务书原文.txt`（由 `TF树作业.docx` 提取）

本作业实现一个 `ament_cmake` 功能包 `tf_homework`，里面 3 个 C++ 节点分别对应任务书的
三题，共 4 个 launch 文件、1 个一键验收脚本。三题都用真实运行日志核对过数值：

- **静态**：`tf2_echo base_link laser` → `translation [0.350, 0.000, 0.180]`，
  `quaternion [0.000, 0.087, 0.000, 0.996]`；
- **动态**：小乌龟运动时 `world -> turtle1` 的平移/朝向实时变化（`view_frames` 测得 62.7 Hz）；
- **监听器**：每 1 s 打印一次 `base_link <- laser` 的平移、四元数、RPY 和 4×4 矩阵。

![第 1 题验收](docs/screenshots/03_tf2_echo_base_link_laser.png)

---

## 1. 完成情况总表

| 任务 | 任务书要求 | 实现位置 | 验收证据 | 状态 |
| --- | --- | --- | --- | --- |
| 1 静态 | 雷达在中心前 0.35 m、高 0.18 m、向下倾斜 10°，发 `base_link -> laser` | `src/tf_homework/src/static_tf_broadcaster.cpp` | `tf2_echo` 数值完全吻合（见 §4.1） | ✅ |
| 2 动态 | 订阅 `/turtle1/pose`，实时发 `world -> turtle1` | `src/tf_homework/src/turtle_tf_broadcaster.cpp` | 运动时平移/朝向连续变化（见 §4.2） | ✅ |
| 3 监听器 | 每 1 s 打印 `base_link` 到 `laser` 的平移和旋转 | `src/tf_homework/src/tf_listener.cpp` | 1 Hz 连续打印 + 4×4 矩阵（见 §4.3） | ✅ |
| 任务书「附」 | 建包带 turtlesim、订阅三段代码、pose 字段 | 见 `src/tf_homework/package.xml`、`CMakeLists.txt`、§4.2 | 编译通过、`/turtle1/pose` 实测 62 Hz | ✅ |
| 额外 | 一键跑通三题并自动核对数值 | `scripts/verify.sh` | `PASS=11 FAIL=0` | ✅ |
| 额外 | RViz 的 TF 显示配置 | `rviz/tf_demo.rviz` | RViz 加载无报错（OpenGL 4.3） | ✅ |

> 说明：任务书背景是 Humble，本机只有 Lyrical，代码按两者都兼容的写法实现，
> 差异集中在 `include/tf_homework/tf2_compat.hpp` 和 `package.xml`，详见 §7。

---

## 2. 目录结构

```text
tf_task_ws/
├── README.md                          # 本报告
├── build.sh                           # 编译
├── run.sh                             # static / listener / turtle / demo / verify
├── src/tf_homework/
│   ├── CMakeLists.txt
│   ├── package.xml
│   ├── include/tf_homework/tf2_compat.hpp   # tf2 头文件兼容层（.h / .hpp）
│   ├── src/
│   │   ├── static_tf_broadcaster.cpp        # 第 1 题
│   │   ├── turtle_tf_broadcaster.cpp        # 第 2 题
│   │   └── tf_listener.cpp                  # 第 3 题
│   ├── launch/
│   │   ├── static_tf.launch.py              # 第 1 题
│   │   ├── turtle_tf.launch.py              # 第 2 题（turtlesim + 广播）
│   │   ├── tf_listener.launch.py            # 第 3 题
│   │   └── all_demo.launch.py               # 三题一起 + 可选 RViz
│   └── rviz/tf_demo.rviz                    # RViz：TF + Grid，fixed frame = world
├── scripts/
│   ├── env.sh                         # source ROS + 工作区，统一 ROS_DOMAIN_ID
│   └── verify.sh                      # 自动跑三题、核对数值、生成 TF 树
├── docs/
│   ├── 任务书原文.txt
│   ├── logs/                          # 真实运行日志、pose CSV、view_frames 输出
│   ├── screenshots/                   # 终端截图 + 数据图
│   └── make_figures.py                # 由日志生成截图、由实测数据画图
└── install/                           # 编译产物（已 .gitignore）
```

---

## 3. 快速开始

```bash
cd ~/公共/感知组作业/tf_task_ws
./build.sh                 # colcon build，~20 s

# 第 1 题：一个终端起静态广播，另一个终端看结果
./run.sh static
ros2 run tf2_ros tf2_echo base_link laser

# 第 3 题：第 1 题的节点保持运行时
./run.sh listener

# 第 2 题：turtlesim + 动态广播
./run.sh turtle
ros2 run turtlesim turtle_teleop_key      # 另开终端，方向键操控
ros2 run tf2_ros tf2_echo world turtle1

# 三题一起 + RViz
./run.sh demo rviz:=true

# 自动验收（不需要键盘，脚本自己发 cmd_vel）
./run.sh verify
```

`run.sh` 内部会 `source /opt/ros/lyrical/setup.bash` 和本工作区的 `install/setup.bash`，
并统一使用 `ROS_DOMAIN_ID=42`，避免和机器上其它 ROS 进程互相干扰。

---

## 4. 三题实现与实测

### 4.1 第 1 题：静态广播（`base_link -> laser`）

实现（`static_tf_broadcaster.cpp`，节选）：

```cpp
// 参数默认值就是任务书里的数值：前 0.35 m、高 0.18 m、向下倾斜 10°
const double x = declare_parameter("x", 0.35);
const double z = declare_parameter("z", 0.18);
const double pitch = declare_parameter("pitch_deg", 10.0) * M_PI / 180.0;

tf2::Quaternion q;
q.setRPY(roll, pitch, yaw);        // 等价于任务书里的 q.setRPY(0, 0.1745, 0)
q.normalize();

geometry_msgs::msg::TransformStamped t;
t.header.stamp = this->get_clock()->now();
t.header.frame_id = "base_link";   // 父坐标系
t.child_frame_id  = "laser";       // 子坐标系
t.transform.translation.x = 0.35;
t.transform.translation.z = 0.18;
t.transform.rotation.x = q.x();    // 不用 toMsg()，直接填四元数四个分量
...
broadcaster_ = std::make_unique<tf2_ros::StaticTransformBroadcaster>(*this);
broadcaster_->sendTransform(t);    // /tf_static 是 transient_local，发一次就够
```

两个容易搞错的点：

1. **为什么只发一次**：`StaticTransformBroadcaster` 用 `transient_local`（锁存）QoS 发到
   `/tf_static`，之后才启动的 `tf2_echo`、RViz、监听器都能拿到这条边；`ros2 topic list`
   里也只会看到 `/tf_static` 而没有 `/tf`。
2. **“向下倾斜”的符号**：ROS 用右手系，绕 `+Y` 轴转正角度时，坐标系的 x 轴向下转。
   所以“向下倾斜 10°”就是 `pitch = +0.1745`（≈ +10°），这与任务书给出的期望四元数
   `(0.00, 0.09, 0.00, 1.00)` 一致。若写成 `-0.1745`，四元数的 y 会变成 `-0.087`，
   雷达会朝上仰。

实测（`ros2 run tf2_ros tf2_echo base_link laser`，完整日志 `docs/logs/01_tf2_echo.log`）：

```text
At time 0.0
- Translation: [0.350, 0.000, 0.180]
- Rotation: in Quaternion (xyzw) [0.000, 0.087, 0.000, 0.996]
- Rotation: in RPY (radian) [0.000, 0.175, 0.000]
- Rotation: in RPY (degree) [0.000, 10.000, 0.000]
- Matrix:
  0.985  0.000  0.174  0.350
  0.000  1.000  0.000  0.000
 -0.174  0.000  0.985  0.180
  0.000  0.000  0.000  1.000
```

- `translation` 正好是任务书要求的 `0.35 0.00 0.18`；
- `quaternion` 的 `y = 0.087`（即 `sin(5°) ≈ 0.0872`）、`w = 0.996`，与 `0.00 0.09 0.00 1.00` 吻合；
- 矩阵第 1 列 `(0.985, 0, -0.174)` 就是 laser 的 x 轴在 base_link 里的方向，z 分量为负 → 雷达低头。

![静态广播节点启动](docs/screenshots/02_static_broadcaster.png)

![雷达安装位置与 10° 俯角示意图](docs/screenshots/laser_geometry.png)

启动时的两行日志（`docs/logs/01_static_broadcaster.log`）：

```text
[INFO] [static_tf_broadcaster]: 发布静态边 base_link -> laser : translation=(0.350, 0.000, 0.180)  rpy=(0.0°, 10.0°, 0.0°) rad=(0.0000, 0.1745, 0.0000)
[INFO] [static_tf_broadcaster]: 四元数 (x=0.0000, y=0.0872, z=0.0000, w=0.9962)，已锁存到 /tf_static，等待 tf2_echo 查询
```

### 4.2 第 2 题：动态广播（`world -> turtle1`）

`/turtle1/pose` 的字段（任务书「附」里列出的就是这些）：

```text
float32 x, y, theta          # theta 是小乌龟朝向角，弧度制
float32 linear_velocity, angular_velocity
```

`turtle_tf_broadcaster.cpp` 的三段代码与任务书「附 4 订阅的三段代码」一一对应：

```cpp
// ① 成员
rclcpp::Subscription<PoseMsg>::SharedPtr pose_sub_;

// ② 构造函数里订阅，绑定回调（turtlesim 用 sensor-data 风格 QoS，这里跟着用）
pose_sub_ = this->create_subscription<PoseMsg>(
  "/turtle1/pose", rclcpp::SensorDataQoS(),
  std::bind(&TurtleTfBroadcaster::on_pose, this, std::placeholders::_1));

// ③ 回调：位姿进来就发 world -> turtle1
void on_pose(const PoseMsg::SharedPtr msg) {
  geometry_msgs::msg::TransformStamped t;
  t.header.stamp = this->get_clock()->now();
  t.header.frame_id = "world";
  t.child_frame_id  = "turtle1";
  t.transform.translation.x = msg->x;
  t.transform.translation.y = msg->y;
  t.transform.translation.z = 0.0;
  tf2::Quaternion q;
  q.setRPY(0.0, 0.0, msg->theta);   // 平面运动只绕 Z 转
  ...
  tf_broadcaster_->sendTransform(t);
}
```

这里用 `TransformBroadcaster`（发到 `/tf`）而不是静态广播，每条边都带当前时间戳，
所以 RViz / `tf2_echo` 能看出它在动。实测 `view_frames` 记录的发布频率是 **62.7 Hz**，
和 turtlesim 的位姿话题一致。

实测：脚本用 `ros2 topic pub /turtle1/cmd_vel` 代替键盘（自动验收用），
先直行 2.5 s、原地转 2 s、再直行 2.5 s；`tf2_echo world turtle1` 的摘录：

```text
frame  1  translation=[5.544, 5.544, 0.000]  yaw=0.000°
frame  4  translation=[7.714, 5.544, 0.000]  yaw=0.000°       # 直行：x 变大，朝向不变
frame  7  translation=[7.714, 5.544, 0.000]  yaw=82.506°      # 原地转：位置不动，yaw 变大
frame  8  translation=[7.837, 6.477, 0.000]  yaw=82.506°      # 转弯后直行：x、y 都在变
frame 10  translation=[8.060, 8.171, 0.000]  yaw=82.506°
```

![turtlesim + 动态广播](docs/screenshots/05_turtle_launch.png)

![tf2_echo world turtle1](docs/screenshots/06_tf2_echo_world_turtle1.png)

把 `docs/logs/02_pose_track.csv`（本次运行 `/turtle1/pose` 的 653 个样本，62 Hz）画出来，
就是小乌龟这一趟的真实轨迹（箭头是该点的朝向）：

![小乌龟轨迹](docs/screenshots/turtle_path.png)

> 键盘操控（`ros2 run turtlesim turtle_teleop_key`）与上面脚本发的 `cmd_vel` 是同一个接口，
> 效果完全一样，只是自动验收时没法按方向键，所以用 `ros2 topic pub` 驱动。

### 4.3 第 3 题：监听器（每 1 s 打印 `base_link` 到 `laser`）

**source 和 target 到底是哪个**（任务书最后一行专门问的）：

```text
lookupTransform(target_frame, source_frame, time)  →  返回 T_target_source
```

- `target`：**参考坐标系**，也就是边 `base_link -> laser` 的**父** frame，这里是 `base_link`；
- `source`：**被查询的坐标系**，也就是**子** frame，这里是 `laser`；
- 返回值 `T_base_link_laser` 的含义是“把 laser 系里的点变换到 base_link 系”；
- `tf2_echo` 的命令行参数顺序也是 `target source`，所以是 `tf2_echo base_link laser`，
  而不是反过来。

代码里对应：

```cpp
// 静态广播节点已在跑，这里直接查最新值（TimePointZero）
tf = buffer_->lookupTransform("base_link", "laser", tf2::TimePointZero);
```

节点用 `rclcpp::WallTimer`（1 s）触发查询，打印平移、四元数、RPY（角度制）以及 4×4 齐次矩阵；
查不到变换时只打 `WARN`（2 s 节流）不会崩。

![监听器每 1 s 打印](docs/screenshots/04_listener.png)

实测输出（`docs/logs/03_tf_listener.log`）：

```text
[INFO] [tf_listener]: 每 1.0 s 查询一次：target(参考系)=base_link  <-  source(被查询系)=laser
[INFO] [tf_listener]: [base_link <- laser] translation=(0.350, 0.000, 0.180)  rotation=(x=0.0000, y=0.0872, z=0.0000, w=0.9962)  rpy=(0.00°, 10.00°, 0.00°)
[INFO] [tf_listener]:   T_base_link_laser =
  [  0.985   0.000   0.174   0.350 ]
  [  0.000   1.000   0.000   0.000 ]
  [ -0.174   0.000   0.985   0.180 ]
  [  0.000   0.000   0.000   1.000 ]
```

---

## 5. TF 树与 RViz

`view_frames` 会把当前所有 frame 和发布者统计画出来。本次实测同时跑着第 1、2 题的节点：

![TF 树](docs/screenshots/tf_tree.png)

```text
turtle1:  parent: 'world'      rate: 62.763
laser:    parent: 'base_link'  rate: 10000.000   # 静态边只发一次，这个“频率”是占位值
```

两棵互不相连的树（`world -> turtle1` 和 `base_link -> laser`）正是这个作业的设定：
第 1、2 题本来就是两个独立场景，`tf2` 允许存在多个根节点。

![view_frames 输出](docs/screenshots/07_view_frames.png)

RViz 配置在 `rviz/tf_demo.rviz`：`Fixed Frame = world`，打开 TF 显示（坐标轴 + 名称）
和一个网格。`./run.sh demo rviz:=true` 会带上它启动，本机实测 RViz 能正常加载
（`OpenGl version: 4.3`，无 TF 报错）。

> 关于截图：本机是 GNOME Wayland 会话，且沙箱禁止读取 `~/.rviz2`、拒绝
> `org.gnome.Shell.Screenshot` 权限（XWayland 下 `XGetImage` 直接 `BadMatch`），
> 所以**没法给出 RViz 窗口的像素截图**。上面用 `tf2_echo` 的数值、`view_frames` 的
> TF 树（graphviz 实拍）和 `/turtle1/pose` 实录轨迹图作为等价证据，三者都能证明
> “坐标系数值跟着小乌龟运动”。

---

## 6. 测试记录

### 6.1 编译

```text
$ ./build.sh
Starting >>> tf_homework
[ 66%] Built target tf_listener
[ 83%] Built target static_tf_broadcaster
[100%] Built target turtle_tf_broadcaster
Finished <<< tf_homework [20.8s]
Summary: 1 package finished [20.9s]
```

0 warning（tf2/tf2_ros 在 Lyrical 里把 `.h` 头文件标记为 deprecated，代码通过
`tf2_compat.hpp` 选 `.hpp`，所以编译日志是干净的）。

![编译](docs/screenshots/01_build.png)

### 6.2 一键验收 `./run.sh verify`

脚本会依次启动静态广播、监听器、turtlesim + 动态广播，自动发 `cmd_vel` 让乌龟动起来，
把每一步的真实输出写进 `docs/logs/`，再按正则核对 11 项数值：

```text
[PASS] translation = [0.350, 0.000, 0.180]
[PASS] quaternion ≈ [0.000, 0.087, 0.000, 0.996]
[PASS] RPY(degree) 俯仰 10°
[PASS] 监听器打印 translation
[PASS] 监听器打印 rotation + rpy
[PASS] 1 s 周期（日志里至少 4 次打印）
[PASS] 动态边存在且能查 world -> turtle1
[PASS] 平移随运动变化（不同位置数）（6 >= 3）
[PASS] 朝向随运动变化（yaw 出现非 0 值）
[PASS] 朝向随运动变化（不同 yaw 数）（3 >= 2）
[PASS] TF 树里同时有 world->turtle1 和 base_link->laser
结果：PASS=11  FAIL=0
```

![自动验收](docs/screenshots/08_verify.png)

### 6.3 日志清单（`docs/logs/`）

| 文件 | 内容 |
| --- | --- |
| `build.log` | `./build.sh` 的完整输出 |
| `01_static_broadcaster.log` | 第 1 题节点启动 |
| `01_tf2_echo.log` | `tf2_echo base_link laser` 原始输出 |
| `01_tf_static_echo.log` | `ros2 topic echo --once /tf_static` |
| `02_turtle_launch.log` | `ros2 launch tf_homework turtle_tf.launch.py` |
| `02_pose_before.log` / `02_pose_after.log` | 运动前后的 `/turtle1/pose` |
| `02_tf2_echo.log` | `tf2_echo world turtle1` 原始输出 |
| `02_pose_track.csv` | 653 个位姿样本（x, y, theta, v, w） |
| `02_view_frames.log` + `frames.gv/.pdf/.png` | TF 树 |
| `03_tf_listener.log` | 监听器 1 Hz 输出 |
| `verify.log` | 一键验收完整输出 |

---

## 7. 与 ROS 2 Lyrical 的适配（任务书按 Humble 写的）

| Humble 写法 | Lyrical 现状 | 本作业的处理 |
| --- | --- | --- |
| `#include <turtlesim/msg/pose.hpp>` | 消息拆到 `turtlesim_msgs` 包 | `__has_include` 二选一，两个发行版都能编 |
| `#include "tf2/LinearMath/Quaternion.h"` | 改名为 `.hpp`，且装到 `include/tf2/tf2/` 下 | `include/tf_homework/tf2_compat.hpp` 统一兜底 |
| `#include "tf2_ros/buffer.h"` 等 | 旧的 `.h` 只剩 deprecated 转发头（会 `#warning`） | 同上，优先用 `.hpp` |
| `ament_target_dependencies(target ...)` | Lyrical 起宏已移除（本机 `ament_cmake_target_dependencies` 虽在，但新包统一用 target 写法） | `target_link_libraries` + `${pkg_TARGETS}` |
| `ros2 pkg create --dependencies ... turtlesim` | `turtlesim_msgs` 是额外的消息包 | `find_package(turtlesim_msgs QUIET)`，`package.xml` 里对应 `exec_depend` |

静态广播只用 `tf2_ros::StaticTransformBroadcaster`，动态广播用 `tf2_ros::TransformBroadcaster`，
监听器用 `tf2_ros::Buffer` + `tf2_ros::TransformListener`，这些 API 在 Humble / Lyrical 上一致，
迁移时不用改逻辑。

### 7.1 从零建一个同样的包

任务书「附 3」给的建包命令，本包就是照它起的（只是多了 Lyrical 拆出来的消息包）：

```bash
ros2 pkg create --build-type ament_cmake \
  --dependencies rclcpp tf2 tf2_ros geometry_msgs turtlesim \
  tf_homework
```

`package.xml` 里有 `<depend>turtlesim</depend>`，CMake 里有 `find_package(turtlesim REQUIRED)`；
Lyrical 下再 `find_package(turtlesim_msgs QUIET)` 找位姿消息，Humble 下这一步会跳过。

---

## 8. 参数与 launch 一览

### 节点参数

| 节点 | 参数 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `static_tf_broadcaster` | `x` / `y` / `z` | `0.35` / `0.0` / `0.18` | 雷达相对 base_link 的位置 (m) |
| | `roll_deg` / `pitch_deg` / `yaw_deg` | `0` / `10` / `0` | 姿态角（角度制，节点内部转弧度） |
| | `parent_frame` / `child_frame` | `base_link` / `laser` | 边的父子 frame |
| `turtle_tf_broadcaster` | `world_frame` / `turtle_frame` | `world` / `turtle1` | 边的父子 frame |
| | `pose_topic` | `/turtle1/pose` | 订阅的位姿话题 |
| `tf_listener` | `target_frame` / `source_frame` | `base_link` / `laser` | 查询的 target / source |
| | `period` | `1.0` | 打印周期 (s) |

### launch 文件

| 文件 | 启动内容 | 常用参数 |
| --- | --- | --- |
| `static_tf.launch.py` | 第 1 题静态广播 | `x` `y` `z` `pitch_deg` … |
| `turtle_tf.launch.py` | turtlesim_node + 动态广播 | `world_frame` `turtle_frame` |
| `tf_listener.launch.py` | 第 3 题监听器 | `target_frame` `source_frame` `period` |
| `all_demo.launch.py` | 三题一起（可选 RViz） | `static_tf` `listener` `turtlesim` `rviz` |

---

## 9. 常见问题

**Q1：`tf2_echo` 刚启动时打印 `Invalid frame ID "base_link" ... frame does not exist`？**
正常。`tf2_echo` 进程刚起来时还没收到锁存的 `/tf_static`（DDS 发现需要零点几秒到两三秒），
过一会儿就会稳定输出；本文档的日志里保留了这段真实过程。

**Q2：监听器一直 `暂时查不到 base_link -> laser`？**
第 1 题的静态广播节点没启动，或者不在同一个 `ROS_DOMAIN_ID`。先跑
`ros2 run tf_homework static_tf_broadcaster`，再 `ros2 topic echo --once /tf_static` 确认。

**Q3：RViz 里看不到乌龟 / TF 报 `No transform from [turtle1] to [world]`？**
`Fixed Frame` 要设成 `world`；并且 `turtle_tf_broadcaster` 必须跟着 turtlesim 一起跑
（`./run.sh turtle` 已经帮你一起启动了）。

**Q4：为什么监听器查的是最新值（`tf2::TimePointZero`）而不是某个时间戳？**
静态边不随时间变化，取最新值和取任意历史值是同一个结果；动态边如果要做时间同步，
就应该用消息里的 `header.stamp`，并在 `lookupTransform` 里传那个时间。

**Q5：编译报 `tf2/LinearMath/Quaternion.h: 没有那个文件`？**
说明用的是 Lyrical（头文件改成了 `.hpp`）。本仓库已经用
`include/tf_homework/tf2_compat.hpp` 处理，如果你把代码抄到别处，记得带上这个头文件。

**Q6：为什么 `view_frames` 里静态边的 rate 是 10000？**
静态边只在启动时发一次，`view_frames` 统计“发布频率”时时间跨度接近 0，会显示成一个
占位的大数，这不代表它真的在 10 kHz 广播。

---

## 10. 任务书要求 → 证据对照

| 任务书原文 | 对应证据 |
| --- | --- |
| “发一条 base_link -> laser 的边” | `tf2_echo base_link laser` 有输出、`/tf_static` 里有该边 |
| “translation 是 0.35 0.00 0.18” | 实测 `[0.350, 0.000, 0.180]` |
| “rotation 约 0.00 0.09 0.00 1.00” | 实测四元数 `[0.000, 0.087, 0.000, 0.996]` |
| “订阅 /turtle1/pose” | `02_pose_*.log`、`02_pose_track.csv` |
| “translation 跟着小乌龟位置变化” | 轨迹图、`02_tf2_echo.log` 中 x/y 变化 |
| “rotation 跟着小乌龟朝向变化” | 同上，yaw 从 0° 变到 82.5° |
| “每 1 s 打印一次” | `03_tf_listener.log` 时间戳间隔 1.000 s |
| “分清 source / target” | §4.3 的说明 + 监听器启动日志里显式打印了 target/source |
