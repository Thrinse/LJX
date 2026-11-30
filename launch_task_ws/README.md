# ROS 2 Launch 事件联动作业

> 工作区：`launch_task_ws/`（本目录）
> 环境：Ubuntu 26.04 + ROS 2 Lyrical + rclcpp 32.0.3
> 任务书：`docs/任务书原文.txt`（由 `Launch作业.pdf` 提取）

本作业实现 3 个功能包，重点演示 ROS 2 Python launch 的事件机制：
`OnProcessExit`、`OnProcessStart`、`RegisterEventHandler`、`EmitEvent`、
`ShutdownProcess`、`TimerAction`、`GroupAction`、`IfCondition` 以及
`IncludeLaunchDescription`。核心的 `chain.launch.py` 可以在**不按 Ctrl+C**
的情况下，按“talker 退出 → 关闭 listener → 启动 monitor → 关闭 monitor →
整系统退出”的顺序自动跑完。

---

## 1. 完成情况总表

| 任务 | 要求 | 实现位置 | 状态 |
| --- | --- | --- | --- |
| 功能包 1 | `demo_nodes_cpp`（ament_cmake + rclcpp），talker / listener | `src/demo_nodes_cpp/` | ✅ |
| 功能包 2 | `demo_monitor`（ament_cmake + rclcpp），monitor | `src/demo_monitor/` | ✅ |
| 功能包 3 | `demo_bringup`（纯 launch 包），只放 launch 文件 | `src/demo_bringup/` | ✅ |
| 节点 1 | talker：1 Hz 发 `hello N`，发满 10 条自动退出，退出码 0 | `talker.cpp` | ✅ |
| 节点 2 | listener：订阅并打印，不主动退出，靠 launch 关闭 | `listener.cpp` | ✅ |
| 节点 3 | monitor：启动/关闭醒目日志、追加写文件、捕获 SIGINT | `monitor.cpp` | ✅ |
| 基础任务 1 | `basic.launch.py`：`topic` / `talker_name` 参数 + `remappings` | `basic.launch.py` | ✅ |
| 基础任务 2 | `chain.launch.py`：完整事件链、全自动退出 | `chain.launch.py` | ✅ |
| 进阶任务 3 | `TimerAction`：listener 退出后延时 3 s 启动 monitor | `monitor_delay=3.0` | ✅ |
| 进阶任务 4 | `GroupAction` + `PushRosNamespace` 放 `demo` 命名空间 | `namespace:=demo` | ✅ |
| 进阶任务 5 | 布尔参数 `use_logger`（默认 true）+ `IfCondition` | `chain.launch.py` | ✅ |
| 挑战任务 6 | `IncludeLaunchDescription` 复用 `basic.launch.py` | `include_demo.launch.py` | ✅ |
| 挑战任务 7 | launch 事件机制 vs lifecycle 节点 | 见 §7 | ✅ |

### 1.1 关于 ROS 2 版本

任务书背景是 **ROS 2 Humble**，但本机只安装了 `Ubuntu 26.04 + ROS 2 Lyrical`
（`/opt/ros/lyrical`）。因此代码按 Humble 也提供的常用 API 编写，并在 Lyrical 上实测：

- `launch.event_handlers.OnProcessExit`
- `launch.events.process.ShutdownProcess` / `matches_executable`
- `launch.actions.TimerAction` / `GroupAction` / `RegisterEventHandler`
- `launch.conditions.IfCondition` / `UnlessCondition`
- `launch_ros.actions.PushRosNamespace`
- CMake 使用 `rclcpp::rclcpp` + `${std_msgs_TARGETS}`（Humble 与 Lyrical 都支持）

> 版本差异提醒：Lyrical 已不再提供 `ament_target_dependencies`（第一次编译就是因此失败），
> 所以 CMake 改成了现代 target 写法。迁移到 Humble 时不需要改 launch 逻辑。

---

## 2. 目录结构

