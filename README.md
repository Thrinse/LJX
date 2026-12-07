# 彩色方块识别作业：话题通信 + 服务通信 + Foxglove 可视化

基于 **ROS 2 Lyrical** 的彩色方块识别程序。订阅相机压缩图像话题，用 OpenCV 识别画面中的
**红 / 绿 / 蓝** 三个方块；通过**服务通信**在控制台随时指定“只识别哪种颜色”；
标注结果通过话题发布，可直接在 **Foxglove** 中查看。

> **本仓库作业索引**
>
> | 作业 | 目录 | 说明 |
> | --- | --- | --- |
> | 彩色方块识别（话题 / 服务 / Foxglove） | 本页 | `ros2_ws/` |
> | **ROS 2 Launch 事件联动** | [`launch_task_ws/README.md`](launch_task_ws/README.md) | 3 个功能包 + OnProcessExit 事件链 |
> | **ROS 2 TF 树（静态 / 动态广播 + 监听器）** | [`tf_task_ws/README.md`](tf_task_ws/README.md) | 1 个功能包 + 3 个节点 + 一键验收 |

---

## 1. 作业要求与完成情况

| 作业要求 | 完成方式 | 状态 |
| --- | --- | --- |
| 使用**话题通信**获取图像 | 订阅 `/camera/compressed`（`sensor_msgs/msg/CompressedImage`） | ✅ |
| 使用**话题通信**发布识别结果 | 发布标注图 `/detector/annotated/compressed`、结构化结果 `/detector/objects`、状态 `/detector/status` | ✅ |
| 识别样图中的三个方块 | HSV 阈值 + 形态学 + 轮廓分析，分别识别红/绿/蓝 | ✅ |
| 使用**服务通信**指定颜色 | 服务 `/detector/set_target_color`（自定义 `SetTargetColor.srv`） | ✅ |
| 在控制台输入指定颜色 | `./set_color.sh` 交互模式；也支持 `./set_color.sh green` 一次性调用 | ✅ |
| 在 **Foxglove** 中可视化 | 标注图直接作为 Foxglove Image 面板的数据源，另可看 Raw Messages | ✅ |
| 在 VS Code（scode）中开发 | 用 VS Code 打开本目录，`build.sh` / `run_demo.sh` 即可编译运行 | ✅ |

> 说明：截图里的输入话题正好是 `/camera/compressed`，与本工程默认话题一致；
> 没有真实相机时，工程自带一个“模拟相机”循环发布样图，方便直接演示。

---

## 2. 效果展示

三个方块全部识别（`all`）：

![三个方块全部识别](sample/results/all.jpg)

按住颜色切换后，只框选目标颜色（标注图就是发布到 `/detector/annotated/compressed` 的画面）：

| 只看红色 | 只看蓝色 | 只看绿色 |
| --- | --- | --- |
| ![红色](sample/results/red.jpg) | ![蓝色](sample/results/blue.jpg) | ![绿色](sample/results/green.jpg) |

顶部状态栏会同时显示当前目标颜色和三种颜色各自的数量，便于确认“另外两个方块其实也被检测到了，
只是没有画框”。控制台对应的输出：

```text
颜色> green
[成功] 已指定识别颜色: green，当前画面中可见 1 个方块
       可选颜色: red, green, blue, all

颜色> 红
[成功] 已指定识别颜色: 红，当前画面中可见 1 个方块
       可选颜色: red, green, blue, all
```

---

## 3. 目录结构

```text
感知组作业/
├── README.md                  # 本说明
├── build.sh                   # 编译脚本（自动处理中文路径问题）
├── run_demo.sh                # 一键启动：模拟相机 + 识别节点 + foxglove_bridge
├── set_color.sh               # 控制台颜色客户端（服务通信）
├── sample/
│   ├── cubes.jpg              # 输入样图（728×545）
│   └── results/               # 实际运行抓取的标注结果
└── ros2_ws/
    ├── src/
    │   ├── cube_interfaces/   # 自定义消息与服务接口（ament_cmake）
    │   │   ├── msg/CubeDetection.msg
    │   │   ├── msg/CubeDetectionArray.msg
    │   │   └── srv/SetTargetColor.srv
    │   └── cube_detector/     # 识别、发布、服务、客户端（ament_python）
    │       ├── cube_detector/color_detector.py    # 纯 OpenCV 算法
    │       ├── cube_detector/detector_node.py     # ROS 节点：话题 + 服务
    │       ├── cube_detector/camera_publisher.py  # 模拟相机
    │       ├── cube_detector/set_color_client.py  # 控制台客户端
    │       ├── launch/demo.launch.py
    │       ├── test/test_color_detector.py
    │       └── sample/cubes.jpg
    └── install/               # 已编译好的安装目录
```

