"""
自动化模块 - GitHub仓库 → 采集 → 推送

完整的自动化工作流系统
"""
from .category_mapper import CategoryMapper
from .auto_workflow import AutoWorkflowManager

__all__ = [
    'CategoryMapper',
    'AutoWorkflowManager'
]
