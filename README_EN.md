# HIS Alert Fatigue Index and Threshold Auto-Optimizer

## Project Overview

Reads HIS alert logs, builds doctor-alert type-time period response rate profiles, uses Bayesian models to dynamically adjust alert thresholds, generates personalized threshold optimization reports, fundamentally reducing invalid alerts and alleviating alert fatigue in clinical decision support systems.

## Features

### Core Features

- **Doctor Response Rate Profiling**: Calculates response rates for each doctor by alert type, time period (hour), and day of week, building multi-dimensional profiles
- **Bayesian Threshold Dynamic Adjustment**: Based on Beta-Binomial model, dynamically calculates optimal alert trigger thresholds combined with doctor's historical response behavior
- **Similar Doctor Clustering**: Uses 25-dimensional feature vectors (alert type × time period × day of week) to characterize doctor behavior, uses KMeans clustering to discover groups of doctors with similar response behavior
- **Alert Type Priority Ranking**: Calculates priority scores by combining response rate and severity, identifying the most ignored alert types
- **Alert Fatigue Index Calculation**: Comprehensive evaluation of doctor/department fatigue level (0-100 score), containing 4 dimensions:
  - Response Rate Score (weight 40%): Lower response rate = higher fatigue
  - Alert Density Score (weight 25%): More alerts per unit time = higher fatigue
  - Ignore Count Score (weight 20%): More ignored high-risk alerts = higher fatigue
  - High-Risk Alert Ratio (weight 15%): Higher proportion of high-severity alerts = higher fatigue
- **Multi-format Report Output**: Supports text (ASCII tables) and HTML interactive visualization reports
- **CLI Command Line Tool**: Flexible support for batch analysis and single doctor/department analysis

### Technical Features

- **Zero External Dependency HTML**: HTML reports use inline SVG charts, no network loading required
- **Flexible Configuration**: Supports .env environment variables, JSON/YAML config files, command-line parameter multi-layer configuration
- **Robust Data Validation**: Automatically detects missing fields, type errors, and outliers
- **Extensible Adapters**: Provides field mapping templates for mainstream HIS systems such as Neusoft and Weining

## Technical Architecture

```
alert-fatigue-optimizer/
├── src/
│   ├── __init__.py
│   ├── bayesian_optimizer.py  # Bayesian threshold adjustment engine
│   ├── clusterer.py           # Doctor clustering analysis
│   ├── config.py              # Configuration management
│   ├── config_manager.py      # Configuration loader
│   ├── data_loader.py         # CSV/JSON data loading
│   ├── engine.py              # Main analysis engine
│   ├── fatigue_index.py       # Fatigue index calculation
│   ├── models.py              # Data model definitions
│   ├── profiler.py            # Doctor profile building
│   ├── ranker.py              # Alert priority ranking
│   ├── reports/               # Report generation module
│   └── cli.py                 # Command-line entry point
├── data/
│   └── sample_alert_log.csv   # Sample alert log
├── tests/                     # Unit tests
├── output/                    # Report output directory
├── docs/                      # Documentation
└── README.md
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic CLI Usage

```bash
# Full analysis, generate all reports
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all

# Text report only
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format text

# HTML report only
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format html

# Analyze specific doctor
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --doctor-id D001

# Analyze specific department
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --dept 心内科
```

### Common Command Examples

```bash
# 1. Full analysis workflow (recommended for first use)
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all

# 2. Quick overview of overall statistics
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format text

# 3. Generate interactive HTML report (suitable for presentations)
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format html

# 4. Analyze single doctor's alert response
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --doctor-id D001 --format all

# 5. Analyze entire department's alert fatigue
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --dept 心内科 --format all

# 6. Use custom output directory
python -m src.cli --log-path /path/to/alert_log.csv --output-dir /path/to/output --format all

# 7. Generate threshold optimization suggestions only
python -m src.cli --log-path data/sample_alert_log.csv --output-dir output --format all
```

### Configuration Management

#### .env Configuration File

```bash
# Copy configuration template
cp .env.example .env

# Edit configuration (supports the following environment variables)
cat > .env << 'EOF'
# Log file path
LOG_PATH=data/sample_alert_log.csv

# Output directory
OUTPUT_DIR=output/

# Alert fatigue index calculation parameters
FATIGUE_WEIGHT_RESPONSE=0.4
FATIGUE_WEIGHT_DENSITY=0.25
FATIGUE_WEIGHT_IGNORE=0.2
FATIGUE_WEIGHT_SEVERITY=0.15

# Bayesian prior parameters
BAYESIAN_PRIOR_ALPHA=1.0
BAYESIAN_PRIOR_BETA=1.0

# Clustering parameters
CLUSTER_N_CLUSTERS=5
CLUSTER_RANDOM_STATE=42

# Alert type list (comma-separated)
ALERT_TYPES=药物相互作用,生命体征异常,检验危急值,过敏史冲突,剂量异常,医嘱冲突,病历完整性,手术安排冲突
EOF
```

#### config.py Configuration

The project also supports hardcoded configuration in `src/config.py`:

```python
# src/config.py key configuration items

