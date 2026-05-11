"""
多仓库管理器 - 管理多个GitHub仓库的采集配置
"""
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path

from ..utils.logger import get_logger
from ..utils.config import config
from ..task_hierarchy_manager import task_hierarchy_manager

logger = get_logger()


class Repository:
    """仓库配置类"""

    def __init__(
        self,
        repo_id: str,
        github_config: Dict[str, str],
        frequency: str = "medium",
        created_at: str = None,
        r2_config: Dict[str, str] = None
    ):
        self.repo_id = repo_id
        self.github_config = github_config
        self.frequency = frequency
        self.created_at = created_at or datetime.now().isoformat()
        self.status = "idle"  # idle, running, paused, error
        self.stats = {
            "total_collected": 0,
            "last_collection": None,
            "next_collection": None,
            "total_tasks": 0,
            "completed_tasks": 0,
            "failed_tasks": 0
        }
        self.frequency_downgraded = False

        # R2存储桶配置
        self.r2_config = r2_config or {}

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "repo_id": self.repo_id,
            "github_config": self.github_config,
            "frequency": self.frequency,
            "created_at": self.created_at,
            "status": self.status,
            "stats": self.stats,
            "frequency_downgraded": self.frequency_downgraded,
            "r2_config": self.r2_config
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Repository':
        """从字典创建"""
        repo = cls(
            repo_id=data["repo_id"],
            github_config=data["github_config"],
            frequency=data.get("frequency", "medium"),
            created_at=data.get("created_at"),
            r2_config=data.get("r2_config")
        )
        repo.status = data.get("status", "idle")
        repo.stats = data.get("stats", repo.stats)
        repo.frequency_downgraded = data.get("frequency_downgraded", False)
        return repo


class RepositoryManager:
    """多仓库管理器"""

    def __init__(self):
        """初始化仓库管理器"""
        self.repositories: Dict[str, Repository] = {}
        self.storage_file = config.config_dir / "repositories.json"

    async def start(self):
        """启动仓库管理器"""
        logger.info("仓库管理器启动中...")
        self._load_repositories()
        logger.info(f"仓库管理器已启动，当前管理的仓库数: {len(self.repositories)}")

    async def stop(self):
        """停止仓库管理器"""
        logger.info("仓库管理器停止中...")
        self._save_repositories()
        logger.info("仓库管理器已停止")

    def add_repository(
        self,
        repo: str,
        github_config: Dict[str, str],
        frequency: str = "medium",
        r2_config: Dict[str, str] = None
    ) -> Repository:
        """
        添加新仓库

        Args:
            repo: 仓库名称 (owner/repo)
            github_config: GitHub配置
            frequency: 采集频率
            r2_config: R2存储桶配置

        Returns:
            Repository对象
        """
        if repo in self.repositories:
            logger.warning(f"仓库已存在: {repo}")
            return self.repositories[repo]

        repository = Repository(
            repo_id=repo,
            github_config=github_config,
            frequency=frequency,
            r2_config=r2_config
        )

        self.repositories[repo] = repository

        # 同时创建对应的定时任务
        task_hierarchy_manager.get_or_create_scheduled_task(repo, frequency)

        self._save_repositories()

        logger.success(f"✅ 已添加仓库: {repo}, 频率: {frequency}")
        return repository

    def remove_repository(self, repo: str) -> bool:
        """
        移除仓库

        Args:
            repo: 仓库名称

        Returns:
            是否成功
        """
        if repo not in self.repositories:
            logger.warning(f"仓库不存在: {repo}")
            return False

        del self.repositories[repo]
        self._save_repositories()

        logger.success(f"✅ 已移除仓库: {repo}")
        return True

    def get_repository(self, repo: str) -> Optional[Repository]:
        """
        获取仓库配置

        Args:
            repo: 仓库名称

        Returns:
            Repository对象或None
        """
        return self.repositories.get(repo)

    def list_repositories(self) -> List[Dict[str, Any]]:
        """
        列出所有仓库

        Returns:
            仓库列表
        """
        return [repo.to_dict() for repo in self.repositories.values()]

    def update_repository_status(self, repo: str, status: str):
        """
        更新仓库状态

        Args:
            repo: 仓库名称
            status: 新状态
        """
        if repo in self.repositories:
            self.repositories[repo].status = status
            self._save_repositories()

    def update_repository_stats(self, repo: str, stats_update: Dict[str, Any]):
        """
        更新仓库统计

        Args:
            repo: 仓库名称
            stats_update: 统计更新
        """
        if repo in self.repositories:
            self.repositories[repo].stats.update(stats_update)
            self._save_repositories()

    def update_repository_frequency(self, repo: str, frequency: str):
        """
        更新仓库采集频率

        Args:
            repo: 仓库名称
            frequency: 新频率
        """
        if repo in self.repositories:
            self.repositories[repo].frequency = frequency

            # 同时更新定时任务的频率
            task_hierarchy_manager.get_or_create_scheduled_task(repo, frequency)

            self._save_repositories()
            logger.info(f"✅ 已更新 {repo} 的采集频率: {frequency}")

    def get_total_stats(self) -> Dict[str, Any]:
        """
        获取所有仓库的总统计

        Returns:
            总统计信息
        """
        total_repos = len(self.repositories)
        total_collected = sum(repo.stats.get("total_collected", 0) for repo in self.repositories.values())
        running_repos = sum(1 for repo in self.repositories.values() if repo.status == "running")

        return {
            "total_repositories": total_repos,
            "running_repositories": running_repos,
            "total_articles_collected": total_collected,
            "idle_repositories": total_repos - running_repos
        }

    def _load_repositories(self):
        """从文件加载仓库配置"""
        if not self.storage_file.exists():
            logger.info("仓库配置文件不存在，创建新文件")
            return

        try:
            with open(self.storage_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            for repo_data in data.get('repositories', []):
                repo = Repository.from_dict(repo_data)
                self.repositories[repo.repo_id] = repo

                # 为每个加载的仓库创建对应的定时任务
                task_hierarchy_manager.get_or_create_scheduled_task(repo.repo_id, repo.frequency)

            logger.info(f"✅ 已加载 {len(self.repositories)} 个仓库配置")

        except Exception as e:
            logger.error(f"❌ 加载仓库配置失败: {e}")

    def _save_repositories(self):
        """保存仓库配置到文件"""
        try:
            data = {
                "repositories": [repo.to_dict() for repo in self.repositories.values()],
                "updated_at": datetime.now().isoformat()
            }

            # 确保目录存在
            self.storage_file.parent.mkdir(parents=True, exist_ok=True)

            with open(self.storage_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.debug("✅ 仓库配置已保存")

        except Exception as e:
            logger.error(f"❌ 保存仓库配置失败: {e}")


# 全局仓库管理器实例
repository_manager = RepositoryManager()
