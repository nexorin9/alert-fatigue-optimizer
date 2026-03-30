"""
医生聚类分析模块测试
"""
import pytest
from datetime import datetime, timedelta
import numpy as np

from src.models import AlertLogEntry
from src.clusterer import DoctorClusterer


def create_test_alert(
    doctor_id: str,
    dept: str = "内科",
    responded: bool = True,
    alert_type: str = "药品相互作用",
    hours_offset: int = 0
) -> AlertLogEntry:
    """创建测试用告警记录"""
    return AlertLogEntry(
        alert_id=f"alert_{np.random.randint(10000)}",
        alert_type=alert_type,
        doctor_id=doctor_id,
        dept=dept,
        timestamp=datetime.now() - timedelta(hours=hours_offset),
        responded=responded,
        response_time=30.0 if responded else None,
        severity=3,
        alert_content="测试告警"
    )


def create_test_data():
    """创建测试数据集"""
    alerts = []

    # 医生1 - 高响应率
    for i in range(50):
        alerts.append(create_test_alert("D001", "内科", True, "药品相互作用", i))
        alerts.append(create_test_alert("D001", "内科", True, "检验危急值", i))

    # 医生2 - 中响应率
    for i in range(50):
        alerts.append(create_test_alert("D002", "外科", True, "药品相互作用", i))
        alerts.append(create_test_alert("D002", "外科", False, "检验危急值", i))

    # 医生3 - 低响应率
    for i in range(50):
        alerts.append(create_test_alert("D003", "儿科", False, "药品相互作用", i))
        alerts.append(create_test_alert("D003", "儿科", False, "检验危急值", i))

    # 医生4 - 高响应率（与D001相似）
    for i in range(50):
        alerts.append(create_test_alert("D004", "内科", True, "药品相互作用", i))
        alerts.append(create_test_alert("D004", "内科", True, "药物过敏提醒", i))

    # 医生5 - 低响应率（与D003相似）
    for i in range(50):
        alerts.append(create_test_alert("D005", "儿科", False, "用药剂量提醒", i))
        alerts.append(create_test_alert("D005", "儿科", False, "重复医嘱提醒", i))

    return alerts


