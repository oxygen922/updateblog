# 测试目录说明

## 📁 目录结构

```
tests/
├── README.md                    # 本文件
├── test_github_client.py       # GitHub客户端测试
├── test_article_collector.py   # 文章采集测试
├── test_ai_processor.py        # AI处理测试
├── integration/                # 集成测试
└── fixtures/                   # 测试夹具和数据
```

## 🎯 测试规范

### 命名规则
- 单元测试：`test_<module_name>.py`
- 集成测试：`integration/<test_name>.py`
- 测试类：`Test<ClassName>`
- 测试方法：`test_<specific_behavior>`

### 基本模板

```python
"""
测试模块说明
"""
import pytest
from src.module import function_to_test


class TestModuleName:
    """测试模块名称"""
    
    def test_function_success_case(self):
        """测试函数成功情况"""
        result = function_to_test(input_data)
        assert result == expected_output
    
    def test_function_error_case(self):
        """测试函数错误情况"""
        with pytest.raises(ExpectedException):
            function_to_test(invalid_input)
```

## 🚀 运行测试

```bash
# 运行所有测试
pytest tests/

# 运行特定测试文件
pytest tests/test_github_client.py

# 运行带覆盖率报告
pytest tests/ --cov=src --cov-report=html

# 运行集成测试
pytest tests/integration/
```

## 📝 测试最佳实践

1. **独立性** - 每个测试应该独立运行
2. **清晰性** - 测试名称应该清楚描述测试内容
3. **完整性** - 测试正常和异常情况
4. **速度** - 单元测试应该快速运行
5. **隔离** - 使用mock避免外部依赖

## 🔧 测试环境

- 使用 `.env.test` 配置测试环境变量
- 测试数据放在 `tests/fixtures/` 目录
- 测试日志输出到 `tests/logs/` 目录

## 📌 注意事项

- ✅ 所有测试文件必须放在 `tests/` 目录
- ✅ **禁止**在项目根目录创建测试文件
- ✅ **禁止**在 `src/` 目录混入测试代码
- ✅ 测试文件命名必须以 `test_` 开头

保持测试组织清晰，让项目维护更简单！ 🚀
