"""
数据加载器测试
"""
import csv
import json
import tempfile
from pathlib import Path
from datetime import datetime

import pytest

from src.data_loader import AlertDataLoader, DataLoadError


class TestAlertDataLoader:
    """测试AlertDataLoader类"""

    def test_load_csv_basic(self):
        """测试基本CSV加载"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp',
                'responded', 'response_time', 'severity', 'alert_content', 'device_id'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true',
                'response_time': '120.5',
                'severity': '3',
                'alert_content': '阿司匹林与华法林相互作用',
                'device_id': 'DEV001'
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_csv(temp_path)

            assert len(data) == 1
            assert data[0].alert_id == 'A001'
            assert data[0].alert_type == '药品相互作用'
            assert data[0].doctor_id == 'D001'
            assert data[0].dept == '内科'
            assert data[0].responded is True
            assert data[0].response_time == 120.5
            assert data[0].severity == 3
            assert isinstance(data[0].timestamp, datetime)
        finally:
            Path(temp_path).unlink()

    def test_load_csv_multiple_records(self):
        """测试加载多条记录"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp',
                'responded', 'response_time', 'severity'
            ])
            writer.writeheader()
            for i in range(5):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': '药品相互作用',
                    'doctor_id': 'D001',
                    'dept': '内科',
                    'timestamp': f'2026-03-{25+i:02d} 08:00:00',
                    'responded': 'true' if i % 2 == 0 else 'false',
                    'response_time': '60.0' if i % 2 == 0 else '',
                    'severity': '3'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_csv(temp_path)

            assert len(data) == 5
            assert data[0].responded is True
            assert data[1].responded is False
        finally:
            Path(temp_path).unlink()

    def test_load_csv_missing_required_field(self):
        """测试缺少必需字段"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['alert_id', 'alert_type'])  # 缺少其他字段
            writer.writeheader()
            writer.writerow({'alert_id': 'A001', 'alert_type': '药品相互作用'})
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            with pytest.raises(DataLoadError, match="缺少必需字段"):
                loader.load_csv(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_csv_empty_file(self):
        """测试空文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['alert_id', 'alert_type'])
            writer.writeheader()
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            with pytest.raises(DataLoadError, match="文件为空"):
                loader.load_csv(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_csv_file_not_found(self):
        """测试文件不存在"""
        loader = AlertDataLoader()
        with pytest.raises(DataLoadError, match="文件不存在"):
            loader.load_csv('/nonexistent/path/file.csv')

    def test_load_csv_wrong_extension(self):
        """测试文件扩展名错误"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write('dummy content')
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            with pytest.raises(DataLoadError, match="期望CSV文件"):
                loader.load_csv(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_json_basic(self):
        """测试JSON加载"""
        records = [{
            'alert_id': 'A001',
            'alert_type': '药品相互作用',
            'doctor_id': 'D001',
            'dept': '内科',
            'timestamp': '2026-03-25T08:00:00',
            'responded': True,
            'response_time': 120.5,
            'severity': 3
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump(records, f)
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_json(temp_path)

            assert len(data) == 1
            assert data[0].alert_id == 'A001'
            assert data[0].responded is True
            assert data[0].response_time == 120.5
        finally:
            Path(temp_path).unlink()

    def test_load_json_invalid_format(self):
        """测试JSON格式错误"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            f.write('not a json')  # 无效JSON
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            with pytest.raises(DataLoadError, match="JSON解析错误"):
                loader.load_json(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_json_file_not_found(self):
        """测试JSON文件不存在"""
        loader = AlertDataLoader()
        with pytest.raises(DataLoadError, match="文件不存在"):
            loader.load_json('/nonexistent/path/file.json')

    def test_load_json_not_array(self):
        """测试JSON根元素不是数组"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump({'alert_id': 'A001'}, f)  # JSON对象而非数组
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            with pytest.raises(DataLoadError, match="JSON数据根元素必须是数组"):
                loader.load_json(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_responded_various_formats(self):
        """测试responded字段的各种格式"""
        test_cases = [
            ('true', True),
            ('True', True),
            ('1', True),
            ('yes', True),
            ('t', True),
            ('y', True),
            ('false', False),
            ('False', False),
            ('0', False),
            ('no', False),
            ('f', False),
            ('已响应', True),
            ('否', False),
        ]

        for input_val, expected in test_cases:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=[
                    'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
                ])
                writer.writeheader()
                writer.writerow({
                    'alert_id': 'A001',
                    'alert_type': '药品相互作用',
                    'doctor_id': 'D001',
                    'dept': '内科',
                    'timestamp': '2026-03-25 08:00:00',
                    'responded': input_val
                })
                temp_path = f.name

            try:
                loader = AlertDataLoader()
                data = loader.load_csv(temp_path)
                assert data[0].responded == expected, f"输入 {input_val} 期望 {expected}, 实际 {data[0].responded}"
            finally:
                Path(temp_path).unlink()

    def test_severity_conversion(self):
        """测试严重程度转换"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded', 'severity'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true',
                'severity': '4'
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_csv(temp_path)
            assert data[0].severity == 4
        finally:
            Path(temp_path).unlink()

    def test_severity_invalid_default(self):
        """测试无效严重程度使用默认值2"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded', 'severity'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true',
                'severity': 'invalid'  # 无效值
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_csv(temp_path)
            assert data[0].severity == 2  # 默认值
        finally:
            Path(temp_path).unlink()

    def test_filter_by_doctor(self):
        """测试按医生ID过滤"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            for i, doc_id in enumerate(['D001', 'D001', 'D002', 'D003']):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': '药品相互作用',
                    'doctor_id': doc_id,
                    'dept': '内科',
                    'timestamp': '2026-03-25 08:00:00',
                    'responded': 'true'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            filtered = loader.filter_by_doctor('D001')
            assert len(filtered) == 2
        finally:
            Path(temp_path).unlink()

    def test_filter_by_dept(self):
        """测试按科室过滤"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            for i, dept in enumerate(['内科', '外科', '内科', '儿科']):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': '药品相互作用',
                    'doctor_id': 'D001',
                    'dept': dept,
                    'timestamp': '2026-03-25 08:00:00',
                    'responded': 'true'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            filtered = loader.filter_by_dept('内科')
            assert len(filtered) == 2
        finally:
            Path(temp_path).unlink()

    def test_filter_by_alert_type(self):
        """测试按告警类型过滤"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            for i, at in enumerate(['药品相互作用', '药物过敏', '药品相互作用']):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': at,
                    'doctor_id': 'D001',
                    'dept': '内科',
                    'timestamp': '2026-03-25 08:00:00',
                    'responded': 'true'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            filtered = loader.filter_by_alert_type('药品相互作用')
            assert len(filtered) == 2
        finally:
            Path(temp_path).unlink()

    def test_filter_by_timerange(self):
        """测试按时间范围过滤"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            dates = ['2026-03-20 08:00:00', '2026-03-25 08:00:00', '2026-03-30 08:00:00']
            for i, date in enumerate(dates):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': '药品相互作用',
                    'doctor_id': 'D001',
                    'dept': '内科',
                    'timestamp': date,
                    'responded': 'true'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            start = datetime(2026, 3, 23)
            end = datetime(2026, 3, 28)
            filtered = loader.filter_by_timerange(start, end)
            assert len(filtered) == 1
            assert filtered[0].alert_id == 'A002'
        finally:
            Path(temp_path).unlink()

    def test_get_statistics(self):
        """测试获取统计数据"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            for i in range(10):
                writer.writerow({
                    'alert_id': f'A00{i+1}',
                    'alert_type': '药品相互作用' if i < 6 else '药物过敏',
                    'doctor_id': f'D00{i % 3 + 1}',
                    'dept': '内科' if i < 7 else '外科',
                    'timestamp': '2026-03-25 08:00:00',
                    'responded': 'true' if i < 7 else 'false'
                })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            stats = loader.get_statistics()

            assert stats['total_count'] == 10
            assert stats['responded_rate'] == 0.7
            assert len(stats['by_dept']) == 2
            assert len(stats['by_alert_type']) == 2
            assert len(stats['by_doctor']) == 3
        finally:
            Path(temp_path).unlink()

    def test_validate_data_valid(self):
        """测试数据验证 - 有效数据"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded', 'response_time'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true',
                'response_time': '60.0'
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            is_valid, errors = loader.validate_data()
            assert is_valid is True
            assert len(errors) == 0
        finally:
            Path(temp_path).unlink()

    def test_validate_data_invalid(self):
        """测试数据验证 - 无效数据"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded', 'response_time'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true',
                'response_time': ''  # responded=True但response_time为空
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            loader.load_csv(temp_path)
            is_valid, errors = loader.validate_data()
            assert is_valid is False
            assert len(errors) > 0
        finally:
            Path(temp_path).unlink()

    def test_timestamp_formats(self):
        """测试各种时间戳格式"""
        test_cases = [
            ('2026-03-25 08:00:00', '%Y-%m-%d %H:%M:%S'),
            ('2026-03-25 08:00', '%Y-%m-%d %H:%M'),
            ('2026-03-25', '%Y-%m-%d'),
            ('2026/03/25 08:00:00', '%Y/%m/%d %H:%M:%S'),
            ('2026/03/25', '%Y/%m/%d'),
        ]

        for timestamp_str, expected_fmt in test_cases:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=[
                    'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
                ])
                writer.writeheader()
                writer.writerow({
                    'alert_id': 'A001',
                    'alert_type': '药品相互作用',
                    'doctor_id': 'D001',
                    'dept': '内科',
                    'timestamp': timestamp_str,
                    'responded': 'true'
                })
                temp_path = f.name

            try:
                loader = AlertDataLoader()
                data = loader.load_csv(temp_path)
                assert data[0].timestamp.year == 2026
                assert data[0].timestamp.month == 3
                assert data[0].timestamp.day == 25
            except Exception as e:
                pytest.fail(f"时间戳格式 {timestamp_str} 解析失败: {e}")
            finally:
                Path(temp_path).unlink()

    def test_gbk_encoding(self):
        """测试GBK编码（中文Windows常见）"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='gbk') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'alert_id', 'alert_type', 'doctor_id', 'dept', 'timestamp', 'responded'
            ])
            writer.writeheader()
            writer.writerow({
                'alert_id': 'A001',
                'alert_type': '药品相互作用',
                'doctor_id': 'D001',
                'dept': '内科',
                'timestamp': '2026-03-25 08:00:00',
                'responded': 'true'
            })
            temp_path = f.name

        try:
            loader = AlertDataLoader()
            data = loader.load_csv(temp_path)
            assert len(data) == 1
            assert data[0].alert_type == '药品相互作用'
            assert data[0].dept == '内科'
        finally:
            Path(temp_path).unlink()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])