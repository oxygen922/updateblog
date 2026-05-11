"""
任务数据模型 - 按照用户需求重新设计

任务层级：
Repository (仓库) → ScheduledTask (定时任务) → ExecutionRecord (执行记录)
"""

from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class RepositoryStatus(str, Enum):
    """仓库状态"""
    ENABLED = "enabled"      # 已启动：定时任务正在运行
    PAUSED = "paused"      # 已暂停：定时任务已停止
    ERROR = "error"         # 错误状态


class ExecutionStatus(str, Enum):
    """执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ExecutionRecord:
    """执行记录 - 每次工作流执行的记录"""
    id: str
    task_id: str
    scheduled_task_id: str
    repository: str
    status: ExecutionStatus
    message: str
    progress: int = 0
    articles_collected: int = 0
    articles_processed: int = 0
    articles_pushed: int = 0
    error: Optional[str] = None
    created_at: datetime = None
    updated_at: datetime = None
    completed_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "scheduled_task_id": self.scheduled_task_id,
            "repository": self.repository,
            "status": self.status.value,
            "message": self.message,
            "progress": self.progress,
            "articles_collected": self.articles_collected,
            "articles_processed": self.articles_processed,
            "articles_pushed": self.articles_pushed,
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class ScheduledTask:
    """定时任务 - 按频率执行的采集任务"""
    id: str
    repository: str
    frequency: str  # high(6h), medium(12h), low(24h), manual
    status: str  # enabled, paused
    last_execution: Optional[datetime] = None
    next_execution: Optional[datetime] = None
    execution_count: int = 0
    total_articles_collected: int = 0
    created_at: datetime = None
    updated_at: datetime = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "repository": self.repository,
            "frequency": self.frequency,
            "status": self.status,
            "last_execution": self.last_execution.isoformat() if self.last_execution else None,
            "next_execution": self.next_execution.isoformat() if self.next_execution else None,
            "execution_count": self.execution_count,
            "total_articles_collected": self.total_articles_collected,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


@dataclass
class RepositoryTask:
    """仓库任务状态 - 用于仓库页面显示"""
    repo_id: str
    status: RepositoryStatus
    frequency: str
    scheduled_task_enabled: bool
    last_execution_time: Optional[datetime]
    last_execution_status: str
    total_executions: int
    total_articles: int
    next_execution_time: Optional[datetime]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repo_id": self.repo_id,
            "status": self.status.value,
            "frequency": self.frequency,
            "scheduled_task_enabled": self.scheduled_task_enabled,
            "last_execution_time": self.last_execution_time.isoformat() if self.last_execution_time else None,
            "last_execution_status": self.last_execution_status,
            "total_executions": self.total_executions,
            "total_articles": self.total_articles,
            "next_execution_time": self.next_execution_time.isoformat() if self.next_execution_time else None,
        }
