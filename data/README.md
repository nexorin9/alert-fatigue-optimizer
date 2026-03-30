# 示例告警日志数据

本目录包含项目提供的示例告警日志数据，用于本地测试和演示。

## 文件说明

| 文件 | 说明 |
|------|------|
| `sample_alert_log.csv` | 模拟告警日志数据（1000条记录） |
| `generate_mock_data.py` | 模拟数据生成脚本 |

## 数据格式

### CSV 字段说明

| 字段名 | 类型 | 必填 | 说明 | 示例值 |
|--------|------|------|------|--------|
| alert_id | string | 是 | 告警唯一标识 | `ALTDOS00001` |
| alert_type | string | 是 | 告警类型（英文键值） | `dose_abnormal` |
| doctor_id | string | 是 | 医生工号 | `D003` |
| dept | string | 是 | 科室名称（中文） | `心内科` |
| timestamp | datetime | 是 | 告警发生时间 | `2026-03-24 05:56:55` |
| responded | bool | 是 | 是否响应 | `true` / `false` |
| response_time | float | 否 | 响应时间（秒） | `97.7` |
| severity | int | 否 | 严重程度（1-4，4为最高） | `2` |
| alert_content | string | 否 | 告警内容描述 | `胰岛素剂量偏高` |
| device_id | string | 否 | 设备ID | `DEV001` |

### 告警类型映射

| 英文键值 | 中文名称 |
|----------|----------|
| `drug_interaction` | 药物相互作用 |
| `vital_sign_abnormal` | 生命体征异常 |
| `critical_lab` | 检验危急值 |
| `allergy_alert` | 过敏史冲突 |
| `dose_abnormal` | 剂量异常 |
| `order_conflict` | 医嘱冲突 |
| `missing_info` | 病历完整性 |
| `surgery_conflict` | 手术安排冲突 |

### 严重程度等级

| 等级 | 含义 |
|------|------|
| 1 | 低 - 提示性信息 |
| 2 | 中 - 需要关注 |
| 3 | 高 - 需要尽快处理 |
| 4 | 危急 - 需要立即处理 |

### 数据覆盖范围

`sample_alert_log.csv` 包含 1000 条模拟数据：

- **时间范围**：2026-03-24 至 2026-03-30（7天）
- **科室数量**：5个（心内科、神经内科、呼吸内科、消化内科、内分泌科）
- **医生数量**：20名（D001 ~ D020，每科4名）
- **告警类型**：8种（详见上表）
- **整体响应率**：约 65%

### 数据分布

各科室告警分布：
- 心内科：约 200 条
- 神经内科：约 200 条
- 呼吸内科：约 200 条
- 消化内科：约 200 条
- 内分泌科：约 200 条

各告警类型分布均匀，每种约 100-150 条。

## 生成新数据

如需生成更大规模的测试数据，可修改 `generate_mock_data.py` 中的参数：

```python
# 主要参数
NUM_RECORDS = 100000  # 生成记录数
NUM_DOCTORS = 50      # 医生数量
NUM_DEPTS = 10        # 科室数量
DAYS = 30             # 时间跨度（天）
```

运行生成脚本：
```bash
python data/generate_mock_data.py
```

## 数据接入真实HIS

对接真实HIS系统时，请参考项目根目录 `README.md` 中的「数据接入指南」章节，将HIS字段映射为本系统格式。