# Alert type list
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

# Default threshold parameters
DEFAULT_THRESHOLDS = {
    "药物相互作用": 0.7,
    "生命体征异常": 0.8,
    "检验危急值": 0.9,
    # ... other alert types
}

# Fatigue index weights (adjustable)
FATIGUE_WEIGHTS = {
    "response_rate": 0.40,   # Response rate weight
    "alert_density": 0.25,   # Alert density weight
    "ignore_count": 0.20,    # Ignore count weight
    "high_severity_ratio": 0.15  # High-risk alert ratio weight
}

# Bayesian prior parameters
BAYESIAN_PRIOR = {
    "alpha": 1.0,
    "beta": 1.0
}
```

## Input Data Format

### CSV File Format

CSV files must contain the following fields:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| alert_id | string | Yes | Unique alert identifier, recommended format: `ALT-YYYYMMDD-NNNNN` |
| alert_type | string | Yes | Alert type, must match `ALERT_TYPES` in `config.py` |
| doctor_id | string | Yes | Doctor ID, e.g., `D001`, `D002` |
| dept | string | Yes | Department name, e.g., `心内科`, `神经内科` |
| timestamp | datetime | Yes | Alert occurrence time, supports multiple formats:<br>`2024-01-15 08:30:00`<br>`2024/01/15 08:30:00`<br>`2024-01-15T08:30:00` |
| responded | bool/string | Yes | Whether responded: `true`/`false` or `1`/`0` |
| response_time | int | No | Response time (seconds), only valid when `responded=true` |
| severity | string | No | Severity: `高`/`中`/`低`, default `中` |

### Data Integration Guide

#### Neusoft HIS System Field Mapping Example

```python
# Neusoft HIS -> This system field mapping
field_mapping = {
    "ALT_ID": "alert_id",        # Alert ID
    "ALT_TYPE": "alert_type",    # Alert type
    "EMP_NO": "doctor_id",       # Doctor ID
    "DEPT_NAME": "dept",         # Department name
    "ALT_TIME": "timestamp",     # Alert time
    "IS_RESP": "responded",      # Whether responded
    "RESP_SEC": "response_time", # Response time (seconds)
    "SEV_LEVEL": "severity"      # Severity
}
```

#### Weining HIS System Field Mapping Example

```python
# Weining HIS -> This system field mapping
field_mapping = {
    "A001": "alert_id",          # Alert number
    "A002": "alert_type",        # Alert category
    "B001": "doctor_id",         # Doctor number
    "B002": "dept",              # Department
    "C001": "timestamp",         # Occurrence time
    "C002": "responded",         # Response flag
    "C003": "response_time",     # Response duration
    "D001": "severity"           # Criticality level
}
```

#### Data Conversion Script Template

```python
import pandas as pd

def convert_his_log(input_file, output_file, mapping):
    """Convert HIS system exported alert log to this system's format"""
    df = pd.read_csv(input_file)
    df = df.rename(columns=mapping)
    # Ensure required fields exist
    required_fields = ["alert_id", "alert_type", "doctor_id", "dept",
                       "timestamp", "responded"]
    for field in required_fields:
        assert field in df.columns, f"Missing required field: {field}"
    # Convert time format
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    # Convert boolean field
    df["responded"] = df["responded"].map({"是": True, "否": False,
                                            "true": True, "false": False,
                                            "1": True, "0": False})
    df.to_csv(output_file, index=False)
    print(f"Conversion complete: {len(df)} records -> {output_file}")
