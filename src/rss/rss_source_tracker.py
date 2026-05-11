"""
RSS源状态跟踪器 - 记录RSS源的可用性
"""
import json
import time
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional
from pathlib import Path

from ..utils.logger import get_logger

logger = get_logger()


class RSSSourceStatus(Enum):
    """RSS源状态"""
    AVAILABLE = "available"  # 可用
    UNAVAILABLE = "unavailable"  # 不可用（404/403等）
    TIMEOUT = "timeout"  # 超时
    UNKNOWN = "unknown"  # 未知（未测试）


class RSSSourceRecord:
    """RSS源记录"""

    def __init__(
        self,
        url: str,
        status: RSSSourceStatus = RSSSourceStatus.UNKNOWN,
        success_count: int = 0,
        failure_count: int = 0,
        last_check: Optional[float] = None,
        last_success: Optional[float] = None,
        last_failure: Optional[float] = None,
        error_message: Optional[str] = None
    ):
        self.url = url
        self.status = status
        self.success_count = success_count
        self.failure_count = failure_count
        self.last_check = last_check
        self.last_success = last_success
        self.last_failure = last_failure
        self.error_message = error_message

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "url": self.url,
            "status": self.status.value,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "last_check": self.last_check,
            "last_success": self.last_success,
            "last_failure": self.last_failure,
            "error_message": self.error_message
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'RSSSourceRecord':
        """从字典创建"""
        return cls(
            url=data["url"],
            status=RSSSourceStatus(data["status"]),
            success_count=data.get("success_count", 0),
            failure_count=data.get("failure_count", 0),
            last_check=data.get("last_check"),
            last_success=data.get("last_success"),
            last_failure=data.get("last_failure"),
            error_message=data.get("error_message")
        )

    def mark_success(self):
        """标记为成功"""
        self.success_count += 1
        self.last_success = time.time()
        self.last_check = self.last_success
        self.status = RSSSourceStatus.AVAILABLE
        self.error_message = None

    def mark_failure(self, error_message: str = ""):
        """标记为失败"""
        self.failure_count += 1
        self.last_failure = time.time()
        self.last_check = self.last_failure

        # 连续失败3次，标记为不可用
        if self.failure_count >= 3:
            self.status = RSSSourceStatus.UNAVAILABLE
        else:
            self.status = RSSSourceStatus.UNKNOWN

        self.error_message = error_message

    def mark_timeout(self):
        """标记为超时"""
        self.failure_count += 1
        self.last_failure = time.time()
        self.last_check = self.last_failure
        self.status = RSSSourceStatus.TIMEOUT
        self.error_message = "Request timeout"

    def get_success_rate(self) -> float:
        """获取成功率"""
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.0
        return self.success_count / total

    def is_available(self) -> bool:
        """判断是否可用"""
        # 状态为可用 且 成功率 > 50%
        return self.status == RSSSourceStatus.AVAILABLE and self.get_success_rate() > 0.5

    def should_retry(self) -> bool:
        """判断是否应该重试"""
        # 如果从未成功过，可以重试
        if self.success_count == 0 and self.failure_count < 5:
            return True

        # 如果最后成功时间在7天内，可以重试
        if self.last_success:
            seven_days_ago = time.time() - (7 * 24 * 3600)
            if self.last_success > seven_days_ago:
                return True

        return False


