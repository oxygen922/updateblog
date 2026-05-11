"""
智能采集器 - 只获取最新文章（整合流程）

流程：
1. URL发现（RSS → AI首页提取，只要最新）
2. 去重和过滤
3. 深度采集正文
"""
from typing import List, Dict, Any, Set
from urllib.parse import urlparse
import re

from .bright_data_fixed import BrightDataClientFixed
from .ai_article_discovery import get_ai_discovery
from ..utils.logger import get_logger

logger = get_logger()


class SmartCollector:
    """智能采集器 - 只获取最新文章"""

    def __init__(self):
        self.bright_data = BrightDataClientFixed()
        self.ai_discovery = get_ai_discovery()

        # URL去重集合
        self.seen_urls: Set[str] = set()

        logger.info("智能采集器初始化完成（最新文章模式）")

    def discover_urls_with_fallback(
        self,
        source_config: Dict[str, Any],
        max_articles: int = 10
    ) -> List[str]:
        """
        步骤一：URL发现（最新文章）

        优先级：
        1. 直接RSS访问（最新，最快）
        2. AI从首页提取（最新，兜底）

        Args:
            source_config: RSS源配置
            max_articles: 最多发现多少个URL

        Returns:
            发现的URL列表
        """
        rss_url = source_config.get('url', '')
        source_name = source_config.get('name', 'Unknown')

        logger.info(f"[步骤1] URL发现: {source_name}")

        # 方法1: 尝试直接访问RSS（最新文章）
        logger.info(f"  [1/2] 尝试直接RSS（最新文章）...")
        urls = self._try_direct_rss(rss_url, max_articles)
        if urls:
            logger.success(f"  ✅ 直接RSS成功: {len(urls)}个URL")
            return urls

        # 方法2: AI从首页提取（最新文章，兜底）
        logger.info(f"  [2/2] 尝试AI从首页提取（最新文章）...")
        urls = self._try_ai_discovery(rss_url, max_articles)
        if urls:
            logger.success(f"  ✅ AI发现成功: {len(urls)}个URL")
            return urls

        logger.error(f"  ❌ 所有URL发现方法都失败了")
        return []

    def deduplicate_and_filter(
        self,
        raw_urls: List[str]
    ) -> List[str]:
        """
        步骤二：去重和过滤

        Args:
            raw_urls: 原始URL列表

        Returns:
            清洗后的URL列表
        """
        logger.info(f"[步骤2] 去重和过滤: {len(raw_urls)}个原始URL")

        # 1. 去重
        unique_urls = []
        for url in raw_urls:
            if url not in self.seen_urls:
                unique_urls.append(url)
                self.seen_urls.add(url)

        logger.info(f"  去重后: {len(unique_urls)}个URL")

        # 2. 过滤功能性页面
        filtered_urls = self._filter_functional_pages(unique_urls)

        logger.info(f"  过滤后: {len(filtered_urls)}个URL")
        return filtered_urls

    def collect_articles(
        self,
        urls: List[str],
        source_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        步骤三：深度采集正文

        Args:
            urls: 待采集的URL列表
            source_config: RSS源配置

        Returns:
            采集到的文章列表
        """
        logger.info(f"[步骤3] 深度采集正文: {len(urls)}个URL")

        collected = []
        for i, url in enumerate(urls, 1):
            try:
                logger.info(f"  [{i}/{len(urls)}] {url[:70]}...")

                # 用Bright Data采集
                article = self.bright_data.fetch_article(url)

                if article and 'content' in article and len(article['content']) > 500:
                    # 添加元数据
                    article['_collector'] = 'Smart_Collector_Latest'
                    article['_source_rss'] = source_config.get('url', '')
                    collected.append(article)

                    logger.success(f"    成功: {article.get('title', 'Untitled')[:50]}")
                else:
                    logger.warning(f"    失败: 内容不足")

            except Exception as e:
                logger.error(f"    异常: {e}")
                continue

        logger.success(f"  采集完成: {len(collected)}篇文章")
        return collected

    def collect_with_smart_pipeline(
        self,
        source_config: Dict[str, Any],
        max_articles: int = 10
    ) -> List[Dict[str, Any]]:
        """
        完整流程：URL发现 → 去重过滤 → 深度采集

        Args:
            source_config: RSS源配置
            max_articles: 最多采集多少篇文章

        Returns:
            采集到的文章列表
        """
        source_name = source_config.get('name', 'Unknown')
        logger.info(f"=" * 80)
        logger.info(f"开始智能采集: {source_name}")
        logger.info(f"=" * 80)

        try:
            # 步骤1: URL发现
            raw_urls = self.discover_urls_with_fallback(source_config, max_articles * 2)
            if not raw_urls:
                logger.error("URL发现失败，停止采集")
                return []

            # 步骤2: 去重和过滤
            filtered_urls = self.deduplicate_and_filter(raw_urls)
            if not filtered_urls:
                logger.error("没有有效URL，停止采集")
                return []

            # 限制数量
            filtered_urls = filtered_urls[:max_articles]

            # 步骤3: 深度采集
            articles = self.collect_articles(filtered_urls, source_config)

            logger.success(f"采集完成: {len(articles)}篇文章")
            return articles

        except Exception as e:
            logger.error(f"采集失败: {e}")
            return []

    # ============ 辅助方法 ============

    def _try_direct_rss(self, rss_url: str, max_articles: int) -> List[str]:
        """尝试直接访问RSS"""
        try:
            import feedparser
            import requests

            response = requests.get(rss_url, timeout=10)
            if response.status_code != 200:
                return []

            feed = feedparser.parse(response.content)
            urls = [entry.get('link', '') for entry in feed.entries[:max_articles]]
            return [url for url in urls if url]

        except Exception as e:
            logger.debug(f"直接RSS失败: {e}")
            return []

    def _try_ai_discovery(self, rss_url: str, max_articles: int) -> List[str]:
        """尝试AI从首页提取"""
        try:
            articles = self.ai_discovery.collect_articles_with_ai_discovery(rss_url, max_articles)
            return [article.get('url', '') for article in articles]

        except Exception as e:
            logger.debug(f"AI发现失败: {e}")
            return []

    def _filter_functional_pages(self, urls: List[str]) -> List[str]:
        """过滤功能性页面"""
        filtered = []

        # 排除模式（功能性页面）
        exclude_patterns = [
            r'/contact', '/register', '/login', '/signin',
            r'/search', '/category/', '/tag/', '/author/',
            r'.xml$', '.rss$', '.css$', '.js$',
            'youtube.com', 'instagram.com', 'twitter.com',
            'facebook.com', 'linkedin.com'
        ]

        # 文章模式（优先保留）
        include_patterns = [
            r'/\d{4}/\d{2}/\d{2}/',  # 日期URL
            r'/articles/', '/posts/', '/news/', '/reviews/',
            r'/blog/', '/story/', '/video/'
        ]

        for url in urls:
            # 检查排除模式
            exclude = False
            for pattern in exclude_patterns:
                if re.search(pattern, url, re.IGNORECASE):
                    exclude = True
                    break

            if exclude:
                continue

            # 如果没有文章模式，检查路径段数量
            has_article_pattern = any(re.search(p, url, re.IGNORECASE) for p in include_patterns)

            if not has_article_pattern:
                # 简单启发式：路径包含3个以上段
                parsed = urlparse(url)
                segments = [s for s in parsed.path.split('/') if s]
                if len(segments) < 3:
                    continue

            filtered.append(url)

        return filtered


# 全局实例
_smart_collector = None

def get_smart_collector() -> SmartCollector:
    """获取智能采集器实例"""
    global _smart_collector
    if _smart_collector is None:
        _smart_collector = SmartCollector()
    return _smart_collector
