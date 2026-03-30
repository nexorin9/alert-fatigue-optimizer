"""ConfigManager 测试模块"""
import os
import pytest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch


# 测试前重置单例
@pytest.fixture(autouse=True)
def reset_config_manager():
    """每个测试前重置 ConfigManager 单例"""
    from src.config_manager import ConfigManager
    ConfigManager.reset_instance()
    yield
    ConfigManager.reset_instance()


class TestConfigManagerBasic:
    """ConfigManager 基本功能测试"""

    def test_singleton_pattern(self, tmp_path):
        """测试单例模式"""
        from src.config_manager import ConfigManager

        # 创建两个实例，应该返回同一个对象
        config1 = ConfigManager(config_dir=tmp_path)
        config2 = ConfigManager(config_dir=tmp_path)
        assert config1 is config2

    def test_get_string_value(self, tmp_path):
        """测试获取字符串配置"""
        from src.config_manager import ConfigManager

        # 设置环境变量
        with patch.dict(os.environ, {"TEST_STRING": "hello"}):
            config = ConfigManager(config_dir=tmp_path)
            assert config.get_string("TEST_STRING") == "hello"

    def test_get_string_default(self, tmp_path):
        """测试获取字符串默认值"""
        from src.config_manager import ConfigManager

        config = ConfigManager(config_dir=tmp_path)
        assert config.get_string("NON_EXIST_KEY", "default") == "default"

    def test_get_int_value(self, tmp_path):
        """测试获取整数配置"""
        from src.config_manager import ConfigManager

        with patch.dict(os.environ, {"TEST_INT": "42"}):
            config = ConfigManager(config_dir=tmp_path)
            assert config.get_int("TEST_INT") == 42

    def test_get_int_default(self, tmp_path):
        """测试获取整数默认值"""
        from src.config_manager import ConfigManager

        config = ConfigManager(config_dir=tmp_path)
        assert config.get_int("NON_EXIST_KEY", 100) == 100

    def test_get_float_value(self, tmp_path):
        """测试获取浮点数配置"""
        from src.config_manager import ConfigManager

        with patch.dict(os.environ, {"TEST_FLOAT": "3.14"}):
            config = ConfigManager(config_dir=tmp_path)
            assert config.get_float("TEST_FLOAT") == 3.14

    def test_get_bool_true_values(self, tmp_path):
        """测试获取布尔配置 - 真值"""
        from src.config_manager import ConfigManager

        for val in ["true", "1", "yes", "on", "TRUE", "True"]:
            with patch.dict(os.environ, {"TEST_BOOL": val}, clear=False):
                config = ConfigManager(config_dir=tmp_path)
                assert config.get_bool("TEST_BOOL") is True, f"Failed for {val}"

    def test_get_bool_false_values(self, tmp_path):
        """测试获取布尔配置 - 假值"""
        from src.config_manager import ConfigManager

        for val in ["false", "0", "no", "off", "FALSE", "False"]:
            with patch.dict(os.environ, {"TEST_BOOL": val}, clear=False):
                config = ConfigManager(config_dir=tmp_path)
                assert config.get_bool("TEST_BOOL") is False, f"Failed for {val}"

    def test_get_list_value(self, tmp_path):
        """测试获取列表配置"""
        from src.config_manager import ConfigManager

        with patch.dict(os.environ, {"TEST_LIST": "a,b,c,d"}):
            config = ConfigManager(config_dir=tmp_path)
            assert config.get_list("TEST_LIST") == ["a", "b", "c", "d"]

    def test_get_list_default(self, tmp_path):
        """测试获取列表默认值"""
        from src.config_manager import ConfigManager

        config = ConfigManager(config_dir=tmp_path)
        default_list = ["x", "y"]
        result = config.get_list("NON_EXIST", default_list)
        assert result == ["x", "y"]

    def test_nested_key(self, tmp_path):
        """测试嵌套键路径"""
        from src.config_manager import ConfigManager

        # 创建 JSON 配置文件
        json_config = {"database": {"host": "localhost", "port": 5432}}
        json_path = tmp_path / "config.json"
        with open(json_path, "w") as f:
            json.dump(json_config, f)

        config = ConfigManager(config_dir=tmp_path)
        assert config.get("database.host") == "localhost"
        assert config.get("database.port") == 5432

    def test_required_field_missing(self, tmp_path):
        """测试必填字段缺失"""
        from src.config_manager import ConfigManager, ConfigValidationError

        config = ConfigManager(config_dir=tmp_path)
        with pytest.raises(ConfigValidationError) as exc_info:
            config.get("NON_EXIST", required=True)
        assert "缺少必填配置项" in str(exc_info.value)


