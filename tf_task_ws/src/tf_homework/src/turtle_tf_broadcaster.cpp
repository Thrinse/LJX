// 第 2 题：动态广播节点
// 订阅小乌龟的位姿话题 /turtle1/pose，把位姿实时发布成一条 world -> turtle1 的动态边（/tf）。
//
// 运行：
//   ros2 run turtlesim turtlesim_node
//   ros2 run tf_homework turtle_tf_broadcaster
//   ros2 run turtlesim turtle_teleop_key          # 另一个终端，方向键操控
// 验证：
//   ros2 run tf2_ros tf2_echo world turtle1        # 数值随小乌龟运动实时变化
//
// 版本说明：Humble 的位姿消息是 turtlesim::msg::Pose（头文件 turtlesim/msg/pose.hpp），
// Lyrical 把它拆到了 turtlesim_msgs 包。下面用 __has_include 兼容两种布局。
#if __has_include(<turtlesim/msg/pose.hpp>)
#include <turtlesim/msg/pose.hpp>
using PoseMsg = turtlesim::msg::Pose;
#else
#include <turtlesim_msgs/msg/pose.hpp>
using PoseMsg = turtlesim_msgs::msg::Pose;
#endif

#include <functional>
#include <memory>
#include <string>

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf_homework/tf2_compat.hpp"

class TurtleTfBroadcaster : public rclcpp::Node
{
public:
  TurtleTfBroadcaster()
  : Node("turtle_tf_broadcaster")
  {
    world_frame_ = this->declare_parameter("world_frame", "world");
    turtle_frame_ = this->declare_parameter("turtle_frame", "turtle1");
    const std::string pose_topic = this->declare_parameter("pose_topic", "/turtle1/pose");

    tf_broadcaster_ = std::make_unique<tf2_ros::TransformBroadcaster>(*this);

    // 订阅小乌龟位姿：位姿一到就把 world -> turtle1 的边发出去（turtlesim 约 62 Hz）
    pose_sub_ = this->create_subscription<PoseMsg>(
      pose_topic, rclcpp::SensorDataQoS(),
      std::bind(&TurtleTfBroadcaster::on_pose, this, std::placeholders::_1));

    RCLCPP_INFO(
      this->get_logger(), "订阅 %s，发布动态边 %s -> %s",
      pose_topic.c_str(), world_frame_.c_str(), turtle_frame_.c_str());
  }

private:
  void on_pose(const PoseMsg::SharedPtr msg)
  {
    geometry_msgs::msg::TransformStamped t;
    t.header.stamp = this->get_clock()->now();
    t.header.frame_id = world_frame_;
    t.child_frame_id = turtle_frame_;

    // 小乌龟的位姿：x, y 是平面位置，theta 是朝向角（弧度）
    t.transform.translation.x = msg->x;
    t.transform.translation.y = msg->y;
    t.transform.translation.z = 0.0;

    // 平面运动只需要绕 Z 轴转 theta
    tf2::Quaternion q;
    q.setRPY(0.0, 0.0, msg->theta);
    t.transform.rotation.x = q.x();
    t.transform.rotation.y = q.y();
    t.transform.rotation.z = q.z();
    t.transform.rotation.w = q.w();

    tf_broadcaster_->sendTransform(t);
  }

  std::string world_frame_;
  std::string turtle_frame_;
  std::unique_ptr<tf2_ros::TransformBroadcaster> tf_broadcaster_;
  rclcpp::Subscription<PoseMsg>::SharedPtr pose_sub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TurtleTfBroadcaster>());
  rclcpp::shutdown();
  return 0;
}
