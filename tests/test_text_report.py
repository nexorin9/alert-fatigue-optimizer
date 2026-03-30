"""
文本报告生成器测试
"""
import pytest
from datetime import datetime, timedelta
from typing import List

from src.models import AlertLogEntry, DoctorProfile
from src.profiler import DoctorProfileBuilder
from src.ranker import AlertTypeRanker
from src.reports.text_report import TextReportGenerator


def create_mock_alert_logs() -> List[AlertLogEntry]:
    """创建模拟告警日志数据"""
    base_time = datetime(2026, 3, 24, 8, 0, 0)
    logs = []

    # 医生D001 - 内科 - 高响应率
    for i in range(10):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{len(logs)}",
            alert_type="药品相互作用",
            doctor_id="D001",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=True,
            response_time=30.0,
            severity=3,
        ))

    # 医生D002 - 内科 - 低响应率
    for i in range(10):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{len(logs)}",
            alert_type="药品相互作用",
            doctor_id="D002",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=False,
            severity=3,
        ))

    # 医生D003 - 外科 - 混合响应率
    for i in range(10):
        responded = i < 6  # 60%响应率
        logs.append(AlertLogEntry(
            alert_id=f"alert_{len(logs)}",
            alert_type="检验危急值",
            doctor_id="D003",
            dept="外科",
            timestamp=base_time + timedelta(hours=i),
            responded=responded,
            response_time=45.0 if responded else None,
            severity=4,
        ))

    # 额外告警类型数据
    for i in range(5):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{len(logs)}",
            alert_type="生命体征异常",
            doctor_id="D001",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=True,
            response_time=20.0,
            severity=4,
        ))

    return logs


@pytest.fixture
def mock_data():
    """创建测试数据"""
    logs = create_mock_alert_logs()
    profiler = DoctorProfileBuilder()
    profiler.add_logs(logs)
    profiles = profiler.build_profiles()

    ranker = AlertTypeRanker()
    ranker.add_logs(logs)

    return {
        'logs': logs,
        'profiles': profiles,
        'ranker': ranker,
    }


@pytest.fixture
def report_generator(mock_data):
    """创建报告生成器"""
    return TextReportGenerator(
        alert_logs=mock_data['logs'],
        profiles=mock_data['profiles'],
        ranker=mock_data['ranker'],
    )


class TestTextReportGenerator:
    """TextReportGenerator 测试类"""

    def test_init(self, mock_data):
        """测试初始化"""
        gen = TextReportGenerator(
            alert_logs=mock_data['logs'],
            profiles=mock_data['profiles'],
            ranker=mock_data['ranker'],
        )
        assert gen.alert_logs == mock_data['logs']
        assert gen.profiles == mock_data['profiles']
        assert gen.ranker == mock_data['ranker']

    def test_format_percentage(self, report_generator):
        """测试百分比格式化"""
        assert "50.0%" in report_generator._format_percentage(0.5)
        assert "100.0%" in report_generator._format_percentage(1.0)
        assert "0.0%" in report_generator._format_percentage(0.0)

    def test_truncate(self, report_generator):
        """测试文本截断"""
        assert report_generator._truncate("hello", 10) == "hello"
        assert report_generator._truncate("hello world", 8) == "hello .."

    def test_generate_doctor_report_existing(self, report_generator, mock_data):
        """测试生成医生报告 - 存在的医生"""
        doctor_id = "D001"
        report = report_generator.generate_doctor_report(doctor_id)

        assert "医生响应率分析报告" in report
        assert doctor_id in report
        assert "内科" in report
        assert "总体响应率" in report
        assert "药品相互作用" in report

    def test_generate_doctor_report_nonexistent(self, report_generator):
        """测试生成医生报告 - 不存在的医生"""
        report = report_generator.generate_doctor_report("NONEXISTENT")
        assert "未找到医生" in report

    def test_generate_dept_report_existing(self, report_generator):
        """测试生成科室报告 - 存在的科室"""
        report = report_generator.generate_dept_report("内科")

        assert "科室告警分析报告" in report
        assert "内科" in report
        assert "医生数量" in report
        assert "总告警数" in report
        assert "总体响应率" in report

    def test_generate_dept_report_nonexistent(self, report_generator):
        """测试生成科室报告 - 不存在的科室"""
        report = report_generator.generate_dept_report("不存在的科室")
        assert "未找到科室" in report

    def test_generate_overall_report(self, report_generator):
        """测试生成整体报告"""
        report = report_generator.generate_overall_report()

        assert "整体分析报告" in report
        assert "总告警数" in report
        assert "总体响应率" in report
        assert "监控医生数" in report
        assert "覆盖科室数" in report
        assert "科室响应率排名" in report
        assert "告警类型优先级排名" in report
        assert "系统优化建议" in report

    def test_generate_summary_table(self, report_generator):
        """测试生成汇总表格"""
        report = report_generator.generate_summary_table()

        assert "汇总表" in report
        assert "内科" in report
        assert "外科" in report

    def test_doctor_report_contains_response_rates(self, report_generator):
        """测试医生报告包含响应率信息"""
        report = report_generator.generate_doctor_report("D001")

        # 应该包含告警类型响应率
        assert "告警类型响应率" in report
        assert "药品相互作用" in report

    def test_dept_report_contains_doctor_list(self, report_generator):
        """测试科室报告包含医生列表"""
        report = report_generator.generate_dept_report("内科")

        assert "科室医生响应率排名" in report
        assert "D001" in report
        assert "D002" in report

    def test_overall_report_contains_rankings(self, report_generator):
        """测试整体报告包含排名"""
        report = report_generator.generate_overall_report()

        assert "科室响应率排名" in report
        assert "告警类型优先级排名" in report

    def test_overall_report_contains_optimization_suggestions(self, report_generator):
        """测试整体报告包含优化建议"""
        report = report_generator.generate_overall_report()

        assert "系统优化建议" in report

    def test_doctor_report_hourly_breakdown(self, report_generator):
        """测试医生报告按时段分析"""
        report = report_generator.generate_doctor_report("D001")

        # 有数据时会包含时段响应率分布
        assert "时段响应率分布" in report

    def test_doctor_report_dayofweek_breakdown(self, report_generator):
        """测试医生报告按星期分析"""
        report = report_generator.generate_doctor_report("D001")

        # 有数据时会包含星期响应率分布
        assert "星期响应率分布" in report

    def test_report_lines_not_empty(self, report_generator):
        """测试报告不为空"""
        doctor_report = report_generator.generate_doctor_report("D001")
        dept_report = report_generator.generate_dept_report("内科")
        overall_report = report_generator.generate_overall_report()

        assert len(doctor_report) > 100
        assert len(dept_report) > 100
        assert len(overall_report) > 100

    def test_truncate_long_alert_type(self, report_generator):
        """测试截断长告警类型名称"""
        # _truncate 应该正确处理长名称
        long_name = "这是一个非常长的告警类型名称"
        truncated = report_generator._truncate(long_name, 10)
        assert len(truncated) <= 10
        assert ".." in truncated

    def test_multiple_doctors_in_dept_report(self, report_generator):
        """测试科室报告包含多个医生"""
        report = report_generator.generate_dept_report("内科")

        # 内科有D001和D002
        assert "D001" in report
        assert "D002" in report

    def test_ranker_integration(self, report_generator):
        """测试与ranker集成"""
        report = report_generator.generate_overall_report()

        rankings = report_generator.ranker.get_overall_ranking()
        assert len(rankings) > 0

        # 报告应该反映排名信息
        for r in rankings:
            assert r.alert_type in report or r.rank in map(int, report)