class TestConfigValidation:
    """配置校验测试"""

    def test_validate_data_fields_required_missing(self):
        """测试必填字段缺失"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        data = {"name": "test"}
        required_fields = ["name", "email", "phone"]

        errors = config.validate_data_fields(data, required_fields)
        assert "email" in errors
        assert "phone" in errors
        assert "name" not in errors

    def test_validate_data_fields_none_value(self):
        """测试字段值为 None"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        data = {"name": None, "email": "test@example.com"}
        required_fields = ["name", "email"]

        errors = config.validate_data_fields(data, required_fields)
        assert "name" in errors
        assert "email" not in errors

    def test_validate_data_fields_empty_string(self):
        """测试字段值为空字符串"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        data = {"name": "", "email": "test@example.com"}
        required_fields = ["name", "email"]

        errors = config.validate_data_fields(data, required_fields)
        assert "name" in errors
        assert "email" not in errors

    def test_validate_data_fields_valid(self):
        """测试所有必填字段有效"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        data = {"name": "test", "email": "test@example.com"}
        required_fields = ["name", "email"]

        errors = config.validate_data_fields(data, required_fields)
        assert len(errors) == 0

    def test_validate_alert_log_fields_valid(self):
        """测试告警日志字段有效"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        record = {
            "alert_id": "A001",
            "alert_type": "药品相互作用",
            "doctor_id": "D001",
            "dept": "内科",
            "timestamp": "2024-01-01 10:00:00",
            "responded": True,
            "response_time": 30,
        }

        errors = config.validate_alert_log_fields(record)
        assert len(errors) == 0

    def test_validate_alert_log_fields_missing_required(self):
        """测试告警日志缺少必填字段"""
        from src.config_manager import ConfigManager

        config = ConfigManager()
        record = {
            "alert_id": "A001",
            # 缺少 alert_type, doctor_id, dept, timestamp
        }

        errors = config.validate_alert_log_fields(record)
        assert len(errors) > 0
        assert "alert_type" in errors
        assert "doctor_id" in errors
        assert "dept" in errors
        assert "timestamp" in errors


class TestConfigMethods:
    """配置方法测试"""

    def test_get_threshold_config(self, tmp_path):
        """测试获取阈值配置"""
        from src.config_manager import ConfigManager

        with patch.dict(
            os.environ,
            {
                "DEFAULT_THRESHOLD": "0.6",
                "MIN_THRESHOLD": "0.2",
                "MAX_THRESHOLD": "0.8",
            },
        ):
            config = ConfigManager(config_dir=tmp_path)
            threshold_config = config.get_threshold_config()

            assert threshold_config["default_threshold"] == 0.6
            assert threshold_config["min_threshold"] == 0.2
            assert threshold_config["max_threshold"] == 0.8

    def test_get_bayesian_config(self, tmp_path):
        """测试获取贝叶斯配置"""
        from src.config_manager import ConfigManager

        with patch.dict(
            os.environ,
            {"BETA_PRIOR_ALPHA": "2.0", "BETA_PRIOR_BETA": "3.0"},
        ):
            config = ConfigManager(config_dir=tmp_path)
            bayesian_config = config.get_bayesian_config()

            assert bayesian_config["beta_prior_alpha"] == 2.0
            assert bayesian_config["beta_prior_beta"] == 3.0

    def test_get_clustering_config(self, tmp_path):
        """测试获取聚类配置"""
        from src.config_manager import ConfigManager

        with patch.dict(os.environ, {"N_CLUSTERS": "7"}):
            config = ConfigManager(config_dir=tmp_path)
            cluster_config = config.get_clustering_config()

            assert cluster_config["n_clusters"] == 7

    def test_get_alert_types(self, tmp_path):
        """测试获取告警类型列表"""
        from src.config_manager import ConfigManager

        with patch.dict(
            os.environ,
            {"ALERT_TYPES": "类型1,类型2,类型3"},
        ):
            config = ConfigManager(config_dir=tmp_path)
            alert_types = config.get_alert_types()

            assert alert_types == ["类型1", "类型2", "类型3"]

    def test_get_alert_types_default(self, tmp_path):
        """测试获取告警类型列表默认值"""
        from src.config_manager import ConfigManager

        config = ConfigManager(config_dir=tmp_path)
        alert_types = config.get_alert_types()

        assert "药品相互作用" in alert_types
        assert "药物过敏提醒" in alert_types
        assert len(alert_types) == 8

    def test_get_departments(self, tmp_path):
        """测试获取科室列表"""
        from src.config_manager import ConfigManager

        with patch.dict(
            os.environ,
            {"DEPARTMENTS": "内科,外科,儿科"},
        ):
            config = ConfigManager(config_dir=tmp_path)
            depts = config.get_departments()

            assert depts == ["内科", "外科", "儿科"]

    def test_get_severity_config(self, tmp_path):
        """测试获取严重程度配置"""
        from src.config_manager import ConfigManager

        with patch.dict(
            os.environ,
            {"SEVERITY_药品相互作用": "5"},
        ):
            config = ConfigManager(config_dir=tmp_path)
            severity_config = config.get_severity_config()

            assert severity_config["药品相互作用"] == 5


class TestConfigPriority:
    """配置优先级测试"""

    def test_env_overrides_json(self, tmp_path):
        """测试环境变量优先级高于 JSON 配置"""
        from src.config_manager import ConfigManager

        # 创建 JSON 配置
        json_config = {"TEST_KEY": "from_json"}
        json_path = tmp_path / "config.json"
        with open(json_path, "w") as f:
            json.dump(json_config, f)

        # 设置环境变量
        with patch.dict(os.environ, {"TEST_KEY": "from_env"}):
            config = ConfigManager(config_dir=tmp_path)
            value = config.get("TEST_KEY")

            assert value == "from_env"

    def test_json_overrides_yaml(self, tmp_path):
        """测试 JSON 配置优先级高于 YAML 配置"""
        from src.config_manager import ConfigManager

        import yaml

        # 创建 YAML 配置
        yaml_config = {"TEST_KEY": "from_yaml"}
        yaml_path = tmp_path / "config.yaml"
        with open(yaml_path, "w") as f:
            yaml.dump(yaml_config, f)

        # 创建 JSON 配置
        json_config = {"TEST_KEY": "from_json"}
        json_path = tmp_path / "config.json"
        with open(json_path, "w") as f:
            json.dump(json_config, f)

        config = ConfigManager(config_dir=tmp_path)
        value = config.get("TEST_KEY")

        # JSON 优先级高于 YAML
        assert value == "from_json"

    def test_yaml_overrides_default(self, tmp_path):
        """测试 YAML 配置优先级高于默认值"""
        from src.config_manager import ConfigManager

        import yaml

        # 创建 YAML 配置
        yaml_config = {"TEST_KEY": "from_yaml"}
        yaml_path = tmp_path / "config.yaml"
        with open(yaml_path, "w") as f:
            yaml.dump(yaml_config, f)

        config = ConfigManager(config_dir=tmp_path)
        value = config.get("TEST_KEY", default="from_default")

        # YAML 优先级高于默认值
        assert value == "from_yaml"


class TestConfigReload:
    """配置重载测试"""

    def test_reload(self, tmp_path):
        """测试配置重载"""
        from src.config_manager import ConfigManager

        config = ConfigManager(config_dir=tmp_path)

        # 设置初始环境变量
        with patch.dict(os.environ, {"TEST_RELOAD": "v1"}):
            assert config.get("TEST_RELOAD") == "v1"

        # 更新环境变量
        with patch.dict(os.environ, {"TEST_RELOAD": "v2"}):
            config.reload()
            assert config.get("TEST_RELOAD") == "v2"


class TestGetConfigManager:
    """get_config_manager 工厂函数测试"""

    def test_get_config_manager(self, tmp_path):
        """测试工厂函数"""
        from src.config_manager import get_config_manager

        config = get_config_manager(config_dir=tmp_path)
        assert config is not None
        assert isinstance(config, type(get_config_manager(config_dir=tmp_path)))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])