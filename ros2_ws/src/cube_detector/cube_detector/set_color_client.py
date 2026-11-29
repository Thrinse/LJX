#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""控制台客户端：通过服务通信指定要识别的方块颜色。

用法：
  ros2 run cube_detector set_color                 # 进入交互模式，按提示输入颜色
  ros2 run cube_detector set_color green           # 一次性设置
  ros2 run cube_detector set_color 绿              # 支持中文别名
"""

import argparse
import sys

import rclpy
from rclpy.node import Node
from rclpy.utilities import remove_ros_args

from cube_interfaces.srv import SetTargetColor

SUPPORTED_HINT = "red / green / blue / all（也支持 r/g/b、红/绿/蓝）"


def call_set_color(node: Node, client, color: str, timeout: float):
    """同步调用服务，返回响应；超时返回 None。"""
    request = SetTargetColor.Request()
    request.color = color
    future = client.call_async(request)
    rclpy.spin_until_future_complete(node, future, timeout_sec=timeout)
    if not future.done():
        return None
    return future.result()


def print_response(color: str, response) -> bool:
    if response is None:
        print("[超时] 没有收到服务响应，请确认 detector_node 已启动。")
        return False

    if response.success:
        print(
            f"[成功] 已指定识别颜色: {color}，"
            f"当前画面中可见 {response.visible_count} 个方块"
        )
    else:
        print(f"[失败] {response.message}")

    if response.available_colors:
        print("       可选颜色: " + ", ".join(response.available_colors))
    return bool(response.success)


def parse_arguments(argv):
    parser = argparse.ArgumentParser(
        description="通过 ROS 2 服务指定方块识别节点要识别的颜色"
    )
    parser.add_argument(
        "color",
        nargs="?",
        help="要识别的颜色：red/green/blue/all；省略则进入交互模式",
    )
    parser.add_argument(
        "--service",
        default="/detector/set_target_color",
        help="服务名（默认 /detector/set_target_color）",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="等待服务响应的超时时间，单位秒（默认 5）",
    )
    return parser.parse_args(argv)


def main(args=None) -> int:
    rclpy.init(args=args)
    cli_args = parse_arguments(remove_ros_args(args=sys.argv)[1:])

    node = Node("set_color_client")
    client = node.create_client(SetTargetColor, cli_args.service)

    exit_code = 0
    try:
        if cli_args.color:
            # ---------- 一次性模式 ----------
            if not client.wait_for_service(timeout_sec=cli_args.timeout):
                print(
                    f"[错误] 服务 {cli_args.service} 不可用，"
                    "请先启动 detector_node。"
                )
                return 1
            response = call_set_color(node, client, cli_args.color, cli_args.timeout)
            exit_code = 0 if print_response(cli_args.color, response) else 1
        else:
            # ---------- 交互模式：在控制台输入颜色 ----------
            print("=" * 58)
            print("           彩色方块识别 · 控制台")
            print("=" * 58)
            print("  输入要识别的颜色后回车：red / green / blue / all")
            print("  也支持中文：红 / 绿 / 蓝；输入 q 退出")
            print("=" * 58)

            if not client.service_is_ready():
                print(f"  等待服务 {cli_args.service} ...")
                if not client.wait_for_service(timeout_sec=10.0):
                    print(
                        "  [警告] 服务暂不可用，仍可继续输入；"
                        "请确认 detector_node 已启动。\n"
                    )

            while rclpy.ok():
                try:
                    text = input("颜色> ").strip()
                except EOFError:
                    break
                if not text:
                    continue
                if text.lower() in ("q", "quit", "exit", "退出"):
                    break

                response = call_set_color(node, client, text, cli_args.timeout)
                print_response(text, response)
                print()
    except KeyboardInterrupt:
        print("\n已退出。")
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
