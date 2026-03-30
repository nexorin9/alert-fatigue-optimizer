# HIS告警疲劳指数与阈值自优化器

## 项目简介

读取HIS告警日志，建立医生-告警类型-时段响应率画像，用贝叶斯模型动态调整告警阈值，生成个性化阈值优化报告，从根本上减少无效告警，缓解临床决策支持系统中的告警疲劳问题。

## 功能特性

### 核心功能

- **医生响应率画像分析**：按告警类型、时段（小时）、星期几计算每位医生的响应率，构建多维度画像
- **贝叶斯阈值动态调整**：基于Beta-Binomial模型，结合医生历史响应行为，动态计算最优告警触发阈值
- **相似医生聚类**：使用25维特征向量（告警类型×时段×星期）表征医生行为，用KMeans聚类发现响应行为相似的医生群体
- **告警类型优先级排序**：综合响应率和严重程度计算优先级得分，识别最被忽略的告警类型
- **告警疲劳指数计算**：综合评估医生/科室的疲劳程度（0-100分），包含4个维度：
  - 响应率得分（权重40%）：响应率越低，疲劳越高
  - 告警密度得分（权重25%）：单位时间告警越多，疲劳越高
  - 忽略次数得分（权重20%）：被忽略的高危告警越多，疲劳越高
  - 高危告警占比（权重15%）：高严重程度告警占比越高，疲劳越高
- **多格式报告输出**：支持文本（ASCII表格）和HTML交互式可视化报告
- **CLI命令行工具**：灵活支持批量分析和单个医生/科室分析

### 技术特点

- **零外部依赖HTML**：HTML报告使用内联SVG图表，无需网络加载
- **配置灵活**：支持 .env 环境变量、JSON/YAML 配置文件、命令行参数多层配置
- **健壮的数据校验**：自动检测缺失字段、类型错误、异常值
- **可扩展的适配器**：提供东软、卫宁等主流HIS系统的字段映射模板

## 技术架构

```
alert-fatigue-optimizer/
├── src/
│   ├── __init__.py
│   ├── bayesian_optimizer.py  # 贝叶斯阈值调整引擎
│   ├── clusterer.py           # 医生聚类分析
│   ├── config.py              # 配置管理
│   ├── config_manager.py      # 配置加载器
│   ├── data_loader.py         # CSV/JSON数据加载
│   ├── engine.py              # 主分析引擎
│   ├── fatigue_index.py       # 疲劳指数计算
│   ├── models.py              # 数据模型定义
│   ├── profiler.py            # 医生画像构建
│   ├── ranker.py              # 告警优先级排序
│   ├── reports/               # 报告生成模块
│   └── cli.py                 # 命令行入口
├── data/
│   └── sample_alert_log.csv   # 示例告警日志
├── tests/                     # 单元测试
├── output/                    # 报告输出目录
├── docs/                      # 文档
└── README.md
```

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 命令行基本用法

```bash
# 完整分析，生成所有报告
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all

# 仅生成文本报告
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format text

# 仅生成HTML报告
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format html

# 分析指定医生
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --doctor-id D001

# 分析指定科室
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --dept 心内科
```

### 常用命令示例

```bash
# 1. 完整分析流程（推荐首次使用）
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all

# 2. 快速查看整体统计
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format text

# 3. 生成交互式HTML报告（适合演示）
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format html

# 4. 分析单个医生的告警响应情况
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --doctor-id D001 --format all

# 5. 分析整个科室的告警疲劳情况
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --dept 心内科 --format all

# 6. 使用自定义输出目录
python -m src.cli --log-path /path/to/alert_log.csv --output-dir /path/to/output --format all

# 7. 仅生成阈值优化建议
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all
```

### 配置管理

#### .env 配置文件

```bash
# 复制配置模板
cp .env.example .env

# 编辑配置（支持以下环境变量）
cat > .env << 'EOF'
# 日志文件路径
LOG_PATH=data/sample_alert_log.csv

# 输出目录
OUTPUT_DIR=output/

# 告警疲劳指数计算参数
FATIGUE_WEIGHT_RESPONSE=0.4
FATIGUE_WEIGHT_DENSITY=0.25
FATIGUE_WEIGHT_IGNORE=0.2
FATIGUE_WEIGHT_SEVERITY=0.15

# 贝叶斯先验参数
BAYESIAN_PRIOR_ALPHA=1.0
BAYESIAN_PRIOR_BETA=1.0

# 聚类参数
CLUSTER_N_CLUSTERS=5
CLUSTER_RANDOM_STATE=42

# 告警类型列表（逗号分隔）
ALERT_TYPES=药物相互作用,生命体征异常,检验危急值,过敏史冲突,剂量异常,医嘱冲突,病历完整性,手术安排冲突
EOF
```

#### config.py 配置

项目同时支持 `src/config.py` 中的硬编码配置：

