# 单个方块的检测结果（像素坐标系，原点在图像左上角）
string color        # 颜色：red / green / blue
float32 x           # 包围框左上角 x（像素）
float32 y           # 包围框左上角 y（像素）
float32 width       # 包围框宽度（像素）
float32 height      # 包围框高度（像素）
float32 center_x    # 包围框中心 x（像素）
float32 center_y    # 包围框中心 y（像素）
float32 area        # 轮廓面积（像素²）
float32 fill_ratio  # 轮廓面积 / 包围框面积，可作为置信度参考
bool is_target      # 是否为当前指定识别的颜色
