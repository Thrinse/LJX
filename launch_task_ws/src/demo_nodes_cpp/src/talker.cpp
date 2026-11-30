// talker：以 1 Hz 向 topic "chatter" 发布 "hello <计数>"，发满 10 条后主动退出。
//
// 关键点：
//  1. 发布满 10 条后调用 rclcpp::shutdown()，让 spin() 正常返回；
//  2. main() 返回 0，launch 的 OnProcessExit 事件里可以拿到“干净退出”的退出码。
#include <chrono>
#include <functional>
#include <memory>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

using namespace std::chrono_literals;

class Talker : public rclcpp::Node
{
public:
  Talker()
  : Node("talker"), count_(0)
  {
    publisher_ = this->create_publisher<std_msgs::msg::String>("chatter", 10);
    timer_ = this->create_wall_timer(1s, std::bind(&Talker::on_timer, this));
    RCLCPP_INFO(
      this->get_logger(),
      "talker started: publishing 10 messages to 'chatter' at 1 Hz, then exiting");
  }

private:
  static constexpr int kMaxMessages = 10;

  void on_timer()
  {
    auto message = std_msgs::msg::String();
    message.data = "hello " + std::to_string(count_ + 1);
    RCLCPP_INFO(this->get_logger(), "Publishing: '%s'", message.data.c_str());
    publisher_->publish(message);

    ++count_;
    if (count_ >= kMaxMessages) {
      RCLCPP_INFO(
        this->get_logger(),
        "published %d messages, shutting down (exit code 0)", kMaxMessages);
      timer_->cancel();
      rclcpp::shutdown();
    }
  }

  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  int count_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<Talker>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
