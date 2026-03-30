"""
贝叶斯阈值动态调整引擎 - 用贝叶斯更新机制根据医生历史响应行为动态调整各告警类型的触发阈值
"""
import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from src.config import BETA_PRIOR_ALPHA, BETA_PRIOR_BETA, MIN_THRESHOLD, MAX_THRESHOLD


@dataclass
class PriorParams:
    """
    Beta分布先验参数

    Attributes:
        alpha: Beta分布的alpha参数（成功次数的先验）
        beta: Beta分布的beta参数（失败次数的先验）
    """
    alpha: float
    beta: float

    @classmethod
    def default(cls) -> 'PriorParams':
        """创建默认先验（均匀分布）"""
        return cls(alpha=BETA_PRIOR_ALPHA, beta=BETA_PRIOR_BETA)

    @classmethod
    def informative(cls, response_rate: float, confidence: float = 0.5) -> 'PriorParams':
        """
        创建信息性先验

        Args:
            response_rate: 基于历史数据的估计响应率
            confidence: 置信度（0-1），越高表示先验越集中

        Returns:
            PriorParams实例
        """
        # 将confidence转换为伪计数
        # confidence越高，pseudo_count越大，先验越集中
        pseudo_count = 2 + confidence * 98  # 2-100的范围

        alpha = response_rate * pseudo_count + 0.5
        beta = (1 - response_rate) * pseudo_count + 0.5

        return cls(alpha=alpha, beta=beta)

    def mean(self) -> float:
        """返回Beta分布的均值"""
        return self.alpha / (self.alpha + self.beta)

    def variance(self) -> float:
        """返回Beta分布的方差"""
        denom = (self.alpha + self.beta) ** 2 * (self.alpha + self.beta + 1)
        if denom == 0:
            return float('inf')
        return (self.alpha * self.beta) / denom

    def std(self) -> float:
        """返回Beta分布的标准差"""
        return math.sqrt(self.variance())


class BayesianUpdater:
    """
    Beta-Binomial贝叶斯更新器

    使用Beta-Binomial模型进行贝叶斯更新：
    - Prior: Beta(alpha, beta)
    - Likelihood: Binomial(n, p) - 观察到的响应/忽略数据
    - Posterior: Beta(alpha + successes, beta + failures)
    """

    def __init__(self, prior: Optional[PriorParams] = None):
        """
        初始化贝叶斯更新器

        Args:
            prior: 先验参数，若为None则使用默认先验
        """
        self.prior = prior or PriorParams.default()

    def update(
        self,
        prior: Optional[PriorParams] = None,
        responses: int = 0,
        non_responses: int = 0
    ) -> PriorParams:
        """
        执行贝叶斯更新

        Args:
            prior: 当前先验参数（可选，默认使用self.prior）
            responses: 已响应次数（成功次数）
            non_responses: 未响应次数（失败次数）

        Returns:
            更新后的后验PriorParams
        """
        if prior is None:
            prior = self.prior

        # Beta-Binomial共轭更新
        new_alpha = prior.alpha + responses
        new_beta = prior.beta + non_responses

        return PriorParams(alpha=new_alpha, beta=new_beta)

    def update_threshold(
        self,
        prior: Optional[PriorParams] = None,
        responses: int = 0,
        non_responses: int = 0,
        target_precision: float = 0.95
    ) -> Tuple[PriorParams, float]:
        """
        更新阈值并返回置信度

        Args:
            prior: 当前先验参数
            responses: 已响应次数
            non_responses: 未响应次数
            target_precision: 目标精度（用于计算置信区间宽度）

        Returns:
            (更新后的后验参数, 置信度)
        """
        posterior = self.update(prior, responses, non_responses)

        # 计算置信度：基于后验样本量和方差
        # 样本量约等于 alpha + beta
        effective_n = posterior.alpha + posterior.beta
        posterior_std = posterior.std()

        # 置信度计算：样本量越大、标准差越小，置信度越高
        # 使用一个基于样本量的简单公式
        if effective_n < 5:
            confidence = 0.3  # 数据太少，低置信度
        elif effective_n < 20:
            confidence = 0.5 + (effective_n - 5) / 30  # 0.5-1.0
        else:
            confidence = 1.0 - posterior_std  # 基于后验标准差

        confidence = max(0.1, min(0.99, confidence))

        return posterior, confidence

    def get_optimal_threshold(
        self,
        prior: Optional[PriorParams] = None,
        responses: int = 0,
        non_responses: int = 0,
        method: str = "mean"
    ) -> float:
        """
        计算最优阈值

        Args:
            prior: 当前先验参数
            responses: 已响应次数
            non_responses: 未响应次数
            method: 计算方法：
                - "mean": 使用后验均值
                - "median": 使用后验中位数
                - "credible_interval_lower": 使用95%可信区间下界
                - "credible_interval_upper": 使用95%可信区间上界

        Returns:
            最优阈值（MIN_THRESHOLD到MAX_THRESHOLD之间）
        """
        posterior, _ = self.update_threshold(prior, responses, non_responses)

        if method == "mean":
            threshold = posterior.mean()
        elif method == "median":
            # Beta分布中位数近似（使用均值作为近似）
            threshold = posterior.mean()
        elif method == "credible_interval_lower":
            threshold = self._beta_quantile(posterior, 0.025)
        elif method == "credible_interval_upper":
            threshold = self._beta_quantile(posterior, 0.975)
        else:
            threshold = posterior.mean()

        # 限制在合理范围内
        return max(MIN_THRESHOLD, min(MAX_THRESHOLD, threshold))

    def _beta_quantile(self, params: PriorParams, quantile: float) -> float:
        """
        计算Beta分布的分位数

        使用近似公式：对于Beta分布，可以使用均值和标准差来近似

        Args:
            params: Beta分布参数
            quantile: 分位数（0-1）

        Returns:
            分位数值
        """
        # 对于alpha和beta都大于1的情况，使用近似
        alpha, beta = params.alpha, params.beta

        if alpha <= 0 or beta <= 0:
            return 0.5

        mean = params.mean()
        std = params.std()

        # 使用反变换的近似
        # 对于小样本，使用均值
        if alpha + beta < 10:
            return mean

        # 对于较大的样本，使用基于标准差的近似
        z = {
            0.025: -1.96,
            0.05: -1.645,
            0.1: -1.28,
            0.25: -0.674,
            0.5: 0,
            0.75: 0.674,
            0.9: 1.28,
            0.95: 1.645,
            0.975: 1.96,
        }.get(quantile, 0)

        # 简单的z-score变换近似
        estimated = mean + z * std * math.sqrt(alpha + beta) / math.sqrt(alpha * beta)

        return max(MIN_THRESHOLD, min(MAX_THRESHOLD, estimated))


