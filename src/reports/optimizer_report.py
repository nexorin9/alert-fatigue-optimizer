"""
阈值优化建议生成器 - 综合贝叶斯分析和聚类结果，生成针对每个医生和告警类型的阈值调整建议
"""
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from src.models import AlertLogEntry, DoctorProfile, ThresholdRecommendation
from src.profiler import DoctorProfileBuilder
from src.clusterer import DoctorClusterer
from src.bayesian_optimizer import ThresholdOptimizer
from src.config import ALERT_TYPES, ALERT_SEVERITY


@dataclass
class DoctorThresholdRecommendation:
    """医生阈值建议"""
    doctor_id: str
    dept: str
    alert_type: str
    current_threshold: float
    recommended_threshold: float
    threshold_lower_ci: float
    threshold_upper_ci: float
    confidence: float
    reasoning: str
    expected_improvement: float
    severity: int
    cluster_id: Optional[int] = None
    similar_doctors_avg_threshold: Optional[float] = None


@dataclass
class DeptThresholdRecommendation:
    """科室阈值建议"""
    dept: str
    alert_type: str
    n_doctors: int
    avg_current_threshold: float
    avg_recommended_threshold: float
    avg_confidence: float
    reasoning: str
    priority: str  # "high", "medium", "low"


@dataclass
class SystemThresholdRecommendation:
    """系统全局阈值建议"""
    alert_type: str
    severity: int
    current_overall_rate: float
    recommended_threshold: float
    confidence: float
    reasoning: str
    affected_doctors_count: int
    priority: str


