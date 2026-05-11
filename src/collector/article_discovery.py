"""
智能文章发现引擎 - 自动化文章源发现
"""
import hashlib
import json
from typing import Dict, List, Any, Optional, Set
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict
import requests

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


@dataclass
class ArticleUrl:
    """文章URL数据类"""
    url: str
    title: str
    source: str
    discovered_at: str
    category_hint: str = ""
    confidence: float = 0.5


class ArticleDiscoveryEngine:
    """智能文章发现引擎"""

    def __init__(self):
        """初始化发现引擎"""
        # 已发现的URL缓存（用于去重）
        self.discovered_urls: Set[str] = set()
        self.discovery_cache_file = config.temp_dir / "discovery_cache.json"

        # RSS源配置
        self.rss_sources = {
            "news-analysis": [
                "https://techcrunch.com/feed/",
                "https://www.theverge.com/rss/index.xml",
                "https://arstechnica.com/feed/",
            ],
            "smartphones": [
                "https://www.gsmarena.com/rss-reviews.php",
                "https://www.androidauthority.com/feed/",
            ],
            "computing": [
                "https://arstechnica.com/feed/",
                "https://www.anandtech.com/rss/",
            ],
            "audio-sound": [
                "https://www.what_hi-fi.com/rss/news",
            ],
            "smart-home": [
                "https://www.cnet.com/home/smart/news/rss/",
            ],
            "wearables": [
                "https://www.wareable.com/rss/news",
            ],
            "photography": [
                "https://www.dpreview.com/feed",
            ],
        }

        # 加载历史缓存
        self._load_cache()

    def _load_cache(self):
        """加载发现缓存"""
        if self.discovery_cache_file.exists():
            try:
                cache_data = json.loads(self.discovery_cache_file.read_text(encoding='utf-8'))
                # 只加载最近7天的记录
                cutoff_date = (datetime.now() - timedelta(days=7)).isoformat()

                for url_data in cache_data.get('urls', []):
                    if url_data.get('discovered_at', '') > cutoff_date:
                        self.discovered_urls.add(url_data['url'])

                logger.info(f"加载发现缓存: {len(self.discovered_urls)}条记录")
            except Exception as e:
                logger.warning(f"加载缓存失败: {e}")

    def _save_cache(self, new_urls: List[ArticleUrl]):
        """保存发现缓存"""
        try:
            # 添加新URL到缓存
            cache_data = {
                'last_updated': datetime.now().isoformat(),
                'urls': [asdict(url) for url in new_urls]
            }

            # 追加写入缓存文件
            if self.discovery_cache_file.exists():
                existing_data = json.loads(self.discovery_cache_file.read_text(encoding='utf-8'))
                cache_data['urls'].extend(existing_data.get('urls', []))

                # 只保留最近30天的记录
                cutoff_date = (datetime.now() - timedelta(days=30)).isoformat()
                cache_data['urls'] = [
                    url for url in cache_data['urls']
                    if url.get('discovered_at', '') > cutoff_date
                ]

            self.discovery_cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.discovery_cache_file.write_text(
                json.dumps(cache_data, indent=2, ensure_ascii=False),
                encoding='utf-8'
            )

            logger.success(f"保存发现缓存: {len(new_urls)}条新记录")
        except Exception as e:
            logger.error(f"保存缓存失败: {e}")

    def _url_hash(self, url: str) -> str:
        """计算URL哈希值"""
        return hashlib.md5(url.strip().lower().encode()).hexdigest()

    def _is_duplicate(self, url: str) -> bool:
        """检查URL是否重复"""
        url_hash = self._url_hash(url)
        return url in self.discovered_urls

    def _normalize_url(self, url: str) -> str:
        """规范化URL"""
        url = url.strip()
        # 移除常见的跟踪参数
        import re
        url = re.sub(r'[?&](utm_[^&]*|ref=[^&]*|source=[^&]*)', '', url)
        return url

    def discover_from_rss(self, category_id: str, category_info: Dict, limit: int = 10) -> List[ArticleUrl]:
        """
        从RSS源发现文章

        Args:
            category_id: 分类ID
            category_info: 分类信息
            limit: 最多返回数量

        Returns:
            发现的文章URL列表
        """
        discovered = []

        # 获取该分类的RSS源
        rss_feeds = self.rss_sources.get(category_id, [])

        # 如果没有配置RSS源，使用通用科技源
        if not rss_feeds:
            rss_feeds = [
                "https://techcrunch.com/feed/",
                "https://www.theverge.com/rss/index.xml"
            ]

        logger.info(f"[{category_id}] 从{len(rss_feeds)}个RSS源发现文章")

        for feed_url in rss_feeds:
            try:
                # 使用feedparser解析RSS
                import feedparser

                feed = feedparser.parse(feed_url)

                for entry in feed.entries[:limit]:
                    try:
                        # 获取文章URL
                        article_url = self._normalize_url(entry.get('link', ''))

                        # 检查去重
                        if self._is_duplicate(article_url):
                            continue

                        # 创建文章URL对象
                        article = ArticleUrl(
                            url=article_url,
                            title=entry.get('title', 'Untitled'),
                            source=feed_url,
                            discovered_at=datetime.now().isoformat(),
                            category_hint=category_id,
                            confidence=0.7  # RSS来源置信度较高
                        )

                        discovered.append(article)
                        self.discovered_urls.add(article_url)

                        # 达到限制数量
                        if len(discovered) >= limit:
                            break

                    except Exception as e:
                        logger.debug(f"解析RSS条目失败: {e}")
                        continue

                if len(discovered) >= limit:
                    break

            except ImportError:
                logger.warning("feedparser未安装，跳过RSS解析")
                break
            except Exception as e:
                logger.warning(f"解析RSS失败 ({feed_url}): {e}")
                continue

        logger.info(f"[{category_id}] RSS发现完成: {len(discovered)}篇")

        # 保存缓存
        if discovered:
            self._save_cache(discovered)

        return discovered

    def discover_from_search(
        self,
        category_id: str,
        category_info: Dict,
        keywords: List[str],
        limit: int = 5
    ) -> List[ArticleUrl]:
        """
        基于关键词搜索发现文章

        Args:
            category_id: 分类ID
            category_info: 分类信息
            keywords: 搜索关键词列表
            limit: 每个关键词最多返回数量

        Returns:
            发现的文章URL列表
        """
        discovered = []

        logger.info(f"[{category_id}] 基于关键词搜索: {keywords[:3]}...")

        # TODO: 这里可以集成搜索API（如Google Search API, Bing Search API）
        # 暂时返回空列表，后续可以添加

        return discovered

    def discover_articles(
        self,
        categories: List[Dict],
        articles_per_category: int = 5
    ) -> Dict[str, List[ArticleUrl]]:
        """
        为所有分类自动发现文章

        Args:
            categories: 分类列表
            articles_per_category: 每个分类文章数量

        Returns:
            {category_id: [ArticleUrl]}
        """
        logger.info(f"开始自动文章发现: {len(categories)}个分类，每类{articles_per_category}篇")

        results = {}

        for category in categories:
            category_id = category.get('id')
            category_name = category.get('name', category_id)

            logger.info(f"正在为分类 [{category_name}] 发现文章...")

            try:
                # 方法1: 从RSS源发现
                articles = self.discover_from_rss(
                    category_id,
                    category,
                    limit=articles_per_category
                )

                # 如果RSS源发现的数量不足，尝试搜索
                if len(articles) < articles_per_category:
                    logger.info(f"[{category_id}] RSS源发现不足，尝试搜索...")

                    # 使用AI生成搜索关键词
                    keywords = self._generate_keywords(category)

                    # 搜索补充
                    search_articles = self.discover_from_search(
                        category_id,
                        category,
                        keywords,
                        limit=articles_per_category - len(articles)
                    )

                    articles.extend(search_articles)

                results[category_id] = articles

                logger.success(f"[{category_id}] 发现完成: {len(articles)}篇")

            except Exception as e:
                logger.error(f"[{category_id}] 发现失败: {e}")
                results[category_id] = []

        total_discovered = sum(len(articles) for articles in results.values())
        logger.success(f"文章发现完成: 总共发现 {total_discovered} 篇")

        return results

    def _generate_keywords(self, category: Dict) -> List[str]:
        """
        使用AI生成搜索关键词

        Args:
            category: 分类信息

        Returns:
            关键词列表
        """
        category_id = category.get('id')
        category_name = category.get('name', '')

        # 基于分类ID和名称生成基础关键词
        keywords = []

        # 分类相关关键词映射
        keyword_mapping = {
            "news-analysis": [
                "artificial intelligence news",
                "machine learning breakthrough",
                "AI trends 2026",
                "tech industry analysis"
            ],
            "smartphones": [
                "smartphone reviews",
                "latest phone releases",
                "Android vs iOS",
                "mobile technology news"
            ],
            "computing": [
                "computer hardware news",
                "CPU GPU reviews",
                "laptop reviews",
                "PC building"
            ],
            "audio-sound": [
                "headphone reviews",
                "audio equipment",
                "sound systems",
                "best speakers"
            ],
            "smart-home": [
                "smart home devices",
                "home automation",
                "IoT devices",
                "smart speakers"
            ],
            "wearables": [
                "fitness trackers",
                "smartwatch reviews",
                "wearable technology",
                "health gadgets"
            ],
            "photography": [
                "camera reviews",
                "photography tips",
                "best cameras 2026",
                "lens reviews"
            ]
        }

        keywords = keyword_mapping.get(category_id, [category_name])

        logger.debug(f"[{category_id}] 生成关键词: {keywords}")
        return keywords