---

## 4. 通信设计

### 4.1 数据流

```text
                 ┌──────────────────────────┐
 /camera/compressed │  cube_detector 节点      │
 (CompressedImage) ─┤  1. 解码图像             │
                    │  2. HSV 分割 + 轮廓      │
                    │  3. 按 target_color 过滤 │
                    └───────┬──────────┬───────┘
                            │          │
        /detector/annotated/compressed  /detector/objects
        (画好框的图，给 Foxglove)        (CubeDetectionArray)
                            │          │
                            └────┬─────┘
                                 ▼
                          Foxglove Studio

控制台 ./set_color.sh
        │ SetTargetColor 服务请求（color=green）
        ▼
 /detector/set_target_color ──> 修改 target_color ──> 下一帧生效
        ▲
        └── 服务响应：success / message / visible_count
```

### 4.2 话题通信

| 话题 | 消息类型 | 方向 | 说明 |
| --- | --- | --- | --- |
| `/camera/compressed` | `sensor_msgs/msg/CompressedImage` | 订阅 | 输入图像，默认来自模拟相机；可换成真实相机/rosbag |
| `/detector/annotated/compressed` | `sensor_msgs/msg/CompressedImage` | 发布 | 标注图（只画目标颜色），Foxglove Image 面板直接显示 |
| `/detector/objects` | `cube_interfaces/msg/CubeDetectionArray` | 发布 | 结构化检测结果：颜色、包围框、中心、面积、`is_target` |
| `/detector/status` | `std_msgs/msg/String` | 发布 | 一行状态：`target=green visible=1 red=1 green=1 blue=1 fps=5.1` |
| `/detector/annotated` | `sensor_msgs/msg/Image` | 发布（可选） | `publish_raw:=true` 时发布原始编码标注图，给 rqt/RViz 用 |

### 4.3 服务通信

| 服务 | 服务类型 | 说明 |
| --- | --- | --- |
| `/detector/set_target_color` | `cube_interfaces/srv/SetTargetColor` | 在控制台指定要识别的颜色 |

```text
# 请求
string color                       # red / green / blue / all

# 响应
bool success                       # 是否设置成功
string message                     # 结果说明
uint32 visible_count               # 当前画面中该颜色方块数量
string[] available_colors          # 支持的颜色列表
```

支持别名：`r` / `红` / `红色` → red，`g` / `绿` → green，`b` / `蓝` → blue，
`a` / `*` / `全部` → all，大小写不敏感。非法输入不会让节点崩溃，会返回
`success=false` 和提示信息。

---

## 5. 识别算法

`cube_detector/color_detector.py` 与 ROS 解耦，方便单元测试：

1. **BGR → HSV**：HSV 对光照变化比 RGB 更稳健；
2. **颜色阈值**（OpenCV 中 H∈[0,180]，S/V∈[0,255]）：

   | 颜色 | H 范围 | S 下限 | V 下限 |
   | --- | --- | --- | --- |
   | 红 | `0–12` 或 `168–180` | 110 | 70 |
   | 绿 | `38–80` | 80 | 50 |
   | 蓝 | `88–128` | 110 | 60 |

   红色跨越 0°，所以用两段掩码合并；
3. **形态学**：5×5 椭圆核开运算去噪、闭运算补洞；
4. **轮廓过滤**：
   - 面积 ≥ 图像面积的 `0.2%`（`min_area_ratio`）；
   - 长宽比 ≤ 3；
   - 轮廓面积 / 包围框面积 ≥ 0.45（排除细长条、零碎色块）；
5. 结果按 x 坐标从左到右排序；`fill_ratio` 同时作为置信度显示在标签上。

阈值集中在 `COLOR_RANGES`，换灯光/相机时只改这一处即可。

---

## 6. 快速开始

### 6.1 依赖

- ROS 2 Lyrical（`/opt/ros/lyrical`）
- `cv_bridge`、`sensor_msgs`、`std_msgs`、`launch_ros`
- OpenCV（`python3-opencv`，本机为 4.10.0）
- Foxglove Bridge（可视化用）：

  ```bash
  sudo apt install ros-lyrical-foxglove-bridge
  ```

  如果已经用别的方式装好并能在 9090 端口启动，可跳过。

