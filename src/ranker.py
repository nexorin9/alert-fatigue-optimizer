"""
告警类型优先级排序模块 - 根据响应率和严重程度计算告警类型优先级
"""
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict

from src.models import AlertLogEntry, SeverityLevel


@dataclass
class AlertTypeRanking:
    """
    告警类型优先级排名
    """
    alert_type: str                    # 告警类型
    total_count: int                   # 总告警数
    responded_count: int                # 已响应数
    ignored_count: int                  # 忽略数
    response_rate: float                # 响应率
    avg_severity: float                 # 平均严重程度
    priority_score: float               # 优先级得分（越高越需要优化）
    rank: int                           # 优先级排名


class AlertTypeRanker:
    """
    告警类型优先级排序器
    根据告警的总体响应率和严重程度计算优先级得分
    识别最被忽略的告警类型
    """

    # 优先级计算权重
    SEVERITY_WEIGHT = 0.4               # 严重程度权重
    IGNORE_RATE_WEIGHT = 0.6           # 忽略率权重

    def __init__(self, alert_logs: Optional[List[AlertLogEntry]] = None):
        """
        初始化告警类型优先级排序器

        Args:
            alert_logs: 告警日志列表（可选）
        """
        self._alert_logs: List[AlertLogEntry] = []
        self._stats: Dict[str, Dict] = {}
        if alert_logs:
            self.add_logs(alert_logs)

    def add_logs(self, alert_logs: List[AlertLogEntry]) -> 'AlertTypeRanker':
        """
        添加告警日志

        Args:
            alert_logs: 告警日志列表

        Returns:
            self（支持链式调用）
        """
        self._alert_logs.extend(alert_logs)
        self._recalculate_stats()
        return self

    def _recalculate_stats(self) -> None:
        """重新计算所有告警类型的统计数据"""
        self._stats = defaultdict(lambda: {
            'total': 0,
            'responded': 0,
            'ignored': 0,
            'severity_sum': 0,
        })

        for alert in self._alert_logs:
            stats = self._stats[alert.alert_type]
            stats['total'] += 1
            stats['severity_sum'] += alert.severity
            if alert.responded:
                stats['responded'] += 1
            else:
                stats['ignored'] += 1

        # 计算响应率和平均严重程度
        for at, stats in self._stats.items():
            if stats['total'] > 0:
                stats['response_rate'] = stats['responded'] / stats['total']
                stats['avg_severity'] = stats['severity_sum'] / stats['total']
            else:
                stats['response_rate'] = 0.0
                stats['avg_severity'] = 0.0

    def calculate_priority_score(self, alert_type: str) -> float:
        """
        计算指定告警类型的优先级得分

        优先级得分综合考虑：
        1. 忽略率（1 - 响应率）：忽略率越高，优先级越高
        2. 严重程度：严重程度越高，优先级越高

        公式: priority_score = ignore_rate_weight * (1 - response_rate) + severity_weight * normalized_severity

        Args:
            alert_type: 告警类型

        Returns:
            优先级得分（0.0-1.0），得分越高越需要优化
        """
        stats = self._stats.get(alert_type)
        if not stats or stats['total'] == 0:
            return 0.0

        # 忽略率
        ignore_rate = 1.0 - stats['response_rate']

        # 归一化严重程度（1-4 -> 0-1）
        normalized_severity = (stats['avg_severity'] - 1.0) / 3.0

        # 综合得分
        priority_score = (
            self.IGNORE_RATE_WEIGHT * ignore_rate +
            self.SEVERITY_WEIGHT * normalized_severity
        )

        return round(priority_score, 4)

    def get_overall_ranking(self) -> List[AlertTypeRanking]:
        """
        获取所有告警类型的优先级排名

        Returns:
            按优先级得分降序排列的告警类型排名列表
        """
        rankings = []

        for alert_type, stats in self._stats.items():
            priority_score = self.calculate_priority_score(alert_type)
            rankings.append(AlertTypeRanking(
                alert_type=alert_type,
                total_count=stats['total'],
                responded_count=stats['responded'],
                ignored_count=stats['ignored'],
                response_rate=stats['response_rate'],
                avg_severity=stats['avg_severity'],
                priority_score=priority_score,
                rank=0,  # 稍后填充
            ))

        # 按优先级得分降序排列
        rankings.sort(key=lambda x: x.priority_score, reverse=True)

        # 填充排名
        for i, ranking in enumerate(rankings):
            ranking.rank = i + 1

        return rankings

    def get_top_neglected(self, n: int = 3) -> List[AlertTypeRanking]:
        """
        获取最被忽略的N个告警类型

        Args:
            n: 返回数量，默认为3

        Returns:
            最被忽略的告警类型列表
        """
        all_rankings = self.get_overall_ranking()
        return all_rankings[:n]

    def get_alert_type_stats(self, alert_type: str) -> Optional[Dict]:
        """
        获取指定告警类型的详细统计

        Args:
            alert_type: 告警类型

        Returns:
            统计信息字典，若不存在返回None
        """
        stats = self._stats.get(alert_type)
        if not stats:
            return None

        return {
            'alert_type': alert_type,
            'total_count': stats['total'],
            'responded_count': stats['responded'],
            'ignored_count': stats['ignored'],
            'response_rate': stats['response_rate'],
            'avg_severity': stats['avg_severity'],
            'priority_score': self.calculate_priority_score(alert_type),
        }

    def get_all_alert_types(self) -> List[str]:
        """
        获取所有告警类型

        Returns:
            告警类型列表
        """
        return list(self._stats.keys())

    def get_stats_summary(self) -> Dict:
        """
        获取统计摘要

        Returns:
            包含整体统计信息的字典
        """
        if not self._stats:
            return {
                'total_alert_types': 0,
                'total_alerts': 0,
                'overall_response_rate': 0.0,
            }

        total_alerts = sum(s['total'] for s in self._stats.values())
        total_responded = sum(s['responded'] for s in self._stats.values())

        return {
            'total_alert_types': len(self._stats),
            'total_alerts': total_alerts,
            'overall_response_rate': total_responded / total_alerts if total_alerts > 0 else 0.0,
        }