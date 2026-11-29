#!/usr/bin/env bash
# ============================================================
#  ROS 2 Lyrical Luth 安装脚本（针对 Ubuntu 26.04 "Resolute"）
#  用法:  bash install_ros2_lyrical.sh
#  会多次提示输入 sudo 密码，请保持终端可见。
# ============================================================
set -euo pipefail

echo "==> [1/6] 设置 locale (UTF-8)"
sudo apt update && sudo apt install -y locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8

echo "==> [2/6] 启用 Ubuntu universe 仓库"
sudo apt install -y software-properties-common
sudo add-apt-repository -y universe

echo "==> [3/6] 安装 curl"
sudo apt update && sudo apt install -y curl

echo "==> [4/6] 添加 ROS 2 软件源（ros2-apt-source 自动配置密钥与源）"
ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' \
  https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
echo "    ros2-apt-source 版本: ${ROS_APT_SOURCE_VERSION}"
curl -L -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb

echo "==> [5/6] 更新软件包缓存"
sudo apt update
sudo apt upgrade -y

echo "==> [6/6] 安装 ROS 2 桌面版（含 RViz、演示、教程）"
sudo apt install -y ros-lyrical-desktop

echo ""
echo "============================================================"
echo " 安装完成！请在每个新终端里先执行："
echo "   source /opt/ros/lyrical/setup.bash"
echo " 或一次性写入 ~/.bashrc："
echo "   echo \"source /opt/ros/lyrical/setup.bash\" >> ~/.bashrc"
echo "============================================================"