```text
launch_task_ws/
├── README.md                      # 本报告
├── build.sh                       # 编译 3 个包（处理 make 负载限流问题）
├── run.sh                         # 一键运行各场景
├── run_namespace_demo.sh          # 进阶任务 4：命名空间 + ros2 node list
├── monitor_log.txt                # monitor 实际追加写入的文件（可重新生成）
├── sample_output/
│   └── monitor_log.txt            # 最终验收用的 10 条消息样例
├── docs/
│   ├── screenshots/               # 终端运行截图（PNG）
│   ├── logs/                      # 真实运行日志（去掉 ANSI 控制符）
│   ├── make_screenshots.py        # 由日志生成终端截图的脚本
│   └── 任务书原文.txt
└── src/
    ├── demo_nodes_cpp/            # ament_cmake + rclcpp
    │   ├── CMakeLists.txt
    │   ├── package.xml
    │   └── src/
    │       ├── talker.cpp
    │       └── listener.cpp
    ├── demo_monitor/              # ament_cmake + rclcpp
    │   ├── CMakeLists.txt
    │   ├── package.xml
    │   └── src/
    │       └── monitor.cpp
    └── demo_bringup/              # 纯 launch 包
        ├── CMakeLists.txt
        ├── package.xml
        └── launch/
            ├── basic.launch.py
            ├── chain.launch.py
            ├── monitor_demo.launch.py
            └── include_demo.launch.py
```

---

## 3. 节点实现

### 3.1 talker（`demo_nodes_cpp`）

- 创建 `std_msgs/msg/String` 发布者，topic 为相对名 `chatter`（可由 launch remap）；
- `create_wall_timer(1s, ...)` 周期发布 `hello 1` … `hello 10`；
- 发满第 10 条后调用 `rclcpp::shutdown()`，`main()` 正常返回 **0**；
- launch 日志中表现为 `published 10 messages, shutting down (exit code 0)` 和
  `process has finished cleanly`。

关键代码：

```cpp
void on_timer()
{
  auto message = std_msgs::msg::String();
  message.data = "hello " + std::to_string(count_ + 1);
  publisher_->publish(message);
  ++count_;
  if (count_ >= kMaxMessages) {
    timer_->cancel();
    rclcpp::shutdown();
  }
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<Talker>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
```

### 3.2 listener（`demo_nodes_cpp`）

- 订阅同一个 `chatter`，收到消息后 `RCLCPP_INFO` 打印 `I heard: '...'`；
- 没有任何主动退出逻辑；
- 在 chain 中由 launch 的 `ShutdownProcess` 事件发送 **SIGINT** 关闭，
  rclcpp 默认信号处理让进程正常退出。

### 3.3 monitor（`demo_monitor`）

- 启动时打印醒目的横幅日志，包含 pid、实际订阅的 topic、日志文件路径；
- 订阅 `chatter`（可通过 launch remap 改 topic），每条消息：
  - `RCLCPP_INFO` 打印 `recorded: '...'`；
  - 以 `[时间戳] 消息内容` 追加写入文件并 `flush()`；
- 文件默认是**执行 `ros2 launch` 时所在目录**的 `monitor_log.txt`，
  也可以通过 `log_file:=...` 参数覆盖；
- 用 `std::signal(SIGINT/SIGTERM, handler)` 捕获关闭信号；handler 只设置
  `volatile std::sig_atomic_t` 标志，主线程 100 ms 定时器检查到标志后：
  1. 打印 `[monitor] shutting down gracefully`；
  2. 写入会话尾并关闭文件；
  3. 调用 `rclcpp::shutdown()` 正常退出。
- 这样既满足“捕获 SIGINT 打印关闭日志”，又避免在信号处理函数里调用
  非 async-signal-safe 的 ROS 日志接口。

---

## 4. launch 文件详解

### 4.1 基础任务 1：`basic.launch.py`

启动 talker 和 listener，参数通过 `DeclareLaunchArgument` 声明、
`LaunchConfiguration` 读取，并用 `remappings` 重映射 topic：

