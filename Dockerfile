# HIS告警疲劳指数与阈值自优化器
# Docker镜像构建文件

FROM python:3.10-slim

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 复制依赖文件
COPY requirements.txt .

# 安装依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 创建输出目录
RUN mkdir -p output

# 默认入口
ENTRYPOINT ["python", "-m", "src.cli"]

# 默认参数
CMD ["--help"]