class ThresholdOptimizer:
    """
    阈值优化器 - 整合贝叶斯更新和阈值计算

    为每个医生-告警类型组合维护后验分布，
    并根据新的响应数据动态更新阈值
    """

    def __init__(self):
        """初始化阈值优化器"""
        # 存储每个(doctor_id, alert_type)的后验参数
        self._posteriors: Dict[Tuple[str, str], PriorParams] = {}
        # 存储每个(doctor_id, alert_type)的观测数据
        self._observations: Dict[Tuple[str, str], Tuple[int, int]] = {}
        # 全局先验
        self._global_prior = PriorParams.default()
        # 贝叶斯更新器
        self._updater = BayesianUpdater()

    def get_posterior(self, doctor_id: str, alert_type: str) -> PriorParams:
        """
        获取指定医生和告警类型的后验分布

        Args:
            doctor_id: 医生工号
            alert_type: 告警类型

        Returns:
            后验PriorParams
        """
        key = (doctor_id, alert_type)
        if key not in self._posteriors:
            return self._global_prior
        return self._posteriors[key]

    def update_observations(
        self,
        doctor_id: str,
        alert_type: str,
        responses: int,
        non_responses: int
    ) -> Tuple[PriorParams, float]:
        """
        更新观测数据并重新计算后验

        Args:
            doctor_id: 医生工号
            alert_type: 告警类型
            responses: 已响应次数
            non_responses: 未响应次数

        Returns:
            (更新后的后验, 置信度)
        """
        key = (doctor_id, alert_type)

        # 获取当前后验（作为新的先验）
        current_prior = self.get_posterior(doctor_id, alert_type)

        # 执行贝叶斯更新
        posterior, confidence = self._updater.update_threshold(
            current_prior, responses, non_responses
        )

        # 存储更新后的后验
        self._posteriors[key] = posterior
        self._observations[key] = (responses, non_responses)

        return posterior, confidence

    def get_optimal_threshold(
        self,
        doctor_id: str,
        alert_type: str,
        method: str = "mean"
    ) -> float:
        """
        获取指定医生和告警类型的最优阈值

        Args:
            doctor_id: 医生工号
            alert_type: 告警类型
            method: 阈值计算方法

        Returns:
            最优阈值
        """
        key = (doctor_id, alert_type)

        # 获取观测数据
        responses, non_responses = self._observations.get(key, (0, 0))

        # 获取当前先验
        prior = self.get_posterior(doctor_id, alert_type)

        return self._updater.get_optimal_threshold(
            prior, responses, non_responses, method
        )

    def get_threshold_recommendation(
        self,
        doctor_id: str,
        alert_type: str
    ) -> Dict:
        """
        获取完整的阈值推荐信息

        Args:
            doctor_id: 医生工号
            alert_type: 告警类型

        Returns:
            包含推荐阈值、置信度、理由等信息的字典
        """
        key = (doctor_id, alert_type)
        responses, non_responses = self._observations.get(key, (0, 0))

        # 计算各种方法下的阈值
        mean_threshold = self.get_optimal_threshold(doctor_id, alert_type, "mean")
        lower_ci = self.get_optimal_threshold(doctor_id, alert_type, "credible_interval_lower")
        upper_ci = self.get_optimal_threshold(doctor_id, alert_type, "credible_interval_upper")

        posterior = self.get_posterior(doctor_id, alert_type)
        confidence = self._calculate_confidence(posterior)

        # 生成推荐理由
        reasoning = self._generate_reasoning(responses, non_responses, mean_threshold, confidence)

        return {
            'doctor_id': doctor_id,
            'alert_type': alert_type,
            'responses': responses,
            'non_responses': non_responses,
            'recommended_threshold': mean_threshold,
            'threshold_lower_ci': lower_ci,
            'threshold_upper_ci': upper_ci,
            'confidence': confidence,
            'reasoning': reasoning,
            'expected_improvement': self._estimate_improvement(responses, non_responses),
            'posterior_alpha': posterior.alpha,
            'posterior_beta': posterior.beta,
        }

    def _calculate_confidence(self, posterior: PriorParams) -> float:
        """计算后验置信度"""
        effective_n = posterior.alpha + posterior.beta
        posterior_std = posterior.std()

        if effective_n < 5:
            confidence = 0.3
        elif effective_n < 20:
            confidence = 0.5 + (effective_n - 5) / 30
        else:
            confidence = 1.0 - posterior_std

        return max(0.1, min(0.99, confidence))

    def _generate_reasoning(
        self,
        responses: int,
        non_responses: int,
        threshold: float,
        confidence: float
    ) -> str:
        """生成阈值推荐理由"""
        total = responses + non_responses

        if total == 0:
            return "缺乏历史数据，使用系统默认阈值"

        response_rate = responses / total if total > 0 else 0

        if confidence < 0.5:
            return f"数据样本较少({total}条)，建议保守阈值{threshold:.2f}"

        if response_rate > 0.8:
            return f"该医生响应率高({response_rate:.1%})，建议适当提高阈值以减少低优先级告警"
        elif response_rate > 0.5:
            return f"该医生响应率中等({response_rate:.1%})，建议维持当前阈值"
        elif response_rate > 0.2:
            return f"该医生响应率较低({response_rate:.1%})，建议降低阈值以减少告警疲劳"
        else:
            return f"该医生响应率很低({response_rate:.1%})，建议显著降低阈值或优先处理"

    def _estimate_improvement(
        self,
        responses: int,
        non_responses: int
    ) -> float:
        """估算阈值优化的预期改善"""
        total = responses + non_responses

        if total == 0:
            return 0.0

        # 简单估算：基于响应率
        response_rate = responses / total
        # 预期改善 = 当前忽略率 - 优化后忽略率（简化估算）
        # 假设优化后响应率提升10%
        current_ignore_rate = 1 - response_rate
        estimated_new_ignore_rate = current_ignore_rate * 0.9

        improvement = current_ignore_rate - estimated_new_ignore_rate
        return max(0.0, min(1.0, improvement))

    def get_global_stats(self) -> Dict:
        """
        获取全局统计信息

        Returns:
            包含全局统计信息的字典
        """
        total_combinations = len(self._observations)
        total_responses = sum(obs[0] for obs in self._observations.values())
        total_non_responses = sum(obs[1] for obs in self._observations.values())

        return {
            'total_doctor_alert_combinations': total_combinations,
            'total_responses': total_responses,
            'total_non_responses': total_non_responses,
            'overall_response_rate': (
                total_responses / (total_responses + total_non_responses)
                if (total_responses + total_non_responses) > 0 else 0.0
            ),
        }