```python
talker = Node(
    package='demo_nodes_cpp',
    executable='talker',
    name=talker_name,
    output='screen',
    emulate_tty=True,
    remappings=[('chatter', topic)],
)
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `topic` | `chatter` | 发布的 topic 名；同时 remap 到 listener/monitor |
| `talker_name` | `talker` | talker 的 ROS 节点名 |
| `listener_name` | `listener` | listener 的 ROS 节点名（本题额外提供） |
| `namespace` | 空 | 可选命名空间，默认根命名空间 |

运行：

```bash
cd ~/公共/感知组作业/launch_task_ws
./run.sh basic
# 或
ros2 launch demo_bringup basic.launch.py
```

![基础 launch 运行结果](docs/screenshots/02_basic.png)

验证参数和 remap（自定义节点名 + `/custom/chatter`）：

```bash
ros2 launch demo_bringup basic.launch.py \
  topic:=/custom/chatter talker_name:=my_talker listener_name:=my_listener
```

![基础 launch 参数与 remap 验证](docs/screenshots/09_basic_args.png)

> basic 不会自动退出（listener 本来就要一直听），演示时用 Ctrl+C 结束；
> 截图末尾 listener 的 `exit code -2` 是被 SIGINT 杀掉的正常表现，不是程序错误。

### 4.2 核心任务：`chain.launch.py`

#### 4.2.1 事件链

```text
talker 发满 10 条 → 自动退出（exit 0）
        │
        └─ OnProcessExit(talker)
             ├─ LogInfo：talker 已退出
             └─ EmitEvent(ShutdownProcess(matches_executable('listener')))
                        │
                        └─ listener 收到 SIGINT → 退出
                                 │
                                 └─ OnProcessExit(listener)
                                      ├─ LogInfo：listener 已退出
                                      └─ TimerAction(period=3.0)
                                           └─ 启动 monitor
                                                │
                                                └─ TimerAction(period=6.0)
                                                     └─ ShutdownProcess(monitor)
                                                              │
                                                              └─ OnProcessExit(monitor)
                                                                   └─ EmitEvent(Shutdown())
                                                                        → 整个 launch 结束
```

对应代码（节选）：

```python
talker_exit_handler = RegisterEventHandler(
    OnProcessExit(
        target_action=talker,
        on_exit=[
            LogInfo(msg='[chain] talker 已退出（发满 10 条消息，exit code 0）'),
            LogInfo(msg='[chain] 触发 ShutdownProcess(listener)，关闭 listener ...'),
            EmitEvent(event=ShutdownProcess(
                process_matcher=matches_executable('listener'))),
        ],
    ))

listener_exit_handler = RegisterEventHandler(
    OnProcessExit(
        target_action=listener,
        on_exit=[
            LogInfo(msg='[chain] listener 已退出'),
            GroupAction(actions=[start_monitor],
                        condition=IfCondition(use_logger)),
            EmitEvent(event=Shutdown(reason='use_logger=false'),
                      condition=UnlessCondition(use_logger)),
        ],
    ))

monitor_exit_handler = RegisterEventHandler(
    OnProcessExit(
        target_action=monitor,
        on_exit=[
            LogInfo(msg='[chain] monitor 已退出，触发 EmitEvent(Shutdown())'),
            EmitEvent(event=Shutdown(reason='monitor exited')),
        ],
    ))
```

#### 4.2.2 为什么关闭 listener 用 `ShutdownProcess` 而不是 `Shutdown`？

`launch.events.Shutdown` 是**整个 launch 系统**的关闭事件；如果直接
`EmitEvent(event=Shutdown())`，monitor 还没来得及启动，整个 launch 就结束了。
题目要求的是“只关闭 listener 进程”，所以这里用进程定向事件：

```python
EmitEvent(event=ShutdownProcess(
    process_matcher=matches_executable('listener')))