class TestDoctorClusterer:
    """DoctorClusterer测试类"""

    def test_init_empty(self):
        """测试空初始化"""
        clusterer = DoctorClusterer()
        assert clusterer._is_fitted is False

    def test_fit(self):
        """测试训练聚类模型"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        assert clusterer._is_fitted is True
        assert len(clusterer._doctor_ids) == 5

    def test_build_feature_vector(self):
        """测试特征向量构建"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        vec = clusterer.build_doctor_feature_vector("D001")
        assert isinstance(vec, np.ndarray)
        # 1 (overall) + 8 (alert types) + 7 (hour bins) + 7 (dayofweek) + 1 (total) + 1 (ignored) = 25
        assert vec.shape[0] == 25

    def test_build_feature_vector_unknown_doctor(self):
        """测试为未知医生构建特征向量"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        with pytest.raises(ValueError):
            clusterer.build_doctor_feature_vector("UNKNOWN")

    def test_predict(self):
        """测试预测聚类"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        cluster_id = clusterer.predict("D001")
        assert isinstance(cluster_id, int)
        assert cluster_id >= 0

    def test_predict_before_fit(self):
        """测试训练前预测"""
        clusterer = DoctorClusterer()

        with pytest.raises(RuntimeError):
            clusterer.predict("D001")

    def test_get_cluster_members(self):
        """测试获取聚类成员"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        cluster_id = clusterer.predict("D001")
        members = clusterer.get_cluster_members(cluster_id)

        assert isinstance(members, list)
        assert "D001" in members

    def test_get_cluster_info(self):
        """测试获取聚类信息"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        cluster_id = clusterer.predict("D001")
        info = clusterer.get_cluster_info(cluster_id)

        assert info.cluster_id == cluster_id
        assert len(info.doctor_ids) > 0
        assert "D001" in info.doctor_ids
        assert 0.0 <= info.avg_response_rate <= 1.0

    def test_find_similar_doctors(self):
        """测试查找相似医生"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        similar = clusterer.find_similar_doctors("D001", top_k=3)

        assert isinstance(similar, list)
        assert len(similar) <= 3
        for doctor_id, score in similar:
            assert isinstance(doctor_id, str)
            assert isinstance(score, float)
            assert score > 0
            assert doctor_id != "D001"  # 不应包含自身

    def test_find_similar_doctors_d001_and_d004(self):
        """测试D001和D004（相似医生）应该互为相似"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        # D001的相似医生中应包含D004
        similar_to_d001 = clusterer.find_similar_doctors("D001", top_k=3)
        similar_ids = [did for did, _ in similar_to_d001]

        # D004的相似医生中应包含D001
        similar_to_d004 = clusterer.find_similar_doctors("D004", top_k=3)
        similar_ids_d004 = [did for did, _ in similar_to_d004]

        # 两者应该有关联（基于相似的响应行为）
        # 由于我们期望D001和D004在同一聚类，它们应该互为相似
        assert "D004" in similar_ids or "D001" in similar_ids_d004

    def test_find_similar_doctors_before_fit(self):
        """测试训练前查找相似医生"""
        clusterer = DoctorClusterer()

        with pytest.raises(RuntimeError):
            clusterer.find_similar_doctors("D001")

    def test_get_all_clusters(self):
        """测试获取所有聚类"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        clusters = clusterer.get_all_clusters()

        assert isinstance(clusters, list)
        assert len(clusters) <= 3  # 实际聚类数可能小于请求数

        for cluster in clusters:
            assert hasattr(cluster, 'cluster_id')
            assert hasattr(cluster, 'doctor_ids')
            assert hasattr(cluster, 'avg_response_rate')

    def test_get_cluster_summary(self):
        """测试获取聚类摘要"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        summary = clusterer.get_cluster_summary()

        assert 'n_clusters' in summary
        assert 'n_doctors' in summary
        assert 'clusters' in summary
        assert summary['n_doctors'] == 5

    def test_clusterer_with_insufficient_doctors(self):
        """测试医生数量不足时的聚类"""
        alerts = []

        # 只创建1个医生的数据
        for i in range(10):
            alerts.append(create_test_alert("D001", "内科", True, "药品相互作用", i))

        clusterer = DoctorClusterer(n_clusters=3)
        with pytest.raises(ValueError):
            clusterer.fit(alerts)

    def test_clusterer_with_no_alerts(self):
        """测试空数据训练"""
        clusterer = DoctorClusterer(n_clusters=2)
        with pytest.raises(ValueError):
            clusterer.fit([])

    def test_predict_unknown_doctor(self):
        """测试预测未知医生"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        with pytest.raises(ValueError):
            clusterer.predict("UNKNOWN")

    def test_cluster_distribution(self):
        """测试聚类分布合理性"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        # 检查聚类是否覆盖了所有医生
        all_members = set()
        for cluster in clusterer.get_all_clusters():
            all_members.update(cluster.doctor_ids)

        assert len(all_members) == 5

    def test_similar_doctors_with_different_response_rates(self):
        """测试不同响应率的医生应该不太相似"""
        alerts = create_test_data()
        clusterer = DoctorClusterer(n_clusters=3)
        clusterer.fit(alerts)

        # D001(高响应)和D003(低响应)应该不太相似
        similar_to_d001 = clusterer.find_similar_doctors("D001", top_k=4)
        similar_ids = [did for did, _ in similar_to_d001]

        # D003应该在列表末尾或不在列表中
        if "D003" in similar_ids:
            d003_score = dict(similar_to_d001).get("D003", 0)
            d004_score = dict(similar_to_d001).get("D004", 0)
            # D004应该比D003更相似
            assert d004_score >= d003_score
