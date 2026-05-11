"""
任务层级管理器 - 新的任务管理系统

管理: Repository (仓库) → ScheduledTask (定时任务) → ExecutionRecord (执行记录)
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import uuid

from .task_models import (
    RepositoryStatus, ExecutionStatus,
    ExecutionRecord, ScheduledTask, RepositoryTask
)
from .utils.logger import get_logger

logger = get_logger()


class TaskHierarchyManager:
    """任务层级管理器"""

    def __init__(self, storage_dir: Path = None):
        self.storage_dir = storage_dir or Path(__file__).parent.parent / "data"
        self.tasks_file = self.storage_dir / "scheduled_tasks.json"
        self.executions_file = self.storage_dir / "execution_records.json"

        # 确保目录存在
        self.storage_dir.mkdir(parents=True, exist_ok=True)

        # 数据存储
        self.scheduled_tasks: Dict[str, ScheduledTask] = {}
        self.execution_records: Dict[str, ExecutionRecord] = {}

        # 加载现有数据
        self._load_data()

    def _load_data(self):
        """加载现有数据"""
        try:
            if self.tasks_file.exists():
                with open(self.tasks_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for task_id, task_data in data.items():
                        task = ScheduledTask(
                            id=task_data['id'],
                            repository=task_data['repository'],
                            frequency=task_data['frequency'],
                            status=task_data['status'],
                            last_execution=datetime.fromisoformat(task_data['last_execution']) if task_data.get('last_execution') else None,
                            next_execution=datetime.fromisoformat(task_data['next_execution']) if task_data.get('next_execution') else None,
                            execution_count=task_data['execution_count'],
                            total_articles_collected=task_data['total_articles_collected'],
                            created_at=datetime.fromisoformat(task_data['created_at']) if task_data.get('created_at') else None,
                            updated_at=datetime.fromisoformat(task_data['updated_at']) if task_data.get('updated_at') else None,
                        )
                        self.scheduled_tasks[task_id] = task
                logger.info(f"加载了 {len(self.scheduled_tasks)} 个定时任务")
        except Exception as e:
            logger.error(f"加载定时任务失败: {e}")

        try:
            if self.executions_file.exists():
                with open(self.executions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for record_id, record_data in data.items():
                        record = ExecutionRecord(
                            id=record_data['id'],
                            task_id=record_data['task_id'],
                            scheduled_task_id=record_data['scheduled_task_id'],
                            repository=record_data['repository'],
                            status=ExecutionStatus(record_data['status']),
                            message=record_data['message'],
                            progress=record_data.get('progress', 0),
                            articles_collected=record_data.get('articles_collected', 0),
                            articles_processed=record_data.get('articles_processed', 0),
                            articles_pushed=record_data.get('articles_pushed', 0),
                            error=record_data.get('error'),
                            created_at=datetime.fromisoformat(record_data['created_at']) if record_data.get('created_at') else None,
                            updated_at=datetime.fromisoformat(record_data['updated_at']) if record_data.get('updated_at') else None,
                            completed_at=datetime.fromisoformat(record_data['completed_at']) if record_data.get('completed_at') else None,
                        )
                        self.execution_records[record_id] = record
                logger.info(f"加载了 {len(self.execution_records)} 条执行记录")
        except Exception as e:
            logger.error(f"加载执行记录失败: {e}")

    def _save_data(self):
        """保存数据到文件"""
        try:
            # 保存定时任务
            tasks_data = {}
            for task_id, task in self.scheduled_tasks.items():
                tasks_data[task_id] = task.to_dict()

            with open(self.tasks_file, 'w', encoding='utf-8') as f:
                json.dump(tasks_data, f, indent=2, ensure_ascii=False)

            # 保存执行记录
            records_data = {}
            for record_id, record in self.execution_records.items():
                records_data[record_id] = record.to_dict()

            with open(self.executions_file, 'w', encoding='utf-8') as f:
                json.dump(records_data, f, indent=2, ensure_ascii=False)

        except Exception as e:
            logger.error(f"保存数据失败: {e}")

    def get_or_create_scheduled_task(self, repository: str, frequency: str) -> ScheduledTask:
        """获取或创建定时任务"""
        task_id = f"scheduled-{repository.replace('/', '-')}"

        if task_id not in self.scheduled_tasks:
            # 创建新的定时任务
            now = datetime.now()
            task = ScheduledTask(
                id=task_id,
                repository=repository,
                frequency=frequency,
                status="paused",  # 默认暂停
                execution_count=0,
                total_articles_collected=0,
                created_at=now,
                updated_at=now
            )
            self.scheduled_tasks[task_id] = task
            self._save_data()
            logger.info(f"创建新的定时任务: {task_id}")
        else:
            task = self.scheduled_tasks[task_id]
            # 更新频率
            if task.frequency != frequency:
                task.frequency = frequency
                task.updated_at = datetime.now()
                self._save_data()

        return task

    def enable_scheduled_task(self, repository: str) -> bool:
        """启用定时任务"""
        task_id = f"scheduled-{repository.replace('/', '-')}"
        if task_id in self.scheduled_tasks:
            task = self.scheduled_tasks[task_id]
            task.status = "enabled"
            task.updated_at = datetime.now()
            self._save_data()
            logger.info(f"启用定时任务: {task_id}")
            return True
        return False

    def pause_scheduled_task(self, repository: str) -> bool:
        """暂停定时任务"""
        task_id = f"scheduled-{repository.replace('/', '-')}"
        if task_id in self.scheduled_tasks:
            task = self.scheduled_tasks[task_id]
            task.status = "paused"
            task.updated_at = datetime.now()
            self._save_data()
            logger.info(f"暂停定时任务: {task_id}")
            return True
        return False

    def clear_execution_records(self, repository: str = None) -> int:
        """
        清理执行记录

        Args:
            repository: 可选，指定仓库。如果为None，清理所有记录

        Returns:
            清理的记录数量
        """
        if repository:
            # 清理指定仓库的记录
            task_id = f"scheduled-{repository.replace('/', '-')}"
            records_to_remove = [
                record_id for record_id, record in self.execution_records.items()
                if record.task_id == task_id
            ]
            for record_id in records_to_remove:
                del self.execution_records[record_id]
        else:
            # 清理所有记录
            records_to_remove = list(self.execution_records.keys())
            self.execution_records.clear()

        self._save_data()
        logger.info(f"清理了 {len(records_to_remove)} 条执行记录")
        return len(records_to_remove)

    def get_all_execution_records(self, limit: int = 50) -> List[ExecutionRecord]:
        """
        获取所有执行记录（按时间倒序）

        Args:
            limit: 最多返回多少条记录

        Returns:
            执行记录列表
        """
        records = list(self.execution_records.values())
        # 按创建时间倒序排序
        records.sort(key=lambda r: r.created_at or datetime.min, reverse=True)
        return records[:limit]

    def create_execution_record(self, repository: str, scheduled_task_id: str) -> ExecutionRecord:
        """创建新的执行记录"""
        record_id = f"exec-{repository.replace('/', '-')}-{uuid.uuid4().hex[:8]}"
        task_id = f"workflow-{repository.replace('/', '-')}-{uuid.uuid4().hex[:8]}"

        now = datetime.now()
        record = ExecutionRecord(
            id=record_id,
            task_id=task_id,
            scheduled_task_id=scheduled_task_id,
            repository=repository,
            status=ExecutionStatus.PENDING,
            message="等待执行",
            progress=0,
            created_at=now,
            updated_at=now
        )

        self.execution_records[record_id] = record
        self._save_data()

        # 更新定时任务的最后执行时间
        if scheduled_task_id in self.scheduled_tasks:
            scheduled_task = self.scheduled_tasks[scheduled_task_id]
            scheduled_task.last_execution = now
            scheduled_task.execution_count += 1
            scheduled_task.updated_at = now
            self._save_data()

        logger.info(f"创建执行记录: {record_id}")
        return record

    def update_execution_record(self, record_id: str, **updates):
        """更新执行记录"""
        if record_id in self.execution_records:
            record = self.execution_records[record_id]

            for key, value in updates.items():
                if hasattr(record, key):
                    setattr(record, key, value)

            record.updated_at = datetime.now()

            # 如果完成，设置完成时间
            if record.status == ExecutionStatus.COMPLETED and not record.completed_at:
                record.completed_at = datetime.now()

            self._save_data()

    def get_repository_task_status(self, repository: str) -> RepositoryTask:
        """获取仓库的任务状态"""
        task_id = f"scheduled-{repository.replace('/', '-')}"

        if task_id in self.scheduled_tasks:
            scheduled_task = self.scheduled_tasks[task_id]

            # 获取最新的执行记录
            repo_records = [r for r in self.execution_records.values() if r.repository == repository]
            latest_record = max(repo_records, key=lambda x: x.created_at) if repo_records else None

            return RepositoryTask(
                repo_id=repository,
                status=RepositoryStatus(scheduled_task.status),
                frequency=scheduled_task.frequency,
                scheduled_task_enabled=True,
                last_execution_time=scheduled_task.last_execution,
                last_execution_status=latest_record.status.value if latest_record else "never",
                total_executions=scheduled_task.execution_count,
                total_articles=scheduled_task.total_articles_collected,
                next_execution_time=scheduled_task.next_execution
            )
        else:
            # 没有定时任务
            return RepositoryTask(
                repo_id=repository,
                status=RepositoryStatus.PAUSED,
                frequency="manual",
                scheduled_task_enabled=False,
                last_execution_time=None,
                last_execution_status="never",
                total_executions=0,
                total_articles=0,
                next_execution_time=None
            )

    def get_execution_records(self, repository: str, limit: int = 20) -> List[ExecutionRecord]:
        """获取仓库的执行记录"""
        records = [r for r in self.execution_records.values() if r.repository == repository]
        records.sort(key=lambda x: x.created_at, reverse=True)
        return records[:limit]

    def get_all_execution_records(self, limit: int = 50) -> List[ExecutionRecord]:
        """获取所有执行记录"""
        records = list(self.execution_records.values())
        records.sort(key=lambda x: x.created_at, reverse=True)
        return records[:limit]


# 全局实例
task_hierarchy_manager = TaskHierarchyManager()
