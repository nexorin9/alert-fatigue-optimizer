"""配置管理模块"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 数据路径配置
LOG_PATH = os.getenv("LOG_PATH", "data/sample_alert_log.csv")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output/")

# 阈值参数
DEFAULT_THRESHOLD = float(os.getenv("DEFAULT_THRESHOLD", "0.5"))
MIN_THRESHOLD = float(os.getenv("MIN_THRESHOLD", "0.1"))
MAX_THRESHOLD = float(os.getenv("MAX_THRESHOLD", "0.9"))

# 贝叶斯先验参数
BETA_PRIOR_ALPHA = float(os.getenv("BETA_PRIOR_ALPHA", "1.0"))
BETA_PRIOR_BETA = float(os.getenv("BETA_PRIOR_BETA", "1.0"))

# 聚类参数
N_CLUSTERS = int(os.getenv("N_CLUSTERS", "5"))

# 告警类型列表
ALERT_TYPES = [
    "药品相互作用",
    "药物过敏提醒",
    "检验危急值",
    "生命体征异常",
    "用药剂量提醒",
    "重复医嘱提醒",
    "手术安全核查",
    "病历质控提醒",
]

# 科室列表
DEPARTMENTS = [
    "内科",
    "外科",
    "儿科",
    "妇产科",
    "急诊科",
]

# 严重程度等级 (1-5, 5为最严重)
ALERT_SEVERITY = {
    "药品相互作用": 4,
    "药物过敏提醒": 5,
    "检验危急值": 5,
    "生命体征异常": 4,
    "用药剂量提醒": 3,
    "重复医嘱提醒": 2,
    "手术安全核查": 4,
    "病历质控提醒": 1,
}

# 报告格式
REPORT_FORMATS = ["text", "html", "all"]

# 时段划分
HOUR_BINS = [
    (0, 6, "凌晨"),
    (6, 9, "早班"),
    (9, 12, "上午"),
    (12, 14, "午间"),
    (14, 18, "下午"),
    (18, 22, "晚班"),
    (22, 24, "夜间"),
]
