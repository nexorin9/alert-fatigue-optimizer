"""
医生响应率画像模块 - 计算医生的告警响应行为特征
"""
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

from src.models import AlertLogEntry, DoctorProfile


class DoctorProfileBuilder:
    """
    医生画像构建器
    基于告警日志计算每个医生的响应率画像
    """

    def __init__(self, alert_logs: Optional[List[AlertLogEntry]] = None):
        """
        初始化医生画像构建器

        Args:
            alert_logs: 告警日志列表（可选，可以后续通过 add_logs 添加）
        """
        self._profiles: Dict[str, DoctorProfile] = {}
        self._alert_logs: List[AlertLogEntry] = []
        if alert_logs:
            self.add_logs(alert_logs)

    def add_logs(self, alert_logs: List[AlertLogEntry]) -> 'DoctorProfileBuilder':
        """
        添加告警日志并更新医生画像

        Args:
            alert_logs: 告警日志列表

        Returns:
            self（支持链式调用）
        """
        self._alert_logs.extend(alert_logs)
        for alert in alert_logs:
            self._get_or_create_profile(alert.doctor_id, alert.dept).add_alert(alert)
        return self

    def _get_or_create_profile(self, doctor_id: str, dept: str) -> DoctorProfile:
        """获取或创建医生画像"""
        if doctor_id not in self._profiles:
            self._profiles[doctor_id] = DoctorProfile(
                doctor_id=doctor_id,
                dept=dept
            )
        return self._profiles[doctor_id]

    def build_profiles(self) -> Dict[str, DoctorProfile]:
        """
        构建所有医生画像（计算最终统计）

        Returns:
            医生ID到医生画像的映射
        """
        # Finalize stats for all profiles
        for profile in self._profiles.values():
            profile.finalize_stats()
        return self._profiles

    def get_profile(self, doctor_id: str) -> Optional[DoctorProfile]:
        """
        获取指定医生的画像

        Args:
            doctor_id: 医生工号

        Returns:
            医生画像，若不存在返回None
        """
        profile = self._profiles.get(doctor_id)
        if profile and profile.total_alerts > 0:
            profile.finalize_stats()
        return profile

    def calculate_response_rate(
        self,
        doctor_id: str,
        alert_type: Optional[str] = None
    ) -> float:
        """
        计算医生的响应率

        Args:
            doctor_id: 医生工号
            alert_type: 告警类型（可选，若不指定则返回总体响应率）

        Returns:
            响应率（0.0-1.0），若医生不存在或无数据返回0.0
        """
        profile = self.get_profile(doctor_id)
        if not profile or profile.total_alerts == 0:
            return 0.0

        if alert_type is None:
            return profile.overall_response_rate

        return profile.alert_type_response_rate.get(alert_type, 0.0)

    def calculate_response_rate_by_hour(self, doctor_id: str) -> Dict[int, float]:
        """
        计算医生各时段的响应率

        Args:
            doctor_id: 医生工号

        Returns:
            小时(0-23)到响应率的映射，无数据的时段为0.0
        """
        profile = self.get_profile(doctor_id)
        if not profile:
            return {hour: 0.0 for hour in range(24)}

        # Fill in missing hours with 0.0
        result = {hour: 0.0 for hour in range(24)}
        result.update(profile.hourly_response_rate)
        return result

    def calculate_response_rate_by_dayofweek(self, doctor_id: str) -> Dict[int, float]:
        """
        计算医生各星期的响应率

        Args:
            doctor_id: 医生工号

        Returns:
            星期(0=周一到6=周日)到响应率的映射
        """
        profile = self.get_profile(doctor_id)
        if not profile:
            return {day: 0.0 for day in range(7)}

        result = {day: 0.0 for day in range(7)}
        result.update(profile.dayofweek_response_rate)
        return result

    def get_all_doctor_ids(self) -> List[str]:
        """获取所有医生ID列表"""
        return list(self._profiles.keys())

    def get_department_doctors(self, dept: str) -> List[str]:
        """
        获取指定科室的所有医生ID

        Args:
            dept: 科室名称

        Returns:
            医生ID列表
        """
        return [
            doctor_id for doctor_id, profile in self._profiles.items()
            if profile.dept == dept
        ]

    def get_overall_stats(self) -> Dict:
        """
        获取整体统计信息

        Returns:
            包含总体统计的字典
        """
        if not self._profiles:
            return {
                'total_doctors': 0,
                'total_alerts': 0,
                'overall_response_rate': 0.0,
                'by_dept': {},
            }

        total_alerts = sum(p.total_alerts for p in self._profiles.values())
        total_responded = sum(p.responded_count for p in self._profiles.values())

        by_dept: Dict[str, Dict] = defaultdict(lambda: {'doctors': 0, 'alerts': 0, 'responded': 0})
        for profile in self._profiles.values():
            dept = profile.dept
            by_dept[dept]['doctors'] += 1
            by_dept[dept]['alerts'] += profile.total_alerts
            by_dept[dept]['responded'] += profile.responded_count

        # Calculate dept-level response rates
        for dept in by_dept:
            stats = by_dept[dept]
            if stats['alerts'] > 0:
                stats['response_rate'] = stats['responded'] / stats['alerts']
            else:
                stats['response_rate'] = 0.0

        return {
            'total_doctors': len(self._profiles),
            'total_alerts': total_alerts,
            'overall_response_rate': total_responded / total_alerts if total_alerts > 0 else 0.0,
            'by_dept': dict(by_dept),
        }

    def get_alert_type_stats(self) -> Dict[str, Dict]:
        """
        获取各告警类型的统计信息

        Returns:
            告警类型到统计信息的映射
        """
        stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {'total': 0, 'responded': 0})

        for alert in self._alert_logs:
            stats[alert.alert_type]['total'] += 1
            if alert.responded:
                stats[alert.alert_type]['responded'] += 1

        # Calculate response rates
        result = {}
        for alert_type, s in stats.items():
            result[alert_type] = {
                'total': s['total'],
                'responded': s['responded'],
                'response_rate': s['responded'] / s['total'] if s['total'] > 0 else 0.0,
            }

        return result
