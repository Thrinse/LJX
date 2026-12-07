// 第 3 题：监听器节点
// 每 1 s 查询一次 base_link -> laser 的变换，打印平移和旋转（平移 / 四元数 / RPY / 4x4 矩阵）。
//
// 先启动第 1 题的静态广播节点，再运行本节点：
//   ros2 run tf_homework tf_listener
//
// 关于 source / target（任务书第 12 行特意问的点）：
//   tf2 的查询签名是 lookupTransform(target_frame, source_frame, time)，
//   返回的是“把 source 坐标系里的点变换到 target 坐标系”的变换，即 T_target_source。
//   - target：参考坐标系（也就是边 base_link -> laser 的父 frame，base_link）
//   - source：被描述的坐标系（子 frame，laser）
//   所以这里写 lookupTransform("base_link", "laser", ...)，
//   顺带一提：tf2_echo 的命令行参数顺序也是 target source，即 `tf2_echo base_link laser`。
#include <cmath>
#include <memory>
#include <string>

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf_homework/tf2_compat.hpp"

using namespace std::chrono_literals;

class TfListener : public rclcpp::Node
{
public:
  TfListener()
  : Node("tf_listener")
  {
    target_frame_ = this->declare_parameter("target_frame", "base_link");
    source_frame_ = this->declare_parameter("source_frame", "laser");
    const double period = this->declare_parameter("period", 1.0);

    // 1) 先把 Buffer 建好：它缓存最近 10 s 的 /tf 与全部 /tf_static
    buffer_ = std::make_unique<tf2_ros::Buffer>(this->get_clock());
    // 2) TransformListener 负责订阅 /tf、/tf_static 并往 Buffer 里灌数据
    listener_ = std::make_shared<tf2_ros::TransformListener>(*buffer_);

    RCLCPP_INFO(
      this->get_logger(),
      "每 %.1f s 查询一次：target(参考系)=%s  <-  source(被查询系)=%s",
      period, target_frame_.c_str(), source_frame_.c_str());

    timer_ = this->create_wall_timer(
      std::chrono::duration<double>(period), std::bind(&TfListener::on_timer, this));
  }

private:
  void on_timer()
  {
    geometry_msgs::msg::TransformStamped tf;
    try {
      // tf2::TimePointZero = “最新的那条”，静态边直接取到锁存值
      tf = buffer_->lookupTransform(target_frame_, source_frame_, tf2::TimePointZero);
    } catch (const tf2::TransformException & ex) {
      RCLCPP_WARN_THROTTLE(
        this->get_logger(), *this->get_clock(), 2000,
        "暂时查不到 %s -> %s：%s", target_frame_.c_str(), source_frame_.c_str(), ex.what());
      return;
    }

    const auto & tr = tf.transform.translation;
    const auto & q_msg = tf.transform.rotation;

    tf2::Quaternion q(q_msg.x, q_msg.y, q_msg.z, q_msg.w);
    double roll = 0.0, pitch = 0.0, yaw = 0.0;
    tf2::Matrix3x3(q).getRPY(roll, pitch, yaw);

    RCLCPP_INFO(
      this->get_logger(),
      "[%s <- %s] translation=(%.3f, %.3f, %.3f)  rotation=(x=%.4f, y=%.4f, z=%.4f, w=%.4f)  "
      "rpy=(%.2f°, %.2f°, %.2f°)",
      target_frame_.c_str(), source_frame_.c_str(), tr.x, tr.y, tr.z,
      q_msg.x, q_msg.y, q_msg.z, q_msg.w,
      roll * 180.0 / M_PI, pitch * 180.0 / M_PI, yaw * 180.0 / M_PI);

    // 再把 T_target_source 的 4x4 齐次矩阵打出来，方便肉眼核对“向下倾斜 10°”：
    // 第 1 列是 laser 的 x 轴在 base_link 里的方向 ≈ (0.985, 0, -0.174)，
    // z 分量为负 -> x 轴朝下，也就是雷达低头 10°。
    const tf2::Matrix3x3 rot(q);
    RCLCPP_INFO(
      this->get_logger(),
      "  T_%s_%s =\n"
      "  [ % .3f  % .3f  % .3f  % .3f ]\n"
      "  [ % .3f  % .3f  % .3f  % .3f ]\n"
      "  [ % .3f  % .3f  % .3f  % .3f ]\n"
      "  [  0.000   0.000   0.000   1.000 ]",
      target_frame_.c_str(), source_frame_.c_str(),
      rot[0][0], rot[0][1], rot[0][2], tr.x,
      rot[1][0], rot[1][1], rot[1][2], tr.y,
      rot[2][0], rot[2][1], rot[2][2], tr.z);
  }

  std::string target_frame_;
  std::string source_frame_;
  std::unique_ptr<tf2_ros::Buffer> buffer_;
  std::shared_ptr<tf2_ros::TransformListener> listener_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TfListener>());
  rclcpp::shutdown();
  return 0;
}
