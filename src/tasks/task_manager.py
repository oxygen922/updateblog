"""
任务管理器 - 管理所有后台任务
"""
import time
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class TaskManager:
    """任务管理器"""

    def __init__(self):
        """初始化任务管理器"""
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self.storage_file = config.temp_dir / "tasks.json"

    async def start(self):
        """启动任务管理器"""
        logger.info("任务管理器启动中...")
        self._load_tasks()
        logger.info(f"任务管理器已启动，当前任务数: {len(self.tasks)}")

    async def stop(self):
        """停止任务管理器"""
        logger.info("任务管理器停止中...")
        self._save_tasks()
        logger.info("任务管理器已停止")

    def create_task(
        self,
        github_config: Dict[str, str],
        article_sources: List[Dict[str, Any]],
        max_articles_per_category: int,
        target_year: int,
        auto_mode: bool = False,
        batch_push: bool = False
    ) -> str:
        """
        创建新任务

        Args:
            github_config: GitHub配置
            article_sources: 文章源列表
            max_articles_per_category: 每个分类最多文章数
            target_year: 目标年份
            auto_mode: 是否为自动模式
            batch_push: 是否批量推送

        Returns:
            任务ID
        """
        task_id = f"task_{int(time.time() * 1000)}"

        self.tasks[task_id] = {
            "task_id": task_id,
            "status": "pending",
            "message": "任务已创建，等待执行",
            "progress": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "github_config": github_config,
            "article_sources": article_sources,
            "max_articles_per_category": max_articles_per_category,
            "target_year": target_year,
            "auto_mode": auto_mode,
            "batch_push": batch_push,
            "result": None,
            "error": None
        }

        self._save_tasks()
        logger.info(f"创建任务: {task_id}, 自动模式: {auto_mode}, 批量推送: {batch_push}")
        return task_id

    def update_task_status(self, task_id: str, updates: Dict[str, Any]):
        """
        更新任务状态（如果任务不存在会自动创建）

        Args:
            task_id: 任务ID
            updates: 更新的字段
        """
        # 如果任务不存在，先创建
        if task_id not in self.tasks:
            logger.info(f"任务不存在，自动创建: {task_id}")
            self.tasks[task_id] = {
                "task_id": task_id,
                "status": "pending",
                "message": "任务已创建",
                "progress": 0,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "result": None,
                "error": None
            }

        self.tasks[task_id].update(updates)
        self.tasks[task_id]["updated_at"] = datetime.now().isoformat()

        self._save_tasks()
        logger.debug(f"更新任务状态: {task_id}, {updates}")

    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态

        Args:
            task_id: 任务ID

        Returns:
            任务信息字典，不存在返回None
        """
        return self.tasks.get(task_id)

    def list_tasks(
        self,
        status: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        列出任务

        Args:
            status: 过滤状态
            limit: 返回数量限制

        Returns:
            任务列表
        """
        tasks = list(self.tasks.values())

        # 按状态过滤
        if status:
            tasks = [t for t in tasks if t.get("status") == status]

        # 按创建时间倒序排序
        tasks.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        # 限制数量
        return tasks[:limit]

    def delete_task(self, task_id: str) -> bool:
        """
        删除任务

        Args:
            task_id: 任务ID

        Returns:
            是否成功
        """
        if task_id not in self.tasks:
            return False

        del self.tasks[task_id]
        self._save_tasks()
        logger.info(f"删除任务: {task_id}")
        return True

    def get_running_tasks(self) -> List[str]:
        """获取正在运行的任务ID列表"""
        return [
            task_id for task_id, task in self.tasks.items()
            if task.get("status") == "running"
        ]

    def get_completed_tasks(self) -> List[str]:
        """获取已完成的任务ID列表"""
        return [
            task_id for task_id, task in self.tasks.items()
            if task.get("status") == "completed"
        ]

    def _load_tasks(self):
        """从文件加载任务"""
        if not self.storage_file.exists():
            return

        try:
            data = json.loads(self.storage_file.read_text(encoding='utf-8'))
            self.tasks = data
            logger.info(f"从文件加载了 {len(self.tasks)} 个任务")
        except Exception as e:
            logger.error(f"加载任务失败: {e}")

    def _save_tasks(self):
        """保存任务到文件"""
        try:
            self.storage_file.write_text(
                json.dumps(self.tasks, indent=2, ensure_ascii=False),
                encoding='utf-8'
            )
        except Exception as e:
            logger.error(f"保存任务失败: {e}")


# 全局任务管理器实例
task_manager = TaskManager()
