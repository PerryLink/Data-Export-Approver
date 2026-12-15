"""核心功能单元测试"""

import os

import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from data_export_approver.core import (
    patch_pandas,
    unpatch_pandas,
    EXPORT_METHODS,
    is_patched,
)


def test_patch_pandas():
    """测试 Monkey Patch 是否正确应用"""
    unpatch_pandas()  # 确保初始状态

    # 保存原始方法
    original_to_csv = pd.DataFrame.to_csv

    # 应用补丁
    patch_pandas()

    # 验证方法已被替换
    assert pd.DataFrame.to_csv != original_to_csv

    # 清理
    unpatch_pandas()


def test_unpatch_pandas():
    """测试移除 Monkey Patch"""
    patch_pandas()
    original_to_csv = pd.DataFrame.to_csv

    unpatch_pandas()

    # 验证方法已恢复
    assert pd.DataFrame.to_csv != original_to_csv


def test_export_with_valid_code():
    """测试使用有效审批码导出"""
    patch_pandas()

    with patch('data_export_approver.cli.request_approval', return_value='VALID-CODE'):
        with patch('data_export_approver.utils.validate_approval_code', return_value=True):
            with patch('data_export_approver.cli.show_approval_success'):
                df = pd.DataFrame({'a': [1, 2, 3]})
                # 应该成功导出
                result = df.to_csv(index=False)
                assert result is not None

    unpatch_pandas()


def test_export_with_invalid_code():
    """测试使用无效审批码导出"""
    patch_pandas()

    with patch('data_export_approver.cli.request_approval', return_value='INVALID'):
        with patch('data_export_approver.utils.validate_approval_code', return_value=False):
            df = pd.DataFrame({'a': [1, 2, 3]})

            # 应该抛出 PermissionError
            with pytest.raises(PermissionError):
                df.to_csv('test.csv')

    unpatch_pandas()


def test_all_export_methods_patched():
    """测试所有导出方法都被正确劫持"""
    patch_pandas()

    for target in (pd.DataFrame, pd.Series):
        for method_name in EXPORT_METHODS:
            if hasattr(target, method_name):
                method = getattr(target, method_name)
                assert getattr(method, '_data_export_approver_wrapped', False)
                assert hasattr(method, '__wrapped__')

    assert is_patched() is True

    unpatch_pandas()
    assert is_patched() is False


def test_series_export_is_patched():
    """Series 的导出方法也必须在补丁范围内。"""
    unpatch_pandas()
    original_series_to_csv = pd.Series.to_csv

    patch_pandas()
    assert pd.Series.to_csv != original_series_to_csv
    assert getattr(pd.Series.to_csv, '_data_export_approver_wrapped', False)

    unpatch_pandas()
    assert pd.Series.to_csv == original_series_to_csv


def test_missing_pandas_warns_instead_of_traceback():
    """缺少 pandas 时应给出警告而不是在导入 core 时直接崩溃。"""
    import subprocess
    import sys
    from pathlib import Path

    src = str(Path(__file__).resolve().parents[1] / "src")
    env = os.environ.copy()
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    code = (
        "import sys\n"
        "sys.modules['pandas'] = None\n"
        "import data_export_approver\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "pandas not installed" in result.stderr


def _run_module(code):
    import subprocess
    import sys
    from pathlib import Path

    src = str(Path(__file__).resolve().parents[1] / "src")
    env = os.environ.copy()
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
    )


def test_cli_test_command_verifies_active_patch():
    """`... test` 应验证补丁确实生效，而不是无条件打印成功。"""
    result = _run_module(
        "import data_export_approver\n"
        "data_export_approver.disable()\n"
        "import sys\n"
        "sys.argv = ['data-export-approver', 'test']\n"
        "from data_export_approver.__main__ import main\n"
        "main()\n"
    )
    assert result.returncode == 1
    assert "未激活" in result.stdout


def test_cli_test_command_reports_active_patch():
    result = _run_module(
        "import sys\n"
        "sys.argv = ['data-export-approver', 'test']\n"
        "from data_export_approver.__main__ import main\n"
        "main()\n"
    )
    assert result.returncode == 0
    assert "已包装" in result.stdout
