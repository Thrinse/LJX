from glob import glob
import os

from setuptools import setup

package_name = "cube_detector"

setup(
    name=package_name,
    version="1.0.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.launch.py")),
        (os.path.join("share", package_name, "sample"), glob("sample/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="perception-student",
    maintainer_email="student@example.com",
    description="彩色方块识别：话题通信 + 服务通信 + Foxglove 可视化",
    license="MIT",
    entry_points={
        "console_scripts": [
            "detector_node = cube_detector.detector_node:main",
            "set_color = cube_detector.set_color_client:main",
            "fake_camera = cube_detector.camera_publisher:main",
        ],
    },
)