```

### Sample Data

This project provides 1000 simulated records in `data/sample_alert_log.csv`, containing:
- 5 departments: 心内科, 神经内科, 呼吸内科, 消化内科, 急诊科
- 20 doctors: D001 ~ D020
- 8 alert types: 药物相互作用, 生命体征异常, 检验危急值, 过敏史冲突, 剂量异常, 医嘱冲突, 病历完整性, 手术安排冲突
- Time span: 7 days of data

## Output Report Description

### Text Reports

After running, the following files are generated in the `output/` directory:

| Filename | Description |
|----------|-------------|
| `overall_report.txt` | System-wide analysis report |
| `dept_科室名_report.txt` | Department perspective report (e.g., `dept_心内科_report.txt`) |
| `doctor_工号_report.txt` | Doctor perspective report (e.g., `doctor_D001_report.txt`) |
| `system_optimizer.txt` | System-level threshold optimization suggestions |
| `doctor_工号_optimizer.txt` | Specific doctor threshold optimization suggestions |
| `dept_科室名_optimizer.txt` | Specific department threshold optimization suggestions |

#### Text Report Content Interpretation

**Overall Report (`overall_report.txt`) contains:**
- Alert log statistics summary (total alerts, response rate, department distribution)
- Department response rate ranking (highest to lowest)
- Alert type priority ranking (combining response rate and severity)
- TOP 10 most fatigued doctors/departments
- Doctor clustering analysis summary (identifying groups with similar response behavior)

**Doctor Report (`doctor_工号_report.txt`) contains:**
- Basic info: Doctor ID, department, total alerts
- Response rate statistics: Overall response rate, response rate by alert type
- Time period analysis: Response rate heatmap by hour/day of week
- Fatigue index: Personal fatigue index (0-100) and dimension scores
- Similar doctors: K most similar doctors by response behavior

**Threshold Optimization Suggestions (`*_optimizer.txt`) contain:**
- Current threshold vs. suggested threshold comparison
- Threshold adjustment rationale (e.g., based on Bayesian update of historical response rate)
- Expected effect (estimated response rate change)

### HTML Reports

HTML reports are interactive visualizations suitable for use in meetings or presentations.

| Filename | Description |
|----------|-------------|
| `overall_report.html` | System-wide visualization report |
| `doctor_工号_report.html` | Doctor perspective visualization report |

#### HTML Report Content Interpretation

**Overall Report (`overall_report.html`) contains:**
- **Response Rate Heatmap**: Rows = departments, columns = alert types, color = response rate (green = high, red = low)
- **Alert Type Priority Bar Chart**: Sorted by priority score in descending order
- **Department Fatigue Index Ranking**: TOP 10 most fatigued departments
- **Doctor Fatigue Index Distribution**: Histogram showing distribution

**Doctor Report (`doctor_工号_report.html`) contains:**
- **Personal Response Rate Radar Chart**: Response rates for each alert type
- **Time Period Response Rate Line Chart**: 24-hour response rate trend
- **Fatigue Index Dashboard**: 0-100 comprehensive score
- **Similar Doctors Cards**: List of other doctors with similar behavior

### Output File Example

```
output/
├── overall_report.txt          # Overall text report
├── overall_report.html         # Overall HTML report (with visualization)
├── doctor_D001_report.txt      # D001 doctor text report
├── doctor_D001_report.html     # D001 doctor HTML report
├── doctor_D001_optimizer.txt   # D001 doctor threshold optimization suggestions
├── dept_心内科_report.txt      # 心内科 department text report
├── dept_心内科_optimizer.txt   # 心内科 department threshold optimization suggestions
├── system_optimizer.txt        # System-level optimization suggestions
└── alert_type_ranking.txt      # Alert type priority ranking
```

## Use Cases

### Scenario 1: Information Center Quarterly Alert Configuration Optimization

**Background**: A tertiary hospital's information center needs to submit an alert configuration optimization report to the medical affairs department each quarter.

**Workflow**:
1. Information center engineer exports the past 3 months of alert logs from HIS (CSV format)
2. Run full analysis with this tool: `python -m src.cli --log-path ./q1_alerts.csv --output-dir ./report --format all`
3. The generated `overall_report.html` contains department × alert type response rate heatmap, allowing intuitive discovery of which departments have consistently low response rates for specific alert types
4. `system_optimizer.txt` provides threshold adjustment suggestions for each alert type, which the information center can use to adjust CDSS alert thresholds
5. Submit the report to the medical affairs department as the basis for next quarter's alert configuration optimization

**Output Value**: Work that originally required 3 person-days of manual statistics is now automatically completed in 10 minutes, and the report can be directly used for management reporting.

---

### Scenario 2: Emergency Department Targeted Intervention

**Background**: The emergency department's nighttime alert response rate is significantly lower than other departments (approximately 45%), and the medical affairs department requires analysis of the reasons.

**Workflow**:
1. Run department-specific analysis: `python -m src.cli --log-path ./alerts.csv --output-dir ./dept_report --dept 急诊科 --format all`
2. Check the time period analysis in `dept_急诊科_report.txt` and find that night shift (22:00-06:00) response rate is only 32%
3. Compare threshold suggestions in `dept_急诊科_optimizer.txt` and find that nighttime high-priority alert threshold is suggested to be lowered from 0.7 to 0.5
4. Combined with fatigue index analysis, emergency department doctors' nighttime fatigue index is as high as 78 (highest in the hospital)
5. Suggest the medical affairs department consider adding backup shifts for emergency night shifts, or implement delayed push strategies for low-priority alerts

**Output Value**: Quantifies the subjective feeling of "too many nighttime alerts causing fatigue," providing data support for scheduling optimization.

---

### Scenario 3: Individual Doctor Performance Evaluation

**Background**: The medical affairs department wants to add "alert response quality" indicators to doctor performance evaluation.

**Workflow**:
1. Run analysis for specific doctor: `python -m src.cli --log-path ./alerts.csv --output-dir ./doctor_report --doctor-id D001 --format all`
2. The generated `doctor_D001_report.html` contains multi-dimensional radar chart:
   - Response rates by alert type
   - 24-hour response rate trend
   - Comparison with similar doctors
3. Fatigue index (0-100 score) can be directly incorporated into the performance scoring system
4. Through clustering analysis, doctors can understand their behavioral differences compared to other doctors in the same department
5. Check threshold suggestions in `doctor_D001_optimizer.txt` to understand personal alert preferences

**Output Value**: Provides doctors with objective alert response profiles, avoiding reliance on purely subjective evaluation.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