class RSSSourceTracker:
    """RSS源状态跟踪器"""

    def __init__(self, storage_path: str = "data/rss_source_status.json"):
        self.storage_path = Path(storage_path)
        self.sources: Dict[str, Dict[str, RSSSourceRecord]] = {}  # {repo_id: {url: RSSSourceRecord}}
        self._load()

    def _load(self):
        """从文件加载状态"""
        try:
            if self.storage_path.exists():
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                for repo_id, sources in data.items():
                    self.sources[repo_id] = {}
                    for url, record_data in sources.items():
                        self.sources[repo_id][url] = RSSSourceRecord.from_dict(record_data)

                logger.info(f"加载RSS源状态: {len(self.sources)} 个仓库")
        except Exception as e:
            logger.error(f"加载RSS源状态失败: {e}")

    def _save(self):
        """保存状态到文件"""
        try:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)

            data = {}
            for repo_id, sources in self.sources.items():
                data[repo_id] = {}
                for url, record in sources.items():
                    data[repo_id][url] = record.to_dict()

            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

        except Exception as e:
            logger.error(f"保存RSS源状态失败: {e}")

    def get_repository_sources(self, repo_id: str) -> Dict[str, RSSSourceRecord]:
        """获取仓库的所有RSS源记录"""
        if repo_id not in self.sources:
            self.sources[repo_id] = {}
        return self.sources[repo_id]

    def get_source_record(self, repo_id: str, url: str) -> RSSSourceRecord:
        """获取或创建RSS源记录"""
        sources = self.get_repository_sources(repo_id)
        if url not in sources:
            sources[url] = RSSSourceRecord(url=url)
        return sources[url]

    def mark_source_success(self, repo_id: str, url: str):
        """标记RSS源成功"""
        record = self.get_source_record(repo_id, url)
        record.mark_success()
        self._save()
        logger.debug(f"RSS源成功: {url} (成功率: {record.get_success_rate():.1%})")

    def mark_source_failure(self, repo_id: str, url: str, error_message: str = ""):
        """标记RSS源失败"""
        record = self.get_source_record(repo_id, url)
        record.mark_failure(error_message)
        self._save()
        logger.debug(f"RSS源失败: {url} (失败次数: {record.failure_count})")

    def mark_source_timeout(self, repo_id: str, url: str):
        """标记RSS源超时"""
        record = self.get_source_record(repo_id, url)
        record.mark_timeout()
        self._save()
        logger.debug(f"RSS源超时: {url}")

    def get_available_sources(self, repo_id: str, all_urls: List[str]) -> List[str]:
        """
        获取可用的RSS源列表

        优先返回可用的源，然后是未知的源，最后是不可用但可重试的源
        """
        sources = self.get_repository_sources(repo_id)

        # 分类
        available = []
        unknown = []
        retryable = []

        for url in all_urls:
            record = sources.get(url)
            if not record:
                # 新源，视为未知
                unknown.append(url)
            elif record.is_available():
                available.append(url)
            elif record.status == RSSSourceStatus.UNKNOWN:
                unknown.append(url)
            elif record.should_retry():
                retryable.append(url)

        # 按成功率排序可用源
        available.sort(key=lambda u: sources[u].get_success_rate(), reverse=True)

        # 返回：可用 + 未知 + 可重试
        result = available + unknown + retryable
        logger.info(f"RSS源优先级: 可用{len(available)} + 未知{len(unknown)} + 可重试{len(retryable)} = {len(result)}")

        return result

    def get_repository_stats(self, repo_id: str) -> dict:
        """获取仓库的RSS源统计"""
        sources = self.get_repository_sources(repo_id)

        stats = {
            "total": len(sources),
            "available": 0,
            "unavailable": 0,
            "timeout": 0,
            "unknown": 0,
            "sources": []
        }

        for url, record in sources.items():
            stats[record.status.value] += 1
            stats["sources"].append({
                "url": url,
                "status": record.status.value,
                "success_count": record.success_count,
                "failure_count": record.failure_count,
                "success_rate": f"{record.get_success_rate():.1%}",
                "last_check": datetime.fromtimestamp(record.last_check).isoformat() if record.last_check else None,
                "error_message": record.error_message
            })

        return stats

    def cleanup_old_records(self, repo_id: str, days: int = 30):
        """清理旧记录（30天未访问的）"""
        sources = self.get_repository_sources(repo_id)
        cutoff_time = time.time() - (days * 24 * 3600)

        to_remove = []
        for url, record in sources.items():
            if record.last_check and record.last_check < cutoff_time:
                to_remove.append(url)

        for url in to_remove:
            del sources[url]

        if to_remove:
            self._save()
            logger.info(f"清理 {len(to_remove)} 个过期RSS源记录")


# 全局实例
rss_source_tracker = RSSSourceTracker()