```

`ShutdownProcess` 由 `ExecuteProcess`（`Node` 的父类）处理，会先给目标进程发
SIGINT，超时再升级 SIGTERM/SIGKILL，正好对应“关闭单个节点进程”。

#### 4.2.3 实测时间线

以 `docs/logs/chain.log` 为证据（一次完整运行，总耗时 **20.14 s**，退出码 **0**）：

| 时刻（相对） | 事件 |
| --- | --- |
| 0 s | talker、listener 启动 |
| 1–10 s | talker 每秒发布 `hello 1` … `hello 10`，listener 逐条打印 |
| ≈10.0 s | talker 发满 10 条，调用 `rclcpp::shutdown()`，退出码 0 |
| ≈10.1 s | `OnProcessExit(talker)` 触发，`ShutdownProcess` 给 listener 发 SIGINT，listener 退出 |
| ≈13.2 s | `TimerAction` 延时结束，monitor 启动（距 listener 退出 **3.18 s**） |
| ≈19.2 s | monitor 被 `ShutdownProcess` 关闭，打印 `[monitor] shutting down gracefully` |
| ≈20.1 s | `OnProcessExit(monitor)` 发出 `Shutdown()`，launch 自动结束（无需 Ctrl+C） |

![chain.launch.py 全流程](docs/screenshots/03_chain.png)

原始日志：[docs/logs/chain.log](docs/logs/chain.log)

### 4.3 进阶任务 3：`TimerAction` 延时 3 秒

`chain.launch.py` 声明了 `monitor_delay`（默认 `3.0`，单位秒），并把 monitor
包在 `TimerAction(period=monitor_delay, ...)` 里。日志中可以看到两条相邻的
用户日志：

```text
[chain] 准备延时 3.0 s 启动 monitor ...
[chain] 延时结束，启动 monitor（monitor_delay=3.0 s）
```

从上一条 listener 退出到最后一条 monitor 启动，节点日志时间戳相差约
**3.18 s**，说明 TimerAction 生效。也可以现场改参数观察：

```bash
ros2 launch demo_bringup chain.launch.py monitor_delay:=5.0
```

### 4.4 进阶任务 4：`GroupAction` + `demo` 命名空间

`chain.launch.py` 中把 talker / listener 放进 `GroupAction`，并用
`PushRosNamespace(namespace)` 统一设置命名空间：

```python
GroupAction(
    actions=[
        PushRosNamespace(namespace),
        talker,
        listener,
    ],
)
```

运行：

```bash
./run_namespace_demo.sh
# 等价于在 chain 上：
# ros2 launch demo_bringup chain.launch.py namespace:=demo
```

脚本会在 t≈5 s 时执行 `ros2 node list`，实测输出：

```text
===== ros2 node list（t≈5 s）=====
/demo/listener
/demo/talker
===== 两个节点都在 /demo 命名空间，等待事件链自动结束 =====
```

![命名空间验证](docs/screenshots/05_namespace.png)

> 注意：`ros2 node list` 默认走 ROS 2 daemon，如果 daemon 是旧实例，可能只返回
> 部分节点甚至空列表。`run_namespace_demo.sh` 会先重启 daemon 再查询，保证一次
> 看到两个节点。monitor 也设置了同一个 `namespace`，日志中它的 topic 为
> `/demo/chatter`，可与 talker/listener 对上。

### 4.5 进阶任务 5：`use_logger` 布尔参数

`chain.launch.py` 声明：

```python
DeclareLaunchArgument(
    'use_logger',
    default_value='true',
    choices=['true', 'false'],
)
```

- `use_logger:=true`（默认）：listener 退出后延时启动 monitor，monitor 退出后
  整系统退出；
- `use_logger:=false`：跳过 monitor，listener 退出后直接
  `EmitEvent(Shutdown())`，整系统退出。

实测对比：

| `use_logger` | monitor 是否启动 | 终止方式 | 总耗时 | 退出码 |
| --- | --- | --- | --- | --- |
| `true`（默认） | 是，延时 3 s，运行 6 s | monitor 退出 → `Shutdown()` | 20.14 s | 0 |
| `false` | 否 | listener 退出 → `Shutdown()` | 10.76 s | 0 |

`use_logger:=false` 的日志末尾：

```text
[chain] listener 已退出
[chain] use_logger=false：跳过 monitor，直接关闭整个 launch
```

![use_logger=false](docs/screenshots/04_chain_use_logger_false.png)

### 4.6 挑战任务 6：`IncludeLaunchDescription` 组合

`include_demo.launch.py` 用 `IncludeLaunchDescription` +
`PythonLaunchDescriptionSource` 把 `basic.launch.py` 作为子 launch 引入，
并通过 `launch_arguments` 透传 `topic` / `talker_name` / `namespace`：

```python
basic_launch = IncludeLaunchDescription(
    PythonLaunchDescriptionSource([
        FindPackageShare('demo_bringup'),
        '/launch/basic.launch.py',
    ]),
    launch_arguments={
        'topic': topic,
        'talker_name': talker_name,
        'namespace': namespace,
    }.items(),
)
```

为了演示后能自动结束，总 launch 额外加了 `duration` 参数和
`TimerAction(duration, [LogInfo(...), EmitEvent(Shutdown())])`。运行：

```bash
./run.sh include
# 或
ros2 launch demo_bringup include_demo.launch.py duration:=14.0
```

实测 14.58 s 后正常退出，日志可见 talker 的 10 条消息和 listener 的打印，
说明子 launch 的参数/节点都被正确复用。

![IncludeLaunchDescription 组合](docs/screenshots/06_include.png)

### 4.7 挑战任务 7：launch 事件机制与 ros2 lifecycle 的异同

**一段话总结：**

> launch 的事件机制和 ROS 2 lifecycle 节点解决的不是同一层的问题。前者是
> **进程级的外部编排**：`OnProcessStart` / `OnProcessExit` 只能观察进程的生死，
> 配合 `EmitEvent`、`TimerAction` 做启动顺序、失败兜底、资源回收和整系统停机，
> 它不知道也管不了节点内部是否已经分配好资源；后者是**节点内部的显式状态机**，
> 把节点划分为 `unconfigured`、`inactive`、`active`、`finalized` 等状态，通过
> `configure` / `activate` / `deactivate` / `cleanup` / `shutdown` 服务和
> `ChangeState` 事件驱动，状态可查询、转换可拒绝，因此可以在不杀进程的情况下
> 完成资源分配、参数刷新和算法热切换。二者可以配合：launch 负责把 lifecycle
> 节点拉起来并触发状态转换，进程意外退出时仍用 `OnProcessExit` 兜底；核心区别
> 在于粒度（进程 vs 节点状态）、控制方式（信号/进程事件 vs 服务/状态机）和
> 确定性（依赖时序 vs 显式状态转换）。

对比表：

| 维度 | launch 事件机制 | ROS 2 lifecycle 节点 |
| --- | --- | --- |
| 管理对象 | 进程（`ExecuteProcess` / `Node`） | 节点内部状态 |
| 状态模型 | 无显式状态机，只有进程 started / exited | `unconfigured → inactive → active → finalized` |
| 触发方式 | `OnProcessStart`、`OnProcessExit`、`TimerAction`、信号 | `configure` / `activate` 等服务、`ChangeState` 事件 |
| 状态可查询 | 不能查询节点内部状态 | `get_state` 服务可查询 |
| 失败处理 | 看退出码，重启或关闭整个系统 | 转换失败留在原状态，可重试 |
| 典型用途 | 启动顺序、进程监督、备用节点、整机停机 | 资源分配/释放、热切换、确定性生命周期 |

---

## 5. 编译与运行

### 5.1 编译

```bash
cd ~/公共/感知组作业/launch_task_ws
./build.sh
```

`build.sh` 做三件事：

1. `source /opt/ros/lyrical/setup.bash`；
2. 设置 `ROS_LOG_DIR`，并用 `--allow-overriding demo_nodes_cpp`
   处理与 `/opt/ros/lyrical` 中同名包的冲突；
3. 显式设置 `MAKEFLAGS="-j$(nproc)"`，避免 colcon 默认追加的
   `make -lN` 在高负载机器上把编译卡住。

编译结果：

```text
Summary: 3 packages finished [19.1s]
```

![编译成功](docs/screenshots/01_build.png)

原始日志：[docs/logs/build.log](docs/logs/build.log)

编译时已开启 `-Wall -Wextra -Wpedantic`，没有编译警告。唯一的潜在警告是
`demo_nodes_cpp` 与系统 underlay 同名，`build.sh` 用 `--allow-overriding`
显式处理；本包只安装可执行文件，不安装头文件/库，因此不会影响 underlay 中
其他包的 ABI。

### 5.2 一键运行

```bash
./run.sh basic                     # 基础 launch（Ctrl+C 结束）
./run.sh chain                     # 核心事件链（全自动退出）
./run.sh chain use_logger:=false   # 进阶任务 5
./run.sh chain monitor_delay:=5.0  # 进阶任务 3
./run.sh namespace                 # 进阶任务 4
./run.sh monitor                   # monitor 录制验证
./run.sh include                   # 挑战任务 6
```

### 5.3 手动运行

```bash
source /opt/ros/lyrical/setup.bash
source install/setup.bash
ros2 launch demo_bringup basic.launch.py
ros2 launch demo_bringup chain.launch.py
```

`monitor_demo.launch.py` 是补充验证文件：让 monitor 与 talker 同时运行，
talker 发满 10 条后关闭 monitor，用来证明 monitor 的“收消息 → 写文件”确实工作。

```bash
ros2 launch demo_bringup monitor_demo.launch.py
cat monitor_log.txt
```

---

## 6. 验收结果

### 6.1 验收要求 1：3 个包编译通过

见 §5.1 与 [build.log](docs/logs/build.log)：`Summary: 3 packages finished [19.1s]`，
无编译警告。

### 6.2 验收要求 2/3：chain 全流程自动跑完、自动退出

`docs/logs/chain.log` 是一次完整运行：

- 退出码：**0**；
- 总耗时：**20.14 s**；
- 全程没有手动 Ctrl+C；
- 最后一行是 `[chain] monitor 已退出，触发 EmitEvent(Shutdown())`，
  之后 launch 进程自行结束。

### 6.3 验收要求 4：monitor_log.txt 内容

**（1）chain 运行产生的文件**

按任务书的事件顺序，monitor 启动时 talker 已经退出，因此 chain 里 monitor
只能写入会话头和会话尾（这正好证明 monitor 确实被启动/关闭了）：

```text
# ===== monitor session start 2026-11-30 09:11:36.602 pid=63 topic=/chatter =====
# ===== monitor session end 2026-11-30 09:11:42.602 pid=63 =====
```

完整文件：[docs/logs/chain_monitor_log.txt](docs/logs/chain_monitor_log.txt)

**（2）monitor_demo 运行产生的文件（10 条真实消息）**

```text
# ===== monitor session start 2026-11-30 09:12:56.787 pid=28 topic=/chatter =====
[2026-11-30 09:12:57.789] hello 1
[2026-11-30 09:12:58.789] hello 2
[2026-11-30 09:12:59.791] hello 3
[2026-11-30 09:13:00.789] hello 4
[2026-11-30 09:13:01.790] hello 5
[2026-11-30 09:13:02.789] hello 6
[2026-11-30 09:13:03.789] hello 7
[2026-11-30 09:13:04.789] hello 8
[2026-11-30 09:13:05.789] hello 9
[2026-11-30 09:13:06.790] hello 10
# ===== monitor session end 2026-11-30 09:13:07.988 pid=28 =====
```

完整文件：[sample_output/monitor_log.txt](sample_output/monitor_log.txt)

![monitor_log.txt 内容](docs/screenshots/08_monitor_log.png)

monitor 运行时的终端输出：

![monitor 录制演示](docs/screenshots/07_monitor_demo.png)

### 6.4 验收要求 5：截图汇总

| 截图 | 内容 |
| --- | --- |
| [01_build.png](docs/screenshots/01_build.png) | 3 个包编译成功 |
| [02_basic.png](docs/screenshots/02_basic.png) | basic.launch.py：10 条消息 |
| [03_chain.png](docs/screenshots/03_chain.png) | chain.launch.py：完整事件链、自动退出 |
| [04_chain_use_logger_false.png](docs/screenshots/04_chain_use_logger_false.png) | use_logger=false 对比 |
| [05_namespace.png](docs/screenshots/05_namespace.png) | demo 命名空间 + node list |
| [06_include.png](docs/screenshots/06_include.png) | IncludeLaunchDescription 组合 |
| [07_monitor_demo.png](docs/screenshots/07_monitor_demo.png) | monitor 与 talker 同时运行 |
| [08_monitor_log.png](docs/screenshots/08_monitor_log.png) | monitor_log.txt 内容 |
| [09_basic_args.png](docs/screenshots/09_basic_args.png) | basic 参数 + remap 验证 |

截图由 `docs/make_screenshots.py` 根据 `docs/logs/` 中的真实终端输出渲染，
原始日志保留在同一目录，便于核对。

---

## 7. 一个必须说明的设计点：monitor 在 chain 中为什么收不到 chatter 消息？

这是任务书事件顺序本身决定的：

1. talker 发满 10 条后退出；
2. talker 退出事件才触发关闭 listener；
3. listener 退出事件才触发启动 monitor。

等 monitor 启动时，talker 已经不存在了，所以它不可能再收到 `chatter` 消息。
这不是 monitor 的 bug，而是“先死后生”的事件链必然结果。

处理方式：

- `chain.launch.py` 严格按任务书顺序实现，不为了“让日志好看”而改变事件链；
- 额外提供 `monitor_demo.launch.py`，让 monitor 与 talker **同时启动**，
  talker 发满 10 条后再关闭 monitor，生成真实的 10 条记录
  （见 §6.3 和 [sample_output/monitor_log.txt](sample_output/monitor_log.txt)）；
- README 和日志都保留这一现象，答辩时可以直接解释“为什么 chain 的
  monitor_log 只有会话头尾”。

---

## 8. 踩坑记录

1. **Lyrical 移除了 `ament_target_dependencies`**
   第一次编译报 `Unknown CMake command "ament_target_dependencies"`，
   改用 `target_link_libraries(<target> rclcpp::rclcpp ${std_msgs_TARGETS})`。
2. **colcon 的 `make -lN` 在高负载机器上卡死**
   colcon 根据 CPU 数追加 `-j2 -l2`，宿主 load average 长期 > 2 时，
   make 认为系统太忙而不再启动编译任务。`build.sh` 显式设置
   `MAKEFLAGS="-j$(nproc)"` 解决。
3. **`OnProcessExit` 不在 `launch_ros.event_handlers`**
   正确位置是 `launch.event_handlers`（`launch_ros.event_handlers` 是空模块）。
4. **关闭单个进程不能用 `launch.events.Shutdown`**
   `Shutdown` 会结束整个 launch；要关闭 listener 必须用
   `ShutdownProcess` + `matches_executable(...)`。
5. **`demo_nodes_cpp` 与系统包同名**
   `/opt/ros/lyrical` 自带同名包，`colcon` 会给出 override 警告。
   `build.sh` 用 `--allow-overriding demo_nodes_cpp` 显式声明；本包只装
   可执行文件，不装头文件/库，安全。
6. **`ros2 node list` 偶尔只显示一个或空**
   ROS 2 daemon 是旧实例时会出现。`run_namespace_demo.sh` 先
   `ros2 daemon stop/start` 再查询，稳定显示 `/demo/listener`、`/demo/talker`。
7. **basic 结束时的 `exit code -2`**
   演示 basic 时用 Ctrl+C 结束，listener 收到 SIGINT 后以 `-2` 退出，
   这是 rclcpp 默认信号处理的正常现象；chain 中由 launch 的
   `ShutdownProcess` 关闭，日志显示 `process has finished cleanly`。

---

## 9. 交付清单

- [x] 3 个功能包源码：`demo_nodes_cpp`、`demo_monitor`、`demo_bringup`
- [x] 基础、核心、进阶、挑战全部 launch 文件
- [x] 编译成功截图 + 全部运行截图（`docs/screenshots/`）
- [x] 原始运行日志（`docs/logs/`）
- [x] `monitor_log.txt` 样例（`sample_output/monitor_log.txt`）
- [x] lifecycle 对比说明（§4.7）
- [x] 一键编译/运行脚本（`build.sh`、`run.sh`、`run_namespace_demo.sh`）

---

*环境：Ubuntu 26.04 + ROS 2 Lyrical + rclcpp 32.0.3 + Python 3.14。*