```python
# src/config.py 关键配置项

# 告警类型列表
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

# 默认阈值参数
DEFAULT_THRESHOLDS = {
    "药物相互作用": 0.7,
    "生命体征异常": 0.8,
    "检验危急值": 0.9,
    # ... 其他告警类型
}

# 疲劳指数权重（可调整）
FATIGUE_WEIGHTS = {
    "response_rate": 0.40,   # 响应率权重
    "alert_density": 0.25,   # 告警密度权重
    "ignore_count": 0.20,    # 忽略次数权重
    "high_severity_ratio": 0.15  # 高危告警占比权重
}

# 贝叶斯先验参数
BAYESIAN_PRIOR = {
    "alpha": 1.0,
    "beta": 1.0
}
```

## 输入数据格式

### CSV文件格式

CSV文件需包含以下字段：

| 字段名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| alert_id | string | 是 | 告警唯一标识，建议格式：`ALT-YYYYMMDD-NNNNN` |
| alert_type | string | 是 | 告警类型，需与 `config.py` 中 `ALERT_TYPES` 匹配 |
| doctor_id | string | 是 | 医生工号，如 `D001`、`D002` |
| dept | string | 是 | 科室名称，如 `心内科`、`神经内科` |
| timestamp | datetime | 是 | 告警发生时间，支持多种格式：<br>`2024-01-15 08:30:00`<br>`2024/01/15 08:30:00`<br>`2024-01-15T08:30:00` |
| responded | bool/string | 是 | 是否响应：`true`/`false` 或 `1`/`0` |
| response_time | int | 否 | 响应时间（秒），仅当 `responded=true` 时有效 |
| severity | string | 否 | 严重程度：`高`/`中`/`低`，默认 `中` |

### 数据接入指南

#### 东软HIS系统字段映射示例

```python
# 东软HIS -> 本系统字段映射
field_mapping = {
    "ALT_ID": "alert_id",        # 告警ID
    "ALT_TYPE": "alert_type",    # 告警类型
    "EMP_NO": "doctor_id",       # 医生工号
    "DEPT_NAME": "dept",         # 科室名称
    "ALT_TIME": "timestamp",     # 告警时间
    "IS_RESP": "responded",      # 是否响应
    "RESP_SEC": "response_time", # 响应时间（秒）
    "SEV_LEVEL": "severity"      # 严重程度
}
```

#### 卫宁HIS系统字段映射示例

```python
# 卫宁HIS -> 本系统字段映射
field_mapping = {
    "A001": "alert_id",          # 告警编号
    "A002": "alert_type",        # 告警分类
    "B001": "doctor_id",         # 医生编号
    "B002": "dept",              # 科室
    "C001": "timestamp",         # 发生时间
    "C002": "responded",         # 应答标志
    "C003": "response_time",     # 应答时长
    "D001": "severity"           # 危急程度
}
```

#### 数据转换脚本模板

```python
import pandas as pd

def convert_his_log(input_file, output_file, mapping):
    """将HIS系统导出的告警日志转换为本系统格式"""
    df = pd.read_csv(input_file)
    df = df.rename(columns=mapping)
    # 确保必填字段存在
    required_fields = ["alert_id", "alert_type", "doctor_id", "dept",
                       "timestamp", "responded"]
    for field in required_fields:
        assert field in df.columns, f"缺少必填字段: {field}"
    # 转换时间格式
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    # 转换布尔字段
    df["responded"] = df["responded"].map({"是": True, "否": False,
                                            "true": True, "false": False,
                                            "1": True, "0": False})
    df.to_csv(output_file, index=False)
    print(f"转换完成: {len(df)} 条记录 -> {output_file}")
```

### 示例数据

本项目在 `data/sample_alert_log.csv` 提供了1000条模拟数据，包含：
- 5个科室：心内科、神经内科、呼吸内科、消化内科、急诊科
- 20名医生：D001 ~ D020
- 8种告警类型：药物相互作用、生命体征异常、检验危急值、过敏史冲突、剂量异常、医嘱冲突、病历完整性、手术安排冲突
- 时间跨度：7天数据

## 输出报告说明

### 文本报告

运行后会在 `output/` 目录生成以下文件：

| 文件名 | 说明 |
|--------|------|
| `overall_report.txt` | 系统整体分析报告 |
| `dept_科室名_report.txt` | 科室视角报告（如 `dept_心内科_report.txt`） |
| `doctor_工号_report.txt` | 医生视角报告（如 `doctor_D001_report.txt`） |
| `system_optimizer.txt` | 系统级阈值优化建议 |
| `doctor_工号_optimizer.txt` | 特定医生阈值优化建议 |
| `dept_科室名_optimizer.txt` | 特定科室阈值优化建议 |

#### 文本报告内容解读

