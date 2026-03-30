"""
数据加载器模块 - 负责从CSV/JSON文件加载告警日志数据
"""
import csv
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Union
from dataclasses import asdict

from src.models import AlertLogEntry

# 配置模块级日志记录器
logger = logging.getLogger(__name__)
_logger_handler = None


def _setup_logger():
    """设置日志记录器（仅设置一次）"""
    global _logger_handler
    if _logger_handler is None:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        _logger_handler = handler


class DataLoadError(Exception):
    """数据加载异常"""
    pass


class AlertDataLoader:
    """
    告警数据加载器
    支持从CSV和JSON文件加载告警日志
    """

    # CSV列名与AlertLogEntry字段的映射
    CSV_FIELD_MAPPING = {
        'alert_id': 'alert_id',
        'alert_type': 'alert_type',
        'doctor_id': 'doctor_id',
        'dept': 'dept',
        'timestamp': 'timestamp',
        'responded': 'responded',
        'response_time': 'response_time',
        'severity': 'severity',
        'alert_content': 'alert_content',
        'device_id': 'device_id',
    }

    # 必需的字段
    REQUIRED_FIELDS = ['alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded']

    def __init__(self, log_path: Optional[str] = None):
        """
        初始化数据加载器

        Args:
            log_path: 日志文件路径
        """
        _setup_logger()
        self.log_path = log_path
        self._data: List[AlertLogEntry] = []
        self._raw_records: List[Dict] = []
        self._load_warnings: List[str] = []

    def load_csv(self, file_path: Optional[str] = None) -> List[AlertLogEntry]:
        """
        从CSV文件加载告警日志

        Args:
            file_path: CSV文件路径，若为None则使用初始化时的log_path

        Returns:
            AlertLogEntry列表

        Raises:
            DataLoadError: 文件不存在或数据格式错误
        """
        _setup_logger()
        path = file_path or self.log_path
        if not path:
            logger.error("未指定日志文件路径")
            raise DataLoadError("未指定日志文件路径")

        file_path_obj = Path(path)
        if not file_path_obj.exists():
            logger.error(f"文件不存在: {path}")
            raise DataLoadError(f"文件不存在: {path}")

        if not file_path_obj.is_file():
            logger.error(f"不是有效文件: {path}")
            raise DataLoadError(f"不是有效文件: {path}")

        if file_path_obj.suffix.lower() != '.csv':
            logger.error(f"期望CSV文件，获得: {path}")
            raise DataLoadError(f"期望CSV文件，获得: {path}")

        try:
            logger.info(f"正在加载CSV文件: {path}")
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                raw_records = list(reader)

            # 验证字段
            self._validate_csv_fields(raw_records, path)

            # 解析并转换记录
            self._raw_records = raw_records
            self._data = self._parse_records(raw_records)

            logger.info(f"成功加载 {len(self._data)} 条告警记录")
            if self._load_warnings:
                logger.warning(f"加载过程中有 {len(self._load_warnings)} 条记录解析失败")

            return self._data

        except csv.Error as e:
            logger.error(f"CSV解析错误: {e}")
            raise DataLoadError(f"CSV解析错误: {e}")
        except UnicodeDecodeError:
            # 尝试GBK编码
            try:
                logger.info(f"UTF-8编码失败，尝试GBK编码: {path}")
                with open(file_path_obj, 'r', encoding='gbk') as f:
                    reader = csv.DictReader(f)
                    raw_records = list(reader)
                self._validate_csv_fields(raw_records, path)
                self._raw_records = raw_records
                self._data = self._parse_records(raw_records)
                logger.info(f"使用GBK编码成功加载 {len(self._data)} 条告警记录")
                return self._data
            except Exception as e2:
                logger.error(f"CSV解析错误(GBK编码尝试也失败): {e2}")
                raise DataLoadError(f"CSV解析错误(GBK编码尝试也失败): {e2}")
        except DataLoadError:
            raise
        except Exception as e:
            logger.error(f"加载文件时出错: {e}")
            raise DataLoadError(f"加载文件时出错: {e}")

    def load_json(self, file_path: Optional[str] = None) -> List[AlertLogEntry]:
        """
        从JSON文件加载告警日志

        Args:
            file_path: JSON文件路径

        Returns:
            AlertLogEntry列表

        Raises:
            DataLoadError: 文件不存在或数据格式错误
        """
        _setup_logger()
        path = file_path or self.log_path
        if not path:
            logger.error("未指定日志文件路径")
            raise DataLoadError("未指定日志文件路径")

        file_path_obj = Path(path)
        if not file_path_obj.exists():
            logger.error(f"文件不存在: {path}")
            raise DataLoadError(f"文件不存在: {path}")

        try:
            logger.info(f"正在加载JSON文件: {path}")
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                raw_records = json.load(f)

            if not isinstance(raw_records, list):
                logger.error("JSON数据根元素必须是数组")
                raise DataLoadError("JSON数据根元素必须是数组")

            # JSON中timestamp已经是ISO格式，直接解析
            self._raw_records = raw_records
            self._data = self._parse_records(raw_records, is_json=True)

            logger.info(f"成功加载 {len(self._data)} 条告警记录")
            if self._load_warnings:
                logger.warning(f"加载过程中有 {len(self._load_warnings)} 条记录解析失败")

            return self._data

        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            raise DataLoadError(f"JSON解析错误: {e}")
        except DataLoadError:
            raise
        except Exception as e:
            logger.error(f"加载文件时出错: {e}")
            raise DataLoadError(f"加载文件时出错: {e}")

    def _validate_csv_fields(self, records: List[Dict], source: str):
        """验证CSV文件的字段完整性"""
        if not records:
            raise DataLoadError(f"文件为空: {source}")

        first_record = records[0]
        missing_fields = [field for field in self.REQUIRED_FIELDS if field not in first_record]

        if missing_fields:
            raise DataLoadError(f"缺少必需字段: {missing_fields}")

    def _parse_records(self, records: List[Dict], is_json: bool = False) -> List[AlertLogEntry]:
        """
        解析记录列表为AlertLogEntry对象列表

        Args:
            records: 原始记录列表
            is_json: 是否为JSON格式（timestamp格式不同）

        Returns:
            AlertLogEntry列表
        """
        parsed_entries = []

        for idx, record in enumerate(records):
            try:
                entry = self._parse_single_record(record, is_json)
                parsed_entries.append(entry)
            except Exception as e:
                # 跳过无效记录，但记录警告
                warning_msg = f"第{idx+1}条记录解析失败: {e}"
                logger.warning(warning_msg)
                self._load_warnings.append(warning_msg)
                continue

        if not parsed_entries:
            raise DataLoadError("没有有效的告警记录")

        return parsed_entries

    def _parse_single_record(self, record: Dict, is_json: bool = False) -> AlertLogEntry:
        """解析单条记录为AlertLogEntry"""
        # 处理时间戳
        timestamp_str = record.get('timestamp', '')
        timestamp = self._parse_timestamp(timestamp_str, is_json)

        # 处理响应状态（必须先于response_time处理，因为后者依赖前者）
        responded_raw = record.get('responded')
        if isinstance(responded_raw, bool):
            responded = responded_raw
        else:
            responded_str = str(responded_raw).lower().strip()
            responded = responded_str in ('true', '1', 'yes', 't', 'y', '已响应', '是')

        # 处理响应时间（当responded=True但response_time为空时，设置为-1表示未知）
        response_time_raw = record.get('response_time')
        response_time = None
        if response_time_raw is not None:
            if isinstance(response_time_raw, str) and response_time_raw.strip():
                try:
                    response_time = float(response_time_raw)
                except ValueError:
                    response_time = -1.0 if responded else None
            elif isinstance(response_time_raw, (int, float)):
                response_time = float(response_time_raw)
            elif responded:
                response_time = -1.0

        # 处理严重程度
        severity_raw = record.get('severity', '2')
        try:
            if isinstance(severity_raw, int):
                severity = severity_raw
            else:
                severity = int(str(severity_raw))
            if severity not in [1, 2, 3, 4]:
                severity = 2
        except (ValueError, TypeError):
            severity = 2

        # 处理可选字段
        alert_content = record.get('alert_content', '')
        device_id = record.get('device_id', None)
        if device_id is not None and str(device_id).strip() == '':
            device_id = None

        return AlertLogEntry(
            alert_id=str(record['alert_id']),
            alert_type=str(record['alert_type']),
            doctor_id=str(record['doctor_id']),
            dept=str(record['dept']),
            timestamp=timestamp,
            responded=responded,
            response_time=response_time,
            severity=severity,
            alert_content=str(alert_content),
            device_id=device_id,
        )

    def _parse_timestamp(self, timestamp_str: str, is_json: bool) -> datetime:
        """
        解析时间戳字符串

        Args:
            timestamp_str: 时间戳字符串
            is_json: 是否为JSON格式（ISO 8601）

        Returns:
            datetime对象
        """
        if not timestamp_str or timestamp_str.strip() == '':
            raise DataLoadError("timestamp不能为空")

        timestamp_str = timestamp_str.strip()

        # ISO 8601格式 (JSON中常用)
        if is_json or 'T' in timestamp_str or '+' in timestamp_str:
            try:
                # 尝试标准ISO格式
                return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except ValueError:
                # 尝试其他ISO变体
                pass

        # 常见CSV日期格式
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%Y-%m-%d',
            '%Y/%m/%d %H:%M:%S',
            '%Y/%m/%d %H:%M',
            '%Y/%m/%d',
            '%d/%m/%Y %H:%M:%S',
            '%d/%m/%Y %H:%M',
            '%d/%m/%Y',
        ]

        for fmt in formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        raise DataLoadError(f"无法解析时间戳: {timestamp_str}")

    def get_data(self) -> List[AlertLogEntry]:
        """获取已加载的数据"""
        return self._data

    def get_raw_records(self) -> List[Dict]:
        """获取原始记录"""
        return self._raw_records

    def get_load_warnings(self) -> List[str]:
        """获取加载过程中的警告信息"""
        return self._load_warnings.copy()

    def filter_by_doctor(self, doctor_id: str) -> List[AlertLogEntry]:
        """按医生ID过滤"""
        return [entry for entry in self._data if entry.doctor_id == doctor_id]

    def filter_by_dept(self, dept: str) -> List[AlertLogEntry]:
        """按科室过滤"""
        return [entry for entry in self._data if entry.dept == dept]

    def filter_by_alert_type(self, alert_type: str) -> List[AlertLogEntry]:
        """按告警类型过滤"""
        return [entry for entry in self._data if entry.alert_type == alert_type]

    def filter_by_timerange(self, start: datetime, end: datetime) -> List[AlertLogEntry]:
        """按时间范围过滤"""
        return [
            entry for entry in self._data
            if start <= entry.timestamp <= end
        ]

    def get_statistics(self) -> Dict:
        """获取数据统计信息"""
        if not self._data:
            return {
                'total_count': 0,
                'by_dept': {},
                'by_alert_type': {},
                'by_doctor': {},
                'responded_rate': 0.0,
            }

        total = len(self._data)
        responded = sum(1 for entry in self._data if entry.responded)

        by_dept: Dict[str, int] = {}
        by_alert_type: Dict[str, int] = {}
        by_doctor: Dict[str, int] = {}

        for entry in self._data:
            by_dept[entry.dept] = by_dept.get(entry.dept, 0) + 1
            by_alert_type[entry.alert_type] = by_alert_type.get(entry.alert_type, 0) + 1
            by_doctor[entry.doctor_id] = by_doctor.get(entry.doctor_id, 0) + 1

        return {
            'total_count': total,
            'by_dept': by_dept,
            'by_alert_type': by_alert_type,
            'by_doctor': by_doctor,
            'responded_rate': responded / total if total > 0 else 0.0,
        }

    def validate_data(self) -> tuple[bool, List[str]]:
        """
        验证已加载数据的完整性和一致性

        Returns:
            (是否有效, 错误信息列表)
        """
        _setup_logger()
        errors = []

        if not self._data:
            errors.append("没有加载任何数据")
            logger.error("数据验证失败: 没有加载任何数据")
            return False, errors

        # 检查必需字段
        for idx, entry in enumerate(self._data):
            if not entry.alert_id:
                errors.append(f"第{idx+1}条记录: alert_id为空")
            if not entry.alert_type:
                errors.append(f"第{idx+1}条记录: alert_type为空")
            if not entry.doctor_id:
                errors.append(f"第{idx+1}条记录: doctor_id为空")
            if not entry.dept:
                errors.append(f"第{idx+1}条记录: dept为空")
            if entry.severity not in [1, 2, 3, 4]:
                errors.append(f"第{idx+1}条记录: severity不在1-4范围内")

        # 检查响应时间与响应状态的逻辑一致性
        for idx, entry in enumerate(self._data):
            if entry.responded and entry.response_time is None:
                errors.append(f"第{idx+1}条记录: responded=True但response_time为空")

        if errors:
            logger.warning(f"数据验证发现 {len(errors)} 个问题")
            for err in errors[:10]:  # 只记录前10个错误
                logger.warning(f"  - {err}")
            if len(errors) > 10:
                logger.warning(f"  ... 还有 {len(errors) - 10} 个错误")
        else:
            logger.info("数据验证通过")

        return len(errors) == 0, errors