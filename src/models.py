"""
数据模型模块 - 定义告警疲劳分析系统的核心数据结构
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, List
from enum import Enum


class AlertType(Enum):
    """告警类型枚举"""
    CRITICAL_LAB = "critical_lab"           # 危急值检验
    DRUG_INTERACTION = "drug_interaction"   # 药物相互作用
    ALLERGY_ALERT = "allergy_alert"         # 过敏提醒
    VITAL_SIGN_ABNORMAL = "vital_sign_abnormal"  # 生命体征异常
    ORDER_CONFLICT = "order_conflict"       # 医嘱冲突
    DOSE_ABNORMAL = "dose_abnormal"         # 剂量异常
    REPEAT_ORDER = "repeat_order"           # 重复医嘱
    MISSING_INFO = "missing_info"           # 信息缺失


class SeverityLevel(Enum):
    """严重程度等级"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class AlertLogEntry:
    """
    告警日志条目
    代表一次告警事件的完整信息
    """
    alert_id: str                          # 告警唯一标识
    alert_type: str                         # 告警类型
    doctor_id: str                          # 医生工号
    dept: str                               # 科室
    timestamp: datetime                     # 告警发生时间
    responded: bool                        # 是否已响应
    response_time: Optional[float] = None  # 响应时间（秒），未响应时为None
    severity: int = 2                      # 严重程度1-4
    alert_content: str = ""                 # 告警内容摘要
    device_id: Optional[str] = None        # 设备ID（可选）

    def __post_init__(self):
        """数据类型校验"""
        if isinstance(self.timestamp, str):
            self.timestamp = datetime.fromisoformat(self.timestamp.replace('Z', '+00:00'))
        if self.severity not in [1, 2, 3, 4]:
            raise ValueError(f"severity must be 1-4, got {self.severity}")
        # -1.0 表示响应时间未知（数据加载时的占位值），转换为None
        # 注意：真实HIS数据中 responded=True 但 response_time=None 是有效数据（未记录响应时间）
        if self.response_time == -1.0:
            self.response_time = None


@dataclass
class DoctorProfile:
    """
    医生画像
    存储医生的告警响应行为特征
    """
    doctor_id: str
    dept: str
    total_alerts: int = 0                  # 总告警数
    responded_count: int = 0                # 已响应数
    ignored_count: int = 0                  # 忽略数

    # 按告警类型统计
    alert_type_response_rate: Dict[str, float] = field(default_factory=dict)
    alert_type_count: Dict[str, int] = field(default_factory=dict)

    #按时段统计
    hourly_response_rate: Dict[int, float] = field(default_factory=dict)  # hour -> rate
    dayofweek_response_rate: Dict[int, float] = field(default_factory=dict)  # 0-6 -> rate

    # 综合响应率
    overall_response_rate: float = 0.0

    # 平均响应时间
    avg_response_time: float = 0.0

    def add_alert(self, alert: AlertLogEntry):
        """更新医生画像，追加一条告警记录"""
        self.total_alerts += 1

        if alert.alert_type not in self.alert_type_count:
            self.alert_type_count[alert.alert_type] = 0
            self.alert_type_response_rate[alert.alert_type] = 0.0
        self.alert_type_count[alert.alert_type] += 1

        hour = alert.timestamp.hour
        dow = alert.timestamp.weekday()

        if alert.responded:
            self.responded_count += 1
            self.alert_type_response_rate[alert.alert_type] = (
                self.alert_type_response_rate.get(alert.alert_type, 0.0) + 1
            )
            if hour not in self.hourly_response_rate:
                self.hourly_response_rate[hour] = [0, 0]
            self.hourly_response_rate[hour][0] += 1  # responded
            self.hourly_response_rate[hour][1] += 1  # total
            if dow not in self.dayofweek_response_rate:
                self.dayofweek_response_rate[dow] = [0, 0]
            self.dayofweek_response_rate[dow][0] += 1  # responded
            self.dayofweek_response_rate[dow][1] += 1  # total
        else:
            self.ignored_count += 1
            # still count for total in hourly/dayofweek
            if hour not in self.hourly_response_rate:
                self.hourly_response_rate[hour] = [0, 0]
            self.hourly_response_rate[hour][1] += 1  # total
            if dow not in self.dayofweek_response_rate:
                self.dayofweek_response_rate[dow] = [0, 0]
            self.dayofweek_response_rate[dow][1] += 1  # total

    def finalize_stats(self):
        """计算最终统计数据（添加完所有告警后调用）"""
        # Guard against re-running finalize_stats (it modifies data in-place)
        if hasattr(self, '_stats_finalized') and self._stats_finalized:
            return

        if self.total_alerts > 0:
            self.overall_response_rate = self.responded_count / self.total_alerts

        for at in self.alert_type_count:
            count = self.alert_type_count[at]
            if count > 0:
                self.alert_type_response_rate[at] /= count

        # Convert [responded, total] to rate for hourly
        for hour in list(self.hourly_response_rate.keys()):
            responded, total = self.hourly_response_rate[hour]
            if total > 0:
                self.hourly_response_rate[hour] = responded / total
            else:
                self.hourly_response_rate[hour] = 0.0

        # Convert [responded, total] to rate for dayofweek
        for dow in list(self.dayofweek_response_rate.keys()):
            responded, total = self.dayofweek_response_rate[dow]
            if total > 0:
                self.dayofweek_response_rate[dow] = responded / total
            else:
                self.dayofweek_response_rate[dow] = 0.0

        self._stats_finalized = True


@dataclass
class AlertStats:
    """
    告警统计数据
    针对特定维度的告警统计聚合
    """
    alert_type: str                         # 告警类型
    total_count: int = 0                    # 总告警数
    responded_count: int = 0                # 已响应数
    ignored_count: int = 0                  # 忽略数
    response_rate: float = 0.0              # 响应率
    avg_response_time: float = 0.0          # 平均响应时间
    by_dept: Dict[str, int] = field(default_factory=dict)  # 按科室分布
    by_hour: Dict[int, int] = field(default_factory=dict)  # 按时段分布

    # 疲劳指标
    fatigue_index: float = 0.0              # 疲劳指数 0-100
    priority_score: float = 0.0             # 优先级得分

    def calculate(self):
        """计算统计指标"""
        if self.total_count > 0:
            self.response_rate = self.responded_count / self.total_count
            self.fatigue_index = (1 - self.response_rate) * 100

        if self.responded_count > 0:
            self.avg_response_time = self.avg_response_time / self.responded_count


@dataclass
class ThresholdRecommendation:
    """
    阈值优化建议
    针对特定医生和告警类型的阈值调整建议
    """
    doctor_id: str
    alert_type: str
    current_threshold: float                 # 当前阈值
    recommended_threshold: float            # 推荐阈值
    confidence: float                       # 置信度 0-1
    reasoning: str                          # 建议理由
    expected_improvement: float = 0.0       # 预期改善百分比


@dataclass
class ClusterInfo:
    """
    医生聚类信息
    包含聚类后的分组信息
    """
    cluster_id: int
    doctor_ids: List[str]
    avg_response_rate: float
    common_alert_types: List[str]
    peak_hours: List[int]
