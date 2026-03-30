"""
医生聚类分析模块 - 将响应行为相似的医生分组，发现忽略模式群组
"""
from typing import List, Dict, Optional, Tuple
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity

from src.models import AlertLogEntry, DoctorProfile, ClusterInfo


class DoctorClusterer:
    """
    医生聚类器
    使用聚类算法将响应行为相似的医生分组
    """

    def __init__(
        self,
        alert_logs: Optional[List[AlertLogEntry]] = None,
        n_clusters: int = 5,
        random_state: int = 42
    ):
        """
        初始化医生聚类器

        Args:
            alert_logs: 告警日志列表
            n_clusters: 聚类数量
            random_state: 随机种子
        """
        self._alert_logs: List[AlertLogEntry] = []
        self._profiles: Dict[str, DoctorProfile] = {}
        self.n_clusters = n_clusters
        self.random_state = random_state

        self._scaler: Optional[StandardScaler] = None
        self._kmeans: Optional[KMeans] = None
        self._feature_vectors: Optional[np.ndarray] = None
        self._doctor_ids: Optional[List[str]] = None
        self._is_fitted = False

        if alert_logs:
            self.fit(alert_logs)

    def fit(self, alert_logs: List[AlertLogEntry]) -> 'DoctorClusterer':
        """
        使用告警日志训练聚类模型

        Args:
            alert_logs: 告警日志列表

        Returns:
            self
        """
        self._alert_logs = alert_logs
        self._build_profiles()
        self._fit_clustering()
        self._is_fitted = True
        return self

    def _build_profiles(self):
        """从告警日志构建医生画像"""
        from src.profiler import DoctorProfileBuilder

        builder = DoctorProfileBuilder()
        builder.add_logs(self._alert_logs)
        self._profiles = builder.build_profiles()
        self._doctor_ids = list(self._profiles.keys())

    def build_doctor_feature_vector(self, doctor_id: str) -> np.ndarray:
        """
        为指定医生构建特征向量

        特征向量包含:
        - 总体响应率 (1维)
        - 各告警类型响应率 (8维，对应8种告警类型)
        - 各时段响应率均值 (7维，对应7个时段)
        - 各星期响应率均值 (7维)
        - 总告警数 (1维，标准化后)
        - 忽略告警数 (1维，标准化后)

        Args:
            doctor_id: 医生工号

        Returns:
            特征向量 (26维)
        """
        from src.config import ALERT_TYPES, HOUR_BINS

        profile = self._profiles.get(doctor_id)
        if profile is None:
            raise ValueError(f"未知医生ID: {doctor_id}")

        features = []

        # 1. 总体响应率 (1维)
        features.append(profile.overall_response_rate)

        # 2. 各告警类型响应率 (8维)
        for alert_type in ALERT_TYPES:
            rate = profile.alert_type_response_rate.get(alert_type, 0.0)
            features.append(rate)

        # 3. 各时段响应率均值 (7维)
        # 将24小时分成7个时段
        hour_bins_features = []
        for start, end, name in HOUR_BINS:
            rates = []
            for hour in range(start, end):
                if hour in profile.hourly_response_rate:
                    rates.append(profile.hourly_response_rate[hour])
            hour_bins_features.append(np.mean(rates) if rates else 0.0)
        features.extend(hour_bins_features)

        # 4. 各星期响应率均值 (7维)
        for day in range(7):
            rate = profile.dayofweek_response_rate.get(day, 0.0)
            features.append(rate)

        # 5. 总告警数 (标准化用)
        features.append(profile.total_alerts)

        # 6. 忽略告警数 (标准化用)
        features.append(profile.ignored_count)

        return np.array(features, dtype=np.float64)

    def _fit_clustering(self):
        """训练聚类模型"""
        # 构建所有医生的特征向量
        self._doctor_ids = list(self._profiles.keys())
        if len(self._doctor_ids) < 2:
            raise ValueError("需要至少2名医生才能进行聚类")

        feature_vectors = []
        for doctor_id in self._doctor_ids:
            vec = self.build_doctor_feature_vector(doctor_id)
            feature_vectors.append(vec)

        self._feature_vectors = np.array(feature_vectors)

        # 分离数值特征和需要标准化的特征
        # 前24个特征是比率(0-1)，最后2个是原始计数
        ratios = self._feature_vectors[:, :24]
        counts = self._feature_vectors[:, 24:]

        # 对计数特征取对数并标准化
        counts_log = np.log1p(counts)
        self._scaler = StandardScaler()
        counts_scaled = self._scaler.fit_transform(counts_log)

        # 合并特征
        X = np.hstack([ratios, counts_scaled])

        # 训练KMeans
        actual_clusters = min(self.n_clusters, len(self._doctor_ids) - 1)
        self._kmeans = KMeans(
            n_clusters=actual_clusters,
            random_state=self.random_state,
            n_init=10
        )
        self._kmeans.fit(X)

    def predict(self, doctor_id: str) -> int:
        """
        预测医生所属聚类

        Args:
            doctor_id: 医生工号

        Returns:
            聚类ID
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        if doctor_id not in self._doctor_ids:
            raise ValueError(f"未知医生ID: {doctor_id}")

        idx = self._doctor_ids.index(doctor_id)
        return int(self._kmeans.labels_[idx])

    def get_cluster_members(self, cluster_id: int) -> List[str]:
        """
        获取指定聚类的所有成员

        Args:
            cluster_id: 聚类ID

        Returns:
            医生ID列表
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        members = []
        for i, label in enumerate(self._kmeans.labels_):
            if label == cluster_id:
                members.append(self._doctor_ids[i])
        return members

    def get_cluster_info(self, cluster_id: int) -> ClusterInfo:
        """
        获取指定聚类的详细信息

        Args:
            cluster_id: 聚类ID

        Returns:
            ClusterInfo对象
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        members = self.get_cluster_members(cluster_id)
        if not members:
            return ClusterInfo(
                cluster_id=cluster_id,
                doctor_ids=[],
                avg_response_rate=0.0,
                common_alert_types=[],
                peak_hours=[]
            )

        # 计算平均响应率
        total_rate = sum(
            self._profiles[mid].overall_response_rate
            for mid in members
        )
        avg_rate = total_rate / len(members)

        # 找出最常见的告警类型
        alert_type_counts: Dict[str, int] = {}
        for mid in members:
            profile = self._profiles[mid]
            for at, count in profile.alert_type_count.items():
                alert_type_counts[at] = alert_type_counts.get(at, 0) + count

        sorted_types = sorted(
            alert_type_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )
        common_alerts = [at for at, _ in sorted_types[:3]]

        # 找出高峰时段
        hour_counts: Dict[int, int] = {}
        for mid in members:
            profile = self._profiles[mid]
            for hour in profile.hourly_response_rate:
                rate = profile.hourly_response_rate[hour]
                if rate > 0.5:  # 响应率超过50%视为活跃时段
                    hour_counts[hour] = hour_counts.get(hour, 0) + 1

        peak_hours = sorted(
            hour_counts.keys(),
            key=lambda h: hour_counts[h],
            reverse=True
        )[:3]

        return ClusterInfo(
            cluster_id=cluster_id,
            doctor_ids=members,
            avg_response_rate=avg_rate,
            common_alert_types=common_alerts,
            peak_hours=peak_hours
        )

    def find_similar_doctors(
        self,
        doctor_id: str,
        top_k: int = 5
    ) -> List[Tuple[str, float]]:
        """
        查找与指定医生最相似的K个医生

        使用余弦相似度计算医生之间的相似性

        Args:
            doctor_id: 医生工号
            top_k: 返回的相似医生数量

        Returns:
            [(医生ID, 相似度得分), ...] 按相似度降序排列
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        if doctor_id not in self._doctor_ids:
            raise ValueError(f"未知医生ID: {doctor_id}")

        # 构建特征向量矩阵
        all_vectors = []
        for did in self._doctor_ids:
            vec = self.build_doctor_feature_vector(did)
            all_vectors.append(vec)

        X = np.array(all_vectors)

        # 计算余弦相似度
        idx = self._doctor_ids.index(doctor_id)
        doctor_vector = X[idx:idx+1]
        similarities = cosine_similarity(doctor_vector, X)[0]

        # 设置自身相似度为-1（排除）
        similarities[idx] = -1

        # 找到top_k最相似的
        top_indices = np.argsort(similarities)[::-1][:top_k]

        return [
            (self._doctor_ids[i], float(similarities[i]))
            for i in top_indices
            if similarities[i] > 0
        ]

    def get_all_clusters(self) -> List[ClusterInfo]:
        """
        获取所有聚类的信息

        Returns:
            ClusterInfo列表
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        unique_labels = set(self._kmeans.labels_)
        return [self.get_cluster_info(label) for label in unique_labels]

    def get_cluster_summary(self) -> Dict:
        """
        获取聚类分析摘要

        Returns:
            包含聚类统计的字典
        """
        if not self._is_fitted:
            raise RuntimeError("模型尚未训练，请先调用fit()")

        clusters = self.get_all_clusters()
        return {
            'n_clusters': len(clusters),
            'n_doctors': len(self._doctor_ids),
            'clusters': [
                {
                    'cluster_id': c.cluster_id,
                    'n_members': len(c.doctor_ids),
                    'avg_response_rate': c.avg_response_rate,
                }
                for c in clusters
            ]
        }
