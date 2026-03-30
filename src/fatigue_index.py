"""
告警疲劳指数模块 - 计算医生、科室和告警类型的告警疲劳指数

疲劳指数（0-100）综合考虑：
1. 响应率（越低越疲劳）
2. 忽略次数（越多越疲劳）
3. 告警密度（单位时间内告警越多越疲劳）
4. 高危告警占比（高危告警越多，处理压力越大）
"""
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict
from datetime import datetime

from src.models import AlertLogEntry, DoctorProfile


@dataclass
class FatigueResult:
    """疲劳指数计算结果"""
    fatigue_index: float           # 疲劳指数 0-100
    response_rate: float          # 响应率 0-1
    ignored_count: int            # 忽略次数
    total_alerts: int             # 总告警数
    alert_density: float          # 告警密度（条/小时）
    high_severity_ratio: float    # 高危告警占比 0-1
    severity_weighted_fatigue: float  # 严重程度加权疲劳指数
    details: Dict                 # 详细分解


class AlertFatigueIndex:
    """
    告警疲劳指数计算器

    计算三个维度的疲劳指数：
    - 医生维度：针对单个医生的告警处理压力
    - 科室维度：针对整个科室的告警处理压力
    - 告警类型维度：针对特定类型告警的响应压力
    """

    # 高危告警严重程度阈值
    HIGH_SEVERITY_THRESHOLD = 3

    # 疲劳指数各维度权重
    RESPONSE_RATE_WEIGHT = 0.40      # 响应率权重
    DENSITY_WEIGHT = 0.25            # 告警密度权重
    IGNORED_WEIGHT = 0.20            # 忽略次数权重
    SEVERITY_WEIGHT = 0.15           # 高危占比权重

    def __init__(self, alert_logs: Optional[List[AlertLogEntry]] = None):
        """
        初始化疲劳指数计算器

        Args:
            alert_logs: 告警日志列表（可选）
        """
        self._logs: List[AlertLogEntry] = []
        self._doctor_stats: Dict[str, Dict] = defaultdict(lambda: {
            'total': 0, 'responded': 0, 'ignored': 0,
            'by_hour': defaultdict(int), 'high_severity': 0
        })
        self._dept_stats: Dict[str, Dict] = defaultdict(lambda: {
            'total': 0, 'responded': 0, 'ignored': 0,
            'by_hour': defaultdict(int), 'high_severity': 0, 'doctors': set()
        })
        self._alert_type_stats: Dict[str, Dict] = defaultdict(lambda: {
            'total': 0, 'responded': 0, 'ignored': 0,
            'high_severity': 0
        })
        self._time_range_hours: float = 0.0

        if alert_logs:
            self.add_logs(alert_logs)

    def add_logs(self, alert_logs: List[AlertLogEntry]) -> 'AlertFatigueIndex':
        """
        添加告警日志并更新统计

        Args:
            alert_logs: 告警日志列表

        Returns:
            self（支持链式调用）
        """
        self._logs.extend(alert_logs)
        self._compute_statistics()
        return self

    def _compute_statistics(self):
        """计算各维度的统计数据"""
        if not self._logs:
            return

        # 计算时间范围
        timestamps = [log.timestamp for log in self._logs]
        min_time = min(timestamps)
        max_time = max(timestamps)
        self._time_range_hours = max(
            (max_time - min_time).total_seconds() / 3600, 1.0
        )

        # 按医生统计
        for log in self._logs:
            doc_stats = self._doctor_stats[log.doctor_id]
            doc_stats['total'] += 1
            doc_stats['by_hour'][log.timestamp.hour] += 1

            if log.responded:
                doc_stats['responded'] += 1
            else:
                doc_stats['ignored'] += 1

            if log.severity >= self.HIGH_SEVERITY_THRESHOLD:
                doc_stats['high_severity'] += 1

            # 按科室统计
            dept_stats = self._dept_stats[log.dept]
            dept_stats['total'] += 1
            dept_stats['by_hour'][log.timestamp.hour] += 1
            dept_stats['doctors'].add(log.doctor_id)

            if log.responded:
                dept_stats['responded'] += 1
            else:
                dept_stats['ignored'] += 1

            if log.severity >= self.HIGH_SEVERITY_THRESHOLD:
                dept_stats['high_severity'] += 1

            # 按告警类型统计
            type_stats = self._alert_type_stats[log.alert_type]
            type_stats['total'] += 1
            if log.responded:
                type_stats['responded'] += 1
            else:
                type_stats['ignored'] += 1
            if log.severity >= self.HIGH_SEVERITY_THRESHOLD:
                type_stats['high_severity'] += 1

    def calculate_doctor_fatigue(
        self,
        doctor_id: str,
        expected_alerts_per_hour: float = 2.0
    ) -> FatigueResult:
        """
        计算医生的告警疲劳指数

        Args:
            doctor_id: 医生工号
            expected_alerts_per_hour: 期望的每小时告警数（用于计算密度）

        Returns:
            FatigueResult对象
        """
        stats = self._doctor_stats.get(doctor_id)

        if stats is None or stats['total'] == 0:
            return FatigueResult(
                fatigue_index=0.0,
                response_rate=0.0,
                ignored_count=0,
                total_alerts=0,
                alert_density=0.0,
                high_severity_ratio=0.0,
                severity_weighted_fatigue=0.0,
                details={'reason': '无告警数据'}
            )

        total = stats['total']
        responded = stats['responded']
        ignored = stats['ignored']
        high_sev = stats['high_severity']

        # 响应率
        response_rate = responded / total if total > 0 else 0.0

        # 告警密度（实际每小时告警数 / 期望每小时告警数，截断到合理范围）
        time_hours = self._time_range_hours
        actual_density = total / time_hours if time_hours > 0 else 0.0
        density_ratio = min(actual_density / expected_alerts_per_hour, 3.0) / 3.0

        # 高危告警占比
        high_severity_ratio = high_sev / total if total > 0 else 0.0

        # 各维度疲劳贡献
        response_fatigue = (1 - response_rate) * 100
        density_fatigue = density_ratio * 100
        ignored_ratio = ignored / total if total > 0 else 0.0
        severity_fatigue = high_severity_ratio * 100

        # 加权疲劳指数
        fatigue_index = (
            response_fatigue * self.RESPONSE_RATE_WEIGHT +
            density_fatigue * self.DENSITY_WEIGHT +
            ignored_ratio * 100 * self.IGNORED_WEIGHT +
            severity_fatigue * self.SEVERITY_WEIGHT
        )

        # 严重程度加权疲劳指数（用于优先级排序）
        severity_weighted_fatigue = (
            response_fatigue * 0.5 +
            severity_fatigue * 0.5
        )

        return FatigueResult(
            fatigue_index=round(fatigue_index, 2),
            response_rate=round(response_rate, 4),
            ignored_count=ignored,
            total_alerts=total,
            alert_density=round(actual_density, 2),
            high_severity_ratio=round(high_severity_ratio, 4),
            severity_weighted_fatigue=round(severity_weighted_fatigue, 2),
            details={
                'response_fatigue': round(response_fatigue, 2),
                'density_fatigue': round(density_fatigue, 2),
                'ignored_ratio': round(ignored_ratio, 4),
                'severity_fatigue': round(severity_fatigue, 2),
                'weights': {
                    'response': self.RESPONSE_RATE_WEIGHT,
                    'density': self.DENSITY_WEIGHT,
                    'ignored': self.IGNORED_WEIGHT,
                    'severity': self.SEVERITY_WEIGHT,
                }
            }
        )

    def calculate_dept_fatigue(
        self,
        dept: str,
        expected_alerts_per_hour: float = 5.0
    ) -> FatigueResult:
        """
        计算科室的告警疲劳指数

        Args:
            dept: 科室名称
            expected_alerts_per_hour: 期望的每小时告警数

        Returns:
            FatigueResult对象
        """
        stats = self._dept_stats.get(dept)

        if stats is None or stats['total'] == 0:
            return FatigueResult(
                fatigue_index=0.0,
                response_rate=0.0,
                ignored_count=0,
                total_alerts=0,
                alert_density=0.0,
                high_severity_ratio=0.0,
                severity_weighted_fatigue=0.0,
                details={'reason': '无告警数据'}
            )

        total = stats['total']
        responded = stats['responded']
        ignored = stats['ignored']
        high_sev = stats['high_severity']
        doctor_count = len(stats['doctors'])

        # 响应率
        response_rate = responded / total if total > 0 else 0.0

        # 告警密度（按科室所有医生平均）
        time_hours = self._time_range_hours
        actual_density = total / time_hours if time_hours > 0 else 0.0
        per_doctor_density = actual_density / doctor_count if doctor_count > 0 else 0.0
        density_ratio = min(per_doctor_density / expected_alerts_per_hour, 3.0) / 3.0

        # 高危告警占比
        high_severity_ratio = high_sev / total if total > 0 else 0.0

        # 各维度疲劳贡献
        response_fatigue = (1 - response_rate) * 100
        density_fatigue = density_ratio * 100
        ignored_ratio = ignored / total if total > 0 else 0.0
        severity_fatigue = high_severity_ratio * 100

        # 加权疲劳指数
        fatigue_index = (
            response_fatigue * self.RESPONSE_RATE_WEIGHT +
            density_fatigue * self.DENSITY_WEIGHT +
            ignored_ratio * 100 * self.IGNORED_WEIGHT +
            severity_fatigue * self.SEVERITY_WEIGHT
        )

        severity_weighted_fatigue = (
            response_fatigue * 0.5 +
            severity_fatigue * 0.5
        )

        return FatigueResult(
            fatigue_index=round(fatigue_index, 2),
            response_rate=round(response_rate, 4),
            ignored_count=ignored,
            total_alerts=total,
            alert_density=round(actual_density, 2),
            high_severity_ratio=round(high_severity_ratio, 4),
            severity_weighted_fatigue=round(severity_weighted_fatigue, 2),
            details={
                'dept': dept,
                'doctor_count': doctor_count,
                'per_doctor_density': round(per_doctor_density, 2),
                'response_fatigue': round(response_fatigue, 2),
                'density_fatigue': round(density_fatigue, 2),
                'ignored_ratio': round(ignored_ratio, 4),
                'severity_fatigue': round(severity_fatigue, 2),
            }
        )

    def calculate_alert_type_fatigue(
        self,
        alert_type: str,
        expected_response_rate: float = 0.80
    ) -> FatigueResult:
        """
        计算告警类型的疲劳指数

        Args:
            alert_type: 告警类型
            expected_response_rate: 期望响应率（用于评估此类型是否被忽视）

        Returns:
            FatigueResult对象
        """
        stats = self._alert_type_stats.get(alert_type)

        if stats is None or stats['total'] == 0:
            return FatigueResult(
                fatigue_index=0.0,
                response_rate=0.0,
                ignored_count=0,
                total_alerts=0,
                alert_density=0.0,
                high_severity_ratio=0.0,
                severity_weighted_fatigue=0.0,
                details={'reason': '无告警数据'}
            )

        total = stats['total']
        responded = stats['responded']
        ignored = stats['ignored']
        high_sev = stats['high_severity']

        # 响应率
        response_rate = responded / total if total > 0 else 0.0

        # 密度标准化（相对于系统平均）
        time_hours = self._time_range_hours
        alert_density = total / time_hours if time_hours > 0 else 0.0
        system_total = sum(s['total'] for s in self._alert_type_stats.values())
        density_ratio = (total / system_total) if system_total > 0 else 0.0

        # 高危告警占比
        high_severity_ratio = high_sev / total if total > 0 else 0.0

        # 与期望响应率的差距
        response_gap = max(0, expected_response_rate - response_rate)

        # 各维度疲劳贡献
        response_fatigue = (1 - response_rate) * 100
        density_fatigue = density_ratio * 100
        ignored_ratio = ignored / total if total > 0 else 0.0
        severity_fatigue = high_severity_ratio * 100

        # 加权疲劳指数（针对告警类型的特殊性调整权重）
        fatigue_index = (
            response_fatigue * 0.45 +
            density_fatigue * 0.15 +
            ignored_ratio * 100 * 0.25 +
            severity_fatigue * 0.15
        )

        severity_weighted_fatigue = (
            response_fatigue * 0.4 +
            response_gap * 100 * 0.3 +
            severity_fatigue * 0.3
        )

        return FatigueResult(
            fatigue_index=round(fatigue_index, 2),
            response_rate=round(response_rate, 4),
            ignored_count=ignored,
            total_alerts=total,
            alert_density=round(alert_density, 2),
            high_severity_ratio=round(high_severity_ratio, 4),
            severity_weighted_fatigue=round(severity_weighted_fatigue, 2),
            details={
                'alert_type': alert_type,
                'expected_response_rate': expected_response_rate,
                'response_gap': round(response_gap, 4),
                'density_ratio': round(density_ratio, 4),
                'response_fatigue': round(response_fatigue, 2),
                'density_fatigue': round(density_fatigue, 2),
                'ignored_ratio': round(ignored_ratio, 4),
                'severity_fatigue': round(severity_fatigue, 2),
            }
        )

    def get_all_doctor_fatigue(self) -> Dict[str, FatigueResult]:
        """获取所有医生的疲劳指数"""
        return {
            doctor_id: self.calculate_doctor_fatigue(doctor_id)
            for doctor_id in self._doctor_stats.keys()
        }

    def get_all_dept_fatigue(self) -> Dict[str, FatigueResult]:
        """获取所有科室的疲劳指数"""
        return {
            dept: self.calculate_dept_fatigue(dept)
            for dept in self._dept_stats.keys()
        }

    def get_all_alert_type_fatigue(self) -> Dict[str, FatigueResult]:
        """获取所有告警类型的疲劳指数"""
        return {
            alert_type: self.calculate_alert_type_fatigue(alert_type)
            for alert_type in self._alert_type_stats.keys()
        }

    def get_top_fatigue_doctors(self, top_k: int = 10) -> List[Tuple[str, FatigueResult]]:
        """
        获取疲劳指数最高的医生

        Args:
            top_k: 返回前k个

        Returns:
            (医生ID, FatigueResult)列表，按疲劳指数降序
        """
        all_fatigue = self.get_all_doctor_fatigue()
        sorted_doctors = sorted(
            all_fatigue.items(),
            key=lambda x: x[1].fatigue_index,
            reverse=True
        )
        return sorted_doctors[:top_k]

    def get_top_fatigue_depts(self, top_k: int = 5) -> List[Tuple[str, FatigueResult]]:
        """
        获取疲劳指数最高的科室

        Args:
            top_k: 返回前k个

        Returns:
            (科室, FatigueResult)列表，按疲劳指数降序
        """
        all_fatigue = self.get_all_dept_fatigue()
        sorted_depts = sorted(
            all_fatigue.items(),
            key=lambda x: x[1].fatigue_index,
            reverse=True
        )
        return sorted_depts[:top_k]

    def get_top_fatigue_alert_types(self, top_k: int = 5) -> List[Tuple[str, FatigueResult]]:
        """
        获取疲劳指数最高的告警类型

        Args:
            top_k: 返回前k个

        Returns:
            (告警类型, FatigueResult)列表，按疲劳指数降序
        """
        all_fatigue = self.get_all_alert_type_fatigue()
        sorted_types = sorted(
            all_fatigue.items(),
            key=lambda x: x[1].fatigue_index,
            reverse=True
        )
        return sorted_types[:top_k]

    def get_summary(self) -> Dict:
        """
        获取疲劳指数汇总信息

        Returns:
            包含各维度汇总的字典
        """
        doctor_fatigue = self.get_all_doctor_fatigue()
        dept_fatigue = self.get_all_dept_fatigue()
        type_fatigue = self.get_all_alert_type_fatigue()

        if not doctor_fatigue:
            return {
                'total_alerts': len(self._logs),
                'total_doctors': 0,
                'total_depts': 0,
                'total_alert_types': 0,
                'avg_doctor_fatigue': 0.0,
                'avg_dept_fatigue': 0.0,
                'avg_alert_type_fatigue': 0.0,
            }

        doctor_fatigues = [f.fatigue_index for f in doctor_fatigue.values()]
        dept_fatigues = [f.fatigue_index for f in dept_fatigue.values()]
        type_fatigues = [f.fatigue_index for f in type_fatigue.values()]

        return {
            'total_alerts': len(self._logs),
            'total_doctors': len(doctor_fatigue),
            'total_depts': len(dept_fatigue),
            'total_alert_types': len(type_fatigue),
            'avg_doctor_fatigue': round(sum(doctor_fatigues) / len(doctor_fatigues), 2) if doctor_fatigues else 0.0,
            'avg_dept_fatigue': round(sum(dept_fatigues) / len(dept_fatigues), 2) if dept_fatigues else 0.0,
            'avg_alert_type_fatigue': round(sum(type_fatigues) / len(type_fatigues), 2) if type_fatigues else 0.0,
            'max_doctor_fatigue': max(doctor_fatigues) if doctor_fatigues else 0.0,
            'max_dept_fatigue': max(dept_fatigues) if dept_fatigues else 0.0,
            'max_alert_type_fatigue': max(type_fatigues) if type_fatigues else 0.0,
        }