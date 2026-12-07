cmake_minimum_required(VERSION 3.10)
project(tf_homework)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
endif()

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(turtlesim REQUIRED)

# Lyrical 把 turtlesim 的消息拆成了 turtlesim_msgs 包；Humble 里还在 turtlesim 内。
# 两个包都尝试找一下，源码里用 __has_include 选择正确的头文件。
find_package(turtlesim_msgs QUIET)
if(turtlesim_msgs_FOUND)
  set(TURTLE_MSG_TARGETS ${turtlesim_msgs_TARGETS})
  message(STATUS "tf_homework: 使用 turtlesim_msgs 提供的 Pose 消息")
else()
  set(TURTLE_MSG_TARGETS ${turtlesim_TARGETS})
  message(STATUS "tf_homework: 使用 turtlesim 内置的 Pose 消息")
endif()

# ---------------------------------------------------------------- 1 静态广播
add_executable(static_tf_broadcaster src/static_tf_broadcaster.cpp)
target_include_directories(static_tf_broadcaster PRIVATE include)
target_link_libraries(static_tf_broadcaster
  ${rclcpp_TARGETS} ${tf2_ros_TARGETS} ${tf2_TARGETS} ${geometry_msgs_TARGETS})

# ---------------------------------------------------------------- 2 动态广播
add_executable(turtle_tf_broadcaster src/turtle_tf_broadcaster.cpp)
target_include_directories(turtle_tf_broadcaster PRIVATE include)
target_link_libraries(turtle_tf_broadcaster
  ${rclcpp_TARGETS} ${tf2_ros_TARGETS} ${tf2_TARGETS}
  ${geometry_msgs_TARGETS} ${TURTLE_MSG_TARGETS})

# ---------------------------------------------------------------- 3 监听器
add_executable(tf_listener src/tf_listener.cpp)
target_include_directories(tf_listener PRIVATE include)
target_link_libraries(tf_listener
  ${rclcpp_TARGETS} ${tf2_ros_TARGETS} ${tf2_TARGETS} ${geometry_msgs_TARGETS})

install(TARGETS static_tf_broadcaster turtle_tf_broadcaster tf_listener
  DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY include/
  DESTINATION include)

install(DIRECTORY launch rviz
  DESTINATION share/${PROJECT_NAME})

ament_package()
