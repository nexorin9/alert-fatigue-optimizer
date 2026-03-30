"""
贝叶斯阈值优化引擎测试
"""
import pytest
import math

from src.bayesian_optimizer import (
    PriorParams,
    BayesianUpdater,
    ThresholdOptimizer,
)


class TestPriorParams:
    """测试PriorParams数据类"""

    def test_default_creation(self):
        """测试默认先验创建"""
        prior = PriorParams.default()
        assert prior.alpha == 1.0
        assert prior.beta == 1.0

    def test_informative_creation(self):
        """测试信息性先验创建"""
        prior = PriorParams.informative(response_rate=0.7, confidence=0.5)
        assert prior.alpha > 0.5
        assert prior.beta > 0.5
        assert prior.mean() > 0.5

    def test_informative_with_high_confidence(self):
        """测试高置信度的信息性先验"""
        prior = PriorParams.informative(response_rate=0.8, confidence=0.9)
        # 高置信度应该有更集中的分布（更大的pseudo_count）
        prior_low = PriorParams.informative(response_rate=0.8, confidence=0.1)
        assert prior.std() < prior_low.std()

    def test_mean_calculation(self):
        """测试均值计算"""
        prior = PriorParams(alpha=2.0, beta=3.0)
        expected_mean = 2.0 / (2.0 + 3.0)
        assert abs(prior.mean() - expected_mean) < 0.0001

    def test_variance_calculation(self):
        """测试方差计算"""
        prior = PriorParams(alpha=2.0, beta=2.0)
        expected_var = (2.0 * 2.0) / (16.0 * 5.0)
        assert abs(prior.variance() - expected_var) < 0.0001

    def test_variance_edge_case(self):
        """测试方差边界情况"""
        prior = PriorParams(alpha=0, beta=0)
        assert prior.variance() == float('inf')

    def test_std_calculation(self):
        """测试标准差计算"""
        prior = PriorParams(alpha=3.0, beta=2.0)
        expected_std = math.sqrt(prior.variance())
        assert abs(prior.std() - expected_std) < 0.0001


class TestBayesianUpdater:
    """测试BayesianUpdater类"""

    def test_initialization_default(self):
        """测试默认初始化"""
        updater = BayesianUpdater()
        assert updater.prior.alpha == 1.0
        assert updater.prior.beta == 1.0

    def test_initialization_custom_prior(self):
        """测试自定义先验初始化"""
        prior = PriorParams(alpha=2.0, beta=3.0)
        updater = BayesianUpdater(prior=prior)
        assert updater.prior.alpha == 2.0
        assert updater.prior.beta == 3.0

    def test_simple_update(self):
        """测试简单更新"""
        updater = BayesianUpdater()
        posterior = updater.update(responses=10, non_responses=5)
        assert posterior.alpha == 11.0  # 1 + 10
        assert posterior.beta == 6.0    # 1 + 5

    def test_update_with_custom_prior(self):
        """测试使用自定义先验更新"""
        prior = PriorParams(alpha=2.0, beta=3.0)
        updater = BayesianUpdater(prior=prior)
        posterior = updater.update(prior=prior, responses=8, non_responses=2)
        assert posterior.alpha == 10.0  # 2 + 8
        assert posterior.beta == 5.0    # 3 + 2

    def test_update_threshold_returns_tuple(self):
        """测试update_threshold返回后验和置信度"""
        updater = BayesianUpdater()
        posterior, confidence = updater.update_threshold(responses=10, non_responses=5)
        assert isinstance(posterior, PriorParams)
        assert 0 <= confidence <= 1
        assert posterior.alpha == 11.0
        assert posterior.beta == 6.0

    def test_confidence_low_sample(self):
        """测试小样本时置信度低"""
        updater = BayesianUpdater()
        _, confidence = updater.update_threshold(responses=1, non_responses=1)
        assert confidence == 0.3

    def test_confidence_medium_sample(self):
        """测试中等样本时置信度中等"""
        updater = BayesianUpdater()
        _, confidence = updater.update_threshold(responses=10, non_responses=5)
        assert 0.5 <= confidence < 1.0

    def test_confidence_high_sample(self):
        """测试大样本时置信度高"""
        updater = BayesianUpdater()
        _, confidence = updater.update_threshold(responses=100, non_responses=50)
        assert confidence > 0.5

    def test_get_optimal_threshold_mean(self):
        """测试使用均值方法计算最优阈值"""
        updater = BayesianUpdater()
        # 70%响应率 -> 阈值应该在0.7附近
        threshold = updater.get_optimal_threshold(responses=70, non_responses=30, method="mean")
        assert 0.5 < threshold < 0.9

    def test_get_optimal_threshold_respects_bounds(self):
        """测试阈值在合理范围内"""
        updater = BayesianUpdater()
        # 100%响应率 -> 阈值应该接近上限
        threshold = updater.get_optimal_threshold(responses=100, non_responses=0, method="mean")
        assert threshold <= 0.9

        # 0%响应率 -> 阈值应该接近下限
        threshold = updater.get_optimal_threshold(responses=0, non_responses=100, method="mean")
        assert threshold >= 0.1

    def test_get_optimal_threshold_credible_interval(self):
        """测试可信区间方法"""
        updater = BayesianUpdater()
        lower = updater.get_optimal_threshold(responses=50, non_responses=50, method="credible_interval_lower")
        upper = updater.get_optimal_threshold(responses=50, non_responses=50, method="credible_interval_upper")
        # 下界应该小于等于上界
        assert lower <= upper


