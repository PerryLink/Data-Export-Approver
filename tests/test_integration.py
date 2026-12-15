"""端到端集成测试"""

import pytest
import pandas as pd
import os
from unittest.mock import patch
from data_export_approver import enable, disable
from data_export_approver.utils import clear_config_cache


@pytest.fixture
def temp_csv(tmp_path):
    """返回一个尚未创建的临时 CSV 路径。"""
    return str(tmp_path / "test_output.csv")


def test_full_export_flow_with_approval(temp_csv):
    """测试完整的导出流程（有审批）"""
    clear_config_cache()
    enable()

    with patch.dict(os.environ, {'DATA_EXPORT_APPROVAL_CODES': 'TEST-APPROVED'}):
        with patch('data_export_approver.cli.request_approval', return_value='TEST-APPROVED'):
            with patch('data_export_approver.cli.show_approval_success'):
                df = pd.DataFrame({'col1': [1, 2, 3], 'col2': ['a', 'b', 'c']})
                df.to_csv(temp_csv, index=False)

                # 验证文件已创建
                assert os.path.exists(temp_csv)

                # 验证内容正确
                df_read = pd.read_csv(temp_csv)
                assert len(df_read) == 3
                assert list(df_read.columns) == ['col1', 'col2']

    disable()


def test_full_export_flow_without_approval(temp_csv):
    """测试完整的导出流程（无审批）"""
    clear_config_cache()
    enable()

    with patch.dict(os.environ, {'DATA_EXPORT_APPROVAL_CODES': 'VALID-CODE'}):
        with patch('data_export_approver.cli.request_approval', return_value='WRONG-CODE'):
            df = pd.DataFrame({'col1': [1, 2, 3]})

            # 应该抛出 PermissionError
            with pytest.raises(PermissionError):
                df.to_csv(temp_csv, index=False)

            # 文件不应该被创建
            assert not os.path.exists(temp_csv)

    disable()


def test_enable_disable():
    """测试手动启用/禁用功能"""
    # 禁用
    disable()

    # 启用
    enable()

    # 验证补丁已应用
    from data_export_approver import core
    assert core._PATCHED is True
    assert core.is_patched() is True

    # 禁用
    disable()

    # 验证补丁已移除
    assert core._PATCHED is False
    assert core.is_patched() is False


def test_multiple_export_methods():
    """测试多种导出方法"""
    clear_config_cache()
    enable()

    with patch.dict(os.environ, {'DATA_EXPORT_APPROVAL_CODES': 'TEST-CODE'}):
        with patch('data_export_approver.cli.request_approval', return_value='TEST-CODE'):
            with patch('data_export_approver.cli.show_approval_success'):
                df = pd.DataFrame({'a': [1, 2, 3]})

                # 测试 to_json
                json_str = df.to_json()
                assert json_str is not None

                # 测试 to_dict
                # 注意: to_dict 不在导出方法列表中，应该不受影响
                dict_result = df.to_dict()
                assert dict_result is not None

    disable()


def test_series_export_requires_approval(tmp_path):
    """Series.to_csv 也必须经过同一审批闸门。"""
    clear_config_cache()
    enable()
    target = tmp_path / "series.csv"

    with patch.dict(os.environ, {'DATA_EXPORT_APPROVAL_CODES': 'VALID-CODE'}):
        with patch('data_export_approver.cli.request_approval', return_value='WRONG-CODE'):
            with pytest.raises(PermissionError):
                pd.Series([1, 2, 3], name='value').to_csv(target)
    assert not target.exists()

    disable()


def test_series_export_with_approval(tmp_path):
    """Series.to_csv 在审批通过后应正常写入。"""
    clear_config_cache()
    enable()
    target = tmp_path / "series.csv"

    with patch.dict(os.environ, {'DATA_EXPORT_APPROVAL_CODES': 'VALID-CODE'}):
        with patch('data_export_approver.cli.request_approval', return_value='VALID-CODE'):
            with patch('data_export_approver.cli.show_approval_success'):
                pd.Series([1, 2, 3], name='value').to_csv(target)

    assert target.exists()
    assert pd.read_csv(target, index_col=0).iloc[:, 0].tolist() == [1, 2, 3]

    disable()
