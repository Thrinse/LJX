// 第 1 题：静态广播节点
// 雷达 laser 装在机器人中心（base_link）前 0.35 m、高 0.18 m、向下倾斜 10° 的位置，
// 发布一条 base_link -> laser 的静态边（/tf_static，transient_local，晚加入的订阅者也能收到）。
//
// 运行：
//   ros2 run tf_homework static_tf_broadcaster
// 验证：
//   ros2 run tf2_ros tf2_echo base_link laser
#include <cmath>
#include <memory>
#include <string>

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf_homework/tf2_compat.hpp"

class StaticTfBroadcaster : public rclcpp::Node
{
public:
  StaticTfBroadcaster()
  : Node("static_tf_broadcaster")
  {
    // 作业要求的数值：前 0.35 m、高 0.18 m、向下倾斜 10°。
    // 参数化只是为了方便 RViz 里调参，默认值就是任务书里的数字。
    const double x = this->declare_parameter("x", 0.35);
    const double y = this->declare_parameter("y", 0.0);
    const double z = this->declare_parameter("z", 0.18);
    // 参数用角度写更好读，节点内部统一换成弧度再交给 setRPY（tf2 的旋转都是弧度制）。
    const double roll_deg = this->declare_parameter("roll_deg", 0.0);
    // 10° -> 0.1745 rad。绕 +Y 轴正转 = 坐标系 x 轴向下低头，也就是“向下倾斜 10°”。
    const double pitch_deg = this->declare_parameter("pitch_deg", 10.0);
    const double yaw_deg = this->declare_parameter("yaw_deg", 0.0);
    const double roll = roll_deg * M_PI / 180.0;
    const double pitch = pitch_deg * M_PI / 180.0;
    const double yaw = yaw_deg * M_PI / 180.0;
    const std::string parent = this->declare_parameter("parent_frame", "base_link");
    const std::string child = this->declare_parameter("child_frame", "laser");

    tf2::Quaternion q;
    q.setRPY(roll, pitch, yaw);   // 任务书第 3 行：q.setRPY(0, 0.1745, 0)
    q.normalize();

    geometry_msgs::msg::TransformStamped t;
    t.header.stamp = this->get_clock()->now();
    t.header.frame_id = parent;
    t.child_frame_id = child;
    t.transform.translation.x = x;
    t.transform.translation.y = y;
    t.transform.translation.z = z;
    t.transform.rotation.x = q.x();
    t.transform.rotation.y = q.y();
    t.transform.rotation.z = q.z();
    t.transform.rotation.w = q.w();

    broadcaster_ = std::make_unique<tf2_ros::StaticTransformBroadcaster>(*this);
    // 静态变换只发一次就够了：/tf_static 使用 transient_local QoS，
    // 之后启动的 tf2_echo / RViz 订阅时也能拿到这条“锁存”的边。
    broadcaster_->sendTransform(t);

    RCLCPP_INFO(
      this->get_logger(),
      "发布静态边 %s -> %s : translation=(%.3f, %.3f, %.3f)  rpy=(%.1f°, %.1f°, %.1f°) rad=(%.4f, %.4f, %.4f)",
      parent.c_str(), child.c_str(), x, y, z,
      roll_deg, pitch_deg, yaw_deg, roll, pitch, yaw);
    RCLCPP_INFO(
      this->get_logger(),
      "四元数 (x=%.4f, y=%.4f, z=%.4f, w=%.4f)，已锁存到 /tf_static，等待 tf2_echo 查询",
      q.x(), q.y(), q.z(), q.w());
  }

private:
  std::unique_ptr<tf2_ros::StaticTransformBroadcaster> broadcaster_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<StaticTfBroadcaster>());
  rclcpp::shutdown();
  return 0;
}
