"""
增强版混合采集器 - 专为每天60篇设计

优化策略：
1. 45个RSS源（多分类覆盖）
2. 全局去重（跨采集任务）
3. 智能负载均衡（从每个源均匀采集）
4. 批量处理（提高效率）
5. 失败自动降级（RSS → Bright Data）

采集流程：
- 目标：每天60篇不重复文章
- 策略：从45个RSS源均匀采集，每个源1-2篇
- 去重：三层去重（URL、标题、内容）
- 降级：RSS失败自动用Bright Data
"""
from typing import Dict, Any, List
from datetime import datetime
import random

from .ai_processor import AIProcessor
from .multi_source_collector import ArticleSourceDiscovery
from .bright_data_fixed import BrightDataClientFixed
from .fallback_collector import get_fallback_collector
from .deduplication_manager import get_dedup_manager
from ..utils.logger import get_logger
from ..utils.config import config
from ..rss.rss_source_tracker import rss_source_tracker

logger = get_logger()


class ScaledHybridCollector:
    """增强版混合采集器 - 每天60篇"""

    def __init__(self, repo_id: str = "default", enable_fallback: bool = True):
        """
        初始化采集器

        Args:
            repo_id: 仓库ID
            enable_fallback: 是否启用多层降级采集（默认启用）
        """
        self.repo_id = repo_id
        self.enable_fallback = enable_fallback
        self.ai_processor = AIProcessor()
        self.discovery = ArticleSourceDiscovery()
        self.bright_data_client = BrightDataClientFixed()
        self.dedup_manager = get_dedup_manager()
        self.rss_tracker = rss_source_tracker
        self.fallback_collector = get_fallback_collector(repo_id) if enable_fallback else None

        # 统计信息
        self.stats = {
            "rss_sources_checked": 0,
            "rss_articles_found": 0,
            "bright_data_fallback": 0,
            "fallback_collections": 0,  # 降级采集次数
            "duplicates_skipped": 0,
            "total_collected": 0
        }

        logger.info(f"增强版混合采集器初始化完成（仓库: {repo_id}，目标：60篇/天，降级采集: {'启用' if enable_fallback else '禁用'}）")

    def collect_daily_articles(
        self,
        category: str = "technology",
        target_articles: int = 60,
        target_audience: str = None
    ) -> List[Dict[str, Any]]:
        """
        采集每天的文章（60篇不重复）

        Args:
            category: 主分类
            target_articles: 目标文章数量
            target_audience: 目标受众

        Returns:
            采集到的文章列表
        """
        logger.info(f"开始每日采集: 目标={target_articles}篇, 分类={category}")

        # 获取所有RSS源
        all_sources = self._get_all_rss_sources(category)

        # 使用RSS源跟踪器排序源（优先可用源）
        source_urls = [s.get('url', '') for s in all_sources if s.get('url')]
        prioritized_urls = self.rss_tracker.get_available_sources(self.repo_id, source_urls)

        # 根据优先级重新排序源配置
        url_to_source = {s.get('url', ''): s for s in all_sources if s.get('url')}
        all_sources = [url_to_source[url] for url in prioritized_urls if url in url_to_source]

        logger.info(f"RSS源优先级排序完成，共{len(all_sources)}个源")

        logger.info(f"共有{len(all_sources)}个RSS源可用，将持续采集直到获得足够文章")

        collected_articles = []
        checked_sources = 0

        # 持续检查RSS源，直到采集到足够的文章或所有源都检查完毕
        for source_config in all_sources:
            if len(collected_articles) >= target_articles:
                logger.info(f"已采集到足够文章：{len(collected_articles)}/{target_articles}")
                break

            articles_from_source = self._collect_from_source(
                source_config,
                category,
                target_audience,
                max_articles=2  # 每个源最多2篇
            )

            collected_articles.extend(articles_from_source)
            checked_sources += 1

            # 实时显示进度
            if len(articles_from_source) > 0:
                logger.info(f"从{source_config.get('name', 'Unknown')}采集到{len(articles_from_source)}篇，总计{len(collected_articles)}/{target_articles}")

            self.stats["rss_sources_checked"] = checked_sources

            # 每10个源打印一次进度
            if checked_sources % 10 == 0:
                logger.info(f"已检查{checked_sources}个源，采集到{len(collected_articles)}篇文章")

        # 多轮采集：如果还没够，继续检查更多轮
        max_rounds = 5  # 最多5轮
        for round_num in range(2, max_rounds + 1):
            if len(collected_articles) >= target_articles:
                break

            logger.info(f"第{round_num - 1}轮采集到{len(collected_articles)}篇，开始第{round_num}轮采集")

            # 重新打乱源顺序（避免重复相同的失败源）
            random.shuffle(all_sources)

            for source_config in all_sources:
                if len(collected_articles) >= target_articles:
                    break

                # 每轮减少每源的文章数（避免重复）
                max_per_source = max(1, 3 - round_num)  # 第2轮2篇，第3轮1篇，第4+轮1篇

                articles_from_source = self._collect_from_source(
                    source_config,
                    category,
                    target_audience,
                    max_articles=max_per_source
                )

                collected_articles.extend(articles_from_source)

                if len(articles_from_source) > 0:
                    logger.info(f"第{round_num}轮: 从{source_config.get('name', 'Unknown')}采集到{len(articles_from_source)}篇，总计{len(collected_articles)}/{target_articles}")

            logger.info(f"第{round_num}轮完成，总计{len(collected_articles)}篇")

        # 如果RSS源都不够，尝试动态发现新源
        if len(collected_articles) < target_articles:
            logger.warning(f"RSS源采集不足（{len(collected_articles)}/{target_articles}），尝试动态发现新源")

            try:
                # 动态发现新的RSS源
                discovered_sources = self.discovery.discover_additional_sources(
                    category=category,
                    min_count=target_articles - len(collected_articles)
                )

                logger.info(f"动态发现了{len(discovered_sources)}个新RSS源")

                for source_config in discovered_sources:
                    if len(collected_articles) >= target_articles:
                        break

                    articles_from_source = self._collect_from_source(
                        source_config,
                        category,
                        target_audience,
                        max_articles=2
                    )

                    collected_articles.extend(articles_from_source)

                    if len(articles_from_source) > 0:
                        logger.info(f"从动态发现的源{source_config.get('name', 'Unknown')}采集到{len(articles_from_source)}篇")

            except Exception as e:
                logger.error(f"动态发现RSS源失败: {e}")

        self.stats["total_collected"] = len(collected_articles)

        logger.info(f"每日采集完成: 检查了{checked_sources}个源，采集到{len(collected_articles)}篇")
        self.print_stats()

        # 保存去重记录
        self.dedup_manager.save()

        return collected_articles[:target_articles]

    def _get_all_rss_sources(self, primary_category: str) -> List[Dict[str, Any]]:
        """
        获取所有RSS源（包含多个分类）

        Args:
            primary_category: 主分类

        Returns:
            RSS源配置列表
        """
        all_sources = []

        # 添加主分类的源
        primary_sources = self.discovery.rss_sources.get(primary_category, [])
        all_sources.extend(primary_sources)

        # 添加其他相关分类的源（增加多样性）
        related_categories = ["technology", "ai", "innovation"]

        for cat in related_categories:
            if cat != primary_category:
                cat_sources = self.discovery.rss_sources.get(cat, [])
                # 只添加部分源（避免太多）
                all_sources.extend(cat_sources[:3])

        logger.info(f"从{len(primary_sources)}个主分类源 + {len(all_sources) - len(primary_sources)}个相关分类源 = {len(all_sources)}个总源")

        return all_sources

    def _collect_from_source(
        self,
        source_config: Dict[str, Any],
        category: str,
        target_audience: str,
        max_articles: int = 2
    ) -> List[Dict[str, Any]]:
        """
        从单个RSS源采集文章

        Args:
            source_config: RSS源配置
            category: 分类
            target_audience: 目标受众
            max_articles: 最大采集数量

        Returns:
            采集到的文章列表
        """
        source_name = source_config.get('name', 'Unknown')
        source_url = source_config.get('url', '')

        logger.debug(f"处理RSS源: {source_name}")

        try:
            import requests
            import feedparser

            # 获取RSS内容
            response = requests.get(source_url, timeout=15)
            response.raise_for_status()

            # 解析RSS
            feed = feedparser.parse(response.content)

            collected = []

            # 遍历RSS条目
            for entry in feed.entries[:max_articles * 2]:  # 多获取一些作为候选
                if len(collected) >= max_articles:
                    break

                try:
                    # 提取基本信息
                    title = entry.get('title', '')
                    url = entry.get('link', '')

                    if not url:
                        continue

                    # 检查去重
                    temp_article = {'url': url, 'title': title}
                    if self.dedup_manager.is_duplicate(temp_article):
                        self.stats["duplicates_skipped"] += 1
                        continue

                    # 提取内容
                    content = entry.get('content', entry.get('description', ''))

                    # 提取图片
                    images = self._extract_images(entry)

                    # 如果内容太少，用Bright Data增强
                    if len(content) < 500:
                        enhanced = self.bright_data_client.fetch_article(url)
                        if enhanced and len(enhanced.get('content', '')) > len(content):
                            article = enhanced
                            article['images'] = images  # 保留RSS图片
                            self.stats["bright_data_fallback"] += 1
                        else:
                            # 构建基本文章
                            article = {
                                'title': title,
                                'content': content,
                                'url': url,
                                'author': source_name,
                                'publish_time': entry.get('published', ''),
                                'images': images,
                                'source': 'RSS_Enhanced'
                            }
                    else:
                        # 使用RSS内容
                        article = {
                            'title': title,
                            'content': content,
                            'url': url,
                            'author': source_name,
                            'publish_time': entry.get('published', ''),
                            'images': images,
                            'source': 'RSS_Enhanced'
                        }

                    # 再次检查去重（完整文章）
                    if self.dedup_manager.is_duplicate(article):
                        self.stats["duplicates_skipped"] += 1
                        continue

                    # 添加到去重集合
                    self.dedup_manager.add_article(article)

                    collected.append(article)
                    self.stats["rss_articles_found"] += 1

                except Exception as e:
                    logger.debug(f"处理RSS条目失败: {e}")
                    continue

            logger.debug(f"从{source_name}采集到{len(collected)}篇文章")

            # 记录RSS源成功
            if len(collected) > 0:
                self.rss_tracker.mark_source_success(self.repo_id, source_url)
            else:
                self.rss_tracker.mark_source_failure(self.repo_id, source_url, "无可用文章")

            return collected

        except requests.exceptions.Timeout:
            logger.warning(f"RSS源超时 ({source_name})")
            self.rss_tracker.mark_source_timeout(self.repo_id, source_url)

            # 尝试降级采集
            return self._try_fallback_collection(source_url, source_name, max_articles)

        except requests.exceptions.HTTPError as e:
            logger.warning(f"RSS源HTTP错误 ({source_name}): {e.response.status_code}")
            self.rss_tracker.mark_source_failure(self.repo_id, source_url, f"HTTP {e.response.status_code}")

            # 尝试降级采集
            return self._try_fallback_collection(source_url, source_name, max_articles)

        except Exception as e:
            logger.warning(f"获取RSS失败 ({source_name}): {e}")
            self.rss_tracker.mark_source_failure(self.repo_id, source_url, str(e))

            # 尝试降级采集
            return self._try_fallback_collection(source_url, source_name, max_articles)

    def _try_fallback_collection(
        self,
        source_url: str,
        source_name: str,
        max_articles: int
    ) -> List[Dict[str, Any]]:
        """
        尝试降级采集（多层降级策略）

        Args:
            source_url: 失败的RSS URL
            source_name: 源名称
            max_articles: 最多采集多少篇

        Returns:
            采集到的文章列表
        """
        if not self.enable_fallback or not self.fallback_collector:
            logger.debug(f"降级采集未启用，跳过: {source_name}")
            return []

        try:
            logger.info(f"启动多层降级采集: {source_name}")

            self.stats["fallback_collections"] += 1

            # 调用降级采集器
            source_config = {
                'url': source_url,
                'name': source_name
            }

            articles = self.fallback_collector.collect_with_fallback(
                source_config,
                max_articles
            )

            if articles:
                logger.success(f"降级采集成功: {len(articles)}篇")

                # 更新RSS源状态为成功
                self.rss_tracker.mark_source_success(self.repo_id, source_url)
            else:
                logger.warning(f"降级采集失败: {source_name}")

            return articles

        except Exception as e:
            logger.error(f"降级采集异常: {e}")
            return []

    def _extract_images(self, entry) -> List[str]:
        """从RSS条目提取图片"""
        import re

        images = []

        # 从media_thumbnail提取
        if 'media_thumbnail' in entry:
            media_thumbnail = entry.get('media_thumbnail')
            if isinstance(media_thumbnail, list):
                for item in media_thumbnail:
                    if isinstance(item, dict) and 'url' in item:
                        images.append(item['url'])
            elif isinstance(media_thumbnail, str):
                images.append(media_thumbnail)

        # 从enclosures提取
        if 'enclosures' in entry:
            for enc in entry.get('enclosures', []):
                if enc.get('type', '').startswith('image/'):
                    images.append(enc.get('href', ''))

        # 从HTML内容中提取
        if 'content' in entry:
            content = entry.get('content', '')
            if isinstance(content, list) and content:
                content = content[0].get('value', '')

            if isinstance(content, str):
                img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
                html_images = re.findall(img_pattern, content)
                images.extend(html_images[:5])

        return images[:10]  # 最多10张

    def print_stats(self):
        """打印统计信息"""
        print("\n" + "=" * 70)
        print("采集统计")
        print("=" * 70)
        print(f"检查的RSS源: {self.stats['rss_sources_checked']}个")
        print(f"发现的RSS文章: {self.stats['rss_articles_found']}篇")
        print(f"Bright Data降级: {self.stats['bright_data_fallback']}次")
        print(f"跳过重复: {self.stats['duplicates_skipped']}篇")
        print(f"最终采集: {self.stats['total_collected']}篇")

        # 打印去重统计
        dedup_stats = self.dedup_manager.get_stats()
        print(f"\n去重记录:")
        print(f"  总URL数: {dedup_stats['total_urls']}")
        print(f"  总标题hash: {dedup_stats['total_title_hashes']}")
        print(f"  总内容hash: {dedup_stats['total_content_hashes']}")


def test_scaled_collection():
    """测试扩展采集（模拟60篇）"""
    print("=" * 70)
    print("扩展混合采集测试（模拟60篇）")
    print("=" * 70)

    collector = ScaledHybridCollector()

    # 测试采集10篇（模拟60篇的流程）
    articles = collector.collect_daily_articles(
        category="technology",
        target_articles=10,  # 测试用10篇
        target_audience="英语，欧美人群"
    )

    print(f"\n[结果] 采集到{len(articles)}篇文章")

    # 显示前5篇
    for idx, article in enumerate(articles[:5], 1):
        print(f"\n{idx}. {article.get('title', 'Unknown')[:60]}...")
        print(f"   来源: {article.get('author', 'Unknown')}")
        print(f"   URL: {article.get('url', 'Unknown')[:60]}...")
        print(f"   内容长度: {len(article.get('content', ''))}字符")
        print(f"   图片数量: {len(article.get('images', []))}")

    return len(articles) > 0


if __name__ == "__main__":
    try:
        success = test_scaled_collection()
        print(f"\n测试{'成功' if success else '失败'}")
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
