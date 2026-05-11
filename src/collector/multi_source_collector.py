"""
智能文章发现与多源降级采集器

功能：
1. 根据分类自动发现多个相关文章源
2. 多源降级策略：一个失败自动换下一个
3. 主题一致性保证
4. 快速失败机制
"""
import requests
import feedparser
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from dataclasses import dataclass

from .iqs_client import IQSClient
from .bright_data_fixed import BrightDataClientFixed
from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


@dataclass
class ArticleSource:
    """文章源数据类"""
    url: str
    title: str
    source: str  # 来源网站名称
    category_hint: str  # 分类提示
    discovered_at: str
    confidence: float = 0.8  # 可信度
    images: list = None  # 图片URL列表

    def __post_init__(self):
        if self.images is None:
            self.images = []


class ArticleSourceDiscovery:
    """文章源发现引擎"""

    def __init__(self):
        """初始化发现引擎"""
        # RSS源配置（按分类组织）- 扩展版支持每天60篇采集
        self.rss_sources = {
            "technology": [
                # 主流科技媒体（主站 + 多分类）
                {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "weight": 0.9},
                {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/", "weight": 0.95},
                {"name": "TechCrunch Startup", "url": "https://techcrunch.com/category/startups/feed/", "weight": 0.9},
                {"name": "The Verge", "url": "https://www.theverge.com/rss/index.xml", "weight": 0.9},
                {"name": "Ars Technica", "url": "https://arstechnica.com/feed/", "weight": 0.8},
                {"name": "Wired", "url": "https://www.wired.com/feed/rss", "weight": 0.8},
                {"name": "Wired Science", "url": "https://www.wired.com/feed/rss/category/science", "weight": 0.85},
                {"name": "Engadget", "url": "https://www.engadget.com/rss.xml", "weight": 0.7},
                {"name": "Gizmodo", "url": "https://gizmodo.com/rss", "weight": 0.7},
                {"name": "TechRadar", "url": "https://www.techradar.com/rss/news", "weight": 0.7},
                {"name": "Mashable Tech", "url": "https://mashable.com/tech/rss", "weight": 0.7},
                {"name": "NextBlock", "url": "https://www.nextblock.io/rss", "weight": 0.6},
                {"name": "GeekWire", "url": "https://www.geekwire.com/feed/", "weight": 0.7},
                {"name": "SiliconAngle", "url": "https://siliconangle.com/feed/", "weight": 0.6},
            ],
            "smartphones": [
                {"name": "GSMArena", "url": "https://www.gsmarena.com/rss-reviews.php", "weight": 0.9},
                {"name": "GSMArena News", "url": "https://www.gsmarena.com/rss-news.php", "weight": 0.85},
                {"name": "Android Authority", "url": "https://www.androidauthority.com/feed/", "weight": 0.8},
                {"name": "Android Police", "url": "https://www.androidpolice.com/feed/", "weight": 0.8},
                {"name": "PhoneArena", "url": "https://www.phonearena.com/feed", "weight": 0.7},
                {"name": "9to5Google", "url": "https://9to5google.com/feed/", "weight": 0.8},
                {"name": "MacRumors", "url": "https://www.macrumors.com/macrumors.xml", "weight": 0.8},
            ],
            "computing": [
                {"name": "AnandTech", "url": "https://www.anandtech.com/rss/", "weight": 0.9},
                {"name": "Tom's Hardware", "url": "https://www.tomshardware.com/feeds/rss", "weight": 0.8},
                {"name": "PC Gamer", "url": "https://www.pcgamer.com/rss", "weight": 0.7},
                {"name": "PCMag", "url": "https://www.pcmag.com/rss", "weight": 0.7},
                {"name": "ExtremeTech", "url": "https://www.extremetech.com/feed", "weight": 0.6},
                {"name": "Computerworld", "url": "https://www.computerworld.com/index.rss", "weight": 0.7},
            ],
            "ai": [
                {"name": "AI News", "url": "https://artificialintelligence-news.com/feed/", "weight": 0.9},
                {"name": "VentureBeat AI", "url": "https://venturebeat.com/ai/feed/", "weight": 0.8},
                {"name": "MIT Technology Review", "url": "https://www.technologyreview.com/feed/", "weight": 0.9},
                {"name": "MIT AI", "url": "https://www.technologyreview.com/topic/artificial-intelligence/feed/", "weight": 0.95},
                {"name": "MIT Computing", "url": "https://www.technologyreview.com/topic/computing/feed/", "weight": 0.9},
                {"name": "Towards Data Science", "url": "https://towardsdatascience.com/feed", "weight": 0.85},
                {"name": "KDnuggets", "url": "https://www.kdnuggets.com/feed", "weight": 0.8},
                {"name": "AI Trends", "url": "https://aitrends.com/feed/", "weight": 0.7},
                {"name": "OpenAI Blog", "url": "https://openai.com/blog/rss.xml", "weight": 0.9},
                {"name": "Google AI Blog", "url": "https://ai.googleblog.com/feeds/posts/default", "weight": 0.9},
                {"name": "DeepMind Blog", "url": "https://deepmind.com/blog/feed/basic", "weight": 0.9},
            ],
            "innovation": [
                {"name": "TechSpot", "url": "https://www.techspot.com/rss.xml", "weight": 0.8},
                {"name": "ZDNet", "url": "https://www.zdnet.com/news/rss.xml", "weight": 0.7},
                {"name": "CNET", "url": "https://www.cnet.com/rss/news/", "weight": 0.7},
                {"name": "Fast Company", "url": "https://www.fastcompany.com/feed", "weight": 0.8},
                {"name": "Business Insider Tech", "url": "https://www.businessinsider.com/tech/rss", "weight": 0.7},
                {"name": "Harvard Business Review", "url": "https://hbr.org/feed", "weight": 0.8},
                {"name": "MIT Sloan", "url": "https://mitsloan.mit.edu/newsroom/rss.xml", "weight": 0.7},
            ]
        }

        # 备用通用科技源
        self.generic_tech_sources = [
            {"name": "TechSpot", "url": "https://www.techspot.com/rss.xml", "weight": 0.7},
            {"name": "Slashdot", "url": "https://rss.slashdot.org/Slashdot/slashdot", "weight": 0.6},
            {"name": "Hacker News", "url": "https://news.ycombinator.com/rss", "weight": 0.6},
        ]

        logger.info("文章源发现引擎初始化完成")

    def discover_articles(
        self,
        category: str,
        keywords: List[str],
        max_articles: int = 10,
        days_back: int = 7
    ) -> List[ArticleSource]:
        """
        根据分类和关键词发现文章

        Args:
            category: 分类（如technology, smartphones）
            keywords: 关键词列表
            max_articles: 最大发现数量
            days_back: 查找最近几天的文章

        Returns:
            文章源列表
        """
        logger.info(f"开始发现文章源: 分类={category}, 关键词={keywords}")

        discovered_sources = []
        cutoff_date = datetime.now() - timedelta(days=days_back)

        # 1. 从RSS源发现
        rss_sources = self.rss_sources.get(category.lower(), [])

        # 如果没有找到特定分类的RSS源，使用通用科技源
        if not rss_sources:
            logger.warning(f"未找到分类 '{category}' 的RSS源，使用通用科技源")
            rss_sources = self.generic_tech_sources

        for rss_config in rss_sources:
            try:
                articles = self._fetch_rss_articles(
                    rss_config["url"],
                    keywords,
                    cutoff_date,
                    rss_config["weight"]
                )
                discovered_sources.extend(articles)

                logger.debug(f"从 {rss_config['name']} 发现 {len(articles)} 篇文章")

                if len(discovered_sources) >= max_articles * 2:  # 多发现一些作为备选
                    break

            except Exception as e:
                logger.warning(f"从 {rss_config['name']} 发现文章失败: {e}")

        # 2. 按可信度和时间排序
        discovered_sources.sort(
            key=lambda x: (x.confidence, x.discovered_at),
            reverse=True
        )

        # 3. 去重并限制数量
        seen_urls = set()
        unique_sources = []
        for source in discovered_sources:
            if source.url not in seen_urls:
                unique_sources.append(source)
                seen_urls.add(source.url)
                if len(unique_sources) >= max_articles:
                    break

        logger.info(f"文章发现完成: 找到 {len(unique_sources)} 个候选文章源")

        # 记录发现的源
        for idx, source in enumerate(unique_sources[:5], 1):
            logger.debug(f"  {idx}. {source.title[:50]}... ({source.source})")

        return unique_sources

    def _fetch_rss_articles(
        self,
        rss_url: str,
        keywords: List[str],
        cutoff_date: datetime,
        weight: float
    ) -> List[ArticleSource]:
        """
        从RSS源获取文章

        Args:
            rss_url: RSS订阅地址
            keywords: 关键词列表
            cutoff_date: 截止日期
            weight: 权重

        Returns:
            文章源列表
        """
        articles = []

        try:
            # 获取RSS内容
            response = requests.get(rss_url, timeout=15)
            response.raise_for_status()

            # 解析RSS
            feed = feedparser.parse(response.content)

            # 提取文章信息
            for entry in feed.entries[:20]:  # 每个源取最新20篇
                try:
                    # 检查日期
                    published = entry.get('published_parsed')
                    if published:
                        pub_date = datetime(*published[:6])
                        if pub_date < cutoff_date:
                            continue

                    # 检查关键词匹配
                    title = entry.get('title', '')
                    description = entry.get('description', '')

                    # 简单的关键词匹配
                    keyword_matches = sum(
                        1 for keyword in keywords
                        if keyword.lower() in title.lower() or keyword.lower() in description.lower()
                    )

                    if keyword_matches > 0:
                        confidence = weight * (1 + keyword_matches * 0.1)

                        # 提取media_thumbnail中的图片
                        images = []
                        if 'media_thumbnail' in entry:
                            media_thumbnail = entry.get('media_thumbnail')
                            if isinstance(media_thumbnail, list) and media_thumbnail:
                                for item in media_thumbnail:
                                    if isinstance(item, dict) and 'url' in item:
                                        images.append(item['url'])
                            elif isinstance(media_thumbnail, str):
                                images.append(media_thumbnail)

                        # 如果没有media_thumbnail，尝试从enclosures提取
                        if not images and 'enclosures' in entry:
                            for enc in entry.get('enclosures', []):
                                if enc.get('type', '').startswith('image/'):
                                    images.append(enc.get('href', ''))

                        articles.append(ArticleSource(
                            url=entry.get('link', ''),
                            title=title,
                            source=feed.feed.get('title', 'Unknown'),
                            category_hint='',
                            discovered_at=datetime.now().isoformat(),
                            confidence=min(confidence, 1.0),
                            images=images  # 添加图片字段
                        ))

                except Exception as e:
                    logger.debug(f"解析RSS条目失败: {e}")
                    continue

            logger.debug(f"从RSS发现 {len(articles)} 篇相关文章")

        except Exception as e:
            logger.warning(f"获取RSS失败 ({rss_url}): {e}")

        return articles

    def discover_additional_sources(
        self,
        category: str,
        min_count: int = 10
    ) -> List[Dict[str, Any]]:
        """
        动态发现额外的RSS源

        当主要RSS源失效时，尝试发现新的可用源

        Args:
            category: 分类
            min_count: 需要的最小源数量

        Returns:
            新发现的RSS源列表
        """
        logger.info(f"动态发现额外的RSS源: 分类={category}, 目标={min_count}个")

        additional_sources = []

        # 1. 从通用科技源中获取
        if category.lower() in ["technology", "tech", "computing", "ai"]:
            additional_sources.extend(self.generic_tech_sources)

        # 2. 获取相关分类的源
        category_lower = category.lower()
        related_categories = []

        if category_lower == "technology":
            related_categories = ["ai", "computing", "smartphones", "innovation"]
        elif category_lower == "ai":
            related_categories = ["technology", "computing", "innovation"]
        elif category_lower == "computing":
            related_categories = ["technology", "smartphones"]
        elif category_lower == "smartphones":
            related_categories = ["technology", "computing"]

        # 添加相关分类的源
        for related_cat in related_categories:
            if related_cat in self.rss_sources:
                additional_sources.extend(self.rss_sources[related_cat][:5])  # 每个相关分类取5个

        # 3. 如果还不够，添加一些知名的备用源
        if len(additional_sources) < min_count:
            backup_sources = [
                {"name": "Reddit Technology", "url": "https://www.reddit.com/r/technology/.rss", "weight": 0.5},
                {"name": "Hacker News", "url": "https://news.ycombinator.com/rss", "weight": 0.6},
                {"name": "Slashdot", "url": "https://rss.slashdot.org/Slashdot/slashdot", "weight": 0.5},
                {"name": "ScienceDaily", "url": "https://www.sciencedaily.com/rss/top.xml", "weight": 0.6},
                {"name": "Tech Xplore", "url": "https://techxplore.com/feed/", "weight": 0.7},
                {"name": "The Register", "url": "https://www.theregister.com/headlines.atom", "weight": 0.6},
                {"name": "InfoWorld", "url": "https://www.infoworld.com/feed/", "weight": 0.6},
                {"name": "Network World", "url": "https://www.networkworld.com/rss.xml", "weight": 0.5},
                {"name": "CSO Online", "url": "https://www.csoonline.com/feed", "weight": 0.5},
                {"name": "Dark Reading", "url": "https://www.darkreading.com/rss.xml", "weight": 0.5},
            ]
            additional_sources.extend(backup_sources)

        # 去重（基于URL）
        seen_urls = set()
        unique_sources = []
        for source in additional_sources:
            if source["url"] not in seen_urls:
                seen_urls.add(source["url"])
                unique_sources.append(source)

        logger.info(f"动态发现了{len(unique_sources)}个额外的RSS源")

        return unique_sources[:min_count * 2]  # 返回两倍的数量以确保有足够的源


class MultiSourceCollector:
    """多源降级采集器"""

    def __init__(self):
        """初始化多源采集器"""
        self.discovery = ArticleSourceDiscovery()

        # 采集器
        self.iqs_client = None
        self.bright_data_client = None

        # 统计信息
        self.stats = {
            "urls_tried": 0,
            "iqs_success": 0,
            "bright_data_success": 0,
            "total_success": 0,
            "fallback_used": 0
        }

    def collect_with_fallback(
        self,
        category: str,
        keywords: List[str],
        max_sources: int = 5
    ) -> Optional[Dict[str, Any]]:
        """
        多源降级采集：一个失败自动换下一个源

        Args:
            category: 文章分类
            keywords: 关键词列表
            max_sources: 尝试的最大源数量

        Returns:
            采集到的文章数据，所有源都失败返回None
        """
        logger.info(f"开始多源降级采集: 分类={category}, 关键词={keywords}")

        # 1. 发现多个文章源
        article_sources = self.discovery.discover_articles(
            category=category,
            keywords=keywords,
            max_articles=max_sources
        )

        if not article_sources:
            logger.error("未发现任何文章源")
            return None

        # 2. 逐个尝试采集
        for idx, source in enumerate(article_sources, 1):
            self.stats["urls_tried"] += 1

            logger.info(f"尝试第{idx}个源: {source.title[:50]}... ({source.source})")

            # 尝试IQS
            article = self._try_iqs(source.url)
            if article:
                # 如果RSS源有图片，添加到文章中
                if source.images and not article.get('images'):
                    article['images'] = source.images
                    logger.debug(f"从RSS源添加了{len(source.images)}张图片")
                self._add_source_info(article, source, "IQS")
                return article

            # IQS失败，尝试Bright Data
            article = self._try_bright_data(source.url)
            if article:
                # 如果RSS源有图片，添加到文章中
                if source.images and not article.get('images'):
                    article['images'] = source.images
                    logger.debug(f"从RSS源添加了{len(source.images)}张图片")
                self._add_source_info(article, source, "BrightData")
                self.stats["fallback_used"] += 1
                return article

            logger.warning(f"第{idx}个源也失败了: {source.url}")

        # 所有源都失败
        logger.error(f"所有{len(article_sources)}个源都采集失败")
        return None

    def _try_iqs(self, url: str) -> Optional[Dict[str, Any]]:
        """尝试IQS采集"""
        try:
            if self.iqs_client is None:
                self.iqs_client = IQSClient()

            article = self.iqs_client.fetch_article(url)
            if article:
                self.stats["iqs_success"] += 1
                self.stats["total_success"] += 1
                logger.success(f"IQS采集成功: {article.get('title', 'Unknown')[:50]}")
                return article

        except Exception as e:
            logger.debug(f"IQS采集失败: {e}")

        return None

    def _try_bright_data(self, url: str) -> Optional[Dict[str, Any]]:
        """尝试Bright Data采集（修正版）"""
        try:
            if self.bright_data_client is None:
                self.bright_data_client = BrightDataClientFixed()

            article = self.bright_data_client.fetch_article(url)
            if article:
                self.stats["bright_data_success"] += 1
                self.stats["total_success"] += 1
                logger.success(f"Bright Data采集成功: {article.get('title', 'Unknown')[:50]}")
                return article

        except Exception as e:
            logger.debug(f"Bright Data采集失败: {e}")

        return None

    def _add_source_info(
        self,
        article: Dict[str, Any],
        source: ArticleSource,
        collector: str
    ):
        """添加源信息到文章数据"""
        article["_source_info"] = {
            "original_url": source.url,
            "source_site": source.source,
            "discovered_at": source.discovered_at,
            "confidence": source.confidence,
            "collector_used": collector
        }

    def get_stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return self.stats.copy()

    def reset_stats(self):
        """重置统计信息"""
        self.stats = {
            "urls_tried": 0,
            "iqs_success": 0,
            "bright_data_success": 0,
            "total_success": 0,
            "fallback_used": 0
        }


# 便捷函数
def collect_article_smart(
    category: str,
    keywords: List[str],
    max_sources: int = 5
) -> Optional[Dict[str, Any]]:
    """
    智能多源采集文章

    Args:
        category: 文章分类
        keywords: 关键词列表
        max_sources: 尝试的最大源数量

    Returns:
        采集到的文章数据
    """
    collector = MultiSourceCollector()
    return collector.collect_with_fallback(category, keywords, max_sources)
