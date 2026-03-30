"""
CLI文本报告生成器 - 将分析结果输出为格式化文本报告（ASCII表格）
支持医生视角和科室视角
"""
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from src.models import AlertLogEntry, DoctorProfile
from src.profiler import DoctorProfileBuilder
from src.ranker import AlertTypeRanker
from src.clusterer import DoctorClusterer
from src.bayesian_optimizer import ThresholdOptimizer


class TextReportGenerator:
    """
    文本报告生成器
    将分析结果输出为格式化ASCII文本报告
    """

    # ASCII边框字符
    HORIZONTAL_LINE = "=" * 80
    THIN_LINE = "-" * 80
    VERTICAL = "|"

    # 星期名称映射
    WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    # 时段名称
    HOUR_BIN_NAMES = ["凌晨(0-6)", "早班(6-9)", "上午(9-12)", "午间(12-14)",
                      "下午(14-18)", "晚班(18-22)", "夜间(22-24)"]

    def __init__(
        self,
        alert_logs: List[AlertLogEntry],
        profiles: Dict[str, DoctorProfile],
        ranker: AlertTypeRanker,
        clusterer: Optional[DoctorClusterer] = None,
        optimizer: Optional[ThresholdOptimizer] = None
    ):
        """
        初始化文本报告生成器

        Args:
            alert_logs: 告警日志列表
            profiles: 医生画像字典
            ranker: 告警类型排序器
            clusterer: 医生聚类器（可选）
            optimizer: 阈值优化器（可选）
        """
        self.alert_logs = alert_logs
        self.profiles = profiles
        self.ranker = ranker
        self.clusterer = clusterer
        self.optimizer = optimizer

        # 预先计算统计数据
        self._dept_stats: Dict[str, Dict] = {}
        self._overall_stats: Dict = {}
        self._calculate_stats()

    def _calculate_stats(self):
        """预计算统计数据"""
        # 计算科室统计
        dept_data: Dict[str, Dict] = {}
        for alert in self.alert_logs:
            if alert.dept not in dept_data:
                dept_data[alert.dept] = {'total': 0, 'responded': 0, 'doctors': set()}
            dept_data[alert.dept]['total'] += 1
            dept_data[alert.dept]['responded'] += 1 if alert.responded else 0
            dept_data[alert.dept]['doctors'].add(alert.doctor_id)

        for dept, stats in dept_data.items():
            stats['response_rate'] = stats['responded'] / stats['total'] if stats['total'] > 0 else 0
            stats['n_doctors'] = len(stats['doctors'])
            del stats['doctors']
        self._dept_stats = dept_data

        # 计算整体统计
        total = len(self.alert_logs)
        responded = sum(1 for a in self.alert_logs if a.responded)
        self._overall_stats = {
            'total_alerts': total,
            'total_responded': responded,
            'overall_response_rate': responded / total if total > 0 else 0,
            'n_doctors': len(self.profiles),
            'n_depts': len(dept_data),
        }

    def _format_percentage(self, value: float, width: int = 6) -> str:
        """格式化百分比"""
        return f"{value * 100:>{width - 1}.1f}%"

    def _format_number(self, value: float, width: int = 6) -> str:
        """格式化数字"""
        return f"{value:>{width}}"

    def _truncate(self, text: str, width: int) -> str:
        """截断文本到指定宽度"""
        if len(text) <= width:
            return text
        return text[:width - 2] + ".."

    def generate_doctor_report(self, doctor_id: str) -> str:
        """
        生成指定医生的文本报告

        Args:
            doctor_id: 医生工号

        Returns:
            格式化的文本报告
        """
        profile = self.profiles.get(doctor_id)
        if not profile:
            return f"未找到医生: {doctor_id}"

        lines = []
        lines.append(self.HORIZONTAL_LINE)
        lines.append(f"医生响应率分析报告 - {doctor_id}")
        lines.append(self.HORIZONTAL_LINE)

        # 基本信息
        lines.append(f"\n【基本信息】")
        lines.append(f"  医生工号: {doctor_id}")
        lines.append(f"  所属科室: {profile.dept}")
        lines.append(f"  总告警数: {profile.total_alerts}")
        lines.append(f"  已响应数: {profile.responded_count}")
        lines.append(f"  忽略数:   {profile.ignored_count}")
        lines.append(f"  总体响应率: {self._format_percentage(profile.overall_response_rate)}")

        # 按告警类型统计
        lines.append(f"\n【告警类型响应率】")
        if profile.alert_type_count:
            # 表头
            lines.append(f"  {'告警类型':<20} {'告警数':>6} {'响应率':>8}")
            lines.append(f"  {'-' * 36}")
            for alert_type, count in sorted(
                profile.alert_type_count.items(),
                key=lambda x: x[1],
                reverse=True
            ):
                rate = profile.alert_type_response_rate.get(alert_type, 0)
                lines.append(f"  {self._truncate(alert_type, 20):<20} {count:>6} {self._format_percentage(rate):>8}")
        else:
            lines.append("  无告警数据")

        # 按时段统计
        lines.append(f"\n【时段响应率分布】")
        if profile.hourly_response_rate:
            # 按7个时段分组显示
            hour_bins = [
                (0, 6, "凌晨"),
                (6, 9, "早班"),
                (9, 12, "上午"),
                (12, 14, "午间"),
                (14, 18, "下午"),
                (18, 22, "晚班"),
                (22, 24, "夜间"),
            ]
            lines.append(f"  {'时段':<12} {'响应率':>8} {'时间段':>12}")
            lines.append(f"  {'-' * 34}")
            for start, end, name in hour_bins:
                rates = []
                for hour in range(start, end):
                    if hour in profile.hourly_response_rate:
                        rate = profile.hourly_response_rate[hour]
                        if isinstance(rate, list):
                            # 格式可能是 [responded, total]
                            if len(rate) == 2 and rate[1] > 0:
                                rates.append(rate[0] / rate[1])
                        elif isinstance(rate, (int, float)):
                            rates.append(rate)
                avg_rate = sum(rates) / len(rates) if rates else 0
                lines.append(f"  {name:<12} {self._format_percentage(avg_rate):>8} {start:02d}:00-{end:02d}:00")
        else:
            lines.append("  无时段数据")

        # 按星期统计
        lines.append(f"\n【星期响应率分布】")
        if profile.dayofweek_response_rate:
            lines.append(f"  {'星期':<8} {'响应率':>8}")
            lines.append(f"  {'-' * 18}")
            for day in range(7):
                rate = profile.dayofweek_response_rate.get(day, 0)
                if isinstance(rate, list):
                    rate = rate[0] / rate[1] if rate[1] > 0 else 0
                lines.append(f"  {self.WEEKDAY_NAMES[day]:<8} {self._format_percentage(rate):>8}")
        else:
            lines.append("  无星期数据")

        # 聚类信息
        if self.clusterer:
            try:
                cluster_id = self.clusterer.predict(doctor_id)
                cluster_info = self.clusterer.get_cluster_info(cluster_id)
                similar = self.clusterer.find_similar_doctors(doctor_id, top_k=3)

                lines.append(f"\n【聚类分析】")
                lines.append(f"  聚类ID: {cluster_id}")
                lines.append(f"  聚类平均响应率: {self._format_percentage(cluster_info.avg_response_rate)}")
                lines.append(f"  聚类内医生数: {len(cluster_info.doctor_ids)}")

                if similar:
                    lines.append(f"  相似医生 (Top 3):")
                    for sim_doctor_id, similarity in similar:
                        sim_profile = self.profiles.get(sim_doctor_id)
                        sim_dept = sim_profile.dept if sim_profile else "未知"
                        lines.append(f"    - {sim_doctor_id} ({sim_dept}) 相似度: {similarity:.2%}")
            except Exception:
                pass

        # 阈值优化建议
        if self.optimizer:
            lines.append(f"\n【阈值优化建议】")
            alert_types = list(profile.alert_type_count.keys())
            if alert_types:
                for at in alert_types[:5]:  # 最多显示5个
                    rec = self.optimizer.get_threshold_recommendation(doctor_id, at)
                    lines.append(f"  {self._truncate(at, 16):<16} 当前:{rec.get('recommended_threshold', 0):.2f} "
                                 f"建议:{rec.get('recommended_threshold', 0):.2f} "
                                 f"置信度:{rec.get('confidence', 0):.0%}")

        lines.append(f"\n{self.HORIZONTAL_LINE}")

        return "\n".join(lines)

    def generate_dept_report(self, dept: str) -> str:
        """
        生成指定科室的文本报告

        Args:
            dept: 科室名称

        Returns:
            格式化的文本报告
        """
        if dept not in self._dept_stats:
            return f"未找到科室: {dept}"

        stats = self._dept_stats[dept]

        lines = []
        lines.append(self.HORIZONTAL_LINE)
        lines.append(f"科室告警分析报告 - {dept}")
        lines.append(self.HORIZONTAL_LINE)

        # 基本统计
        lines.append(f"\n【科室整体统计】")
        lines.append(f"  科室名称: {dept}")
        lines.append(f"  医生数量: {stats['n_doctors']}")
        lines.append(f"  总告警数: {stats['total']}")
        lines.append(f"  已响应数: {stats['responded']}")
        lines.append(f"  总体响应率: {self._format_percentage(stats['response_rate'])}")

        # 科室医生列表
        dept_doctors = [(did, p) for did, p in self.profiles.items() if p.dept == dept]
        if dept_doctors:
            lines.append(f"\n【科室医生响应率排名】")
            # 按响应率排序
            sorted_doctors = sorted(dept_doctors, key=lambda x: x[1].overall_response_rate, reverse=True)

            lines.append(f"  {'排名':>4} {'医生工号':<12} {'总告警':>6} {'已响应':>6} {'响应率':>8}")
            lines.append(f"  {'-' * 40}")
            for rank, (doctor_id, profile) in enumerate(sorted_doctors, 1):
                lines.append(f"  {rank:>4} {doctor_id:<12} {profile.total_alerts:>6} "
                             f"{profile.responded_count:>6} {self._format_percentage(profile.overall_response_rate):>8}")

        # 告警类型分布
        dept_alerts = [a for a in self.alert_logs if a.dept == dept]
        at_counts: Dict[str, Dict] = {}
        for alert in dept_alerts:
            if alert.alert_type not in at_counts:
                at_counts[alert.alert_type] = {'total': 0, 'responded': 0}
            at_counts[alert.alert_type]['total'] += 1
            at_counts[alert.alert_type]['responded'] += 1 if alert.responded else 0

        if at_counts:
            lines.append(f"\n【告警类型分布】")
            lines.append(f"  {'告警类型':<20} {'告警数':>6} {'响应率':>8}")
            lines.append(f"  {'-' * 36}")
            for at, counts in sorted(at_counts.items(), key=lambda x: x[1]['total'], reverse=True):
                rate = counts['responded'] / counts['total'] if counts['total'] > 0 else 0
                lines.append(f"  {self._truncate(at, 20):<20} {counts['total']:>6} {self._format_percentage(rate):>8}")

        lines.append(f"\n{self.HORIZONTAL_LINE}")

        return "\n".join(lines)

    def generate_overall_report(self) -> str:
        """
        生成系统整体分析报告

        Returns:
            格式化的文本报告
        """
        lines = []
        lines.append(self.HORIZONTAL_LINE)
        lines.append("HIS告警疲劳分析系统 - 整体分析报告")
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(self.HORIZONTAL_LINE)

        # 整体统计
        lines.append(f"\n【整体统计数据】")
        lines.append(f"  总告警数:     {self._overall_stats['total_alerts']}")
        lines.append(f"  已响应数:     {self._overall_stats['total_responded']}")
        lines.append(f"  总体响应率:   {self._format_percentage(self._overall_stats['overall_response_rate'])}")
        lines.append(f"  监控医生数:   {self._overall_stats['n_doctors']}")
        lines.append(f"  覆盖科室数:   {self._overall_stats['n_depts']}")

        # 科室排名
        lines.append(f"\n【科室响应率排名】")
        if self._dept_stats:
            sorted_depts = sorted(
                self._dept_stats.items(),
                key=lambda x: x[1]['response_rate'],
                reverse=True
            )
            lines.append(f"  {'排名':>4} {'科室':<10} {'告警数':>8} {'响应率':>8}")
            lines.append(f"  {'-' * 34}")
            for rank, (dept, stats) in enumerate(sorted_depts, 1):
                lines.append(f"  {rank:>4} {dept:<10} {stats['total']:>8} {self._format_percentage(stats['response_rate']):>8}")
        else:
            lines.append("  无科室数据")

        # 告警类型优先级排名
        lines.append(f"\n【告警类型优先级排名】")
        rankings = self.ranker.get_overall_ranking()
        if rankings:
            lines.append(f"  {'排名':>4} {'告警类型':<16} {'告警数':>6} {'响应率':>8} {'优先级':>6}")
            lines.append(f"  {'-' * 44}")
            for r in rankings:
                lines.append(f"  {r.rank:>4} {self._truncate(r.alert_type, 16):<16} "
                             f"{r.total_count:>6} {self._format_percentage(r.response_rate):>8} {r.priority_score:>6.2f}")
        else:
            lines.append("  无告警类型数据")

        # 高优先级（低响应率）告警类型
        top_neglected = self.ranker.get_top_neglected(n=3)
        if top_neglected:
            lines.append(f"\n【最被忽略的告警类型 (Top 3)】")
            for r in top_neglected:
                lines.append(f"  - {r.alert_type}: 响应率 {self._format_percentage(r.response_rate)}, "
                             f"忽略数 {r.ignored_count}, 优先级得分 {r.priority_score:.2f}")

        # 聚类分析摘要
        if self.clusterer:
            try:
                cluster_summary = self.clusterer.get_cluster_summary()
                lines.append(f"\n【医生聚类分析摘要】")
                lines.append(f"  聚类数量: {cluster_summary['n_clusters']}")
                lines.append(f"  医生总数: {cluster_summary['n_doctors']}")
                lines.append(f"\n  {'聚类ID':>6} {'医生数':>6} {'平均响应率':>10}")
                lines.append(f"  {'-' * 26}")
                for c in sorted(cluster_summary['clusters'], key=lambda x: x['cluster_id']):
                    lines.append(f"  {c['cluster_id']:>6} {c['n_members']:>6} {self._format_percentage(c['avg_response_rate']):>10}")
            except Exception:
                pass

        # 系统建议
        lines.append(f"\n【系统优化建议】")

        # 基于响应率的建议
        low_rate_threshold = 0.5
        high_rate_threshold = 0.8

        low_response_depts = [
            (dept, stats) for dept, stats in self._dept_stats.items()
            if stats['response_rate'] < low_rate_threshold
        ]
        if low_response_depts:
            lines.append(f"  1. 重点关注响应率低于 {int(low_rate_threshold * 100)}% 的科室:")
            for dept, stats in sorted(low_response_depts, key=lambda x: x[1]['response_rate']):
                lines.append(f"     - {dept}: {self._format_percentage(stats['response_rate'])}")

        high_response_depts = [
            (dept, stats) for dept, stats in self._dept_stats.items()
            if stats['response_rate'] > high_rate_threshold
        ]
        if high_response_depts:
            lines.append(f"  2. 响应率优秀的科室 (可借鉴经验):")
            for dept, stats in sorted(high_response_depts, key=lambda x: x[1]['response_rate'], reverse=True)[:3]:
                lines.append(f"     - {dept}: {self._format_percentage(stats['response_rate'])}")

        # 基于告警类型的建议
        if top_neglected:
            lines.append(f"  3. 告警类型优化建议:")
            for r in top_neglected:
                if r.response_rate < 0.5:
                    lines.append(f"     - {r.alert_type}: 当前响应率较低，建议优化告警触发条件或增加提醒")

        lines.append(f"\n{self.HORIZONTAL_LINE}")

        return "\n".join(lines)

    def generate_summary_table(self) -> str:
        """
        生成汇总表格（紧凑格式）

        Returns:
            格式化的汇总表格
        """
        lines = []
        lines.append(self.HORIZONTAL_LINE)
        lines.append("告警响应率汇总表")
        lines.append(self.HORIZONTAL_LINE)

        # 表头
        header = f"  {'科室':<8}"
        for i in range(min(8, len(self.ranker.get_all_alert_types()))):
            header += f" {'类型' + str(i+1):<10}"
        header += f" {'平均':>6}"
        lines.append(header)
        lines.append(self.THIN_LINE)

        # 科室数据
        for dept in sorted(self._dept_stats.keys()):
            stats = self._dept_stats[dept]
            row = f"  {dept:<8}"

            # 获取该科室各告警类型的响应率
            dept_alerts = [a for a in self.alert_logs if a.dept == dept]
            at_rates = {}
            for alert in dept_alerts:
                if alert.alert_type not in at_rates:
                    at_rates[alert.alert_type] = {'total': 0, 'responded': 0}
                at_rates[alert.alert_type]['total'] += 1
                at_rates[alert.alert_type]['responded'] += 1 if alert.responded else 0

            for at in list(at_rates.keys())[:8]:
                rate = at_rates[at]['responded'] / at_rates[at]['total'] if at_rates[at]['total'] > 0 else 0
                row += f" {self._format_percentage(rate):>10}"
            row += f" {self._format_percentage(stats['response_rate']):>6}"
            lines.append(row)

        lines.append(self.HORIZONTAL_LINE)

        return "\n".join(lines)
