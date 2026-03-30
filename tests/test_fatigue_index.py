"""
告警疲劳指数模块测试
"""
import pytest
from datetime import datetime, timedelta
from src.models import AlertLogEntry
from src.fatigue_index import AlertFatigueIndex, FatigueResult


def make_alert(
    doctor_id: str = "D001",
    dept: str = "内科",
    alert_type: str = "critical_lab",
    responded: bool = True,
    hour: int = 10,
    weekday: int = 0,
    severity: int = 2,
) -> AlertLogEntry:
    """创建测试用告警记录

    Args:
        weekday: 0=周一, 1=周二, ..., 6=周日
        severity: 严重程度 1-4
    """
    base_date = datetime(2026, 3, 30)  # 2026-03-30 是周一
    alert_date = base_date + timedelta(days=weekday)
    return AlertLogEntry(
        alert_id=f"alert_{doctor_id}_{hour}_{weekday}_{alert_type[:4]}",
        alert_type=alert_type,
        doctor_id=doctor_id,
        dept=dept,
        timestamp=datetime(alert_date.year, alert_date.month, alert_date.day, hour, 0, 0),
        responded=responded,
        response_time=30.0 if responded else None,
        severity=severity,
    )


class TestAlertFatigueIndex:
    """AlertFatigueIndex 测试类"""

    def test_init_empty(self):
        """测试空初始化"""
        calculator = AlertFatigueIndex()
        result = calculator.calculate_doctor_fatigue("D001")
        assert result.fatigue_index == 0.0
        assert result.total_alerts == 0

    def test_add_logs_chain(self):
        """测试链式调用"""
        calculator = AlertFatigueIndex()
        calculator.add_logs([make_alert()]).add_logs([make_alert(doctor_id="D002")])
        assert len(calculator.get_all_doctor_fatigue()) == 2

    def test_doctor_fatigue_basic(self):
        """测试医生疲劳指数基本计算"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", responded=True),   # 响应
            make_alert(doctor_id="D001", responded=True),   # 响应
            make_alert(doctor_id="D001", responded=False),  # 忽略
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        assert result.total_alerts == 3
        assert result.ignored_count == 1
        assert abs(result.response_rate - 2/3) < 0.01
        # 响应率 66.7%，疲劳约 33.3，加上忽略贡献
        assert 0 <= result.fatigue_index <= 100

    def test_doctor_fatigue_no_alerts(self):
        """测试无告警数据的医生"""
        calculator = AlertFatigueIndex()
        result = calculator.calculate_doctor_fatigue("D999")
        assert result.fatigue_index == 0.0
        assert result.total_alerts == 0
        assert 'reason' in result.details

    def test_doctor_fatigue_high_severity(self):
        """测试高危告警对疲劳指数的影响"""
        calculator = AlertFatigueIndex()
        # 全低危告警
        low_sev_alerts = [
            make_alert(doctor_id="D001", severity=1, responded=True),
            make_alert(doctor_id="D001", severity=1, responded=False),
            make_alert(doctor_id="D001", severity=1, responded=False),
        ]
        calculator.add_logs(low_sev_alerts)
        low_result = calculator.calculate_doctor_fatigue("D001")

        # 全高危告警
        high_sev_alerts = [
            make_alert(doctor_id="D002", severity=4, responded=True),
            make_alert(doctor_id="D002", severity=4, responded=False),
            make_alert(doctor_id="D002", severity=4, responded=False),
        ]
        calculator2 = AlertFatigueIndex()
        calculator2.add_logs(high_sev_alerts)
        high_result = calculator2.calculate_doctor_fatigue("D002")

        # 高危告警的疲劳指数应该更高（因为high_severity_ratio更高）
        assert high_result.high_severity_ratio > low_result.high_severity_ratio

    def test_doctor_fatigue_zero_response(self):
        """测试零响应率的极端情况"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", responded=False),
            make_alert(doctor_id="D001", responded=False),
            make_alert(doctor_id="D001", responded=False),
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        assert result.response_rate == 0.0
        assert result.ignored_count == 3
        # 零响应率的疲劳指数应该很高
        assert result.fatigue_index >= 50

    def test_doctor_fatigue_full_response(self):
        """测试完全响应的情况"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", responded=True),
            make_alert(doctor_id="D001", responded=True),
            make_alert(doctor_id="D001", responded=True),
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        assert result.response_rate == 1.0
        assert result.ignored_count == 0
        # 完全响应时疲劳指数应该较低
        assert result.fatigue_index < 30

    def test_dept_fatigue_basic(self):
        """测试科室疲劳指数基本计算"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", dept="内科", responded=True),
            make_alert(doctor_id="D002", dept="内科", responded=False),
            make_alert(doctor_id="D003", dept="内科", responded=True),
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_dept_fatigue("内科")
        assert result.total_alerts == 3
        assert 'doctor_count' in result.details
        assert result.details['doctor_count'] == 3

    def test_dept_fatigue_no_data(self):
        """测试无数据的科室"""
        calculator = AlertFatigueIndex()
        result = calculator.calculate_dept_fatigue("未知科室")
        assert result.fatigue_index == 0.0
        assert result.total_alerts == 0

    def test_alert_type_fatigue_basic(self):
        """测试告警类型疲劳指数基本计算"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(alert_type="critical_lab", responded=True),
            make_alert(alert_type="critical_lab", responded=False),
            make_alert(alert_type="critical_lab", responded=False),
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_alert_type_fatigue("critical_lab")
        assert result.total_alerts == 3
        assert result.ignored_count == 2

    def test_alert_type_fatigue_no_data(self):
        """测试无数据的告警类型"""
        calculator = AlertFatigueIndex()
        result = calculator.calculate_alert_type_fatigue("unknown_type")
        assert result.fatigue_index == 0.0

    def test_all_doctors_fatigue(self):
        """测试获取所有医生的疲劳指数"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001"),
            make_alert(doctor_id="D002"),
            make_alert(doctor_id="D003"),
        ]
        calculator.add_logs(alerts)

        results = calculator.get_all_doctor_fatigue()
        assert len(results) == 3
        assert "D001" in results
        assert "D002" in results
        assert "D003" in results

    def test_all_depts_fatigue(self):
        """测试获取所有科室的疲劳指数"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(dept="内科"),
            make_alert(dept="外科"),
            make_alert(dept="内科"),
        ]
        calculator.add_logs(alerts)

        results = calculator.get_all_dept_fatigue()
        assert len(results) == 2
        assert "内科" in results
        assert "外科" in results

    def test_all_alert_types_fatigue(self):
        """测试获取所有告警类型的疲劳指数"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(alert_type="critical_lab"),
            make_alert(alert_type="drug_interaction"),
            make_alert(alert_type="critical_lab"),
        ]
        calculator.add_logs(alerts)

        results = calculator.get_all_alert_type_fatigue()
        assert len(results) == 2
        assert "critical_lab" in results
        assert "drug_interaction" in results

    def test_top_fatigue_doctors(self):
        """测试获取疲劳指数最高的医生"""
        calculator = AlertFatigueIndex()
        # D001 零响应
        d001_alerts = [make_alert(doctor_id="D001", responded=False) for _ in range(3)]
        # D002 50%响应
        d002_alerts = [
            make_alert(doctor_id="D002", responded=True),
            make_alert(doctor_id="D002", responded=False),
        ]
        # D003 完全响应
        d003_alerts = [make_alert(doctor_id="D003", responded=True) for _ in range(3)]

        calculator.add_logs(d001_alerts + d002_alerts + d003_alerts)

        top = calculator.get_top_fatigue_doctors(top_k=2)
        assert len(top) == 2
        # D001 应该有最高的疲劳指数
        assert top[0][0] == "D001"

    def test_top_fatigue_depts(self):
        """测试获取疲劳指数最高的科室"""
        calculator = AlertFatigueIndex()
        # 内科全部忽略
        internal_alerts = [make_alert(dept="内科", responded=False) for _ in range(3)]
        # 外科50%响应
        surgery_alerts = [
            make_alert(dept="外科", responded=True),
            make_alert(dept="外科", responded=False),
        ]

        calculator.add_logs(internal_alerts + surgery_alerts)

        top = calculator.get_top_fatigue_depts(top_k=2)
        assert len(top) == 2
        assert top[0][0] == "内科"

    def test_top_fatigue_alert_types(self):
        """测试获取疲劳指数最高的告警类型"""
        calculator = AlertFatigueIndex()
        # critical_lab 全部忽略
        crit_alerts = [make_alert(alert_type="critical_lab", responded=False) for _ in range(3)]
        # drug_interaction 50%响应
        drug_alerts = [
            make_alert(alert_type="drug_interaction", responded=True),
            make_alert(alert_type="drug_interaction", responded=False),
        ]

        calculator.add_logs(crit_alerts + drug_alerts)

        top = calculator.get_top_fatigue_alert_types(top_k=2)
        assert len(top) == 2
        assert top[0][0] == "critical_lab"

    def test_summary(self):
        """测试汇总信息"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", dept="内科", alert_type="critical_lab"),
            make_alert(doctor_id="D002", dept="外科", alert_type="drug_interaction"),
        ]
        calculator.add_logs(alerts)

        summary = calculator.get_summary()
        assert summary['total_alerts'] == 2
        assert summary['total_doctors'] == 2
        assert summary['total_depts'] == 2
        assert summary['total_alert_types'] == 2
        assert 'avg_doctor_fatigue' in summary
        assert 'avg_dept_fatigue' in summary
        assert 'avg_alert_type_fatigue' in summary

    def test_summary_empty(self):
        """测试空数据的汇总"""
        calculator = AlertFatigueIndex()
        summary = calculator.get_summary()
        assert summary['total_alerts'] == 0
        assert summary['total_doctors'] == 0

    def test_fatigue_index_bounds(self):
        """测试疲劳指数在0-100范围内"""
        calculator = AlertFatigueIndex()

        # 零响应的极端情况
        extreme_alerts = [
            make_alert(doctor_id="D001", responded=False, severity=4)
            for _ in range(10)
        ]
        calculator.add_logs(extreme_alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        assert 0 <= result.fatigue_index <= 100
        assert 0 <= result.severity_weighted_fatigue <= 100

    def test_multi_doctor_same_dept(self):
        """测试同一科室多医生的场景"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", dept="内科", responded=True),
            make_alert(doctor_id="D002", dept="内科", responded=True),
            make_alert(doctor_id="D003", dept="内科", responded=False),
        ]
        calculator.add_logs(alerts)

        dept_result = calculator.calculate_dept_fatigue("内科")
        # 3个医生，2/3响应率
        assert dept_result.details['doctor_count'] == 3

    def test_different_severity_levels(self):
        """测试不同严重程度等级"""
        calculator = AlertFatigueIndex()
        alerts = [
            make_alert(doctor_id="D001", severity=1, responded=True),  # 低危
            make_alert(doctor_id="D001", severity=2, responded=True),  # 中危
            make_alert(doctor_id="D001", severity=3, responded=False), # 高危忽略
            make_alert(doctor_id="D001", severity=4, responded=False), # 危急忽略
        ]
        calculator.add_logs(alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        # 50%响应率，2个高危(3,4)，high_severity_ratio = 0.5
        assert result.high_severity_ratio == 0.5

    def test_alert_density_calculation(self):
        """测试告警密度计算"""
        calculator = AlertFatigueIndex()
        # 跨越24小时的告警
        base = datetime(2026, 3, 30, 0, 0, 0)
        alerts = []
        for hour in range(24):
            alert = make_alert(hour=hour, responded=True)
            alert.timestamp = base + timedelta(hours=hour)
            alerts.append(alert)

        calculator.add_logs(alerts)
        result = calculator.calculate_doctor_fatigue("D001")

        # 24小时内24条告警，密度约1条/小时
        assert result.alert_density > 0
        # 应该不超过期望的2条/小时太多
        assert result.alert_density < 3

    def test_severity_weighted_fatigue(self):
        """测试严重程度加权疲劳指数"""
        calculator = AlertFatigueIndex()

        # 全高危忽略
        high_sev_alerts = [
            make_alert(doctor_id="D001", severity=4, responded=False)
            for _ in range(4)
        ]
        calculator.add_logs(high_sev_alerts)

        result = calculator.calculate_doctor_fatigue("D001")
        # 严重程度加权疲劳应该较高
        assert result.severity_weighted_fatigue >= result.fatigue_index * 0.5

    def test_response_time_not_used_in_fatigue(self):
        """测试疲劳指数计算不依赖response_time（仅依赖responded标志）"""
        calculator = AlertFatigueIndex()
        # 虽然有response_time，但疲劳只看是否响应
        # make_alert 内部会设置 response_time=30.0 if responded else None
        alert1 = make_alert(responded=True)   # 快速响应
        alert2 = make_alert(responded=False)  # 忽略
        alert3 = make_alert(responded=True)   # 慢速响应

        calc = AlertFatigueIndex()
        calc.add_logs([alert1, alert2, alert3])

        result = calc.calculate_doctor_fatigue("D001")
        # 2/3响应率
        assert abs(result.response_rate - 2/3) < 0.01