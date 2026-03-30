"""
模拟告警日志数据生成器
生成符合AlertLogEntry数据模型的测试数据
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

# 科室配置
DEPARTMENTS = [
    "心内科",
    "呼吸内科",
    "消化内科",
    "神经内科",
    "内分泌科",
]

# 医生配置：每个科室4名医生
DOCTORS = [
    # 心内科 (4)
    {"doctor_id": "D001", "dept": "心内科", "name": "张明"},
    {"doctor_id": "D002", "dept": "心内科", "name": "李华"},
    {"doctor_id": "D003", "dept": "心内科", "name": "王芳"},
    {"doctor_id": "D004", "dept": "心内科", "name": "刘伟"},
    # 呼吸内科 (4)
    {"doctor_id": "D005", "dept": "呼吸内科", "name": "陈静"},
    {"doctor_id": "D006", "dept": "呼吸内科", "name": "赵磊"},
    {"doctor_id": "D007", "dept": "呼吸内科", "name": "孙颖"},
    {"doctor_id": "D008", "dept": "呼吸内科", "name": "周涛"},
    # 消化内科 (4)
    {"doctor_id": "D009", "dept": "消化内科", "name": "吴婷"},
    {"doctor_id": "D010", "dept": "消化内科", "name": "郑强"},
    {"doctor_id": "D011", "dept": "消化内科", "name": "黄丽"},
    {"doctor_id": "D012", "dept": "消化内科", "name": "林峰"},
    # 神经内科 (4)
    {"doctor_id": "D013", "dept": "神经内科", "name": "杨洋"},
    {"doctor_id": "D014", "dept": "神经内科", "name": "徐鹏"},
    {"doctor_id": "D015", "dept": "神经内科", "name": "马慧"},
    {"doctor_id": "D016", "dept": "神经内科", "name": "朱刚"},
    # 内分泌科 (4)
    {"doctor_id": "D017", "dept": "内分泌科", "name": "胡敏"},
    {"doctor_id": "D018", "dept": "内分泌科", "name": "郭靖"},
    {"doctor_id": "D019", "dept": "内分泌科", "name": "梁静"},
    {"doctor_id": "D020", "dept": "内分泌科", "name": "谢军"},
]

# 告警类型配置
ALERT_TYPES = [
    ("critical_lab", "危急值检验", 4),       # 危急值，严重程度最高
    ("drug_interaction", "药物相互作用", 3),  # 药物相互作用，严重程度高
    ("allergy_alert", "过敏提醒", 3),         # 过敏提醒
    ("vital_sign_abnormal", "生命体征异常", 3),  # 生命体征异常
    ("order_conflict", "医嘱冲突", 2),       # 医嘱冲突
    ("dose_abnormal", "剂量异常", 2),         # 剂量异常
    ("repeat_order", "重复医嘱", 1),          # 重复医嘱，严重程度低
    ("missing_info", "信息缺失", 1),         # 信息缺失
]

# 告警内容模板
ALERT_CONTENT_TEMPLATES = {
    "critical_lab": [
        "血钾 {value} mmol/L（危急值）",
        "血钠 {value} mmol/L（危急值）",
        "血糖 {value} mmol/L（危急值）",
        "心肌酶谱异常：CK {value} U/L",
    ],
    "drug_interaction": [
        "阿司匹林与华法林联用增加出血风险",
        "头孢类与酒精产生双硫仑反应",
        "ACEI与保钾利尿剂联用需警惕高血钾",
        "氨基糖苷类与呋塞米联用增加耳毒性",
    ],
    "allergy_alert": [
        "患者青霉素皮试阳性",
        "患者磺胺类药物过敏史",
        "患者对碘对比剂过敏",
        "患者麻醉药过敏史",
    ],
    "vital_sign_abnormal": [
        "血压 {value} mmHg（异常升高）",
        "心率 {value} bpm（异常）",
        "呼吸频率 {value} /min（异常）",
        "体温 {value} ℃（发热）",
    ],
    "order_conflict": [
        "同时开具多种镇痛药",
        "重复检查项目：同一检查24h内重复",
        "用药途径冲突：同一药物不同途径",
        "手术安排与检查时间冲突",
    ],
    "dose_abnormal": [
        "阿司匹林剂量 {value} mg（超出常规）",
        "胰岛素剂量 {value} U（偏高）",
        "抗生素剂量 {value} g（需确认）",
        "降压药剂量 {value} mg（需核对）",
    ],
    "repeat_order": [
        "同一药品24h内重复开具",
        "重复化验项目：血常规",
        "重复检查项目：心电图",
        "同效药物重复使用",
    ],
    "missing_info": [
        "医嘱缺少诊断依据",
        "处方缺少体重信息",
        "检查申请缺少临床症状描述",
        "输血申请缺少输血史",
    ],
}

# 医生响应特征：不同医生有不同的响应率和响应时间分布
DOCTOR_RESPONSE_PROFILES = {
    # 高响应率医生（认真负责型）
    "high": {"response_rate": 0.90, "response_time_range": (30, 180)},  # 30秒-3分钟
    # 中等响应率医生（普通型）
    "medium": {"response_rate": 0.65, "response_time_range": (60, 600)},  # 1-10分钟
    # 低响应率医生（疲劳型）
    "low": {"response_rate": 0.35, "response_time_range": (120, 1800)},  # 2-30分钟
    # 极低响应率医生（忽略型）
    "critical": {"response_rate": 0.15, "response_time_range": (300, 3600)},  # 5-60分钟
}

# 为每个医生分配响应特征
DOCTOR_PROFILES = {
    "D001": "high", "D002": "medium", "D003": "medium", "D004": "high",
    "D005": "medium", "D006": "low", "D007": "high", "D008": "medium",
    "D009": "high", "D010": "critical", "D011": "medium", "D012": "low",
    "D013": "medium", "D014": "high", "D015": "low", "D016": "critical",
    "D017": "high", "D018": "medium", "D019": "critical", "D020": "low",
}

# 设备ID列表（用于部分告警）
DEVICE_IDS = ["DEV001", "DEV002", "DEV003", "DEV004", "DEV005", None, None, None]


def generate_alert_id(alert_type: str, index: int) -> str:
    """生成告警ID"""
    type_code = alert_type[:3].upper()
    return f"ALT{type_code}{index:05d}"


def generate_timestamp(base_date: datetime, day_offset: int, hour: int) -> datetime:
    """生成时间戳"""
    return base_date + timedelta(days=day_offset, hours=hour, minutes=random.randint(0, 59))


def generate_response_time(profile: str, responded: bool) -> float:
    """生成响应时间（秒）"""
    if not responded:
        return -1.0

    profile_config = DOCTOR_RESPONSE_PROFILES[profile]
    min_time, max_time = profile_config["response_time_range"]
    return random.uniform(min_time, max_time)


def generate_alert_content(alert_type: str) -> str:
    """生成告警内容"""
    templates = ALERT_CONTENT_TEMPLATES.get(alert_type, ["告警内容示例"])
    template = random.choice(templates)

    # 替换占位符
    if "{value}" in template:
        if "mmol" in template or "mmHg" in template:
            value = random.uniform(2.5, 7.5)
        elif "bpm" in template:
            value = random.randint(50, 150)
        elif "/min" in template:
            value = random.randint(10, 40)
        elif "℃" in template:
            value = random.uniform(37.5, 40.5)
        elif "mg" in template:
            value = random.randint(50, 500)
        elif "g" in template:
            value = random.uniform(0.5, 3.0)
        elif "U/L" in template or "U" in template:
            value = random.randint(100, 500)
        else:
            value = random.randint(1, 100)
        template = template.format(value=f"{value:.1f}")

    return template


def generate_mock_data(
    num_records: int = 1000,
    start_date: datetime = None,
    output_path: str = None
) -> list[dict]:
    """
    生成模拟告警日志数据

    Args:
        num_records: 记录数量
        start_date: 开始日期（默认7天前）
        output_path: 输出CSV文件路径

    Returns:
        生成的记录列表
    """
    if start_date is None:
        start_date = datetime.now() - timedelta(days=7)

    records = []
    alert_index = 1

    # 计算每天每小时每种告警类型的基准数量
    hours_per_day = 24
    days = 7

    # 按比例分配告警类型（更常见的告警类型生成更多）
    alert_type_weights = [0.15, 0.15, 0.12, 0.18, 0.12, 0.10, 0.10, 0.08]

    for day_offset in range(days):
        for hour in range(hours_per_day):
            # 白天（8-18点）告警密度更高
            if 8 <= hour <= 18:
                base_count = random.randint(15, 25)
            elif 18 <= hour <= 22:
                base_count = random.randint(8, 15)
            else:  # 夜间
                base_count = random.randint(3, 8)

            # 每天每小时生成约15-25条告警（1000条/7天 ≈ 143条/天 ≈ 6条/小时）
            # 实际分配会略有调整
            for _ in range(base_count):
                if alert_index > num_records:
                    break

                # 选择告警类型（按权重）
                alert_type_choice = random.choices(
                    [at[0] for at in ALERT_TYPES],
                    weights=alert_type_weights,
                    k=1
                )[0]

                # 获取告警类型信息
                alert_type_info = next(at for at in ALERT_TYPES if at[0] == alert_type_choice)

                # 选择医生（随机）
                doctor = random.choice(DOCTORS)

                # 根据医生profile决定是否响应
                profile = DOCTOR_PROFILES[doctor["doctor_id"]]
                response_rate = DOCTOR_RESPONSE_PROFILES[profile]["response_rate"]

                # 高严重程度的告警响应率略高
                if alert_type_info[2] >= 3:
                    responded = random.random() < (response_rate + 0.1)
                else:
                    responded = random.random() < response_rate

                # 生成响应时间
                response_time = generate_response_time(profile, responded)

                # 生成设备ID（部分告警有）
                device_id = random.choice(DEVICE_IDS)

                # 生成时间戳
                timestamp = generate_timestamp(start_date, day_offset, hour)

                # 生成告警内容
                alert_content = generate_alert_content(alert_type_choice)

                record = {
                    "alert_id": generate_alert_id(alert_type_choice, alert_index),
                    "alert_type": alert_type_choice,
                    "doctor_id": doctor["doctor_id"],
                    "dept": doctor["dept"],
                    "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    "responded": "true" if responded else "false",
                    "response_time": f"{response_time:.1f}" if response_time > 0 else "",
                    "severity": alert_type_info[2],
                    "alert_content": alert_content,
                    "device_id": device_id if device_id else "",
                }

                records.append(record)
                alert_index += 1

            if alert_index > num_records:
                break
        if alert_index > num_records:
            break

    # 确保记录数恰好为num_records
    records = records[:num_records]

    # 写入CSV
    if output_path:
        write_csv(records, output_path)

    return records


def write_csv(records: list[dict], output_path: str):
    """将记录写入CSV文件"""
    fieldnames = [
        "alert_id", "alert_type", "doctor_id", "dept", "timestamp",
        "responded", "response_time", "severity", "alert_content", "device_id"
    ]

    output_path_obj = Path(output_path)
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path_obj, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"已生成 {len(records)} 条告警记录")
    print(f"输出文件: {output_path_obj.absolute()}")


def verify_data(output_path: str):
    """验证生成的数据"""
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from src.data_loader import AlertDataLoader

    print("\n=== 数据验证 ===")
    loader = AlertDataLoader(output_path)
    try:
        data = loader.load_csv(output_path)
        stats = loader.get_statistics()

        print(f"总记录数: {stats['total_count']}")
        print(f"总响应率: {stats['responded_rate']:.2%}")
        print(f"\n按科室分布:")
        for dept, count in sorted(stats['by_dept'].items()):
            print(f"  {dept}: {count}")

        print(f"\n按告警类型分布:")
        for alert_type, count in sorted(stats['by_alert_type'].items()):
            print(f"  {alert_type}: {count}")

        print(f"\n按医生分布:")
        for doctor_id, count in sorted(stats['by_doctor'].items()):
            print(f"  {doctor_id}: {count}")

        print("\n数据验证通过!")
        return True

    except Exception as e:
        print(f"数据验证失败: {e}")
        return False


if __name__ == "__main__":
    import sys

    # 输出路径
    output_dir = Path(__file__).parent
    output_path = output_dir / "sample_alert_log.csv"

    print("=== 模拟告警日志数据生成器 ===")
    print(f"生成参数: 1000条记录, 5个科室, 20名医生, 8种告警类型, 7天数据")
    print()

    # 生成数据
    records = generate_mock_data(
        num_records=1000,
        output_path=str(output_path)
    )

    # 验证数据
    verify_data(str(output_path))