"""
HTML报告生成器测试
"""
import pytest
from datetime import datetime, timedelta
from src.models import AlertLogEntry, DoctorProfile
from src.profiler import DoctorProfileBuilder
from src.ranker import AlertTypeRanker
from src.reports.html_report import HTMLReportGenerator


def create_sample_alert_logs():
    """创建测试用告警日志"""
    logs = []
    base_time = datetime(2024, 1, 1, 9, 0, 0)

    # 创建医生D001的告警（响应率高）
    for i in range(10):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{i}",
            alert_type="critical_lab",
            doctor_id="D001",
            dept="内科",
            timestamp=base_time + timedelta(hours=i),
            responded=True,
            response_time=30.0,
            severity=3
        ))

    # 创建医生D002的告警（响应率低）
    for i in range(10):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{i+100}",
            alert_type="drug_interaction",
            doctor_id="D002",
            dept="外科",
            timestamp=base_time + timedelta(hours=i),
            responded=i < 3,  # 只有3个响应
            response_time=60.0 if i < 3 else None,
            severity=2
        ))

    # 创建医生D003的告警（混合）
    for i in range(5):
        logs.append(AlertLogEntry(
            alert_id=f"alert_{i+200}",
            alert_type="vital_sign_abnormal",
            doctor_id="D003",
            dept="内科",
            timestamp=base_time + timedelta(days=i),
            responded=i % 2 == 0,
            response_time=45.0 if i % 2 == 0 else None,
            severity=3
        ))

    return logs


def create_ranker(alert_logs):
    """创建告警类型排序器"""
    ranker = AlertTypeRanker(alert_logs)
    # ranker会通过get_overall_ranking()等方法自动计算统计数据
    return ranker