class OptimizerReportGenerator:
    """
    阈值优化建议生成器

    综合贝叶斯分析和聚类结果，为每个医生、科室和系统生成阈值调整建议
    """

    def __init__(
        self,
        alert_logs: List[AlertLogEntry],
        profiles: Dict[str, DoctorProfile],
        optimizer: ThresholdOptimizer,
        clusterer: Optional[DoctorClusterer] = None
    ):
        """
        初始化阈值优化建议生成器

        Args:
            alert_logs: 告警日志列表
            profiles: 医生画像字典
            optimizer: 阈值优化器
            clusterer: 医生聚类器（可选）
        """
        self.alert_logs = alert_logs
        self.profiles = profiles
        self.optimizer = optimizer
        self.clusterer = clusterer

        # 预计算统计数据
        self._dept_profiles: Dict[str, List[str]] = {}  # dept -> [doctor_ids]
        self._alert_type_stats: Dict[str, Dict] = {}  # alert_type -> stats
        self._calculate_stats()

    def _calculate_stats(self):
        """预计算统计数据"""
        # 按科室分组医生
        for doctor_id, profile in self.profiles.items():
            if profile.dept not in self._dept_profiles:
                self._dept_profiles[profile.dept] = []
            self._dept_profiles[profile.dept].append(doctor_id)

        # 按告警类型统计
        at_data: Dict[str, Dict] = {at: {'total': 0, 'responded': 0} for at in ALERT_TYPES}
        for alert in self.alert_logs:
            if alert.alert_type in at_data:
                at_data[alert.alert_type]['total'] += 1
                at_data[alert.alert_type]['responded'] += 1 if alert.responded else 0

        for at, stats in at_data.items():
            if stats['total'] > 0:
                stats['response_rate'] = stats['responded'] / stats['total']
            else:
                stats['response_rate'] = 0.0
        self._alert_type_stats = at_data

    def generate_threshold_recommendations(
        self,
        doctor_id: str
    ) -> List[DoctorThresholdRecommendation]:
        """
        生成指定医生的阈值建议列表

        Args:
            doctor_id: 医生工号

        Returns:
            医生阈值建议列表
        """
        profile = self.profiles.get(doctor_id)
        if not profile:
            return []

        recommendations = []
        alert_types = list(profile.alert_type_count.keys())

        # 获取聚类信息（如果可用）
        cluster_id = None
        similar_doctors_thresholds: Dict[str, float] = {}
        if self.clusterer:
            try:
                cluster_id = self.clusterer.predict(doctor_id)
                similar = self.clusterer.find_similar_doctors(doctor_id, top_k=5)
                for sim_id, _ in similar:
                    for at in alert_types:
                        rec = self.optimizer.get_threshold_recommendation(sim_id, at)
                        if sim_id not in similar_doctors_thresholds:
                            similar_doctors_thresholds[sim_id] = rec['recommended_threshold']
            except Exception:
                pass

        for alert_type in alert_types:
            rec = self.optimizer.get_threshold_recommendation(doctor_id, alert_type)

            # 计算相似医生的平均阈值
            similar_avg = None
            if similar_doctors_thresholds:
                similar_avg = sum(similar_doctors_thresholds.values()) / len(similar_doctors_thresholds)

            # 获取严重程度
            severity = ALERT_SEVERITY.get(alert_type, 2)

            # 生成详细的建议理由
            reasoning = self._generate_doctor_reasoning(
                doctor_id, alert_type, rec, profile, severity
            )

            recommendation = DoctorThresholdRecommendation(
                doctor_id=doctor_id,
                dept=profile.dept,
                alert_type=alert_type,
                current_threshold=rec['recommended_threshold'],
                recommended_threshold=rec['recommended_threshold'],
                threshold_lower_ci=rec.get('threshold_lower_ci', 0),
                threshold_upper_ci=rec.get('threshold_upper_ci', 0),
                confidence=rec.get('confidence', 0),
                reasoning=reasoning,
                expected_improvement=rec.get('expected_improvement', 0),
                severity=severity,
                cluster_id=cluster_id,
                similar_doctors_avg_threshold=similar_avg
            )
            recommendations.append(recommendation)

        # 按严重程度和置信度排序
        recommendations.sort(key=lambda x: (-x.severity, -x.confidence))
        return recommendations

    def _generate_doctor_reasoning(
        self,
        doctor_id: str,
        alert_type: str,
        rec: Dict,
        profile: DoctorProfile,
        severity: int
    ) -> str:
        """生成医生阈值建议的理由"""
        responses = rec.get('responses', 0)
        non_responses = rec.get('non_responses', 0)
        total = responses + non_responses
        confidence = rec.get('confidence', 0)
        recommended = rec.get('recommended_threshold', 0.5)
        response_rate = responses / total if total > 0 else 0

        parts = []

        # 数据充分性说明
        if total < 5:
            parts.append(f"历史数据较少({total}条)，建议采用保守阈值")
        elif total < 20:
            parts.append(f"有{total}条历史数据，置信度{confidence:.0%}")
        else:
            parts.append(f"数据充分({total}条)，置信度较高")

        # 响应行为分析
        if response_rate > 0.8:
            parts.append("该医生对此类告警响应积极")
        elif response_rate > 0.5:
            parts.append("响应率中等")
        elif response_rate > 0.2:
            parts.append("存在一定忽略现象")
        else:
            parts.append("忽略率较高，需重点关注")

        # 严重程度说明
        if severity >= 4:
            parts.append(f"{alert_type}严重程度高，建议保持较高灵敏度")
        elif severity <= 2:
            parts.append(f"{alert_type}严重程度较低，可适当放宽阈值")
        else:
            parts.append(f"{alert_type}严重程度中等")

        # 建议阈值
        parts.append(f"建议阈值: {recommended:.2f}")

        return "; ".join(parts)

    def generate_dept_recommendations(
        self,
        dept: str
    ) -> List[DeptThresholdRecommendation]:
        """
        生成指定科室的阈值建议

        Args:
            dept: 科室名称

        Returns:
            科室阈值建议列表
        """
        if dept not in self._dept_profiles:
            return []

        doctor_ids = self._dept_profiles[dept]
        if not doctor_ids:
            return []

        # 收集该科室所有医生-告警类型组合的数据
        dept_alert_types: Dict[str, List[Tuple[str, Dict]]] = {}
        for doctor_id in doctor_ids:
            profile = self.profiles.get(doctor_id)
            if not profile:
                continue
            for at in profile.alert_type_count.keys():
                if at not in dept_alert_types:
                    dept_alert_types[at] = []
                rec = self.optimizer.get_threshold_recommendation(doctor_id, at)
                dept_alert_types[at].append((doctor_id, rec))

        recommendations = []
        for alert_type, doctor_recs in dept_alert_types.items():
            if not doctor_recs:
                continue

            # 计算平均值
            avg_current = sum(r[1]['recommended_threshold'] for r in doctor_recs) / len(doctor_recs)
            avg_confidence = sum(r[1].get('confidence', 0) for r in doctor_recs) / len(doctor_recs)
            avg_responses = sum(r[1].get('responses', 0) for r in doctor_recs)
            total_non_responses = sum(r[1].get('non_responses', 0) for r in doctor_recs)

            # 确定优先级
            response_rate = avg_responses / (avg_responses + total_non_responses) if (avg_responses + total_non_responses) > 0 else 0
            severity = ALERT_SEVERITY.get(alert_type, 2)
            priority = self._calculate_priority(response_rate, severity)

            # 生成建议
            reasoning = self._generate_dept_reasoning(
                dept, alert_type, avg_current, response_rate, len(doctor_recs)
            )

            recommendation = DeptThresholdRecommendation(
                dept=dept,
                alert_type=alert_type,
                n_doctors=len(doctor_recs),
                avg_current_threshold=avg_current,
                avg_recommended_threshold=avg_current,
                avg_confidence=avg_confidence,
                reasoning=reasoning,
                priority=priority
            )
            recommendations.append(recommendation)

        # 按优先级排序
        priority_order = {"high": 0, "medium": 1, "low": 2}
        recommendations.sort(key=lambda x: priority_order[x.priority])
        return recommendations

    def _generate_dept_reasoning(
        self,
        dept: str,
        alert_type: str,
        avg_threshold: float,
        response_rate: float,
        n_doctors: int
    ) -> str:
        """生成科室阈值建议的理由"""
        parts = []

        parts.append(f"科室: {dept}")

        if response_rate < 0.3:
            parts.append(f"该科室整体响应率较低({response_rate:.1%})")
        elif response_rate < 0.5:
            parts.append(f"该科室响应率有提升空间({response_rate:.1%})")
        else:
            parts.append(f"该科室响应率基本正常({response_rate:.1%})")

        if n_doctors > 3:
            parts.append(f"涉及{n_doctors}名医生的数据")
        else:
            parts.append(f"涉及{n_doctors}名医生")

        if avg_threshold < 0.3:
            parts.append("建议适当提高阈值以减少低优先级告警")
        elif avg_threshold > 0.7:
            parts.append("建议降低阈值以提高告警灵敏度")

        return "; ".join(parts)

    def generate_system_recommendations(self) -> List[SystemThresholdRecommendation]:
        """
        生成系统全局阈值建议

        Returns:
            系统阈值建议列表
        """
        recommendations = []

        for alert_type in ALERT_TYPES:
            stats = self._alert_type_stats.get(alert_type, {})
            total = stats.get('total', 0)
            response_rate = stats.get('response_rate', 0)

            if total == 0:
                continue

            severity = ALERT_SEVERITY.get(alert_type, 2)

            # 统计有多少医生受此影响
            affected_doctors = set()
            for alert in self.alert_logs:
                if alert.alert_type == alert_type:
                    affected_doctors.add(alert.doctor_id)

            # 计算推荐阈值
            if response_rate < 0.3:
                # 低响应率：建议提高灵敏度
                recommended_threshold = max(0.1, 0.3 + (0.3 - response_rate) * 0.5)
            elif response_rate > 0.7:
                # 高响应率：可以适当放宽
                recommended_threshold = min(0.9, 0.7 + (response_rate - 0.5) * 0.3)
            else:
                recommended_threshold = 0.5

            confidence = min(0.9, total / 1000)  # 数据量越大置信度越高
            priority = self._calculate_priority(response_rate, severity)

            # 生成理由
            reasoning = self._generate_system_reasoning(
                alert_type, response_rate, severity, total
            )

            recommendation = SystemThresholdRecommendation(
                alert_type=alert_type,
                severity=severity,
                current_overall_rate=response_rate,
                recommended_threshold=recommended_threshold,
                confidence=confidence,
                reasoning=reasoning,
                affected_doctors_count=len(affected_doctors),
                priority=priority
            )
            recommendations.append(recommendation)

        # 按优先级排序
        priority_order = {"high": 0, "medium": 1, "low": 2}
        recommendations.sort(key=lambda x: priority_order[x.priority])
        return recommendations

    def _generate_system_reasoning(
        self,
        alert_type: str,
        response_rate: float,
        severity: int,
        total: int
    ) -> str:
        """生成系统阈值建议的理由"""
        parts = []

        # 响应率分析
        if response_rate < 0.3:
            parts.append(f"{alert_type}整体响应率偏低")
        elif response_rate < 0.5:
            parts.append(f"{alert_type}响应率有提升空间")
        elif response_rate < 0.7:
            parts.append(f"{alert_type}响应率基本正常")
        else:
            parts.append(f"{alert_type}响应率良好")

        # 严重程度说明
        if severity >= 4:
            parts.append("严重程度高，需保持高灵敏度")
        elif severity <= 2:
            parts.append("严重程度较低，可适当放宽")

        # 数据量说明
        if total > 500:
            parts.append(f"数据量充足({total}条)")
        elif total > 100:
            parts.append(f"数据量一般({total}条)")
        else:
            parts.append(f"数据量较少({total}条)")

        return "; ".join(parts)

    def _calculate_priority(
        self,
        response_rate: float,
        severity: int
    ) -> str:
        """
        计算优先级

        Args:
            response_rate: 响应率
            severity: 严重程度 (1-5)

        Returns:
            优先级 "high", "medium", "low"
        """
        # 高优先级：低响应率 + 高严重程度
        if response_rate < 0.3 and severity >= 4:
            return "high"
        # 低优先级：高响应率 + 低严重程度
        if response_rate > 0.7 and severity <= 2:
            return "low"
        return "medium"

    def generate_formatted_doctor_report(
        self,
        doctor_id: str,
        max_alert_types: int = 5
    ) -> str:
        """
        生成格式化的医生阈值建议报告

        Args:
            doctor_id: 医生工号
            max_alert_types: 最多显示的告警类型数

        Returns:
            格式化的文本报告
        """
        profile = self.profiles.get(doctor_id)
        if not profile:
            return f"未找到医生: {doctor_id}"

        recommendations = self.generate_threshold_recommendations(doctor_id)
        if not recommendations:
            return f"医生 {doctor_id} 暂无阈值建议"

        lines = []
        lines.append("=" * 80)
        lines.append(f"医生阈值优化建议报告 - {doctor_id}")
        lines.append("=" * 80)
        lines.append(f"科室: {profile.dept}")
        lines.append(f"总告警数: {profile.total_alerts}")
        lines.append(f"总体响应率: {profile.overall_response_rate:.1%}")

        if recommendations and recommendations[0].cluster_id is not None:
            lines.append(f"聚类ID: {recommendations[0].cluster_id}")

        lines.append("")
        lines.append("【阈值优化建议】")

        for i, rec in enumerate(recommendations[:max_alert_types], 1):
            lines.append(f"\n{i}. {rec.alert_type}")
            lines.append(f"   推荐阈值: {rec.recommended_threshold:.2f} "
                        f"(95% CI: {rec.threshold_lower_ci:.2f} - {rec.threshold_upper_ci:.2f})")
            lines.append(f"   置信度: {rec.confidence:.0%}")
            lines.append(f"   预期改善: {rec.expected_improvement:.1%}")
            lines.append(f"   理由: {rec.reasoning}")

            if rec.similar_doctors_avg_threshold is not None:
                lines.append(f"   相似医生平均阈值: {rec.similar_doctors_avg_threshold:.2f}")

        lines.append("")
        lines.append("=" * 80)

        return "\n".join(lines)

    def generate_formatted_dept_report(self, dept: str) -> str:
        """
        生成格式化的科室阈值建议报告

        Args:
            dept: 科室名称

        Returns:
            格式化的文本报告
        """
        recommendations = self.generate_dept_recommendations(dept)
        if not recommendations:
            return f"科室 {dept} 暂无阈值建议"

        lines = []
        lines.append("=" * 80)
        lines.append(f"科室阈值优化建议报告 - {dept}")
        lines.append("=" * 80)

        # 按优先级分组
        high_priority = [r for r in recommendations if r.priority == "high"]
        medium_priority = [r for r in recommendations if r.priority == "medium"]
        low_priority = [r for r in recommendations if r.priority == "low"]

        if high_priority:
            lines.append("\n【高优先级】")
            for rec in high_priority:
                lines.append(f"  - {rec.alert_type}: 推荐阈值 {rec.avg_recommended_threshold:.2f}")
                lines.append(f"    {rec.reasoning}")

        if medium_priority:
            lines.append("\n【中优先级】")
            for rec in medium_priority:
                lines.append(f"  - {rec.alert_type}: 推荐阈值 {rec.avg_recommended_threshold:.2f}")
                lines.append(f"    {rec.reasoning}")

        if low_priority:
            lines.append("\n【低优先级】")
            for rec in low_priority:
                lines.append(f"  - {rec.alert_type}: 推荐阈值 {rec.avg_recommended_threshold:.2f}")
                lines.append(f"    {rec.reasoning}")

        lines.append("")
        lines.append("=" * 80)

        return "\n".join(lines)

    def generate_formatted_system_report(self) -> str:
        """
        生成格式化的系统阈值建议报告

        Returns:
            格式化的文本报告
        """
        recommendations = self.generate_system_recommendations()
        if not recommendations:
            return "暂无系统阈值建议"

        lines = []
        lines.append("=" * 80)
        lines.append("系统阈值优化建议报告")
        lines.append("=" * 80)

        for rec in recommendations:
            priority_tag = {
                "high": "[高优先级]",
                "medium": "[中优先级]",
                "low": "[低优先级]"
            }.get(rec.priority, "")

            lines.append(f"\n{priority_tag} {rec.alert_type}")
            lines.append(f"  当前响应率: {rec.current_overall_rate:.1%}")
            lines.append(f"  推荐阈值: {rec.recommended_threshold:.2f}")
            lines.append(f"  置信度: {rec.confidence:.0%}")
            lines.append(f"  影响医生数: {rec.affected_doctors_count}")
            lines.append(f"  理由: {rec.reasoning}")

        lines.append("")
        lines.append("=" * 80)

        return "\n".join(lines)