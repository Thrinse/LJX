# 一帧图像中所有方块的检测结果
std_msgs/Header header

string target_color     # 当前指定的识别颜色：red / green / blue / all
uint32 image_width      # 图像宽度（像素）
uint32 image_height     # 图像高度（像素）
CubeDetection[] detections
