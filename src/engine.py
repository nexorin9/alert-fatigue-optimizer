"""
HIS告警疲劳分析主引擎 - 整合所有分析模块，提供统一入口

AlertFatigueEngine 整合以下模块：
- AlertDataLoader: 告警日志数据加载
- DoctorProfileBuilder: 医生响应率画像计算
- BayesianThresholdOptimizer: 贝叶斯阈值动态调整
- DoctorClusterer: 相似医生聚类分析
- AlertTypeRanker: 告警类型优先级排序
- AlertFatigueIndex: 疲劳指数计算
"""
import logging
from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime

from src.models import AlertLogEntry, DoctorProfile
from src.data_loader import AlertDataLoader
from src.profiler import DoctorProfileBuilder
from src.bayesian_optimizer import ThresholdOptimizer
from src.clusterer import DoctorClusterer
from src.ranker import AlertTypeRanker
from src.fatigue_index import AlertFatigueIndex, FatigueResult

# 配置模块级日志记录器
logger = logging.getLogger(__name__)


class AlertFatigueEngine:
    """
    HIS告警疲劳分析主引擎

    提供统一的分析入口，支持：
    - 全量分析：对所有数据进行完整分析
    - 单医生分析：针对特定医生的深度分析
    - 汇总统计：获取整体分析结果
    """

    def __init__(
        self,
        log_path: Optional[str] = None,
        alert_logs: Optional[List[AlertLogEntry]] = None,
        n_clusters: int = 5
    ):
        """
        初始化告警疲劳分析引擎

        Args:
            log_path: 告警日志文件路径（CSV或JSON）
            alert_logs: 告警日志列表（直接传入）
            n_clusters: 聚类数量，默认为5
        """
        # 配置日志
        self._setup_logger()

        # 数据加载器
        self._data_loader: Optional[AlertDataLoader] = None
        self._alert_logs: List[AlertLogEntry] = []

        # 各分析模块
        self._profiler: Optional[DoctorProfileBuilder] = None
        self._optimizer: Optional[ThresholdOptimizer] = None
        self._clusterer: Optional[DoctorClusterer] = None
        self._ranker: Optional[AlertTypeRanker] = None
        self._fatigue_index: Optional[AlertFatigueIndex] = None

        # 分析状态
        self._is_analyzed = False
        self._analysis_time: Optional[datetime] = None
        self._n_clusters = n_clusters

        # 如果提供了数据，直接加载
        if alert_logs:
            logger.info(f"直接传入 {len(alert_logs)} 条告警日志")
            self._alert_logs = alert_logs
            self._initialize_modules()
        elif log_path:
            self.load_data(log_path)

    def _setup_logger(self):
        """设置日志记录器"""
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)

    def load_data(self, log_path: str) -> 'AlertFatigueEngine':
        """
        加载告警日志数据

        Args:
            log_path: 告警日志文件路径（CSV或JSON）

        Returns:
            self（支持链式调用）
        """
        logger.info(f"开始加载数据文件: {log_path}")

        self._data_loader = AlertDataLoader(log_path)

        # 根据文件扩展名选择加载方法
        try:
            if log_path.lower().endswith('.json'):
                self._alert_logs = self._data_loader.load_json(log_path)
            else:
                # 默认当作CSV处理
                self._alert_logs = self._data_loader.load_csv(log_path)

            logger.info(f"数据加载成功: {len(self._alert_logs)} 条记录")

            # 记录加载警告
            warnings = self._data_loader.get_load_warnings()
            if warnings:
                logger.warning(f"数据加载过程中有 {len(warnings)} 条记录解析失败")

        except Exception as e:
            logger.error(f"数据加载失败: {e}")
            raise

        self._initialize_modules()
        return self

    def _initialize_modules(self):
        """初始化所有分析模块"""
        if not self._alert_logs:
            logger.warning("没有告警日志数据，跳过模块初始化")
            return

        logger.info("初始化分析模块...")

        # 初始化医生画像模块
        logger.debug("初始化医生画像模块...")
        self._profiler = DoctorProfileBuilder()
        self._profiler.add_logs(self._alert_logs)
        self._profiler.build_profiles()
        logger.info("医生画像模块初始化完成")

        # 初始化贝叶斯阈值优化器
        logger.debug("初始化贝叶斯阈值优化器...")
        self._optimizer = ThresholdOptimizer()
        self._update_optimizer_from_profiles()
        logger.info("贝叶斯阈值优化器初始化完成")

        # 初始化告警类型优先级排序器
        logger.debug("初始化告警类型优先级排序器...")
        self._ranker = AlertTypeRanker()
        self._ranker.add_logs(self._alert_logs)
        logger.info("告警类型优先级排序器初始化完成")

        # 初始化疲劳指数计算器
        logger.debug("初始化疲劳指数计算器...")
        self._fatigue_index = AlertFatigueIndex()
        self._fatigue_index.add_logs(self._alert_logs)
        logger.info("疲劳指数计算器初始化完成")

        # 初始化聚类器（在全量分析时训练）
        self._clusterer = None
        logger.debug("聚类器待训练，将在 run_full_analysis 时初始化")

    def _update_optimizer_from_profiles(self):
        """从医生画像更新贝叶斯优化器的观测数据"""
        if not self._profiler:
            return

        for doctor_id, profile in self._profiler._profiles.items():
            for alert_type, rate in profile.alert_type_response_rate.items():
                count = profile.alert_type_count.get(alert_type, 0)
                if count > 0:
                    responses = int(rate * count)
                    non_responses = count - responses
                    self._optimizer.update_observations(
                        doctor_id, alert_type, responses, non_responses
                    )

    def run_full_analysis(self) -> Dict[str, Any]:
        """
        执行全量分析

        运行所有分析模块，生成完整的分析报告

        Returns:
            包含全量分析结果的字典
        """
        if not self._alert_logs:
            logger.error("执行全量分析失败: 没有加载数据")
            return {'error': 'No data loaded'}

        logger.info("开始执行全量分析...")
        self._analysis_time = datetime.now()

        try:
            # 确保聚类器已训练
            doctor_ids = self._get_doctor_ids()
            if self._clusterer is None and len(doctor_ids) >= 2:
                logger.info(f"训练医生聚类器 (n_clusters={min(self._n_clusters, len(doctor_ids) - 1)})...")
                self._clusterer = DoctorClusterer(
                    self._alert_logs,
                    n_clusters=min(self._n_clusters, len(doctor_ids) - 1)
                )
                logger.info("聚类器训练完成")

            result = {
                'summary': self.get_summary_stats(),
                'doctor_profiles': self._get_all_doctor_profiles(),
                'alert_type_rankings': self._get_alert_type_rankings(),
                'top_fatigue': self._get_top_fatigue(),
                'cluster_info': self._get_cluster_summary() if self._clusterer else None,
                'analysis_time': self._analysis_time.isoformat() if self._analysis_time else None,
            }

            self._is_analyzed = True
            logger.info(f"全量分析完成: {result['summary']['total_doctors']} 名医生, {result['summary']['total_alerts']} 条告警")
            return result

        except Exception as e:
            logger.error(f"全量分析执行失败: {e}")
            raise

    def analyze_doctor(self, doctor_id: str) -> Dict[str, Any]:
        """
        分析特定医生的告警响应行为

        Args:
            doctor_id: 医生工号

        Returns:
            包含该医生详细分析结果的字典
        """
        if not self._profiler:
            logger.error(f"医生 {doctor_id} 分析失败: 画像模块未初始化")
            return {'error': 'Profiler not initialized'}

        profile = self._profiler.get_profile(doctor_id)
        if not profile:
            logger.warning(f"医生 {doctor_id} 未找到")
            return {'error': f'Doctor {doctor_id} not found'}

        logger.info(f"分析医生 {doctor_id} 的告警响应行为...")

        try:
            # 获取该医生的各项分析结果
            result = {
                'doctor_id': doctor_id,
                'profile': self._format_profile(profile),
                'response_rate_by_type': self._get_doctor_response_by_type(doctor_id),
                'response_rate_by_hour': self._profiler.calculate_response_rate_by_hour(doctor_id),
                'response_rate_by_dayofweek': self._profiler.calculate_response_rate_by_dayofweek(doctor_id),
                'fatigue_index': self._get_doctor_fatigue(doctor_id),
                'threshold_recommendations': self._get_doctor_threshold_recs(doctor_id),
                'cluster_info': self._get_doctor_cluster(doctor_id),
                'similar_doctors': self._get_similar_doctors(doctor_id),
            }

            logger.info(f"医生 {doctor_id} 分析完成")
            return result

        except Exception as e:
            logger.error(f"医生 {doctor_id} 分析过程出错: {e}")
            raise

    def get_summary_stats(self) -> Dict[str, Any]:
        """
        获取分析汇总统计

        Returns:
            包含汇总统计的字典
        """
        if not self._alert_logs:
            return {
                'total_alerts': 0,
                'total_doctors': 0,
                'total_depts': 0,
                'total_alert_types': 0,
                'overall_response_rate': 0.0,
            }

        # 基础统计
        total_alerts = len(self._alert_logs)
        total_responded = sum(1 for a in self._alert_logs if a.responded)

        # 医生和科室统计
        doctor_ids = self._get_doctor_ids()
        depts = set(a.dept for a in self._alert_logs)
        alert_types = set(a.alert_type for a in self._alert_logs)

        # 获取各模块的汇总
        profiler_summary = self._profiler.get_overall_stats() if self._profiler else {}
        ranker_summary = self._ranker.get_stats_summary() if self._ranker else {}
        fatigue_summary = self._fatigue_index.get_summary() if self._fatigue_index else {}

        return {
            'total_alerts': total_alerts,
            'total_responded': total_responded,
            'total_ignored': total_alerts - total_responded,
            'overall_response_rate': total_responded / total_alerts if total_alerts > 0 else 0.0,
            'total_doctors': len(doctor_ids),
            'total_depts': len(depts),
            'total_alert_types': len(alert_types),
            'profiler': profiler_summary,
            'ranker': ranker_summary,
            'fatigue': fatigue_summary,
            'top_neglected_alert_types': [
                {'alert_type': r.alert_type, 'priority_score': r.priority_score}
                for r in (self._ranker.get_top_neglected(3) if self._ranker else [])
            ],
        }

    def _get_doctor_ids(self) -> List[str]:
        """获取所有医生ID"""
        if self._profiler:
            return self._profiler.get_all_doctor_ids()
        return list(set(a.doctor_id for a in self._alert_logs))

    def _format_profile(self, profile: DoctorProfile) -> Dict:
        """格式化医生画像为字典"""
        return {
            'doctor_id': profile.doctor_id,
            'dept': profile.dept,
            'total_alerts': profile.total_alerts,
            'responded_count': profile.responded_count,
            'ignored_count': profile.ignored_count,
            'overall_response_rate': profile.overall_response_rate,
            'alert_type_counts': profile.alert_type_count,
            'avg_response_time': profile.avg_response_time,
        }

    def _get_all_doctor_profiles(self) -> Dict[str, Dict]:
        """获取所有医生画像"""
        if not self._profiler:
            return {}

        profiles = {}
        for doctor_id in self._get_doctor_ids():
            profile = self._profiler.get_profile(doctor_id)
            if profile:
                profiles[doctor_id] = self._format_profile(profile)
        return profiles

    def _get_doctor_response_by_type(self, doctor_id: str) -> Dict[str, float]:
        """获取医生各告警类型的响应率"""
        if not self._profiler:
            return {}

        result = {}
        for doctor_id_key in self._get_doctor_ids():
            if doctor_id_key == doctor_id:
                profile = self._profiler.get_profile(doctor_id)
                if profile:
                    result = dict(profile.alert_type_response_rate)
                break
        return result

    def _get_doctor_fatigue(self, doctor_id: str) -> Optional[Dict]:
        """获取医生疲劳指数"""
        if not self._fatigue_index:
            return None

        fatigue = self._fatigue_index.calculate_doctor_fatigue(doctor_id)
        return {
            'fatigue_index': fatigue.fatigue_index,
            'response_rate': fatigue.response_rate,
            'ignored_count': fatigue.ignored_count,
            'total_alerts': fatigue.total_alerts,
            'alert_density': fatigue.alert_density,
            'high_severity_ratio': fatigue.high_severity_ratio,
        }

    def _get_doctor_threshold_recs(self, doctor_id: str) -> List[Dict]:
        """获取医生的阈值推荐"""
        if not self._optimizer:
            return []

        recommendations = []
        profile = self._profiler.get_profile(doctor_id) if self._profiler else None
        if not profile:
            return []

        for alert_type in profile.alert_type_count.keys():
            rec = self._optimizer.get_threshold_recommendation(doctor_id, alert_type)
            recommendations.append({
                'alert_type': alert_type,
                'recommended_threshold': rec['recommended_threshold'],
                'confidence': rec['confidence'],
                'reasoning': rec['reasoning'],
                'expected_improvement': rec['expected_improvement'],
            })
        return recommendations

    def _get_doctor_cluster(self, doctor_id: str) -> Optional[Dict]:
        """获取医生所属聚类信息"""
        if not self._clusterer:
            return None

        try:
            cluster_id = self._clusterer.predict(doctor_id)
            cluster_info = self._clusterer.get_cluster_info(cluster_id)
            return {
                'cluster_id': cluster_id,
                'avg_response_rate': cluster_info.avg_response_rate,
                'member_count': len(cluster_info.doctor_ids),
            }
        except Exception:
            return None

    def _get_similar_doctors(self, doctor_id: str, top_k: int = 5) -> List[Dict]:
        """获取相似的医生"""
        if not self._clusterer:
            return []

        try:
            similar = self._clusterer.find_similar_doctors(doctor_id, top_k)
            return [
                {'doctor_id': did, 'similarity': score}
                for did, score in similar
            ]
        except Exception:
            return []

    def _get_alert_type_rankings(self) -> List[Dict]:
        """获取告警类型优先级排名"""
        if not self._ranker:
            return []

        rankings = self._ranker.get_overall_ranking()
        return [
            {
                'rank': r.rank,
                'alert_type': r.alert_type,
                'total_count': r.total_count,
                'response_rate': r.response_rate,
                'priority_score': r.priority_score,
            }
            for r in rankings
        ]

    def _get_top_fatigue(self) -> Dict[str, List]:
        """获取疲劳指数排名"""
        if not self._fatigue_index:
            return {}

        top_doctors = self._fatigue_index.get_top_fatigue_doctors(5)
        top_depts = self._fatigue_index.get_top_fatigue_depts(3)
        top_types = self._fatigue_index.get_top_fatigue_alert_types(3)

        return {
            'doctors': [
                {'doctor_id': did, 'fatigue_index': f.fatigue_index}
                for did, f in top_doctors
            ],
            'departments': [
                {'dept': dept, 'fatigue_index': f.fatigue_index}
                for dept, f in top_depts
            ],
            'alert_types': [
                {'alert_type': at, 'fatigue_index': f.fatigue_index}
                for at, f in top_types
            ],
        }

    def _get_cluster_summary(self) -> Optional[Dict]:
        """获取聚类分析摘要"""
        if not self._clusterer:
            return None

        return self._clusterer.get_cluster_summary()

    def get_alert_logs(self) -> List[AlertLogEntry]:
        """获取加载的告警日志"""
        return self._alert_logs

    def get_profiler(self) -> Optional[DoctorProfileBuilder]:
        """获取医生画像构建器"""
        return self._profiler

    def get_optimizer(self) -> Optional[ThresholdOptimizer]:
        """获取阈值优化器"""
        return self._optimizer

    def get_ranker(self) -> Optional[AlertTypeRanker]:
        """获取告警类型优先级排序器"""
        return self._ranker

    def get_fatigue_index(self) -> Optional[AlertFatigueIndex]:
        """获取疲劳指数计算器"""
        return self._fatigue_index

    def get_clusterer(self) -> Optional[DoctorClusterer]:
        """获取聚类器"""
        return self._clusterer