class TestHTMLReportGenerator:
    """HTML报告生成器测试类"""

    def test_init(self):
        """测试初始化"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        assert generator is not None
        assert len(generator.alert_logs) == len(logs)
        assert len(generator.profiles) == 3
        assert generator.ranker is ranker

    def test_generate_doctor_html(self):
        """测试生成医生HTML报告"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)
        html = generator.generate_doctor_html("D001")

        assert html is not None
        assert len(html) > 0
        assert "D001" in html
        assert "HTML" in html or "<html" in html.lower()
        assert "内科" in html

    def test_generate_doctor_html_not_found(self):
        """测试生成不存在的医生HTML报告"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)
        html = generator.generate_doctor_html("D999")

        assert "未找到" in html or "错误" in html or "error" in html.lower()

    def test_generate_overall_html(self):
        """测试生成整体HTML报告"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)
        html = generator.generate_overall_html()

        assert html is not None
        assert len(html) > 0
        assert "HIS" in html or "告警" in html
        assert "html" in html.lower()
        # 检查是否包含统计数据
        assert "总告警数" in html or "total" in html.lower()

    def test_format_percentage(self):
        """测试百分比格式化"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        assert generator._format_percentage(0.8) == "80.0%"
        assert generator._format_percentage(0.123) == "12.3%"
        assert generator._format_percentage(1.0) == "100.0%"
        assert generator._format_percentage(0.0) == "0.0%"

    def test_get_response_rate_color(self):
        """测试响应率颜色映射"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        # 高响应率 - 绿色
        assert generator._get_response_rate_color(0.9) == "#28a745"
        # 中等响应率 - 黄色
        assert generator._get_response_rate_color(0.6) == "#ffc107"
        # 较低响应率 - 橙色
        assert generator._get_response_rate_color(0.4) == "#fd7e14"
        # 低响应率 - 红色
        assert generator._get_response_rate_color(0.2) == "#dc3545"

    def test_get_heatmap_cell_color(self):
        """测试热力图单元格颜色"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        # 测试不同响应率对应的颜色
        color1, text1 = generator._get_heatmap_cell_color(0.9)
        color2, text2 = generator._get_heatmap_cell_color(0.5)
        color3, text3 = generator._get_heatmap_cell_color(0.1)

        # 高响应率应该是深绿色
        assert color1 == "#1a5f1a"
        assert text1 == "#ffffff"
        # 中等响应率应该是黄色
        assert color2 == "#c4a000"
        assert text2 == "#000000"
        # 低响应率应该是深红色
        assert color3 == "#a01010"
        assert text3 == "#ffffff"

    def test_generate_bar_chart_svg(self):
        """测试生成柱状图SVG"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        data = {"类型A": 0.8, "类型B": 0.6, "类型C": 0.4}
        svg = generator._generate_bar_chart_svg(data, "测试图表")

        assert svg is not None
        assert len(svg) > 0
        assert "<svg" in svg
        assert "</svg>" in svg
        assert "测试图表" in svg

    def test_generate_bar_chart_svg_empty(self):
        """测试空数据的柱状图"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        svg = generator._generate_bar_chart_svg({}, "空图表")
        assert svg == ""

    def test_generate_line_chart_svg(self):
        """测试生成折线图SVG"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        data = {0: 0.5, 1: 0.6, 2: 0.7, 3: 0.8, 4: 0.9}
        svg = generator._generate_line_chart_svg(data, "测试折线图")

        assert svg is not None
        assert len(svg) > 0
        assert "<svg" in svg
        assert "测试折线图" in svg

    def test_generate_line_chart_svg_single_point(self):
        """测试单点折线图（不应渲染路径）"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        data = {0: 0.5}
        svg = generator._generate_line_chart_svg(data, "单点图")
        # 单点数据不应生成路径
        assert "<path" not in svg or "M " not in svg

    def test_generate_heatmap_data(self):
        """测试热力图数据生成"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        depts, alert_types, heatmap_data = generator._generate_heatmap_data()

        assert len(depts) > 0
        assert len(alert_types) > 0
        assert len(heatmap_data) == len(depts)
        for row in heatmap_data:
            assert len(row) == len(alert_types)

    def test_generate_heatmap_svg(self):
        """测试生成热力图SVG"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        svg = generator._generate_heatmap_svg()

        assert svg is not None
        assert len(svg) > 0
        assert "<svg" in svg
        assert "热力图" in svg or "heatmap" in svg.lower()

    def test_generate_heatmap_svg_empty(self):
        """测试空数据的热力图"""
        logs = []
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = AlertTypeRanker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        svg = generator._generate_heatmap_svg()
        assert svg == ""

    def test_error_html(self):
        """测试错误HTML生成"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        html = generator._generate_error_html("测试错误信息")
        assert "测试错误信息" in html
        assert "html" in html.lower() or "<html" in html.lower()

    def test_dept_stats_calculation(self):
        """测试科室统计计算"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        assert "内科" in generator._dept_stats
        assert "外科" in generator._dept_stats
        assert generator._dept_stats["内科"]["n_doctors"] == 2  # D001和D003
        assert generator._dept_stats["外科"]["n_doctors"] == 1  # D002

    def test_overall_stats_calculation(self):
        """测试整体统计计算"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        assert generator._overall_stats["total_alerts"] == len(logs)
        assert generator._overall_stats["n_doctors"] == 3
        assert generator._overall_stats["n_depts"] == 2
        assert "overall_response_rate" in generator._overall_stats

    def test_html_contains_css(self):
        """测试生成的HTML包含内联CSS"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        doctor_html = generator.generate_doctor_html("D001")
        overall_html = generator.generate_overall_html()

        # 检查是否有style标签或内联样式
        assert "<style>" in doctor_html or "style=" in doctor_html
        assert "<style>" in overall_html or "style=" in overall_html

    def test_html_contains_svg_charts(self):
        """测试HTML包含SVG图表"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        overall_html = generator.generate_overall_html()

        # 整体报告应该包含SVG图表
        assert "<svg" in overall_html

    def test_html_contains_response_rate_info(self):
        """测试HTML包含响应率信息"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        generator = HTMLReportGenerator(logs, profiles, ranker)

        doctor_html = generator.generate_doctor_html("D001")

        # 应该包含百分比格式的响应率
        assert "%" in doctor_html
        # D001的响应率是100%
        assert "100.0%" in doctor_html or "100%" in doctor_html


class TestHTMLReportGeneratorWithClusterer:
    """带聚类器的HTML报告生成器测试"""

    def test_generate_html_with_clusterer(self):
        """测试带聚类器的HTML生成"""
        logs = create_sample_alert_logs()
        profiler = DoctorProfileBuilder(logs)
        profiles = profiler.build_profiles()
        ranker = create_ranker(logs)

        # 简单聚类 - fit需要的是alert_logs列表，不是profiles
        from src.clusterer import DoctorClusterer
        clusterer = DoctorClusterer(n_clusters=2)
        clusterer.fit(logs)  # 传入告警日志列表

        generator = HTMLReportGenerator(logs, profiles, ranker, clusterer=clusterer)

        html = generator.generate_doctor_html("D001")

        assert html is not None
        assert "聚类" in html or "cluster" in html.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