class TestThresholdOptimizer:
    """测试ThresholdOptimizer类"""

    def test_initialization(self):
        """测试初始化"""
        optimizer = ThresholdOptimizer()
        stats = optimizer.get_global_stats()
        assert stats['total_doctor_alert_combinations'] == 0
        assert stats['overall_response_rate'] == 0.0

    def test_update_observations_new_key(self):
        """测试更新新的医生-告警组合"""
        optimizer = ThresholdOptimizer()
        posterior, confidence = optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=10,
            non_responses=5
        )
        assert posterior.alpha == 11.0
        assert posterior.beta == 6.0
        assert 0 <= confidence <= 1

    def test_update_observations_existing_key(self):
        """测试更新已存在的医生-告警组合"""
        optimizer = ThresholdOptimizer()
        # 第一次更新
        optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=10,
            non_responses=5
        )
        # 第二次更新
        posterior, confidence = optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=5,
            non_responses=2
        )
        # 第二次更新后：alpha = 1 + 10 + 5 = 16, beta = 1 + 5 + 2 = 8
        assert posterior.alpha == 16.0
        assert posterior.beta == 8.0

    def test_get_posterior_new_combination(self):
        """测试获取新组合的后验"""
        optimizer = ThresholdOptimizer()
        posterior = optimizer.get_posterior("D999", "未知告警")
        # 应该是全局先验
        assert posterior.alpha == 1.0
        assert posterior.beta == 1.0

    def test_get_posterior_existing_combination(self):
        """测试获取已存在组合的后验"""
        optimizer = ThresholdOptimizer()
        optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=20,
            non_responses=5
        )
        posterior = optimizer.get_posterior("D001", "药品相互作用")
        assert posterior.alpha == 21.0
        assert posterior.beta == 6.0

    def test_get_optimal_threshold(self):
        """测试获取最优阈值"""
        optimizer = ThresholdOptimizer()
        optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=15,
            non_responses=5
        )
        threshold = optimizer.get_optimal_threshold("D001", "药品相互作用")
        assert 0.3 <= threshold <= 0.9

    def test_get_threshold_recommendation(self):
        """测试获取完整阈值推荐"""
        optimizer = ThresholdOptimizer()
        optimizer.update_observations(
            doctor_id="D001",
            alert_type="药品相互作用",
            responses=15,
            non_responses=5
        )
        rec = optimizer.get_threshold_recommendation("D001", "药品相互作用")

        assert 'doctor_id' in rec
        assert 'alert_type' in rec
        assert 'recommended_threshold' in rec
        assert 'confidence' in rec
        assert 'reasoning' in rec
        assert 'expected_improvement' in rec
        assert rec['responses'] == 15
        assert rec['non_responses'] == 5

    def test_get_threshold_recommendation_no_data(self):
        """测试无数据时的阈值推荐"""
        optimizer = ThresholdOptimizer()
        rec = optimizer.get_threshold_recommendation("D999", "未知告警")

        assert rec['recommended_threshold'] >= 0.1
        assert rec['recommended_threshold'] <= 0.9
        assert '缺乏历史数据' in rec['reasoning']

    def test_global_stats(self):
        """测试全局统计"""
        optimizer = ThresholdOptimizer()
        optimizer.update_observations("D001", "告警1", responses=10, non_responses=5)
        optimizer.update_observations("D002", "告警2", responses=8, non_responses=2)

        stats = optimizer.get_global_stats()
        assert stats['total_doctor_alert_combinations'] == 2
        assert stats['total_responses'] == 18
        assert stats['total_non_responses'] == 7
        assert abs(stats['overall_response_rate'] - 18/25) < 0.0001


class TestIntegration:
    """集成测试"""

    def test_full_workflow(self):
        """测试完整工作流"""
        # 创建优化器
        optimizer = ThresholdOptimizer()

        # 模拟医生D001对不同告警类型的响应
        optimizer.update_observations("D001", "药品相互作用", responses=20, non_responses=5)
        optimizer.update_observations("D001", "检验危急值", responses=15, non_responses=10)

        # 模拟医生D002
        optimizer.update_observations("D002", "药品相互作用", responses=10, non_responses=15)

        # 获取各医生的阈值推荐
        rec_d001_interaction = optimizer.get_threshold_recommendation("D001", "药品相互作用")
        rec_d001_lab = optimizer.get_threshold_recommendation("D001", "检验危急值")
        rec_d002_interaction = optimizer.get_threshold_recommendation("D002", "药品相互作用")

        # D001对药品相互作用响应率高(80%)，阈值应该较高
        assert rec_d001_interaction['recommended_threshold'] > rec_d001_lab['recommended_threshold']

        # D002对药品相互作用响应率低(40%)，阈值应该较低
        assert rec_d002_interaction['recommended_threshold'] < rec_d001_interaction['recommended_threshold']

        # 检查全局统计
        stats = optimizer.get_global_stats()
        assert stats['total_doctor_alert_combinations'] == 3
        assert stats['overall_response_rate'] > 0.5

    def test_convergence_behavior(self):
        """测试收敛行为"""
        optimizer = ThresholdOptimizer()

        # 初始状态
        initial_threshold = optimizer.get_optimal_threshold("D001", "告警1")

        # 多次更新后
        for i in range(10):
            optimizer.update_observations("D001", "告警1", responses=10, non_responses=5)

        updated_threshold = optimizer.get_optimal_threshold("D001", "告警1")

        # 在多次更新后，阈值应该趋于稳定（不会有太大变化）
        # 这里我们主要测试不会崩溃
        assert 0.1 <= updated_threshold <= 0.9
