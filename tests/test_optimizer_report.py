"""
阈值优化建议生成器测试
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from src.models import AlertLogEntry, DoctorProfile
from src.profiler import DoctorProfileBuilder
from src.bayesian_optimizer import ThresholdOptimizer
from src.clusterer import DoctorClusterer
from src.reports.optimizer_report import (
    OptimizerReportGenerator,
    DoctorThresholdRecommendation,
    DeptThresholdRecommendation,
    SystemThresholdRecommendation
)


def create_mock_alert_logs():
    """创建模拟告警日志"""
    logs = []
    base_time = datetime(2024, 1, 1, 9, 0, 0)

    # 创建医生D001的告警日志
    for i in range(20):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{i}",
            alert_type="药品相互作用",
            doctor_id="D001",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=i % 3 != 0,  # 约67%响应率
            response_time=30.0 if i % 3 != 0 else None
        ))

    # 创建医生D002的告警日志
    for i in range(15):
        logs.append(AlertLogEntry(
            alert_id=f"alert_d002_{i}",
            alert_type="检验危急值",
            doctor_id="D002",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=i % 5 != 0,  # 约80%响应率
            response_time=20.0 if i % 5 != 0 else None
        ))

    # 创建医生D003的告警日志
    for i in range(10):
        logs.append(AlertLogEntry(
            alert_id=f"alert_d003_{i}",
            alert_type="药物过敏提醒",
            doctor_id="D003",
            dept="外科",
            timestamp=base_time + timedelta(hours=i),
            responded=i % 2 == 0,  # 50%响应率
            response_time=25.0 if i % 2 == 0 else None
        ))

    return logs


def create_mock_profiles(logs):
    """创建模拟医生画像"""
    builder = DoctorProfileBuilder()
    builder.add_logs(logs)
    return builder.build_profiles()


class TestOptimizerReportGenerator:
    """测试OptimizerReportGenerator类"""

    def test_init(self):
        """测试初始化"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        assert generator.alert_logs == logs
        assert generator.profiles == profiles
        assert generator.optimizer == optimizer
        assert len(generator._dept_profiles) > 0
        assert len(generator._alert_type_stats) > 0

    def test_init_with_clusterer(self):
        """测试带聚类器的初始化"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        clusterer = DoctorClusterer(alert_logs=logs, n_clusters=3)

        generator = OptimizerReportGenerator(logs, profiles, optimizer, clusterer)

        assert generator.clusterer is clusterer

    def test_generate_threshold_recommendations(self):
        """测试生成医生阈值建议"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        # 更新optimizer的观测数据
        optimizer.update_observations("D001", "药品相互作用", 14, 6)
        optimizer.update_observations("D001", "药物过敏提醒", 5, 5)

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_threshold_recommendations("D001")

        assert len(recommendations) > 0
        assert all(isinstance(r, DoctorThresholdRecommendation) for r in recommendations)
        assert all(r.doctor_id == "D001" for r in recommendations)

    def test_generate_threshold_recommendations_unknown_doctor(self):
        """测试未知医生的阈值建议"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_threshold_recommendations("UNKNOWN")

        assert recommendations == []

    def test_generate_dept_recommendations(self):
        """测试生成科室阈值建议"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        # 更新optimizer的观测数据
        optimizer.update_observations("D001", "药品相互作用", 14, 6)
        optimizer.update_observations("D002", "检验危急值", 12, 3)

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_dept_recommendations("内科")

        assert len(recommendations) > 0
        assert all(isinstance(r, DeptThresholdRecommendation) for r in recommendations)
        assert all(r.dept == "内科" for r in recommendations)

    def test_generate_dept_recommendations_unknown_dept(self):
        """测试未知科室的阈值建议"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_dept_recommendations("未知科室")

        assert recommendations == []

    def test_generate_system_recommendations(self):
        """测试生成系统阈值建议"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_system_recommendations()

        assert len(recommendations) > 0
        assert all(isinstance(r, SystemThresholdRecommendation) for r in recommendations)
        # 严重程度高的告警类型应该在前面
        for i in range(len(recommendations) - 1):
            assert recommendations[i].priority != "low" or recommendations[i + 1].priority == "low"

    def test_calculate_priority(self):
        """测试优先级计算"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        # 高优先级：低响应率 + 高严重程度
        assert generator._calculate_priority(0.2, 5) == "high"
        # 低优先级：高响应率 + 低严重程度
        assert generator._calculate_priority(0.8, 1) == "low"
        # 中优先级：其他情况
        assert generator._calculate_priority(0.5, 3) == "medium"

    def test_generate_doctor_reasoning(self):
        """测试医生理由生成"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        profile = profiles["D001"]
        rec = {
            'responses': 14,
            'non_responses': 6,
            'recommended_threshold': 0.6,
            'confidence': 0.7
        }

        reasoning = generator._generate_doctor_reasoning("D001", "药品相互作用", rec, profile, 4)

        assert len(reasoning) > 0
        assert "药品相互作用" in reasoning or "D001" in reasoning

    def test_generate_dept_reasoning(self):
        """测试科室理由生成"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        reasoning = generator._generate_dept_reasoning("内科", "药品相互作用", 0.5, 0.6, 3)

        assert len(reasoning) > 0
        assert "内科" in reasoning

    def test_generate_system_reasoning(self):
        """测试系统理由生成"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        reasoning = generator._generate_system_reasoning("药品相互作用", 0.6, 4, 500)

        assert len(reasoning) > 0
        assert "药品相互作用" in reasoning

    def test_generate_formatted_doctor_report(self):
        """测试格式化医生报告"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        optimizer.update_observations("D001", "药品相互作用", 14, 6)
        optimizer.update_observations("D001", "药物过敏提醒", 5, 5)

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        report = generator.generate_formatted_doctor_report("D001")

        assert "D001" in report
        assert "阈值优化建议" in report
        assert len(report) > 100

    def test_generate_formatted_dept_report(self):
        """测试格式化科室报告"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        optimizer.update_observations("D001", "药品相互作用", 14, 6)
        optimizer.update_observations("D002", "检验危急值", 12, 3)

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        report = generator.generate_formatted_dept_report("内科")

        assert "内科" in report
        assert "阈值优化建议" in report or "优先级" in report

    def test_generate_formatted_system_report(self):
        """测试格式化系统报告"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        report = generator.generate_formatted_system_report()

        assert "系统" in report
        assert "阈值优化建议" in report

    def test_recommendations_sorted_by_severity_and_confidence(self):
        """测试建议按严重程度和置信度排序"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_threshold_recommendations("D001")

        if len(recommendations) > 1:
            # 检查是否按严重程度降序排序
            for i in range(len(recommendations) - 1):
                assert recommendations[i].severity >= recommendations[i + 1].severity

    def test_empty_alert_logs(self):
        """测试空告警日志"""
        optimizer = ThresholdOptimizer()
        generator = OptimizerReportGenerator([], {}, optimizer)

        recommendations = generator.generate_system_recommendations()

        assert recommendations == []

    def test_dept_recommendations_priority_order(self):
        """测试科室建议按优先级排序"""
        logs = create_mock_alert_logs()
        profiles = create_mock_profiles(logs)
        optimizer = ThresholdOptimizer()
        optimizer.update_observations("D001", "药品相互作用", 14, 6)
        optimizer.update_observations("D001", "药物过敏提醒", 5, 5)
        optimizer.update_observations("D002", "检验危急值", 12, 3)

        generator = OptimizerReportGenerator(logs, profiles, optimizer)

        recommendations = generator.generate_dept_recommendations("内科")

        priority_order = {"high": 0, "medium": 1, "low": 2}
        for i in range(len(recommendations) - 1):
            assert priority_order[recommendations[i].priority] <= priority_order[recommendations[i + 1].priority]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])