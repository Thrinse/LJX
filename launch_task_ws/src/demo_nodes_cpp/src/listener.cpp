// listener：订阅 topic "chatter" 并打印收到的消息。
//
// 本节点不包含任何主动退出逻辑：它默认收到 SIGINT 后由 rclcpp 关闭，
// 在 chain.launch.py 中由 launch 的 ShutdownProcess 事件发送 SIGINT 来关闭。
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

class Listener : public rclcpp::Node
{
public:
  Listener()
  : Node("listener")
  {
    subscription_ = this->create_subscription<std_msgs::msg::String>(
      "chatter", 10,
      [this](std_msgs::msg::String::ConstSharedPtr msg) {
        RCLCPP_INFO(this->get_logger(), "I heard: '%s'", msg->data.c_str());
      });
    RCLCPP_INFO(
      this->get_logger(),
      "listener started: waiting for messages on 'chatter' (will be stopped by launch)");
  }

private:
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<Listener>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
