"""
医生画像模块测试
"""
import pytest
from datetime import datetime
from src.models import AlertLogEntry
from src.profiler import DoctorProfileBuilder


def make_alert(
    doctor_id: str = "D001",
    dept: str = "内科",
    alert_type: str = "critical_lab",
    responded: bool = True,
    hour: int = 10,
    weekday: int = 0,
) -> AlertLogEntry:
    """创建测试用告警记录

    Args:
        weekday: 0=周一, 1=周二, ..., 6=周日
    """
    # 2026-03-30 是周一，weekday=0
    # 用 timedelta 避免月份边界问题
    from datetime import timedelta
    base_date = datetime(2026, 3, 30)
    alert_date = base_date + timedelta(days=weekday)
    return AlertLogEntry(
        alert_id=f"alert_{doctor_id}_{hour}_{weekday}",
        alert_type=alert_type,
        doctor_id=doctor_id,
        dept=dept,
        timestamp=datetime(alert_date.year, alert_date.month, alert_date.day, hour, 0, 0),
        responded=responded,
        response_time=30.0 if responded else None,
        severity=2,
    )


class TestDoctorProfileBuilder:
    """DoctorProfileBuilder 测试类"""

    def test_init_empty(self):
        """测试空初始化"""
        builder = DoctorProfileBuilder()
        assert builder.get_all_doctor_ids() == []

    def test_add_single_alert(self):
        """测试添加单条告警"""
        builder = DoctorProfileBuilder()
        alert = make_alert(doctor_id="D001", responded=True)
        builder.add_logs([alert])

        assert "D001" in builder.get_all_doctor_ids()
        profile = builder.get_profile("D001")
        assert profile is not None
        assert profile.total_alerts == 1
        assert profile.responded_count == 1

    def test_add_multiple_alerts_same_doctor(self):
        """测试添加多条同医生告警"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", responded=True, hour=10),
            make_alert(doctor_id="D001", responded=True, hour=11),
            make_alert(doctor_id="D001", responded=False, hour=12),
        ]
        builder.add_logs(alerts)

        profile = builder.get_profile("D001")
        assert profile.total_alerts == 3
        assert profile.responded_count == 2
        assert profile.ignored_count == 1
        assert abs(profile.overall_response_rate - 2/3) < 0.01

    def test_response_rate_by_alert_type(self):
        """测试按告警类型计算响应率"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", alert_type="critical_lab", responded=True),
            make_alert(doctor_id="D001", alert_type="critical_lab", responded=True),
            make_alert(doctor_id="D001", alert_type="critical_lab", responded=False),
            make_alert(doctor_id="D001", alert_type="drug_interaction", responded=True),
        ]
        builder.add_logs(alerts)

        rate_all = builder.calculate_response_rate("D001")
        rate_critical = builder.calculate_response_rate("D001", "critical_lab")
        rate_drug = builder.calculate_response_rate("D001", "drug_interaction")

        assert abs(rate_all - 0.75) < 0.01
        assert abs(rate_critical - 2/3) < 0.01
        assert abs(rate_drug - 1.0) < 0.01

    def test_response_rate_by_hour(self):
        """测试按时段计算响应率"""
        builder = DoctorProfileBuilder()
        # 10点响应率100%
        alerts = [
            make_alert(doctor_id="D001", hour=10, responded=True),
            make_alert(doctor_id="D001", hour=10, responded=True),
        ]
        # 11点响应率50%
        alerts.extend([
            make_alert(doctor_id="D001", hour=11, responded=True),
            make_alert(doctor_id="D001", hour=11, responded=False),
        ])
        builder.add_logs(alerts)

        hourly = builder.calculate_response_rate_by_hour("D001")
        assert abs(hourly[10] - 1.0) < 0.01
        assert abs(hourly[11] - 0.5) < 0.01
        # 未出现的时段应该为0
        assert hourly[15] == 0.0

    def test_response_rate_by_day_of_week(self):
        """测试按星期计算响应率"""
        builder = DoctorProfileBuilder()
        # 周一全部响应
        alerts = [
            make_alert(doctor_id="D001", weekday=0, responded=True),
            make_alert(doctor_id="D001", weekday=0, responded=True),
        ]
        # 周三50%响应
        alerts.extend([
            make_alert(doctor_id="D001", weekday=2, responded=True),
            make_alert(doctor_id="D001", weekday=2, responded=False),
        ])
        builder.add_logs(alerts)

        daily = builder.calculate_response_rate_by_dayofweek("D001")
        assert abs(daily[0] - 1.0) < 0.01
        assert abs(daily[2] - 0.5) < 0.01
        # 未出现的星期应该为0
        assert daily[6] == 0.0

    def test_multiple_doctors(self):
        """测试多医生场景"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", responded=True),
            make_alert(doctor_id="D001", responded=False),
            make_alert(doctor_id="D002", responded=True),
            make_alert(doctor_id="D002", responded=True),
            make_alert(doctor_id="D002", responded=True),
        ]
        builder.add_logs(alerts)

        assert len(builder.get_all_doctor_ids()) == 2
        assert abs(builder.calculate_response_rate("D001") - 0.5) < 0.01
        assert abs(builder.calculate_response_rate("D002") - 1.0) < 0.01

    def test_department_doctors(self):
        """测试获取科室医生"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", dept="内科", responded=True),
            make_alert(doctor_id="D002", dept="内科", responded=True),
            make_alert(doctor_id="D003", dept="外科", responded=True),
        ]
        builder.add_logs(alerts)

        internal_med = builder.get_department_doctors("内科")
        surgery = builder.get_department_doctors("外科")
        peds = builder.get_department_doctors("儿科")

        assert set(internal_med) == {"D001", "D002"}
        assert surgery == ["D003"]
        assert peds == []

    def test_overall_stats(self):
        """测试整体统计"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", dept="内科", responded=True),
            make_alert(doctor_id="D001", dept="内科", responded=False),
            make_alert(doctor_id="D002", dept="内科", responded=True),
            make_alert(doctor_id="D003", dept="外科", responded=True),
        ]
        builder.add_logs(alerts)

        stats = builder.get_overall_stats()
        assert stats['total_doctors'] == 3
        assert stats['total_alerts'] == 4
        assert abs(stats['overall_response_rate'] - 0.75) < 0.01
        assert stats['by_dept']['内科']['doctors'] == 2
        assert stats['by_dept']['外科']['doctors'] == 1

    def test_alert_type_stats(self):
        """测试告警类型统计"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", alert_type="critical_lab", responded=True),
            make_alert(doctor_id="D001", alert_type="critical_lab", responded=False),
            make_alert(doctor_id="D001", alert_type="drug_interaction", responded=True),
        ]
        builder.add_logs(alerts)

        type_stats = builder.get_alert_type_stats()
        assert type_stats['critical_lab']['total'] == 2
        assert type_stats['critical_lab']['response_rate'] == 0.5
        assert type_stats['drug_interaction']['response_rate'] == 1.0

    def test_nonexistent_doctor(self):
        """测试不存在的医生"""
        builder = DoctorProfileBuilder()
        alerts = [make_alert(doctor_id="D001")]
        builder.add_logs(alerts)

        assert builder.get_profile("D999") is None
        assert builder.calculate_response_rate("D999") == 0.0
        assert builder.calculate_response_rate_by_hour("D999") == {h: 0.0 for h in range(24)}
        assert builder.calculate_response_rate_by_dayofweek("D999") == {d: 0.0 for d in range(7)}

    def test_chain_call(self):
        """测试链式调用"""
        builder = DoctorProfileBuilder()
        builder.add_logs([make_alert(doctor_id="D001")]).add_logs([make_alert(doctor_id="D002")])
        assert len(builder.get_all_doctor_ids()) == 2

    def test_build_profiles(self):
        """测试构建所有画像"""
        builder = DoctorProfileBuilder()
        alerts = [
            make_alert(doctor_id="D001", responded=True),
            make_alert(doctor_id="D001", responded=False),
        ]
        builder.add_logs(alerts)
        profiles = builder.build_profiles()

        assert "D001" in profiles
        assert abs(profiles["D001"].overall_response_rate - 0.5) < 0.01
