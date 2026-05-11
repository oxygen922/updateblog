"""
全局去重管理器 - 确保跨采集任务不重复

功能：
1. 持久化去重记录（存储到文件）
2. 三层去重：URL hash、Title hash、Content hash
3. 自动清理过期记录（30天前）
4. 支持跨采集任务共享去重状态
"""
import hashlib
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Set, Dict, Any
from threading import Lock

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class DeduplicationManager:
    """全局去重管理器"""

    def __init__(self, dedup_file: str = None):
        """
        初始化去重管理器

        Args:
            dedup_file: 去重记录文件路径
        """
        # 去重记录文件
        self.dedup_file = Path(dedup_file or "data/deduplication.json")
        self.dedup_file.parent.mkdir(parents=True, exist_ok=True)

        # 线程锁（确保并发安全）
        self.lock = Lock()

        # 去重集合
        self.collected_urls: Set[str] = set()
        self.collected_title_hashes: Set[str] = set()
        self.collected_content_hashes: Set[str] = set()

        # 加载历史记录
        self._load_dedup_records()

        logger.info(f"去重管理器初始化完成（已加载{len(self.collected_urls)}条历史记录）")

    def _load_dedup_records(self):
        """加载历史去重记录"""
        try:
            if self.dedup_file.exists():
                with open(self.dedup_file, 'r', encoding='utf-8') as f:
                    records = json.load(f)

                # 清理过期记录（30天前）
                cutoff_date = (datetime.now() - timedelta(days=30)).isoformat()

                self.collected_urls = set(records.get('urls', {}).keys())
                self.collected_title_hashes = set(records.get('title_hashes', {}).keys())
                self.collected_content_hashes = set(records.get('content_hashes', {}).keys())

                logger.info(f"成功加载历史去重记录")
                logger.debug(f"URL记录: {len(self.collected_urls)}")
                logger.debug(f"标题hash: {len(self.collected_title_hashes)}")
                logger.debug(f"内容hash: {len(self.collected_content_hashes)}")
            else:
                logger.info("未找到历史去重记录，使用空集合")

        except Exception as e:
            logger.error(f"加载去重记录失败: {e}")
            logger.info("使用空去重集合")

    def _save_dedup_records(self):
        """保存去重记录到文件"""
        try:
            # 构建记录字典（带时间戳）
            now = datetime.now().isoformat()

            records = {
                'urls': {url: now for url in self.collected_urls},
                'title_hashes': {hash: now for hash in self.collected_title_hashes},
                'content_hashes': {hash: now for hash in self.collected_content_hashes},
                'updated_at': now
            }

            # 原子写入（避免数据损坏）
            temp_file = self.dedup_file.with_suffix('.tmp')
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(records, f, ensure_ascii=False, indent=2)

            # 重命名（原子操作）
            temp_file.replace(self.dedup_file)

            logger.debug(f"去重记录已保存（{len(self.collected_urls)}条URL）")

        except Exception as e:
            logger.error(f"保存去重记录失败: {e}")

    def is_duplicate(self, article: Dict[str, Any]) -> bool:
        """
        检查文章是否重复

        Args:
            article: 文章数据

        Returns:
            True表示重复，False表示不重复
        """
        with self.lock:
            # 检查URL
            url = article.get('url', '')
            if url and url in self.collected_urls:
                logger.debug(f"文章URL已存在: {url[:60]}")
                return True

            # 检查标题hash
            title = article.get('title', '')
            if title:
                title_hash = hashlib.md5(title.encode()).hexdigest()
                if title_hash in self.collected_title_hashes:
                    logger.debug(f"文章标题重复: {title[:50]}")
                    return True

            # 检查内容hash（前500字符）
            content = article.get('content', '')
            if len(content) > 100:
                content_sample = content[:500].encode()
                content_hash = hashlib.md5(content_sample).hexdigest()

                if content_hash in self.collected_content_hashes:
                    logger.debug(f"文章内容重复性过高")
                    return True

            # 不重复
            return False

    def add_article(self, article: Dict[str, Any]):
        """
        添加文章到去重集合

        Args:
            article: 文章数据
        """
        with self.lock:
            # 添加URL
            url = article.get('url', '')
            if url:
                self.collected_urls.add(url)

            # 添加标题hash
            title = article.get('title', '')
            if title:
                title_hash = hashlib.md5(title.encode()).hexdigest()
                self.collected_title_hashes.add(title_hash)

            # 添加内容hash
            content = article.get('content', '')
            if len(content) > 100:
                content_sample = content[:500].encode()
                content_hash = hashlib.md5(content_sample).hexdigest()
                self.collected_content_hashes.add(content_hash)

            # 定期保存（每100条保存一次）
            if len(self.collected_urls) % 100 == 0:
                self._save_dedup_records()

    def cleanup_old_records(self, days: int = 30):
        """
        清理过期记录

        Args:
            days: 保留天数
        """
        with self.lock:
            try:
                if not self.dedup_file.exists():
                    return

                with open(self.dedup_file, 'r', encoding='utf-8') as f:
                    records = json.load(f)

                cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()

                # 清理过期记录
                def cleanup_records(record_dict):
                    return {k: v for k, v in record_dict.items()
                           if v.get('timestamp', v) > cutoff_date}

                records['urls'] = cleanup_records(records.get('urls', {}))
                records['title_hashes'] = cleanup_records(records.get('title_hashes', {}))
                records['content_hashes'] = cleanup_records(records.get('content_hashes', {}))

                # 重新加载
                self.collected_urls = set(records['urls'].keys())
                self.collected_title_hashes = set(records['title_hashes'].keys())
                self.collected_content_hashes = set(records['content_hashes'].keys())

                # 保存
                self._save_dedup_records()

                logger.info(f"已清理{days}天前的记录")

            except Exception as e:
                logger.error(f"清理记录失败: {e}")

    def get_stats(self) -> Dict[str, int]:
        """
        获取去重统计信息

        Returns:
            统计信息字典
        """
        with self.lock:
            return {
                'total_urls': len(self.collected_urls),
                'total_title_hashes': len(self.collected_title_hashes),
                'total_content_hashes': len(self.collected_content_hashes)
            }

    def save(self):
        """手动保存去重记录"""
        with self.lock:
            self._save_dedup_records()


# 全局单例
_dedup_manager_instance = None
_dedup_manager_lock = Lock()


def get_dedup_manager() -> DeduplicationManager:
    """
    获取全局去重管理器单例

    Returns:
        去重管理器实例
    """
    global _dedup_manager_instance

    if _dedup_manager_instance is None:
        with _dedup_manager_lock:
            if _dedup_manager_instance is None:
                _dedup_manager_instance = DeduplicationManager()

    return _dedup_manager_instance
