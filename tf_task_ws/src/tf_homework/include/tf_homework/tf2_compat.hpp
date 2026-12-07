// tf2 / tf2_ros 头文件兼容层。
//
// Humble 及大多数发行版：tf2/LinearMath/Quaternion.h、tf2_ros/buffer.h ...
// Lyrical：头文件统一改名为 .hpp（旧的 .h 只留作已废弃的转发头，会打印 #warning），
//          并且 tf2 的头文件装到 include/tf2/tf2/ 下。
// 用 __has_include 兜住两种布局，业务代码只 include 本文件。
#pragma once

#if __has_include(<tf2/LinearMath/Quaternion.h>)
#include <tf2/LinearMath/Matrix3x3.h>
#include <tf2/LinearMath/Quaternion.h>
#include <tf2/exceptions.h>
#else
#include <tf2/LinearMath/Matrix3x3.hpp>
#include <tf2/LinearMath/Quaternion.hpp>
#include <tf2/exceptions.hpp>
#endif

#if __has_include(<tf2_ros/buffer.hpp>)
#include <tf2_ros/buffer.hpp>
#include <tf2_ros/static_transform_broadcaster.hpp>
#include <tf2_ros/transform_broadcaster.hpp>
#include <tf2_ros/transform_listener.hpp>
#else
#include <tf2_ros/buffer.h>
#include <tf2_ros/static_transform_broadcaster.h>
#include <tf2_ros/transform_broadcaster.h>
#include <tf2_ros/transform_listener.h>
#endif
