"""
测试告警日志数据模型
"""
import pytest
from datetime import datetime
from src.models import (
    AlertLogEntry,
    DoctorProfile,
    AlertStats,
    AlertType,
    SeverityLevel,
    ThresholdRecommendation,
    ClusterInfo
)


class TestAlertLogEntry:
    """测试 AlertLogEntry 数据类"""

    def test_create_valid_entry(self):
        """测试创建有效的告警条目"""
        entry = AlertLogEntry(
            alert_id="ALT001",
            alert_type="critical_lab",
            doctor_id="D001",
            dept="急诊科",
            timestamp=datetime(2024, 1, 15, 10, 30),
            responded=True,
            response_time=45.5,
            severity=3
        )
        assert entry.alert_id == "ALT001"
        assert entry.alert_type == "critical_lab"
        assert entry.responded is True
        assert entry.response_time == 45.5

    def test_create_entry_from_string_timestamp(self):
        """测试从字符串时间戳创建条目"""
        entry = AlertLogEntry(
            alert_id="ALT002",
            alert_type="drug_interaction",
            doctor_id="D002",
            dept="心内科",
            timestamp="2024-01-15T10:30:00+08:00",
            responded=False,
            severity=2
        )
        assert isinstance(entry.timestamp, datetime)

    def test_responded_with_no_response_time(self):
        """测试已响应但无响应时间的告警（真实HIS数据可能如此）"""
        # responded=True 但 response_time=None 是有效数据（表示已响应但未记录时间）
        entry = AlertLogEntry(
            alert_id="ALT003",
            alert_type="allergy_alert",
            doctor_id="D003",
            dept="呼吸科",
            timestamp=datetime.now(),
            responded=True,
            response_time=None
        )
        assert entry.responded is True
        assert entry.response_time is None

    def test_response_time_sentinel_value(self):
        """测试响应时间的占位值处理"""
        # -1.0 作为占位值，应被转换为 None
        entry = AlertLogEntry(
            alert_id="ALT003b",
            alert_type="allergy_alert",
            doctor_id="D003",
            dept="呼吸科",
            timestamp=datetime.now(),
            responded=True,
            response_time=-1.0
        )
        assert entry.response_time is None

    def test_invalid_severity(self):
        """测试无效的严重程度值"""
        with pytest.raises(ValueError):
            AlertLogEntry(
                alert_id="ALT004",
                alert_type="vital_sign_abnormal",
                doctor_id="D004",
                dept="ICU",
                timestamp=datetime.now(),
                responded=False,
                severity=5  # 无效值
            )

    def test_optional_fields(self):
        """测试可选字段"""
        entry = AlertLogEntry(
            alert_id="ALT005",
            alert_type="order_conflict",
            doctor_id="D005",
            dept="普外科",
            timestamp=datetime.now(),
            responded=False,
            device_id="DEV001"
        )
        assert entry.device_id == "DEV001"
        assert entry.severity == 2  # 默认值


class TestDoctorProfile:
    """测试 DoctorProfile 数据类"""

    def test_create_profile(self):
        """测试创建医生画像"""
        profile = DoctorProfile(
            doctor_id="D001",
            dept="心内科"
        )
        assert profile.doctor_id == "D001"
        assert profile.total_alerts == 0
        assert profile.responded_count == 0

    def test_add_alert_responded(self):
        """测试添加已响应告警"""
        profile = DoctorProfile(doctor_id="D001", dept="心内科")
        entry = AlertLogEntry(
            alert_id="ALT001",
            alert_type="critical_lab",
            doctor_id="D001",
            dept="心内科",
            timestamp=datetime(2024, 1, 15, 10, 30),
            responded=True,
            response_time=30.0
        )
        profile.add_alert(entry)
        assert profile.total_alerts == 1
        assert profile.responded_count == 1
        assert profile.ignored_count == 0

    def test_add_alert_ignored(self):
        """测试添加忽略告警"""
        profile = DoctorProfile(doctor_id="D002", dept="急诊科")
        entry = AlertLogEntry(
            alert_id="ALT002",
            alert_type="drug_interaction",
            doctor_id="D002",
            dept="急诊科",
            timestamp=datetime(2024, 1, 15, 14, 0),
            responded=False,
            response_time=None
        )
        profile.add_alert(entry)
        assert profile.total_alerts == 1
        assert profile.responded_count == 0
        assert profile.ignored_count == 1

    def test_finalize_stats(self):
        """测试统计计算"""
        profile = DoctorProfile(doctor_id="D003", dept="呼吸科")

        # 添加多条告警
        for i in range(10):
            responded = i < 7  # 70%响应率
            entry = AlertLogEntry(
                alert_id=f"ALT{i}",
                alert_type="allergy_alert",
                doctor_id="D003",
                dept="呼吸科",
                timestamp=datetime(2024, 1, 15, 10 + i % 5, 0),
                responded=responded,
                response_time=30.0 if responded else None
            )
            profile.add_alert(entry)

        profile.finalize_stats()
        assert profile.total_alerts == 10
        assert profile.responded_count == 7
        assert profile.ignored_count == 3
        assert abs(profile.overall_response_rate - 0.7) < 0.01


class TestAlertStats:
    """测试 AlertStats 数据类"""

    def test_create_stats(self):
        """测试创建统计对象"""
        stats = AlertStats(
            alert_type="critical_lab",
            total_count=100,
            responded_count=75
        )
        assert stats.alert_type == "critical_lab"
        assert stats.response_rate == 0.0  # 尚未计算

    def test_calculate_stats(self):
        """测试统计计算"""
        stats = AlertStats(
            alert_type="drug_interaction",
            total_count=100,
            responded_count=80
        )
        stats.calculate()
        assert abs(stats.response_rate - 0.8) < 0.01
        assert abs(stats.fatigue_index - 20.0) < 0.01


class TestThresholdRecommendation:
    """测试 ThresholdRecommendation 数据类"""

    def test_create_recommendation(self):
        """测试创建阈值建议"""
        rec = ThresholdRecommendation(
            doctor_id="D001",
            alert_type="critical_lab",
            current_threshold=0.5,
            recommended_threshold=0.7,
            confidence=0.85,
            reasoning="该医生对此类告警响应率较高，建议提高阈值以减少类似告警"
        )
        assert rec.doctor_id == "D001"
        assert rec.confidence == 0.85
        assert rec.expected_improvement == 0.0


class TestClusterInfo:
    """测试 ClusterInfo 数据类"""

    def test_create_cluster_info(self):
        """测试创建聚类信息"""
        cluster = ClusterInfo(
            cluster_id=0,
            doctor_ids=["D001", "D002", "D003"],
            avg_response_rate=0.75,
            common_alert_types=["critical_lab", "drug_interaction"],
            peak_hours=[9, 10, 11]
        )
        assert cluster.cluster_id == 0
        assert len(cluster.doctor_ids) == 3
        assert 10 in cluster.peak_hours


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