### 6.2 编译

```bash
cd ~/公共/感知组作业
./build.sh
```

脚本会自动 `source /opt/ros/lyrical/setup.bash`、创建日志目录并编译。

> **中文路径注意事项**：ROS 2 的 `rosidl` 接口生成器在含非 ASCII 字符的路径下会报
> `list index out of range`。`build.sh` 会自动检测，并把**构建目录**放到
> `/tmp/cube_ros2_build_<uid>`（安装目录仍在本工程内），从而绕开该问题。
> 如果以后把工程移动到纯英文路径，直接 `colcon build` 也可以。

### 6.3 启动

终端 1：

```bash
cd ~/公共/感知组作业
./run_demo.sh
```

该命令启动三个节点：

1. `fake_camera`：把 `sample/cubes.jpg` 以 5 FPS 发布到 `/camera/compressed`；
2. `cube_detector`：订阅图像、识别、发布标注图和检测结果、提供颜色服务；
3. `foxglove_bridge`：监听 `ws://0.0.0.0:9090`（如果已安装）。

终端 2（控制台指定颜色）：

```bash
cd ~/公共/感知组作业
./set_color.sh
```

然后按提示输入：

```text
==========================================================
           彩色方块识别 · 控制台
==========================================================
  输入要识别的颜色后回车：red / green / blue / all
  也支持中文：红 / 绿 / 蓝；输入 q 退出
==========================================================
颜色> green
[成功] 已指定识别颜色: green，当前画面中可见 1 个方块
       可选颜色: red, green, blue, all

颜色> blue
[成功] 已指定识别颜色: blue，当前画面中可见 1 个方块
       可选颜色: red, green, blue, all
```

一次性设置（脚本/命令行）：

```bash
./set_color.sh green
# 或直接用 ROS 2 服务调用
ros2 service call /detector/set_target_color \
  cube_interfaces/srv/SetTargetColor "{color: green}"
```

### 6.4 Foxglove 可视化

1. 确认 `./run_demo.sh` 已启动，日志里出现
   `Server listening on port 9090`；
2. 打开 Foxglove Studio → **Open connection** → **Foxglove WebSocket** →
   `ws://localhost:9090`；
3. 添加 **Image** 面板，Topic 选 `/detector/annotated/compressed`；
   画面里就是带彩色框和顶部状态栏的标注图；
4. （可选）再加一个 **Raw Messages** 面板看 `/detector/objects`，
   或看 `/detector/status` 的实时文本；
5. 在终端 2 输入颜色，Foxglove 里的框会立即切换。

> 如果 9090 端口已有别的 `foxglove_bridge` 在跑，用
> `./run_demo.sh foxglove:=false` 只启动识别部分，Foxglove 连原来的 bridge 即可。
>
> 若你的 Foxglove 客户端较旧，连不上新版 bridge（子协议已变为
> `foxglove.sdk.v1`），升级 Foxglove / foxglove_bridge 即可。

### 6.5 换成真实相机或 rosbag

```bash
# 已有 /camera/compressed 发布者，不再启动模拟相机
./run_demo.sh use_fake_camera:=false

# 话题名不同就重映射
./run_demo.sh use_fake_camera:=false image_topic:=/my_camera/image/compressed
```

也可以单独启动识别节点：

```bash
source ros2_ws/install/setup.bash
ros2 run cube_detector detector_node --ros-args \
  -p image_topic:=/camera/compressed \
  -p target_color:=green
```

---

## 7. 参数说明

### `detector_node`

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `image_topic` | `/camera/compressed` | 输入压缩图像话题 |
| `annotated_topic` | `/detector/annotated/compressed` | 标注图话题 |
| `detections_topic` | `/detector/objects` | 结构化结果话题 |
| `status_topic` | `/detector/status` | 状态话题 |
| `service_name` | `/detector/set_target_color` | 颜色服务名 |
| `target_color` | `all` | 启动时默认目标：red/green/blue/all |
| `min_area_ratio` | `0.002` | 最小轮廓面积 / 图像面积 |
| `publish_raw` | `false` | 是否额外发布 `sensor_msgs/Image` 原始标注图 |

### `fake_camera`

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `image_path` | 包内 `sample/cubes.jpg` | 要发布的图片 |
| `topic` | `/camera/compressed` | 发布话题 |
| `fps` | `5.0` | 发布帧率 |
| `jpeg_quality` | `90` | JPEG 质量 |
| `frame_id` | `camera` | 图像坐标系 |

