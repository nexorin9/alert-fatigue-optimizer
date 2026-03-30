"""
告警类型优先级排序模块测试
"""
import pytest
from datetime import datetime
from src.models import AlertLogEntry
from src.ranker import AlertTypeRanker, AlertTypeRanking


def make_alert(
    alert_type: str = "critical_lab",
    responded: bool = True,
    severity: int = 2,
) -> AlertLogEntry:
    """创建测试用告警记录"""
    return AlertLogEntry(
        alert_id=f"alert_{alert_type}_{responded}_{severity}",
        alert_type=alert_type,
        doctor_id="D001",
        dept="内科",
        timestamp=datetime(2026, 3, 30, 10, 0, 0),
        responded=responded,
        response_time=30.0 if responded else None,
        severity=severity,
    )


class TestAlertTypeRanker:
    """AlertTypeRanker 测试类"""

    def test_init_empty(self):
        """测试空初始化"""
        ranker = AlertTypeRanker()
        assert ranker.get_all_alert_types() == []
        assert ranker.get_stats_summary()['total_alert_types'] == 0

    def test_add_single_alert_type(self):
        """测试单类型单条告警"""
        ranker = AlertTypeRanker()
        alerts = [make_alert(alert_type="critical_lab", responded=True, severity=4)]
        ranker.add_logs(alerts)

        stats = ranker.get_alert_type_stats("critical_lab")
        assert stats is not None
        assert stats['total_count'] == 1
        assert stats['responded_count'] == 1
        assert stats['ignored_count'] == 0
        assert stats['response_rate'] == 1.0
        assert stats['avg_severity'] == 4.0

    def test_response_rate_calculation(self):
        """测试响应率计算"""
        ranker = AlertTypeRanker()
        alerts = [
            make_alert(alert_type="drug_interaction", responded=True),
            make_alert(alert_type="drug_interaction", responded=True),
            make_alert(alert_type="drug_interaction", responded=False),
            make_alert(alert_type="drug_interaction", responded=False),
        ]
        ranker.add_logs(alerts)

        stats = ranker.get_alert_type_stats("drug_interaction")
        assert stats['response_rate'] == 0.5
        assert stats['responded_count'] == 2
        assert stats['ignored_count'] == 2

    def test_priority_score_low_response_high_severity(self):
        """测试低响应率高严重程度的优先级"""
        ranker = AlertTypeRanker()
        # 低响应率 + 高严重程度
        alerts = [
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=False, severity=4),
        ]
        ranker.add_logs(alerts)

        score = ranker.calculate_priority_score("critical_lab")
        # ignore_rate = 1.0, normalized_severity = (4-1)/3 = 1.0
        # score = 0.6 * 1.0 + 0.4 * 1.0 = 1.0
        assert score == 1.0

    def test_priority_score_high_response_low_severity(self):
        """测试高响应率低严重程度的优先级"""
        ranker = AlertTypeRanker()
        # 高响应率 + 低严重程度
        alerts = [
            make_alert(alert_type="missing_info", responded=True, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
        ]
        ranker.add_logs(alerts)

        score = ranker.calculate_priority_score("missing_info")
        # ignore_rate = 0.0, normalized_severity = (1-1)/3 = 0.0
        # score = 0.6 * 0.0 + 0.4 * 0.0 = 0.0
        assert score == 0.0

    def test_priority_score_mixed(self):
        """测试混合场景的优先级"""
        ranker = AlertTypeRanker()
        # 50%响应率 + 中等严重程度
        alerts = [
            make_alert(alert_type="vital_sign", responded=True, severity=3),
            make_alert(alert_type="vital_sign", responded=False, severity=3),
        ]
        ranker.add_logs(alerts)

        score = ranker.calculate_priority_score("vital_sign")
        # ignore_rate = 0.5, normalized_severity = (3-1)/3 = 0.667
        # score = 0.6 * 0.5 + 0.4 * 0.667 = 0.3 + 0.267 = 0.567
        assert abs(score - 0.5667) < 0.01

    def test_overall_ranking_sorted(self):
        """测试整体排名按优先级降序"""
        ranker = AlertTypeRanker()
        alerts = [
            # 高优先级：低响应率 + 高严重程度
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            # 中优先级：50%响应率 + 中等严重程度
            make_alert(alert_type="vital_sign", responded=True, severity=3),
            make_alert(alert_type="vital_sign", responded=False, severity=3),
            # 低优先级：高响应率 + 低严重程度
            make_alert(alert_type="missing_info", responded=True, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
        ]
        ranker.add_logs(alerts)

        rankings = ranker.get_overall_ranking()

        assert len(rankings) == 3
        # 按优先级得分降序
        assert rankings[0].alert_type == "critical_lab"
        assert rankings[1].alert_type == "vital_sign"
        assert rankings[2].alert_type == "missing_info"
        # 排名从1开始
        assert rankings[0].rank == 1
        assert rankings[1].rank == 2
        assert rankings[2].rank == 3

    def test_top_neglected(self):
        """测试获取最被忽略的告警类型"""
        ranker = AlertTypeRanker()
        alerts = [
            # critical_lab: 0% 响应率
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            # drug_interaction: 50% 响应率
            make_alert(alert_type="drug_interaction", responded=True, severity=3),
            make_alert(alert_type="drug_interaction", responded=False, severity=3),
            # missing_info: 100% 响应率
            make_alert(alert_type="missing_info", responded=True, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
        ]
        ranker.add_logs(alerts)

        top = ranker.get_top_neglected(n=2)

        assert len(top) == 2
        assert top[0].alert_type == "critical_lab"
        assert top[1].alert_type == "drug_interaction"

    def test_nonexistent_alert_type(self):
        """测试不存在的告警类型"""
        ranker = AlertTypeRanker()
        alerts = [make_alert(alert_type="critical_lab")]
        ranker.add_logs(alerts)

        assert ranker.get_alert_type_stats("nonexistent") is None
        assert ranker.calculate_priority_score("nonexistent") == 0.0

    def test_chain_call(self):
        """测试链式调用"""
        ranker = AlertTypeRanker()
        ranker.add_logs([make_alert(alert_type="critical_lab")]).add_logs(
            [make_alert(alert_type="drug_interaction")]
        )
        assert len(ranker.get_all_alert_types()) == 2

    def test_stats_summary(self):
        """测试统计摘要"""
        ranker = AlertTypeRanker()
        alerts = [
            make_alert(alert_type="critical_lab", responded=True),
            make_alert(alert_type="critical_lab", responded=False),
            make_alert(alert_type="drug_interaction", responded=True),
        ]
        ranker.add_logs(alerts)

        summary = ranker.get_stats_summary()
        assert summary['total_alert_types'] == 2
        assert summary['total_alerts'] == 3
        assert abs(summary['overall_response_rate'] - 2/3) < 0.01

    def test_multiple_alert_types_same_response_rate(self):
        """测试相同响应率不同严重程度时的排序"""
        ranker = AlertTypeRanker()
        alerts = [
            # 相同响应率，高严重程度
            make_alert(alert_type="critical_lab", responded=False, severity=4),
            make_alert(alert_type="critical_lab", responded=True, severity=4),
            # 相同响应率，低严重程度
            make_alert(alert_type="missing_info", responded=False, severity=1),
            make_alert(alert_type="missing_info", responded=True, severity=1),
        ]
        ranker.add_logs(alerts)

        rankings = ranker.get_overall_ranking()

        assert len(rankings) == 2
        # 高严重程度的应该排在前面
        assert rankings[0].alert_type == "critical_lab"
        assert rankings[1].alert_type == "missing_info"

    def test_average_severity_calculation(self):
        """测试平均严重程度计算"""
        ranker = AlertTypeRanker()
        alerts = [
            make_alert(alert_type="vital_sign", severity=2),
            make_alert(alert_type="vital_sign", severity=4),
            make_alert(alert_type="vital_sign", severity=3),
        ]
        ranker.add_logs(alerts)

        stats = ranker.get_alert_type_stats("vital_sign")
        assert abs(stats['avg_severity'] - 3.0) < 0.01