**整体报告 (`overall_report.txt`) 包含：**
- 告警日志统计摘要（总告警数、响应率、科室分布）
- 科室响应率排名（从高到低）
- 告警类型优先级排名（结合响应率和严重程度）
- 疲劳指数最高的医生/科室 TOP 10
- 医生聚类分析摘要（识别响应行为相似的群体）

**医生报告 (`doctor_工号_report.txt`) 包含：**
- 基本信息：工号、科室、告警总数
- 响应率统计：整体响应率、按告警类型响应率
- 时段分析：按小时/按星期几的响应率热力图
- 疲劳指数：个人疲劳指数（0-100）及各维度得分
- 相似医生：响应行为最相似的 K 位医生

**阈值优化建议 (`*_optimizer.txt`) 包含：**
- 当前阈值与建议阈值对比
- 阈值调整理由（如：基于历史响应率贝叶斯更新）
- 预期效果（预计响应率变化）

### HTML报告

HTML报告为交互式可视化，适合在会议或演示中使用。

| 文件名 | 说明 |
|--------|------|
| `overall_report.html` | 系统整体可视化报告 |
| `doctor_工号_report.html` | 医生视角可视化报告 |

#### HTML报告内容解读

**整体报告 (`overall_report.html`) 包含：**
- **响应率热力图**：行=科室，列=告警类型，颜色=响应率（绿色=高，红色=低）
- **告警类型优先级柱状图**：按优先级得分降序排列
- **科室疲劳指数排名**：TOP 10 最疲劳科室
- **医生疲劳指数分布**：直方图展示分布情况

**医生报告 (`doctor_工号_report.html`) 包含：**
- **个人响应率雷达图**：各告警类型的响应率
- **时段响应率折线图**：24小时响应率趋势
- **疲劳指数仪表盘**：0-100分综合评分
- **相似医生卡片**：行为相似的其他医生列表

### 输出文件示例

```
output/
├── overall_report.txt          # 整体文本报告
├── overall_report.html         # 整体HTML报告（含可视化）
├── doctor_D001_report.txt      # D001医生文本报告
├── doctor_D001_report.html     # D001医生HTML报告
├── doctor_D001_optimizer.txt   # D001医生阈值优化建议
├── dept_心内科_report.txt      # 心内科文本报告
├── dept_心内科_optimizer.txt   # 心内科阈值优化建议
├── system_optimizer.txt        # 系统级优化建议
└── alert_type_ranking.txt      # 告警类型优先级排名
```

## 适用场景

### 场景一：信息科季度告警配置优化

**背景**：某三甲医院信息科每季度需向医务处提交告警配置优化报告。

**操作流程**：
1. 信息科工程师从HIS导出过去3个月的告警日志（CSV格式）
2. 使用本工具运行完整分析：`python -m src.cli --log-path ./q1_alerts.csv --output-dir ./report --format all`
3. 生成的 `overall_report.html` 包含科室×告警类型响应率热力图，可直观发现哪些科室对特定告警类型响应率持续偏低
4. `system_optimizer.txt` 提供各告警类型的阈值调整建议，信息科可据此调整CDSS告警阈值
5. 将报告提交医务处，作为下一季度告警配置优化的依据

**输出价值**：原来需要3人日手工统计的工作，现在10分钟自动完成，报告可直接用于管理层汇报。

---

### 场景二：急诊科针对性干预

**背景**：急诊科夜间告警响应率明显低于其他科室（约45%），医务处要求分析原因。

**操作流程**：
1. 运行科室专项分析：`python -m src.cli --log-path ./alerts.csv --output-dir ./dept_report --dept 急诊科 --format all`
2. 查看 `dept_急诊科_report.txt` 中的时段分析，发现夜班（22:00-06:00）响应率仅32%
3. 对比 `dept_急诊科_optimizer.txt` 中的阈值建议，发现夜间高优先级告警阈值建议从0.7下调至0.5
4. 结合疲劳指数分析，急诊科医生夜间疲劳指数高达78分（全院最高）
5. 建议医务处考虑急诊夜班增加备班，或对低优先级告警实行延迟推送策略

**输出价值**：量化了"夜间告警过多导致疲劳"这一主观感受，为排班优化提供数据支撑。

---

### 场景三：医生个体化绩效评估

**背景**：医务处希望在医生绩效评估中加入"告警响应质量"指标。

**操作流程**：
1. 针对特定医生运行分析：`python -m src.cli --log-path ./alerts.csv --output-dir ./doctor_report --doctor-id D001 --format all`
2. 生成的 `doctor_D001_report.html` 包含多维度雷达图：
   - 各告警类型响应率
   - 24小时响应率趋势
   - 与相似医生的对比
3. 疲劳指数（0-100分）可直接纳入绩效评分体系
4. 通过聚类分析，医生可了解自己与同科室内其他医生的行为差异
5. 对比 `doctor_D001_optimizer.txt` 中的建议阈值，了解个人告警偏好

**输出价值**：为医生提供客观的告警响应画像，避免单纯依赖主观评价。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