### `demo.launch.py`

`image_topic`、`image_path`、`fps`、`target_color`、`min_area_ratio`、
`use_fake_camera`、`foxglove`、`foxglove_port`。

---

## 8. 测试记录

### 8.1 单元测试

```bash
cd ros2_ws/src/cube_detector
python3 -m pytest test -q
# 6 passed
```

覆盖：三色识别、包围框位置、小噪点过滤、颜色别名、标注函数不修改原图、空图输入。

### 8.2 端到端测试（本机实测）

```text
### set all
[成功] 已指定识别颜色: all，当前画面中可见 3 个方块

### set green
[成功] 已指定识别颜色: green，当前画面中可见 1 个方块

### set red
[成功] 已指定识别颜色: red，当前画面中可见 1 个方块

### set blue
[成功] 已指定识别颜色: blue，当前画面中可见 1 个方块

### status
data: target=blue visible=1 red=1 green=1 blue=1 fps=5.1
```

`/detector/objects` 中 green 的检测结果（节选）：

```yaml
target_color: green
detections:
- color: red    # x=125, y=55, w=121, h=131, is_target: false
- color: blue   # x=330, y=61, w=102, h=131, is_target: false
- color: green  # x=540, y=62, w=142, h=134, is_target: true
```

### 8.3 Foxglove 链路验证

用最小 WebSocket 客户端连接 `ws://127.0.0.1:9090`（foxglove_bridge 3.6.0）：

- 握手 `HTTP/1.1 101 Switching Protocols`；
- 收到 7 个 channel，包括 `/camera/compressed`、`/detector/objects`、
  `/detector/annotated/compressed`、`/detector/status`；
- 订阅后收到状态字符串与 **142301 字节**的标注图 CDR 数据，说明 Foxglove
  可以正常解码显示。

---

## 9. 常见问题

**Q1：`colcon build` 报 `list index out of range` / `rosidl_generate_interfaces` 失败？**
工作区路径含中文。用 `./build.sh`，或手动指定 ASCII 构建目录：

```bash
colcon build --build-base /tmp/cube_build --install-base "$PWD/install"
```

**Q2：Foxglove 连不上 9090？**
先看启动日志有没有 `Server listening on port 9090`；确认
`ss -ltn | grep 9090` 有监听；`ros2 pkg prefix foxglove_bridge` 能找到包。
如果 bridge 未安装，执行 `sudo apt install ros-lyrical-foxglove-bridge`。

**Q3：Foxglove 里 Image 面板没画面？**
确认 Topic 是 `/detector/annotated/compressed`；在终端执行
`ros2 topic hz /detector/annotated/compressed` 看是否有 5 Hz 左右的数据；
如果画面是黑的，检查 `/camera/compressed` 是否有输入。

**Q4：服务调用提示“服务暂不可用”？**
`detector_node` 还没启动或已退出。重新 `./run_demo.sh`，用
`ros2 service list | grep set_target_color` 确认服务存在。

**Q5：换灯光后识别不准？**
改 `color_detector.py` 里 `COLOR_RANGES` 的 H/S/V 范围；也可以调大
`min_area_ratio` 过滤小色块。先用 `rqt_image_view` 看
`/detector/annotated/compressed` 定位问题。

**Q6：为什么图上标签是英文？**
OpenCV 的 Hershey 字体不支持中文，硬画中文会变成问号；颜色名用
`RED/GREEN/BLUE` 更稳。控制台、日志、文档均为中文。

---

## 10. 作业要点对应

- **话题通信**：一个订阅（图像）+ 三个发布（标注图、检测数组、状态），
  用 `ros2 topic list/echo/hz` 可完整观察；
- **服务通信**：自定义 `SetTargetColor.srv`，客户端 `set_color` 在控制台
  输入颜色，服务端实时修改识别目标并返回当前可见数量；
- **三个方块识别**：HSV 阈值 + 形态学 + 轮廓几何过滤，红/绿/蓝分别独立检测；
- **Foxglove 可视化**：标注图作为 Image 面板数据源，结构化和状态话题作为
  Raw Messages，无需额外插件；
- **控制台输入颜色**：`./set_color.sh` 交互模式（也支持中文别名和一次性参数）。

---

*环境：Ubuntu 26.04 + ROS 2 Lyrical + Python 3.14 + OpenCV 4.10 + foxglove_bridge 3.6.0。*
