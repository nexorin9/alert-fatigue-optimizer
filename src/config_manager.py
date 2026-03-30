"""配置管理器模块

支持 .env 加载、配置文件（YAML/JSON）、环境变量覆盖，
提供健壮的配置管理和数据校验。
"""
import os
import json
from pathlib import Path
from typing import Any, Optional, Dict, List, Union
from dotenv import load_dotenv


class ConfigValidationError(Exception):
    """配置校验错误"""
    pass


class ConfigManager:
    """配置管理器

    支持多种配置来源，按优先级排序：
    1. 环境变量（最高优先级）
    2. YAML 配置文件
    3. JSON 配置文件
    4. .env 文件
    5. 默认值（最低优先级）
    """

    _instance: Optional["ConfigManager"] = None

    def __new__(cls, *args, **kwargs):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(
        self,
        config_dir: Optional[Union[str, Path]] = None,
        env_path: Optional[Union[str, Path]] = None,
    ):
        """初始化配置管理器

        Args:
            config_dir: 配置文件目录，默认为项目根目录
            env_path: .env 文件路径，默认为项目根目录的 .env
        """
        if self._initialized:
            return

        self._initialized = True
        self._config_dir = Path(config_dir) if config_dir else self._get_project_root()
        self._env_path = Path(env_path) if env_path else self._config_dir / ".env"

        # 加载 .env 文件
        if self._env_path.exists():
            load_dotenv(self._env_path)

        # 配置缓存
        self._yaml_config: Dict[str, Any] = {}
        self._json_config: Dict[str, Any] = {}
        self._env_config: Dict[str, Any] = {}

        # 加载配置文件
        self._load_config_files()

    def _get_project_root(self) -> Path:
        """获取项目根目录"""
        return Path(__file__).parent.parent

    def _load_config_files(self):
        """加载所有配置文件"""
        # 加载 YAML 配置
        yaml_path = self._config_dir / "config.yaml"
        if yaml_path.exists():
            try:
                import yaml
                with open(yaml_path, "r", encoding="utf-8") as f:
                    self._yaml_config = yaml.safe_load(f) or {}
            except ImportError:
                # 如果没有 pyyaml，则跳过 YAML 加载
                pass
            except Exception:
                pass

        # 加载 JSON 配置
        json_path = self._config_dir / "config.json"
        if json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    self._json_config = json.load(f) or {}
            except Exception:
                pass

    def _get_value_from_env(self, key: str) -> Optional[str]:
        """从环境变量获取值"""
        return os.getenv(key)

    def _get_nested_value(
        self, config: Dict[str, Any], key_path: str
    ) -> Optional[Any]:
        """从嵌套配置字典获取值

        Args:
            config: 配置字典
            key_path: 键路径，支持点号分隔（如 "database.host"）

        Returns:
            配置值，如果键不存在则返回 None
        """
        keys = key_path.split(".")
        value = config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return None
        return value

    def get(
        self,
        key: str,
        default: Any = None,
        required: bool = False,
        value_type: Optional[type] = None,
    ) -> Any:
        """获取配置值

        按优先级从不同配置源获取值：
        1. 环境变量（最高优先级）
        2. JSON 配置文件
        3. YAML 配置文件
        4. 默认值（最低优先级）

        Args:
            key: 配置键（支持点号分隔的路径，如 "database.host"）
            default: 默认值
            required: 是否为必填配置
            value_type: 期望的值类型，用于类型转换

        Returns:
            配置值

        Raises:
            ConfigValidationError: 当 required=True 且值为空时
        """
        # 1. 尝试从环境变量获取
        env_value = self._get_value_from_env(key)
        if env_value is not None:
            value = env_value
        else:
            # 2. 尝试从 JSON 配置获取
            value = self._get_nested_value(self._json_config, key)
            if value is None:
                # 3. 尝试从 YAML 配置获取
                value = self._get_nested_value(self._yaml_config, key)

        # 4. 使用默认值
        if value is None:
            value = default

        # 检查必填
        if required and value is None:
            raise ConfigValidationError(f"缺少必填配置项: {key}")

        # 类型转换
        if value is not None and value_type is not None:
            value = self._convert_type(value, value_type)

        return value

    def _convert_type(self, value: Any, value_type: type) -> Any:
        """类型转换

        Args:
            value: 待转换的值
            value_type: 目标类型

        Returns:
            转换后的值
        """
        if isinstance(value, value_type):
            return value

        try:
            if value_type == bool:
                if isinstance(value, str):
                    return value.lower() in ("true", "1", "yes", "on")
                return bool(value)
            elif value_type == int:
                if isinstance(value, float):
                    return int(value)
                return int(str(value))
            elif value_type == float:
                return float(str(value))
            elif value_type == str:
                return str(value)
            elif value_type == list:
                if isinstance(value, str):
                    return [item.strip() for item in value.split(",")]
                return list(value)
            elif value_type == dict:
                if isinstance(value, str):
                    return json.loads(value)
                return dict(value)
            else:
                return value_type(value)
        except (ValueError, TypeError):
            return value

    def get_string(self, key: str, default: str = "") -> str:
        """获取字符串配置"""
        return str(self.get(key, default))

    def get_int(self, key: str, default: int = 0) -> int:
        """获取整数配置"""
        return int(self.get(key, default, value_type=int))

    def get_float(self, key: str, default: float = 0.0) -> float:
        """获取浮点数配置"""
        return float(self.get(key, default, value_type=float))

    def get_bool(self, key: str, default: bool = False) -> bool:
        """获取布尔配置"""
        return bool(self.get(key, default, value_type=bool))

    def get_list(self, key: str, default: Optional[List] = None) -> List:
        """获取列表配置"""
        if default is None:
            default = []
        return list(self.get(key, default, value_type=list))

    def validate_data_fields(
        self,
        data: Dict[str, Any],
        required_fields: List[str],
        optional_fields: Optional[List[str]] = None,
    ) -> Dict[str, List[str]]:
        """校验数据字段完整性

        Args:
            data: 待校验的数据字典
            required_fields: 必填字段列表
            optional_fields: 可选字段列表

        Returns:
            错误信息字典，键为字段名，值为错误信息列表
            如果所有字段都有效，返回空字典
        """
        errors: Dict[str, List[str]] = {}
        optional_fields = optional_fields or []

        # 检查必填字段
        for field in required_fields:
            field_errors = []

            if field not in data:
                field_errors.append(f"缺少必填字段: {field}")
            elif data[field] is None:
                field_errors.append(f"字段不能为空: {field}")
            elif isinstance(data[field], str) and not data[field].strip():
                field_errors.append(f"字段不能为空字符串: {field}")

            if field_errors:
                errors[field] = field_errors

        # 检查未知字段（警告但不报错）
        known_fields = set(required_fields) | set(optional_fields)
        unknown_fields = set(data.keys()) - known_fields
        # 未知字段不作为错误，仅作为信息

        return errors

    def validate_alert_log_fields(self, record: Dict[str, Any]) -> Dict[str, List[str]]:
        """校验告警日志记录字段

        HIS 告警日志必需字段：
        - alert_id: 告警ID
        - alert_type: 告警类型
        - doctor_id: 医生ID
        - dept: 科室
        - timestamp: 时间戳

        可选字段：
        - responded: 是否响应
        - response_time: 响应时间（秒）
        - severity: 严重程度

        Args:
            record: 告警日志记录

        Returns:
            错误信息字典
        """
        required_fields = [
            "alert_id",
            "alert_type",
            "doctor_id",
            "dept",
            "timestamp",
        ]
        optional_fields = [
            "responded",
            "response_time",
            "severity",
        ]
        return self.validate_data_fields(record, required_fields, optional_fields)

    def get_threshold_config(self) -> Dict[str, float]:
        """获取阈值配置

        Returns:
            阈值配置字典，包含 default_threshold, min_threshold, max_threshold
        """
        return {
            "default_threshold": self.get_float("DEFAULT_THRESHOLD", 0.5),
            "min_threshold": self.get_float("MIN_THRESHOLD", 0.1),
            "max_threshold": self.get_float("MAX_THRESHOLD", 0.9),
        }

    def get_bayesian_config(self) -> Dict[str, float]:
        """获取贝叶斯先验配置

        Returns:
            贝叶斯配置字典，包含 beta_prior_alpha, beta_prior_beta
        """
        return {
            "beta_prior_alpha": self.get_float("BETA_PRIOR_ALPHA", 1.0),
            "beta_prior_beta": self.get_float("BETA_PRIOR_BETA", 1.0),
        }

    def get_clustering_config(self) -> Dict[str, Any]:
        """获取聚类配置

        Returns:
            聚类配置字典，包含 n_clusters
        """
        return {
            "n_clusters": self.get_int("N_CLUSTERS", 5),
        }

    def get_alert_types(self) -> List[str]:
        """获取告警类型列表"""
        alert_types_str = self.get("ALERT_TYPES", "")
        if alert_types_str:
            if isinstance(alert_types_str, str):
                return [t.strip() for t in alert_types_str.split(",")]
            return list(alert_types_str)
        # 默认值
        return [
            "药品相互作用",
            "药物过敏提醒",
            "检验危急值",
            "生命体征异常",
            "用药剂量提醒",
            "重复医嘱提醒",
            "手术安全核查",
            "病历质控提醒",
        ]

    def get_departments(self) -> List[str]:
        """获取科室列表"""
        depts_str = self.get("DEPARTMENTS", "")
        if depts_str:
            if isinstance(depts_str, str):
                return [d.strip() for d in depts_str.split(",")]
            return list(depts_str)
        # 默认值
        return [
            "内科",
            "外科",
            "儿科",
            "妇产科",
            "急诊科",
        ]

    def get_severity_config(self) -> Dict[str, int]:
        """获取告警严重程度配置"""
        return {
            "药品相互作用": self.get_int("SEVERITY_药品相互作用", 4),
            "药物过敏提醒": self.get_int("SEVERITY_药物过敏提醒", 5),
            "检验危急值": self.get_int("SEVERITY_检验危急值", 5),
            "生命体征异常": self.get_int("SEVERITY_生命体征异常", 4),
            "用药剂量提醒": self.get_int("SEVERITY_用药剂量提醒", 3),
            "重复医嘱提醒": self.get_int("SEVERITY_重复医嘱提醒", 2),
            "手术安全核查": self.get_int("SEVERITY_手术安全核查", 4),
            "病历质控提醒": self.get_int("SEVERITY_病历质控提醒", 1),
        }

    def reload(self):
        """重新加载配置"""
        self._yaml_config = {}
        self._json_config = {}
        # 重新加载 .env
        if self._env_path.exists():
            load_dotenv(self._env_path, override=True)
        self._load_config_files()

    @classmethod
    def reset_instance(cls):
        """重置单例实例（主要用于测试）"""
        cls._instance = None


def get_config_manager(
    config_dir: Optional[Union[str, Path]] = None,
) -> ConfigManager:
    """获取配置管理器实例

    Args:
        config_dir: 配置文件目录

    Returns:
        ConfigManager 单例实例
    """
    return ConfigManager(config_dir=config_dir)