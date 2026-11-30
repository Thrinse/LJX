// monitor：由 launch 事件链“被启动 / 被关闭”的节点。
//
// 功能：
//  1. 启动时打印醒目日志（含 pid、topic、日志文件），并在文件里写会话头；
//  2. 订阅指定 topic（默认 chatter，可通过 launch remap），把每条消息追加写入文件；
//  3. 捕获 SIGINT/SIGTERM，在主线程打印 "[monitor] shutting down gracefully" 后正常退出。
//
// 之所以用“信号处理函数只置位 + 定时器检查”的方式，是为了不在信号处理函数里调用
// 非 async-signal-safe 的 ROS 日志/关闭接口；这样也能保证关闭日志稳定打印。
#include <chrono>
#include <csignal>
#include <cstdio>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <memory>
#include <string>

#include <unistd.h>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

namespace
{
volatile std::sig_atomic_t g_shutdown_requested = 0;

void handle_signal(int /*signum*/)
{
  g_shutdown_requested = 1;
}

std::string now_string()
{
  const auto now = std::chrono::system_clock::now();
  const auto seconds = std::chrono::system_clock::to_time_t(now);
  const auto millis =
    std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()) % 1000;

  std::tm local_tm{};
  localtime_r(&seconds, &local_tm);

  char buffer[64];
  std::snprintf(
    buffer, sizeof(buffer), "%04d-%02d-%02d %02d:%02d:%02d.%03d",
    local_tm.tm_year + 1900, local_tm.tm_mon + 1, local_tm.tm_mday,
    local_tm.tm_hour, local_tm.tm_min, local_tm.tm_sec,
    static_cast<int>(millis.count()));
  return std::string(buffer);
}
}  // namespace

class Monitor : public rclcpp::Node
{
public:
  Monitor()
  : Node("monitor")
  {
    log_file_ = this->declare_parameter<std::string>("log_file", "monitor_log.txt");

    std::error_code error_code;
    const std::filesystem::path parent = std::filesystem::path(log_file_).parent_path();
    if (!parent.empty()) {
      std::filesystem::create_directories(parent, error_code);
      if (error_code) {
        RCLCPP_WARN(
          this->get_logger(), "cannot create log directory '%s': %s",
          parent.string().c_str(), error_code.message().c_str());
      }
    }

    file_.open(log_file_, std::ios::out | std::ios::app);
    if (!file_.is_open()) {
      RCLCPP_ERROR(this->get_logger(), "cannot open log file '%s'", log_file_.c_str());
    }

    subscription_ = this->create_subscription<std_msgs::msg::String>(
      "chatter", 10,
      [this](std_msgs::msg::String::ConstSharedPtr msg) {
        this->on_message(*msg);
      });

    RCLCPP_INFO(this->get_logger(), "============================================================");
    RCLCPP_INFO(this->get_logger(), "[monitor] started, pid=%d", static_cast<int>(::getpid()));
    RCLCPP_INFO(
      this->get_logger(), "[monitor] subscribing to '%s'",
      subscription_->get_topic_name());
    RCLCPP_INFO(
      this->get_logger(), "[monitor] appending messages to '%s'",
      log_file_.c_str());
    RCLCPP_INFO(this->get_logger(), "============================================================");

    if (file_.is_open()) {
      file_ << "# ===== monitor session start " << now_string()
            << " pid=" << static_cast<int>(::getpid())
            << " topic=" << subscription_->get_topic_name()
            << " =====" << std::endl;
    }

    // rclcpp::init() 已经安装了默认的 SIGINT 处理器，这里覆盖成“只置位”的版本。
    std::signal(SIGINT, handle_signal);
    std::signal(SIGTERM, handle_signal);

    shutdown_check_timer_ = this->create_wall_timer(
      std::chrono::milliseconds(100),
      [this]() {
        if (g_shutdown_requested != 0 && !shutting_down_) {
          this->shutdown_gracefully();
        }
      });
  }

private:
  void on_message(const std_msgs::msg::String & msg)
  {
    RCLCPP_INFO(this->get_logger(), "recorded: '%s'", msg.data.c_str());
    if (file_.is_open()) {
      file_ << "[" << now_string() << "] " << msg.data << std::endl;
      file_.flush();
    }
  }

  void shutdown_gracefully()
  {
    shutting_down_ = true;
    RCLCPP_INFO(this->get_logger(), "[monitor] shutting down gracefully");
    if (file_.is_open()) {
      file_ << "# ===== monitor session end " << now_string()
            << " pid=" << static_cast<int>(::getpid()) << " =====" << std::endl;
      file_.close();
    }
    rclcpp::shutdown();
  }

  std::string log_file_;
  std::ofstream file_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr subscription_;
  rclcpp::TimerBase::SharedPtr shutdown_check_timer_;
  bool shutting_down_ = false;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<Monitor>();
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
