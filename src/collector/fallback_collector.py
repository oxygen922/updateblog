"""
完整的降级采集器 - 多层降级策略

优先级：
1. 直接访问RSS（最快）
2. Sitemap提取（可靠）
3. AI从首页提取（兜底）
4. Bright Data增强单篇文章（已有）
"""
from typing import List, Dict, Any, Optional
import feedparser
import requests

from .bright_data_fixed import BrightDataClientFixed
from .ai_article_discovery import get_ai_discovery
from .sitemap_extractor import get_sitemap_extractor
from ..utils.logger import get_logger

logger = get_logger()


class FallbackCollector:
    """完整的降级采集器"""

    def __init__(self, repo_id: str = "default"):
        self.repo_id = repo_id
        self.bright_data = BrightDataClientFixed()
        self.ai_discovery = get_ai_discovery()
        self.sitemap_extractor = get_sitemap_extractor()

        logger.info("降级采集器初始化完成")

    def collect_with_fallback(
        self,
        source_config: Dict[str, Any],
        max_articles: int = 10  # 增加到10篇
    ) -> List[Dict[str, Any]]:
        """
        多层降级采集（优化版：采集更多文章）

        Args:
            source_config: RSS源配置
            max_articles: 最多采集多少篇（默认10）

        Returns:
            采集到的文章列表
        """
        rss_url = source_config.get('url', '')
        source_name = source_config.get('name', 'Unknown')

        logger.info(f"开始降级采集: {source_name}（目标：{max_articles}篇）")

        # 方案1: 直接访问RSS（最优先）
        logger.info(f"[1/3] 尝试直接访问RSS...")
        articles = self._try_direct_rss(rss_url, max_articles)
        if articles:
            logger.success(f"✅ 直接RSS成功: {len(articles)}篇")
            return articles

        # 方案2: Sitemap提取
        logger.info(f"[2/3] 尝试sitemap提取...")
        main_url = self._extract_main_domain(rss_url)
        articles = self.sitemap_extractor.collect_articles_from_sitemap(main_url, max_articles)
        if articles:
            logger.success(f"✅ sitemap成功: {len(articles)}篇")
            return articles

        # 方案3: AI从首页提取（兜底）
        logger.info(f"[3/3] 尝试AI从首页提取...")
        articles = self.ai_discovery.collect_articles_with_ai_discovery(rss_url, max_articles)
        if articles:
            logger.success(f"✅ AI发现成功: {len(articles)}篇")
            return articles

        logger.error(f"❌ 所有降级方案都失败了")
        return []

    def _extract_main_domain(self, rss_url: str) -> str:
        """提取主域名"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(rss_url)
            domain = parsed.netloc
            if not domain.startswith('www.'):
                domain = 'www.' + domain
            return f'https://{domain}'
        except:
            return rss_url

    def _try_direct_rss(self, rss_url: str, max_articles: int) -> List[Dict[str, Any]]:
        """尝试直接访问RSS"""
        try:
            response = requests.get(rss_url, timeout=10)

            if response.status_code == 200:
                feed = feedparser.parse(response.content)

                articles = []
                for entry in feed.entries[:max_articles]:
                    url = entry.get('link', '')
                    title = entry.get('title', '')

                    if not url:
                        continue

                    # 如果RSS内容太短，用Bright Data增强
                    content = entry.get('content', entry.get('description', ''))

                    if len(content) < 500:
                        enhanced = self.bright_data.fetch_article(url)
                        if enhanced and len(enhanced.get('content', '')) > len(content):
                            articles.append(enhanced)
                        else:
                            articles.append({
                                'url': url,
                                'title': title,
                                'content': content,
                                '_collector': 'RSS_Direct'
                            })
                    else:
                        articles.append({
                            'url': url,
                            'title': title,
                            'content': content,
                            '_collector': 'RSS_Direct'
                        })

                return articles

            return []

        except Exception as e:
            logger.debug(f"直接RSS失败: {e}")
            return []


# 全局实例
_fallback_collector = None

def get_fallback_collector(repo_id: str = "default") -> FallbackCollector:
    """获取降级采集器实例"""
    global _fallback_collector
    if _fallback_collector is None:
        _fallback_collector = FallbackCollector(repo_id)
    return _fallback_collector
