# HIS告警日志数据接入指南

本文档说明如何将不同HIS系统的告警日志接入到「HIS告警疲劳指数与阈值自优化器」。

---

## 目录

- [目标数据格式](#目标数据格式)
- [字段说明](#字段说明)
- [东软HIS字段映射](#东软his字段映射)
- [卫宁HIS字段映射](#卫宁his字段映射)
- [嘉和美康HIS字段映射](#嘉和美康his字段映射)
- [通用数据转换脚本](#通用数据转换脚本)
- [常见问题处理](#常见问题处理)

---

## 目标数据格式

本系统期望的CSV字段格式如下：

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| alert_id | string | 是 | 告警唯一标识，建议格式：`ALT-YYYYMMDD-NNNNN` |
| alert_type | string | 是 | 告警类型，需与 `config.py` 中 `ALERT_TYPES` 匹配 |
| doctor_id | string | 是 | 医生工号，如 `D001`、`D002` |
| dept | string | 是 | 科室名称，如 `心内科`、`神经内科` |
| timestamp | datetime | 是 | 告警发生时间，支持格式：`2024-01-15 08:30:00`、`2024/01/15 08:30:00`、`2024-01-15T08:30:00` |
| responded | bool | 是 | 是否响应：`true`/`false`、`1`/`0`、`是`/`否` |
| response_time | int/float | 否 | 响应时间（秒），仅当 `responded=true` 时有效 |
| severity | int | 否 | 严重程度：1=高、2=中、3=低，默认2 |
| alert_content | string | 否 | 告警内容描述 |
| device_id | string | 否 | 设备ID |

---

## 字段说明

### alert_type 允许值

需与 `src/config.py` 中的 `ALERT_TYPES` 匹配：

```python
ALERT_TYPES = [
    "药物相互作用",
    "生命体征异常",
    "检验危急值",
    "过敏史冲突",
    "剂量异常",
    "医嘱冲突",
    "病历完整性",
    "手术安排冲突"
]
```

若HIS系统使用不同的告警类型编码，请参考各厂商映射表进行转换。

### severity 严重程度

| 值 | 含义 | 说明 |
|----|------|------|
| 1 | 高 | 需要立即处理 |
| 2 | 中 | 需要当日处理 |
| 3 | 低 | 可以延迟处理 |
| 4 | 信息 | 仅作提示 |

### responded 响应状态

支持多种输入格式，系统会自动转换：

| 输入值 | 转换结果 |
|--------|----------|
| `true`、`True`、`TRUE`、`1`、`是`、`yes`、`T`、`Y` | `True` |
| `false`、`False`、`FALSE`、`0`、`否`、`no`、`F`、`N` | `False` |

---

## 东软HIS字段映射

东软HIS是国内装机量最大的HIS之一，其CDSS告警日志通常存储在 `CDSS_ALERT_LOG` 表中。

### 字段映射表

| 东软字段 | 本系统字段 | 说明 |
|----------|------------|------|
| `ALT_ID` | `alert_id` | 告警记录ID |
| `ALT_TYPE_CODE` | `alert_type` | 告警类型编码（需对照转换） |
| `EMP_NO` | `doctor_id` | 医生工号 |
| `DEPT_CODE` | `dept` | 科室编码（需对照转换为科室名称） |
| `ALT_TIME` | `timestamp` | 告警发生时间 |
| `IS_RESP` | `responded` | 是否响应（1=是，0=否） |
| `RESP_TIME` | `response_time` | 响应时长（秒） |
| `SEV_CODE` | `severity` | 严重程度编码 |
| `ALT_DESC` | `alert_content` | 告警描述 |
| `MONITOR_ID` | `device_id` | 监护设备ID |

### 东软告警类型编码转换

```python
# 东软CDSS告警类型编码 -> 本系统 alert_type
NEUSOFT_ALERT_TYPE_MAP = {
    "A01": "药物相互作用",
    "A02": "剂量异常",
    "A03": "过敏史冲突",
    "B01": "生命体征异常",
    "B02": "检验危急值",
    "C01": "医嘱冲突",
    "C02": "手术安排冲突",
    "D01": "病历完整性",
}
```

### 东软科室编码转换

```python
# 东软科室编码 -> 科室名称
NEUSOFT_DEPT_MAP = {
    "D01": "心内科",
    "D02": "神经内科",
    "D03": "呼吸内科",
    "D04": "消化内科",
    "D05": "急诊科",
    "D06": "内分泌科",
    "D07": "肾内科",
    "D08": "血液科",
    "D09": "肿瘤科",
    "D10": "普外科",
}
```

### 东软严重程度编码

| 东软SEV_CODE | 本系统severity | 说明 |
|--------------|----------------|------|
| 1 | 1 | 高危急 |
| 2 | 2 | 中危急 |
| 3 | 3 | 低危急 |
| 0 | 4 | 信息提示 |

### 东软数据转换示例

```python
import pandas as pd
from datetime import datetime

# 东软HIS导出数据字段映射
NEUSOFT_FIELD_MAP = {
    "ALT_ID": "alert_id",
    "ALT_TYPE_CODE": "alert_type",
    "EMP_NO": "doctor_id",
    "DEPT_CODE": "dept",
    "ALT_TIME": "timestamp",
    "IS_RESP": "responded",
    "RESP_TIME": "response_time",
    "SEV_CODE": "severity",
    "ALT_DESC": "alert_content",
    "MONITOR_ID": "device_id",
}

NEUSOFT_ALERT_TYPE_MAP = {
    "A01": "药物相互作用",
    "A02": "剂量异常",
    "A03": "过敏史冲突",
    "B01": "生命体征异常",
    "B02": "检验危急值",
    "C01": "医嘱冲突",
    "C02": "手术安排冲突",
    "D01": "病历完整性",
}

NEUSOFT_DEPT_MAP = {
    "D01": "心内科",
    "D02": "神经内科",
    "D03": "呼吸内科",
    "D04": "消化内科",
    "D05": "急诊科",
    "D06": "内分泌科",
    "D07": "肾内科",
    "D08": "血液科",
    "D09": "肿瘤科",
    "D10": "普外科",
}

def convert_neusoft_log(input_file, output_file):
    """转换东软HIS告警日志为本系统格式"""
    df = pd.read_csv(input_file, encoding='utf-8')

    # 重命名字段
    df = df.rename(columns=NEUSOFT_FIELD_MAP)

    # 转换告警类型
    df['alert_type'] = df['alert_type'].map(NEUSOFT_ALERT_TYPE_MAP)

    # 转换科室名称
    df['dept'] = df['dept'].map(NEUSOFT_DEPT_MAP)

    # 转换响应状态（东软: 1=响应, 0=未响应）
    df['responded'] = df['responded'].map({1: True, 0: False})

    # 转换严重程度
    df['severity'] = df['severity'].map({1: 1, 2: 2, 3: 3, 0: 4}).fillna(2).astype(int)

    # 转换时间格式
    df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')

    # 删除无法映射的行
    df = df.dropna(subset=['alert_type', 'dept'])

    df.to_csv(output_file, index=False, encoding='utf-8')
    print(f"东软数据转换完成: {len(df)} 条记录 -> {output_file}")
```

---

## 卫宁HIS字段映射

卫宁HIS（卫宁健康）采用模块化设计，CDSS告警数据通常从 `CDSS_ALERT` 表导出。

### 字段映射表

| 卫宁字段 | 本系统字段 | 说明 |
|----------|------------|------|
| `A001` | `alert_id` | 告警编号 |
| `A002` | `alert_type` | 告警分类 |
| `B001` | `doctor_id` | 医生编号 |
| `B002` | `dept` | 科室名称 |
| `C001` | `timestamp` | 发生时间 |
| `C002` | `responded` | 应答标志 |
| `C003` | `response_time` | 应答时长（秒） |
| `D001` | `severity` | 危急程度 |
| `E001` | `alert_content` | 告警内容 |
| `F001` | `device_id` | 设备编号 |

### 卫宁告警类型映射

```python
# 卫宁告警分类 -> 本系统 alert_type
WEINING_ALERT_TYPE_MAP = {
    "药物提醒": "药物相互作用",
    "剂量提醒": "剂量异常",
    "过敏提醒": "过敏史冲突",
    "生命体征": "生命体征异常",
    "检验提醒": "检验危急值",
    "医嘱提醒": "医嘱冲突",
    "手术提醒": "手术安排冲突",
    "病历提醒": "病历完整性",
}
```

### 卫宁应答标志映射

| 卫宁C002 | 本系统responded |
|----------|-----------------|
| `Y`、`1`、`true` | `True` |
| `N`、`0`、`false` | `False` |

### 卫宁危急程度映射

| 卫宁D001 | 本系统severity |
|----------|----------------|
| `危急` | 1 |
| `严重` | 2 |
| `一般` | 3 |
| `提示` | 4 |

### 卫宁数据转换示例

```python
import pandas as pd

WEINING_FIELD_MAP = {
    "A001": "alert_id",
    "A002": "alert_type",
    "B001": "doctor_id",
    "B002": "dept",
    "C001": "timestamp",
    "C002": "responded",
    "C003": "response_time",
    "D001": "severity",
    "E001": "alert_content",
    "F001": "device_id",
}

WEINING_ALERT_TYPE_MAP = {
    "药物提醒": "药物相互作用",
    "剂量提醒": "剂量异常",
    "过敏提醒": "过敏史冲突",
    "生命体征": "生命体征异常",
    "检验提醒": "检验危急值",
    "医嘱提醒": "医嘱冲突",
    "手术提醒": "手术安排冲突",
    "病历提醒": "病历完整性",
}

WEINING_SEVERITY_MAP = {
    "危急": 1,
    "严重": 2,
    "一般": 3,
    "提示": 4,
}

def convert_weining_log(input_file, output_file):
    """转换卫宁HIS告警日志为本系统格式"""
    df = pd.read_csv(input_file, encoding='utf-8')

    # 重命名字段
    df = df.rename(columns=WEINING_FIELD_MAP)

    # 转换告警类型
    df['alert_type'] = df['alert_type'].map(WEINING_ALERT_TYPE_MAP)

    # 转换响应状态
    df['responded'] = df['responded'].map({
        'Y': True, '1': True, 'true': True,
        'N': False, '0': False, 'false': False
    })

    # 转换严重程度
    df['severity'] = df['severity'].map(WEINING_SEVERITY_MAP).fillna(2).astype(int)

    # 转换时间格式
    df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')

    df = df.dropna(subset=['alert_type', 'dept'])

    df.to_csv(output_file, index=False, encoding='utf-8')
    print(f"卫宁数据转换完成: {len(df)} 条记录 -> {output_file}")
```

---

## 嘉和美康HIS字段映射

嘉和美康HIS在北方市场有一定装机量，其告警日志通常从 `HMCDSS_ALERT_LOG` 表导出。

### 字段映射表

| 嘉和美康字段 | 本系统字段 | 说明 |
|--------------|------------|------|
| `LOG_SERIAL` | `alert_id` | 日志序号 |
| `ALERT_KIND` | `alert_type` | 告警种类 |
| `DOC_CODE` | `doctor_id` | 医生代码 |
| `DEPT_NAME` | `dept` | 科室名称 |
| `OCCUR_TIME` | `timestamp` | 发生时间 |
| `IS_HANDLED` | `responded` | 是否处理 |
| `HANDLE_SEC` | `response_time` | 处理秒数 |
| `URGENT_LEVEL` | `severity` | 紧急级别 |
| `MESSAGE` | `alert_content` | 告警信息 |
| `EQUIP_NO` | `device_id` | 设备编号 |

### 嘉和美康告警种类映射

```python
# 嘉和美康告警种类 -> 本系统 alert_type
JIAHE_ALERT_TYPE_MAP = {
    "drug_interaction": "药物相互作用",
    "drug_dosage": "剂量异常",
    "allergy_alert": "过敏史冲突",
    "vital_sign": "生命体征异常",
    "lab_critical": "检验危急值",
    "order_conflict": "医嘱冲突",
    "surgery_conflict": "手术安排冲突",
    "emr_complete": "病历完整性",
}
```

### 嘉和美康紧急级别映射

| 嘉和美康URGENT_LEVEL | 本系统severity |
|----------------------|----------------|
| `1` | 1 |
| `2` | 2 |
| `3` | 3 |
| `4` | 4 |

### 嘉和美康数据转换示例

```python
import pandas as pd

JIAHE_FIELD_MAP = {
    "LOG_SERIAL": "alert_id",
    "ALERT_KIND": "alert_type",
    "DOC_CODE": "doctor_id",
    "DEPT_NAME": "dept",
    "OCCUR_TIME": "timestamp",
    "IS_HANDLED": "responded",
    "HANDLE_SEC": "response_time",
    "URGENT_LEVEL": "severity",
    "MESSAGE": "alert_content",
    "EQUIP_NO": "device_id",
}

JIAHE_ALERT_TYPE_MAP = {
    "drug_interaction": "药物相互作用",
    "drug_dosage": "剂量异常",
    "allergy_alert": "过敏史冲突",
    "vital_sign": "生命体征异常",
    "lab_critical": "检验危急值",
    "order_conflict": "医嘱冲突",
    "surgery_conflict": "手术安排冲突",
    "emr_complete": "病历完整性",
}

def convert_jiahe_log(input_file, output_file):
    """转换嘉和美康HIS告警日志为本系统格式"""
    df = pd.read_csv(input_file, encoding='utf-8')

    # 重命名字段
    df = df.rename(columns=JIAHE_FIELD_MAP)

    # 转换告警类型
    df['alert_type'] = df['alert_type'].map(JIAHE_ALERT_TYPE_MAP)

    # 转换响应状态（Y/N或1/0）
    df['responded'] = df['responded'].map({
        'Y': True, '1': True, 'true': True,
        'N': False, '0': False, 'false': False
    })

    # 转换严重程度
    df['severity'] = pd.to_numeric(df['severity'], errors='coerce').fillna(2).astype(int)

    # 转换时间格式
    df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')

    df = df.dropna(subset=['alert_type', 'dept'])

    df.to_csv(output_file, index=False, encoding='utf-8')
    print(f"嘉和美康数据转换完成: {len(df)} 条记录 -> {output_file}")
```

---

## 通用数据转换脚本

以下是一个通用的数据转换脚本模板，支持自定义字段映射：

```python
#!/usr/bin/env python3
"""
HIS告警日志通用转换脚本

使用方法:
    python convert_his_log.py --input his_export.csv --output alert_log.csv \
        --mapping mapping.json

mapping.json 格式:
{
    "field_map": {
        "源字段名": "目标字段名"
    },
    "alert_type_map": {
        "源告警类型": "目标告警类型"
    },
    "dept_map": {
        "源科室编码": "目标科室名称"
    },
    "severity_map": {
        "源严重程度": "目标严重程度值"
    }
}
"""

import argparse
import csv
import json
import pandas as pd
from pathlib import Path


def load_mapping(mapping_file):
    """加载映射配置"""
    with open(mapping_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def convert_log(input_file, output_file, mapping_file):
    """通用日志转换函数"""
    mapping = load_mapping(mapping_file)
    field_map = mapping.get('field_map', {})
    alert_type_map = mapping.get('alert_type_map', {})
    dept_map = mapping.get('dept_map', {})
    severity_map = mapping.get('severity_map', {})

    # 读取数据
    df = pd.read_csv(input_file, encoding='utf-8')

    # 重命名字段
    df = df.rename(columns=field_map)

    # 转换告警类型
    if 'alert_type' in df.columns and alert_type_map:
        df['alert_type'] = df['alert_type'].map(alert_type_map)

    # 转换科室
    if 'dept' in df.columns and dept_map:
        df['dept'] = df['dept'].map(dept_map)

    # 转换严重程度
    if 'severity' in df.columns and severity_map:
        df['severity'] = df['severity'].map(severity_map).fillna(2).astype(int)

    # 转换响应状态
    if 'responded' in df.columns:
        responded_map = {
            'true': True, 'True': True, 'TRUE': True, '1': True, '是': True,
            'false': False, 'False': False, 'FALSE': False, '0': False, '否': False
        }
        df['responded'] = df['responded'].map(responded_map)

    # 转换时间格式
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')

    # 删除无法映射的行
    df = df.dropna(subset=['alert_type', 'dept'])

    # 确保必需字段存在
    required_fields = ['alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded']
    for field in required_fields:
        if field not in df.columns:
            raise ValueError(f"缺少必填字段: {field}")

    # 保存结果
    df.to_csv(output_file, index=False, encoding='utf-8')
    print(f"转换完成: {len(df)} 条记录 -> {output_file}")


def main():
    parser = argparse.ArgumentParser(description='HIS告警日志转换工具')
    parser.add_argument('--input', required=True, help='输入文件路径')
    parser.add_argument('--output', required=True, help='输出文件路径')
    parser.add_argument('--mapping', required=True, help='映射配置文件路径')
    args = parser.parse_args()

    convert_log(args.input, args.output, args.mapping)


if __name__ == '__main__':
    main()
```

### 映射配置文件示例

```json
{
    "field_map": {
        "ALT_ID": "alert_id",
        "ALT_TYPE": "alert_type",
        "EMP_NO": "doctor_id",
        "DEPT_NAME": "dept",
        "ALT_TIME": "timestamp",
        "IS_RESP": "responded",
        "RESP_SEC": "response_time",
        "SEV_LEVEL": "severity"
    },
    "alert_type_map": {
        "A01": "药物相互作用",
        "A02": "剂量异常",
        "A03": "过敏史冲突",
        "B01": "生命体征异常",
        "B02": "检验危急值",
        "C01": "医嘱冲突",
        "C02": "手术安排冲突",
        "D01": "病历完整性"
    },
    "dept_map": {
        "D01": "心内科",
        "D02": "神经内科",
        "D03": "呼吸内科",
        "D04": "消化内科",
        "D05": "急诊科"
    },
    "severity_map": {
        "高": 1,
        "中": 2,
        "低": 3,
        "提示": 4
    }
}
```

---

## 常见问题处理

### Q1: HIS系统导出的CSV编码不是UTF-8怎么办？

```python
# 尝试不同编码读取
encodings = ['utf-8', 'gbk', 'gb2312', 'gb18030']

for encoding in encodings:
    try:
        df = pd.read_csv(input_file, encoding=encoding)
        print(f"成功使用 {encoding} 编码读取")
        break
    except UnicodeDecodeError:
        continue
```

### Q2: 告警类型在HIS中无法匹配怎么办？

保留原值，在转换后检查并手动补充映射：

```python
# 查看所有不匹配的告警类型
unmapped_types = df[~df['alert_type'].isin(ALERT_TYPES)]['alert_type'].unique()
print("未匹配的告警类型:", unmapped_types)
```

### Q3: 科室是编码而不是名称怎么办？

联系HIS厂商获取科室编码表，或从医院信息科获取科室对照表。

### Q4: 时间戳格式多样怎么办？

```python
# 尝试多种时间格式
time_formats = [
    '%Y-%m-%d %H:%M:%S',
    '%Y/%m/%d %H:%M:%S',
    '%Y-%m-%dT%H:%M:%S',
    '%Y-%m-%d %H:%M',
    '%d/%m/%Y %H:%M:%S',
]

def parse_timestamp(ts_str):
    for fmt in time_formats:
        try:
            return pd.to_datetime(ts_str, format=fmt)
        except ValueError:
            continue
    return pd.NaT  # 无法解析返回NaT

df['timestamp'] = df['原始时间字段'].apply(parse_timestamp)
```

### Q5: 部分responded=True的记录没有response_time怎么办？

本系统会自动处理这种情况，将缺失的response_time设置为-1（表示未知），不会影响分析结果。

### Q6: 如何验证转换后的数据？

```bash
# 运行数据验证
python -m src.cli --log-path output/converted_alert_log.csv --output-dir output --format text

# 检查数据统计
python -c "
from src.data_loader import AlertDataLoader
loader = AlertDataLoader('output/converted_alert_log.csv')
loader.load_csv()
stats = loader.get_statistics()
print(f'总记录数: {stats[\"total_count\"]}')
print(f'总响应率: {stats[\"responded_rate\"]:.2%}')
print(f'科室数: {len(stats[\"by_dept\"])}')
print(f'医生数: {len(stats[\"by_doctor\"])}')
"
```

---

## 数据安全注意事项

1. **数据脱敏**：导出的告警日志应包含脱敏数据，不得包含患者姓名、身份证号、手机号等个人信息
2. **传输安全**：数据传输过程应使用加密通道，不得明文传输
3. **存储安全**：转换后的CSV文件应在使用完毕后删除或加密存储
4. **访问控制**：严格限制对原始HIS数据的访问权限

---

## 获取帮助

如遇到本指南未覆盖的数据接入问题，请提交Issue并提供：
- HIS系统名称和版本
- 告警日志表的字段结构（脱敏后）
- 原始数据样本（脱敏后，几条即可）
