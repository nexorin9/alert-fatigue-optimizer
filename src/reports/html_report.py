"""
HTML可视化报告生成器 - 生成交互式HTML报告（含热力图、柱状图、折线图）
使用内联CSS无外部依赖
"""
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from collections import defaultdict

from src.models import AlertLogEntry, DoctorProfile
from src.profiler import DoctorProfileBuilder
from src.ranker import AlertTypeRanker
from src.clusterer import DoctorClusterer
from src.bayesian_optimizer import ThresholdOptimizer


class HTMLReportGenerator:
    """
    HTML报告生成器
    生成交互式HTML可视化报告
    """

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
        初始化HTML报告生成器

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

        # 预计算统计数据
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

    def _format_percentage(self, value: float) -> str:
        """格式化百分比"""
        return f"{value * 100:.1f}%"

    def _get_response_rate_color(self, rate: float) -> str:
        """根据响应率获取颜色（渐变：红->黄->绿）"""
        if rate >= 0.8:
            return "#28a745"  # 绿色
        elif rate >= 0.6:
            return "#ffc107"  # 黄色
        elif rate >= 0.4:
            return "#fd7e14"  # 橙色
        else:
            return "#dc3545"  # 红色

    def _get_heatmap_cell_color(self, rate: float) -> Tuple[str, str]:
        """获取热力图单元格颜色和文字颜色"""
        # 将0-1的响应率映射到渐变色（深红到深绿）
        if rate >= 0.8:
            color = "#1a5f1a"  # 深绿
            text_color = "#ffffff"
        elif rate >= 0.6:
            color = "#4a9f4a"
            text_color = "#ffffff"
        elif rate >= 0.4:
            color = "#c4a000"  # 黄色
            text_color = "#000000"
        elif rate >= 0.2:
            color = "#d4700a"  # 橙色
            text_color = "#ffffff"
        else:
            color = "#a01010"  # 深红
            text_color = "#ffffff"
        return color, text_color

    def _generate_bar_chart_svg(self, data: Dict[str, float], title: str, width: int = 400, height: int = 200) -> str:
        """生成柱状图SVG"""
        if not data:
            return ""

        sorted_items = sorted(data.items(), key=lambda x: x[1], reverse=True)
        max_value = max(data.values()) if data else 1.0
        bar_height = 20
        bar_spacing = 5
        label_width = 100
        chart_width = width - label_width - 60
        chart_height = len(sorted_items) * (bar_height + bar_spacing)
        total_height = max(height, chart_height + 40)

        svg_parts = [
            f'<svg width="{width}" height="{total_height}" xmlns="http://www.w3.org/2000/svg">',
            f'<style>',
            f'.bar {{ fill: #4a90d9; }}',
            f'.bar-low {{ fill: #dc3545; }}',
            f'.bar-mid {{ fill: #ffc107; }}',
            f'.bar-high {{ fill: #28a745; }}',
            f'.label {{ font-family: Arial, sans-serif; font-size: 11px; fill: #333; }}',
            f'.value {{ font-family: Arial, sans-serif; font-size: 10px; fill: #666; }}',
            f'.title {{ font-family: Arial, sans-serif; font-size: 12px; font-weight: bold; fill: #333; }}',
            f'</style>',
            f'<text x="{width//2}" y="18" text-anchor="middle" class="title">{title}</text>',
        ]

        for i, (label, value) in enumerate(sorted_items[:8]):  # 最多显示8个
            y = 35 + i * (bar_height + bar_spacing)
            bar_width = (value / max_value) * chart_width if max_value > 0 else 0

            # 根据值的大小选择颜色
            if value >= 0.8:
                bar_class = "bar-high"
            elif value >= 0.5:
                bar_class = "bar-mid"
            else:
                bar_class = "bar-low"

            svg_parts.append(
                f'<text x="{label_width - 5}" y="{y + 14}" text-anchor="end" class="label">'
                f'{label[:10]}</text>'
            )
            svg_parts.append(
                f'<rect x="{label_width}" y="{y}" width="{bar_width}" height="{bar_height}" '
                f'rx="3" class="{bar_class}" opacity="0.8"/>'
            )
            svg_parts.append(
                f'<text x="{label_width + bar_width + 5}" y="{y + 14}" class="value">'
                f'{self._format_percentage(value)}</text>'
            )

        svg_parts.append('</svg>')
        return "\n".join(svg_parts)

    def _generate_line_chart_svg(self, data: Dict[int, float], title: str, width: int = 400, height: int = 180) -> str:
        """生成折线图SVG"""
        if not data:
            return ""

        # 按键排序
        sorted_items = sorted(data.items())
        points = [(k, v) for k, v in sorted_items]

        chart_left = 40
        chart_right = width - 20
        chart_top = 20
        chart_bottom = height - 30
        chart_width = chart_right - chart_left
        chart_height = chart_bottom - chart_top

        # 生成路径
        if len(points) > 1:
            x_step = chart_width / (len(points) - 1) if len(points) > 1 else 0
            path_parts = []
            for i, (x, y) in enumerate(points):
                px = chart_left + i * x_step
                py = chart_bottom - (y * chart_height)
                path_parts.append(f"{px:.1f},{py:.1f}")

            path_d = f"M {' L '.join(path_parts)}"

            # 生成点
            circles = []
            for i, (x, y) in enumerate(points):
                px = chart_left + i * x_step
                py = chart_bottom - (y * chart_height)
                color = self._get_response_rate_color(y)
                circles.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
                )

            svg_parts = [
                f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">',
                f'<style>',
                f'.line {{ fill: none; stroke: #4a90d9; stroke-width: 2; }}',
                f'.grid {{ stroke: #e0e0e0; stroke-width: 1; }}',
                f'.label {{ font-family: Arial, sans-serif; font-size: 10px; fill: #666; }}',
                f'.title {{ font-family: Arial, sans-serif; font-size: 12px; font-weight: bold; fill: #333; }}',
                f'</style>',
                f'<text x="{width//2}" y="14" text-anchor="middle" class="title">{title}</text>',
                # 网格线
                f'<line x1="{chart_left}" y1="{chart_bottom}" x2="{chart_right}" y2="{chart_bottom}" class="grid"/>',
                f'<line x1="{chart_left}" y1="{chart_top}" x2="{chart_right}" y2="{chart_top}" class="grid"/>',
                # X轴标签
                f'<text x="{chart_left}" y="{chart_bottom + 15}" class="label">0</text>',
                f'<text x="{chart_right}" y="{chart_bottom + 15}" text-anchor="end" class="label">{len(points)-1}</text>',
                # 路径和点
                f'<path d="{path_d}" class="line"/>',
                *circles,
                '</svg>'
            ]
            return "\n".join(svg_parts)

        return ""

    def _generate_heatmap_data(self) -> Tuple[List[str], List[str], List[List[float]]]:
        """生成热力图数据：科室×告警类型响应率"""
        depts = sorted(self._dept_stats.keys())
        alert_types = list(self.ranker.get_all_alert_types()) if self.ranker else []

        # 构建科室×告警类型的响应率矩阵
        heatmap_data = []
        for dept in depts:
            dept_alerts = [a for a in self.alert_logs if a.dept == dept]
            row = []
            for at in alert_types:
                at_alerts = [a for a in dept_alerts if a.alert_type == at]
                if at_alerts:
                    responded = sum(1 for a in at_alerts if a.responded)
                    rate = responded / len(at_alerts)
                else:
                    rate = 0.0
                row.append(rate)
            heatmap_data.append(row)

        return depts, alert_types, heatmap_data

    def _generate_heatmap_svg(self, width: int = 500, height: int = 300) -> str:
        """生成热力图SVG（科室×告警类型响应率）"""
        depts, alert_types, heatmap_data = self._generate_heatmap_data()

        if not depts or not alert_types:
            return ""

        cell_width = min(60, (width - 120) // len(alert_types))
        cell_height = min(30, (height - 60) // len(depts))
        label_width = 80
        legend_width = 20

        svg_width = label_width + len(alert_types) * cell_width + legend_width + 20
        svg_height = 40 + len(depts) * cell_height + 40

        svg_parts = [
            f'<svg width="{svg_width}" height="{svg_height}" xmlns="http://www.w3.org/2000/svg">',
            f'<style>',
            f'.cell-text {{ font-family: Arial, sans-serif; font-size: 9px; fill: #fff; text-anchor: middle; dominant-baseline: middle; }}',
            f'.row-label {{ font-family: Arial, sans-serif; font-size: 10px; fill: #333; text-anchor: end; }}',
            f'.col-label {{ font-family: Arial, sans-serif; font-size: 9px; fill: #333; text-anchor: middle; transform: rotate(-30deg); transform-origin: center; }}',
            f'.title {{ font-family: Arial, sans-serif; font-size: 12px; font-weight: bold; fill: #333; }}',
            f'.legend-text {{ font-family: Arial, sans-serif; font-size: 8px; fill: #666; }}',
            f'</style>',
            f'<text x="{svg_width//2}" y="15" text-anchor="middle" class="title">科室×告警类型 响应率热力图</text>',
        ]

        # 绘制列标签（告警类型）
        for j, at in enumerate(alert_types):
            x = label_width + j * cell_width + cell_width // 2
            svg_parts.append(
                f'<text x="{x}" y="35" class="col-label">{at[:8]}</text>'
            )

        # 绘制热力图单元格
        for i, (dept, row) in enumerate(zip(depts, heatmap_data)):
            # 行标签
            svg_parts.append(
                f'<text x="{label_width - 5}" y="{50 + i * cell_height + cell_height//2 + 4}" class="row-label">{dept[:8]}</text>'
            )

            for j, rate in enumerate(row):
                x = label_width + j * cell_width
                y = 45 + i * cell_height
                color, text_color = self._get_heatmap_cell_color(rate)

                svg_parts.append(
                    f'<rect x="{x}" y="{y}" width="{cell_width-1}" height="{cell_height-1}" fill="{color}" rx="2"/>'
                )
                svg_parts.append(
                    f'<text x="{x + cell_width//2}" y="{y + cell_height//2 + 3}" class="cell-text" fill="{text_color}">'
                    f'{self._format_percentage(rate)}</text>'
                )

        # 图例
        legend_x = label_width + len(alert_types) * cell_width + 10
        legend_labels = ["<20%", "20-40%", "40-60%", "60-80%", ">80%"]
        legend_colors = ["#a01010", "#d4700a", "#c4a000", "#4a9f4a", "#1a5f1a"]

        svg_parts.append(f'<text x="{legend_x}" y="45" class="title" font-size="9">图例</text>')
        for k, (label, col) in enumerate(zip(legend_labels, legend_colors)):
            ly = 60 + k * 20
            svg_parts.append(
                f'<rect x="{legend_x}" y="{ly}" width="15" height="15" fill="{col}" rx="2"/>'
            )
            svg_parts.append(
                f'<text x="{legend_x + 20}" y="{ly + 11}" class="legend-text">{label}</text>'
            )

        svg_parts.append('</svg>')
        return "\n".join(svg_parts)

    def generate_doctor_html(self, doctor_id: str) -> str:
        """
        生成指定医生的HTML报告

        Args:
            doctor_id: 医生工号

        Returns:
            HTML格式的报告
        """
        profile = self.profiles.get(doctor_id)
        if not profile:
            return self._generate_error_html(f"未找到医生: {doctor_id}")

        # 计算该医生的统计数据
        hourly_data = profile.hourly_response_rate if profile.hourly_response_rate else {}
        dayofweek_data = profile.dayofweek_response_rate if profile.dayofweek_response_rate else {}

        # 按时段分组的小时数据
        hour_bins = {
            "凌晨(0-6)": [hourly_data.get(h, 0) for h in range(0, 6) if h in hourly_data],
            "早班(6-9)": [hourly_data.get(h, 0) for h in range(6, 9) if h in hourly_data],
            "上午(9-12)": [hourly_data.get(h, 0) for h in range(9, 12) if h in hourly_data],
            "午间(12-14)": [hourly_data.get(h, 0) for h in range(12, 14) if h in hourly_data],
            "下午(14-18)": [hourly_data.get(h, 0) for h in range(14, 18) if h in hourly_data],
            "晚班(18-22)": [hourly_data.get(h, 0) for h in range(18, 22) if h in hourly_data],
            "夜间(22-24)": [hourly_data.get(h, 0) for h in range(22, 24) if h in hourly_data],
        }

        # 计算各时段平均值
        hour_bin_avg = {}
        for bin_name, values in hour_bins.items():
            if values:
                hour_bin_avg[bin_name] = sum(values) / len(values)
            else:
                hour_bin_avg[bin_name] = 0.0

        # 星期数据
        dow_data = {self.WEEKDAY_NAMES[d]: dayofweek_data.get(d, 0) for d in range(7)}

        # 生成柱状图
        alert_type_chart = self._generate_bar_chart_svg(
            profile.alert_type_response_rate,
            "告警类型响应率",
            width=450,
            height=200
        )

        hour_chart = self._generate_bar_chart_svg(
            hour_bin_avg,
            "时段响应率",
            width=400,
            height=180
        )

        dow_chart = self._generate_bar_chart_svg(
            dow_data,
            "星期响应率",
            width=400,
            height=180
        )

        # 聚类信息
        cluster_html = ""
        if self.clusterer:
            try:
                cluster_id = self.clusterer.predict(doctor_id)
                cluster_info = self.clusterer.get_cluster_info(cluster_id)
                similar = self.clusterer.find_similar_doctors(doctor_id, top_k=3)

                cluster_html = f"""
                <div class="section">
                    <h3>聚类分析</h3>
                    <table class="info-table">
                        <tr><td class="label">聚类ID</td><td>{cluster_id}</td></tr>
                        <tr><td class="label">聚类平均响应率</td><td>{self._format_percentage(cluster_info.avg_response_rate)}</td></tr>
                        <tr><td class="label">聚类内医生数</td><td>{len(cluster_info.doctor_ids)}</td></tr>
                    </table>
                    <h4>相似医生 (Top 3)</h4>
                    <ul>
                        {"".join(f'<li>{sim_id} ({self.profiles.get(sim_id, None) and self.profiles[sim_id].dept or "未知"}) - 相似度: {sim:.2%}</li>' for sim_id, sim in similar)}
                    </ul>
                </div>
                """
            except Exception:
                cluster_html = ""

        # 阈值优化建议
        threshold_html = ""
        if self.optimizer:
            try:
                alert_types = list(profile.alert_type_count.keys())
                threshold_rows = []
                for at in alert_types[:5]:
                    rec = self.optimizer.get_threshold_recommendation(doctor_id, at)
                    current = rec.get('current_threshold', 0)
                    recommended = rec.get('recommended_threshold', 0)
                    confidence = rec.get('confidence', 0)
                    threshold_rows.append(f"""
                        <tr>
                            <td>{at[:15]}</td>
                            <td>{current:.2f}</td>
                            <td>{recommended:.2f}</td>
                            <td>{self._format_percentage(confidence)}</td>
                        </tr>
                    """)
                if threshold_rows:
                    threshold_html = f"""
                    <div class="section">
                        <h3>阈值优化建议</h3>
                        <table class="data-table">
                            <thead>
                                <tr><th>告警类型</th><th>当前阈值</th><th>推荐阈值</th><th>置信度</th></tr>
                            </thead>
                            <tbody>
                                {"".join(threshold_rows)}
                            </tbody>
                        </table>
                    </div>
                    """
            except Exception:
                threshold_html = ""

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医生响应率分析报告 - {doctor_id}</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background: #f5f5f5; color: #333; line-height: 1.6; }}
        .container {{ max-width: 1000px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #4a90d9 0%, #2d6bb8 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
        .header h1 {{ font-size: 24px; margin-bottom: 10px; }}
        .header .subtitle {{ opacity: 0.9; font-size: 14px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); text-align: center; }}
        .stat-card .value {{ font-size: 28px; font-weight: bold; color: #4a90d9; }}
        .stat-card .label {{ font-size: 12px; color: #666; margin-top: 5px; }}
        .section {{ background: white; padding: 25px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
        .section h3 {{ color: #2d6bb8; border-bottom: 2px solid #4a90d9; padding-bottom: 10px; margin-bottom: 15px; font-size: 16px; }}
        .section h4 {{ color: #555; margin: 15px 0 10px; font-size: 14px; }}
        .info-table {{ width: 100%; border-collapse: collapse; }}
        .info-table td {{ padding: 8px 12px; border-bottom: 1px solid #eee; }}
        .info-table .label {{ font-weight: 600; color: #666; width: 40%; }}
        .data-table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        .data-table th, .data-table td {{ padding: 10px 12px; text-align: left; border-bottom: 1px solid #eee; }}
        .data-table th {{ background: #f8f9fa; font-weight: 600; color: #555; }}
        .data-table tr:hover {{ background: #f8f9fa; }}
        .charts-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 20px; margin-top: 15px; }}
        .chart-container {{ background: white; padding: 15px; border-radius: 8px; border: 1px solid #eee; text-align: center; }}
        .chart-container svg {{ max-width: 100%; height: auto; }}
        ul {{ list-style: none; padding-left: 0; }}
        ul li {{ padding: 5px 0; border-bottom: 1px solid #f0f0f0; }}
        ul li:last-child {{ border-bottom: none; }}
        .footer {{ text-align: center; color: #999; font-size: 12px; margin-top: 30px; padding: 20px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>👨‍⚕️ 医生响应率分析报告</h1>
            <div class="subtitle">医生工号: {doctor_id} | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">{profile.total_alerts}</div>
                <div class="label">总告警数</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: #28a745;">{profile.responded_count}</div>
                <div class="label">已响应</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: #dc3545;">{profile.ignored_count}</div>
                <div class="label">已忽略</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: {self._get_response_rate_color(profile.overall_response_rate)};">{self._format_percentage(profile.overall_response_rate)}</div>
                <div class="label">总体响应率</div>
            </div>
        </div>

        <div class="section">
            <h3>📋 基本信息</h3>
            <table class="info-table">
                <tr><td class="label">医生工号</td><td>{doctor_id}</td></tr>
                <tr><td class="label">所属科室</td><td>{profile.dept}</td></tr>
                <tr><td class="label">总告警数</td><td>{profile.total_alerts}</td></tr>
                <tr><td class="label">已响应数</td><td>{profile.responded_count}</td></tr>
                <tr><td class="label">忽略数</td><td>{profile.ignored_count}</td></tr>
            </table>
        </div>

        <div class="section">
            <h3>📊 告警类型响应率</h3>
            <table class="data-table">
                <thead>
                    <tr><th>告警类型</th><th>告警数</th><th>响应率</th></tr>
                </thead>
                <tbody>
                    {''.join(f'<tr><td>{at[:20]}</td><td>{profile.alert_type_count.get(at, 0)}</td><td style="color:{self._get_response_rate_color(profile.alert_type_response_rate.get(at, 0))}">{self._format_percentage(profile.alert_type_response_rate.get(at, 0))}</td></tr>' for at in sorted(profile.alert_type_count.keys(), key=lambda x: profile.alert_type_count.get(x, 0), reverse=True))}
                </tbody>
            </table>
        </div>

        <div class="charts-grid">
            <div class="chart-container">
                {alert_type_chart}
            </div>
        </div>

        <div class="section">
            <h3>⏰ 时段响应率分布</h3>
            <div class="charts-grid">
                <div class="chart-container">
                    {hour_chart}
                </div>
                <div class="chart-container">
                    {dow_chart}
                </div>
            </div>
        </div>

        {cluster_html}

        {threshold_html}

        <div class="footer">
            HIS告警疲劳分析系统 | 数据仅供参考，实际数据以系统为准
        </div>
    </div>
</body>
</html>"""

        return html

    def generate_overall_html(self) -> str:
        """
        生成系统整体的HTML报告

        Returns:
            HTML格式的整体报告
        """
        # 生成科室响应率柱状图
        dept_rates = {dept: stats['response_rate'] for dept, stats in self._dept_stats.items()}
        dept_chart = self._generate_bar_chart_svg(dept_rates, "科室响应率排名", width=450, height=200)

        # 获取告警类型优先级排名
        rankings = self.ranker.get_overall_ranking() if self.ranker else []
        at_rates = {r.alert_type: r.response_rate for r in rankings}
        at_chart = self._generate_bar_chart_svg(at_rates, "告警类型响应率", width=450, height=200)

        # 生成热力图
        heatmap = self._generate_heatmap_svg(width=500, height=300)

        # 告警类型优先级表格
        ranking_rows = ""
        if rankings:
            ranking_rows = "\n".join([
                f"""<tr>
                    <td>{r.rank}</td>
                    <td>{r.alert_type[:15]}</td>
                    <td>{r.total_count}</td>
                    <td style="color:{self._get_response_rate_color(r.response_rate)}">{self._format_percentage(r.response_rate)}</td>
                    <td>{r.priority_score:.2f}</td>
                    <td>{"🔴 严重忽视" if r.response_rate < 0.3 else "🟡 需关注" if r.response_rate < 0.5 else "🟢 正常"}</td>
                </tr>"""
                for r in rankings
            ])

        # 高忽视告警类型
        top_neglected = self.ranker.get_top_neglected(n=5) if self.ranker else []
        neglected_rows = ""
        if top_neglected:
            neglected_rows = "\n".join([
                f"""<tr>
                    <td>{r.alert_type[:15]}</td>
                    <td>{r.ignored_count}</td>
                    <td style="color:{self._get_response_rate_color(r.response_rate)}">{self._format_percentage(r.response_rate)}</td>
                    <td>{r.priority_score:.2f}</td>
                </tr>"""
                for r in top_neglected
            ])

        # 聚类摘要
        cluster_summary_html = ""
        if self.clusterer:
            try:
                summary = self.clusterer.get_cluster_summary()
                cluster_rows = "\n".join([
                    f"""<tr>
                        <td>{c['cluster_id']}</td>
                        <td>{c['n_members']}</td>
                        <td style="color:{self._get_response_rate_color(c['avg_response_rate'])}">{self._format_percentage(c['avg_response_rate'])}</td>
                    </tr>"""
                    for c in sorted(summary['clusters'], key=lambda x: x['avg_response_rate'], reverse=True)
                ])
                cluster_summary_html = f"""
                <div class="section">
                    <h3>👥 医生聚类分析</h3>
                    <div class="stats-grid" style="margin-bottom: 15px;">
                        <div class="stat-card">
                            <div class="value">{summary['n_clusters']}</div>
                            <div class="label">聚类数量</div>
                        </div>
                        <div class="stat-card">
                            <div class="value">{summary['n_doctors']}</div>
                            <div class="label">医生总数</div>
                        </div>
                    </div>
                    <table class="data-table">
                        <thead>
                            <tr><th>聚类ID</th><th>医生数</th><th>平均响应率</th></tr>
                        </thead>
                        <tbody>
                            {cluster_rows}
                        </tbody>
                    </table>
                </div>
                """
            except Exception:
                cluster_summary_html = ""

        # 优化建议
        low_response_depts = [
            (dept, stats) for dept, stats in self._dept_stats.items()
            if stats['response_rate'] < 0.5
        ]
        high_response_depts = [
            (dept, stats) for dept, stats in self._dept_stats.items()
            if stats['response_rate'] > 0.7
        ]

        suggestions = []
        if low_response_depts:
            suggestions.append(f"<li><strong>重点关注科室</strong>：{', '.join([d for d, _ in sorted(low_response_depts, key=lambda x: x[1]['response_rate'])])} 响应率低于50%，建议调查原因并采取干预措施。</li>")
        if high_response_depts:
            suggestions.append(f"<li><strong>优秀科室</strong>：{', '.join([d for d, _ in sorted(high_response_depts, key=lambda x: x[1]['response_rate'], reverse=True)[:3]])} 响应率超过70%，可总结推广其经验。</li>")
        if top_neglected and top_neglected[0].response_rate < 0.4:
            suggestions.append(f"<li><strong>告警类型优化</strong>：{top_neglected[0].alert_type} 响应率过低，建议优化告警触发条件或增加多级提醒。</li>")

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>HIS告警疲劳分析系统 - 整体分析报告</title>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background: #f5f5f5; color: #333; line-height: 1.6; }}
        .container {{ max-width: 1100px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #2d6bb8 0%, #1a4a8a 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
        .header h1 {{ font-size: 26px; margin-bottom: 10px; }}
        .header .subtitle {{ opacity: 0.9; font-size: 14px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); text-align: center; }}
        .stat-card .value {{ font-size: 28px; font-weight: bold; color: #4a90d9; }}
        .stat-card .label {{ font-size: 12px; color: #666; margin-top: 5px; }}
        .section {{ background: white; padding: 25px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
        .section h3 {{ color: #2d6bb8; border-bottom: 2px solid #4a90d9; padding-bottom: 10px; margin-bottom: 15px; font-size: 16px; }}
        .section h4 {{ color: #555; margin: 15px 0 10px; font-size: 14px; }}
        .data-table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        .data-table th, .data-table td {{ padding: 10px 12px; text-align: left; border-bottom: 1px solid #eee; }}
        .data-table th {{ background: #f8f9fa; font-weight: 600; color: #555; }}
        .data-table tr:hover {{ background: #f8f9fa; }}
        .charts-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 20px; margin-top: 15px; }}
        .chart-container {{ background: white; padding: 15px; border-radius: 8px; border: 1px solid #eee; text-align: center; }}
        .chart-container svg {{ max-width: 100%; height: auto; }}
        .heatmap-container {{ display: flex; justify-content: center; margin-top: 15px; }}
        .heatmap-container svg {{ max-width: 100%; height: auto; }}
        .suggestions {{ background: #fff3cd; border: 1px solid #ffc107; border-radius: 8px; padding: 20px; }}
        .suggestions h3 {{ color: #856404; border-bottom-color: #ffc107; }}
        .suggestions ul {{ padding-left: 20px; }}
        .suggestions li {{ margin: 10px 0; color: #856404; }}
        .highlight-box {{ background: #d4edda; border: 1px solid #28a745; border-radius: 8px; padding: 15px; margin-top: 15px; }}
        .highlight-box h4 {{ color: #155724; margin-bottom: 10px; }}
        .footer {{ text-align: center; color: #999; font-size: 12px; margin-top: 30px; padding: 20px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 HIS告警疲劳分析系统</h1>
            <div class="subtitle">整体分析报告 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">{self._overall_stats['total_alerts']}</div>
                <div class="label">总告警数</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: #28a745;">{self._overall_stats['total_responded']}</div>
                <div class="label">已响应</div>
            </div>
            <div class="stat-card">
                <div class="value" style="color: {self._get_response_rate_color(self._overall_stats['overall_response_rate'])};">{self._format_percentage(self._overall_stats['overall_response_rate'])}</div>
                <div class="label">总体响应率</div>
            </div>
            <div class="stat-card">
                <div class="value">{self._overall_stats['n_doctors']}</div>
                <div class="label">监控医生数</div>
            </div>
            <div class="stat-card">
                <div class="value">{self._overall_stats['n_depts']}</div>
                <div class="label">覆盖科室数</div>
            </div>
        </div>

        <div class="section">
            <h3>📈 科室与告警类型分析</h3>
            <div class="charts-grid">
                <div class="chart-container">
                    {dept_chart}
                </div>
                <div class="chart-container">
                    {at_chart}
                </div>
            </div>
        </div>

        <div class="section">
            <h3>🔥 响应率热力图（科室×告警类型）</h3>
            <div class="heatmap-container">
                {heatmap}
            </div>
        </div>

        <div class="section">
            <h3>🏆 告警类型优先级排名</h3>
            <table class="data-table">
                <thead>
                    <tr><th>排名</th><th>告警类型</th><th>告警数</th><th>响应率</th><th>优先级得分</th><th>状态</th></tr>
                </thead>
                <tbody>
                    {ranking_rows}
                </tbody>
            </table>
        </div>

        <div class="section">
            <h3>⚠️ 最被忽略的告警类型 (Top 5)</h3>
            <table class="data-table">
                <thead>
                    <tr><th>告警类型</th><th>忽略数</th><th>响应率</th><th>优先级得分</th></tr>
                </thead>
                <tbody>
                    {neglected_rows}
                </tbody>
            </table>
        </div>

        {cluster_summary_html}

        <div class="section suggestions">
            <h3>💡 系统优化建议</h3>
            <ul>
                {''.join(f'<li>{s}</li>' for s in suggestions)}
            </ul>
        </div>

        <div class="section">
            <h3>📊 科室详细统计</h3>
            <table class="data-table">
                <thead>
                    <tr><th>科室</th><th>医生数</th><th>总告警数</th><th>已响应</th><th>响应率</th><th>状态</th></tr>
                </thead>
                <tbody>
                    {''.join(f'''<tr>
                        <td>{dept}</td>
                        <td>{stats['n_doctors']}</td>
                        <td>{stats['total']}</td>
                        <td>{stats['responded']}</td>
                        <td style="color:{self._get_response_rate_color(stats['response_rate'])}">{self._format_percentage(stats['response_rate'])}</td>
                        <td>{"🟢 正常" if stats['response_rate'] >= 0.6 else "🟡 预警" if stats['response_rate'] >= 0.4 else "🔴 危险"}</td>
                    </tr>''' for dept, stats in sorted(self._dept_stats.items(), key=lambda x: x[1]['response_rate'], reverse=True))}
                </tbody>
            </table>
        </div>

        <div class="footer">
            HIS告警疲劳分析系统 | 数据仅供参考，实际数据以系统为准
        </div>
    </div>
</body>
</html>"""

        return html

    def _generate_error_html(self, message: str) -> str:
        """生成错误提示HTML"""
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>错误</title>
    <style>
        body {{ font-family: Arial, sans-serif; background: #f5f5f5; display: flex; justify-content: center; align-items: center; height: 100vh; }}
        .error {{ background: white; padding: 40px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); text-align: center; }}
        .error h1 {{ color: #dc3545; }}
        .error p {{ color: #666; margin-top: 10px; }}
    </style>
</head>
<body>
    <div class="error">
        <h1>⚠️ 出错啦</h1>
        <p>{message}</p>
    </div>
</body>
</html>"""
