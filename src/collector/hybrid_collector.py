"""
混合智能采集系统 - 优化方案

由于IQS搜索有网络问题，使用混合策略：
1. DeepSeek AI → 关键词规划（✅成功）
2. RSS源增强 → 提取RSS源中的完整文章
3. Google搜索API（可选） → 获取文章URL
4. 多源降级 → IQS + Bright Data
5. 智能去重 → 避免重复性
"""

import sys
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from datetime import datetime, timedelta
import re

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.collector.ai_processor import AIProcessor
from src.collector.multi_source_collector import ArticleSourceDiscovery
from src.collector.iqs_client import IQSClient
from src.collector.bright_data_fixed import BrightDataClientFixed
from src.utils.logger import get_logger
from src.utils.config import config
import feedparser
import requests

logger = get_logger()


class HybridIntelligentCollector:
    """混合智能采集器 - 优化方案"""

    def __init__(self):
        """初始化混合采集器"""
        self.ai_processor = AIProcessor()
        self.discovery = ArticleSourceDiscovery()
        self.iqs_client = IQSClient()
        self.bright_data_client = BrightDataClientFixed()

        # 去重集合
        self.collected_urls: Set[str] = set()
        self.collected_hashes: Set[str] = set()
        self.collected_titles: Set[str] = set()

        # 统计信息
        self.stats = {
            "ai_keywords": 0,
            "rss_articles": 0,
            "iqs_success": 0,
            "bright_data_success": 0,
            "duplicates_skipped": 0,
            "total_collected": 0
        }

    def collect_articles_smart(
        self,
        category: str,
        target_audience: str = None,
        max_articles: int = 5
    ) -> List[Dict[str, Any]]:
        """
        智能文章采集（混合方案）

        Args:
            category: 文章分类
            target_audience: 目标受众
            max_articles: 最大采集数量

        Returns:
            采集到的文章列表
        """
        logger.info(f"开始智能文章采集: 分类={category}, 受众={target_audience}")

        # 步骤1：AI关键词规划
        keywords = self.step1_ai_keywords_planning(category, target_audience)
        if not keywords:
            logger.error("AI关键词规划失败，使用默认关键词")
            keywords = [category, "technology", "innovation"]

        # 步骤2：从RSS源获取完整文章（含图片）
        rss_articles = self.step2_enhanced_rss_collection(keywords, max_articles)

        # 步骤3：多源采集（内容增强）
        enhanced_articles = self.step3_content_enhancement(rss_articles, max_articles)

        # 步骤4：质量检查和去重
        final_articles = self.step4_quality_check(enhanced_articles)

        self.stats["total_collected"] = len(final_articles)

        logger.info(f"智能采集完成: 采集到 {len(final_articles)} 篇高质量文章")
        self.print_stats()

        return final_articles

    def step1_ai_keywords_planning(self, category: str, target_audience: str) -> List[str]:
        """步骤1：AI关键词规划"""
        print("\n" + "=" * 70)
        print("步骤1: AI关键词规划")
        print("=" * 70)

        try:
            prompt = f"""请为文章采集规划搜索关键词。

**要求**：
- 分类: {category}
- 目标受众: {target_audience or config.deepseek.target_audience}
- 目标年份: {config.collector.target_year}

**输出要求**：
1. 提供5-10个搜索关键词
2. 关键词要具体、热门、有搜索价值
3. 避免过于宽泛的词
4. 每个关键词一行
5. 只输出关键词，不要解释

**示例格式**：
AI artificial intelligence trends
machine learning applications
digital transformation 2025
...

现在请为'{category}'分类生成搜索关键词：
"""

            response = self.ai_processor.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个专业的SEO和内容策略专家。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )

            keywords_text = response.choices[0].message.content.strip()

            # 解析关键词
            keywords = [
                line.strip() for line in keywords_text.split('\n')
                if line.strip() and len(line.strip()) > 3
            ]

            keywords = keywords[:10]  # 限制数量

            print(f"[成功] AI生成了{len(keywords)}个关键词:")
            for idx, keyword in enumerate(keywords, 1):
                print(f"  {idx}. {keyword}")

            self.stats["ai_keywords"] = len(keywords)
            return keywords

        except Exception as e:
            logger.error(f"AI关键词规划失败: {e}")
            return []

    def step2_enhanced_rss_collection(self, keywords: List[str], max_articles: int) -> List[Dict[str, Any]]:
        """步骤2：增强RSS采集（获取完整内容和图片）"""
        print("\n" + "=" * 70)
        print("步骤2: 增强RSS采集（含图片）")
        print("=" * 70)

        rss_sources = self.discovery.rss_sources.get("technology", [])

        all_articles = []

        for rss_config in rss_sources[:3]:  # 只用前3个RSS源
            print(f"处理RSS源: {rss_config['name']}")

            try:
                # 获取RSS内容
                response = requests.get(rss_config["url"], timeout=15)
                response.raise_for_status()

                # 解析RSS
                feed = feedparser.parse(response.content)

                # 提取文章（包含完整内容和图片）
                for entry in feed.entries[:20]:  # 每个源取20篇
                    try:
                        # 检查关键词匹配
                        title = entry.get('title', '')
                        description = entry.get('description', '')

                        # 简单的关键词匹配（更宽松）
                        title_lower = title.lower()
                        desc_lower = description.lower()

                        keyword_matches = 0
                        for keyword in keywords:
                            # 简化关键词（去掉年份和复杂词汇）
                            simple_keyword = keyword.lower().replace('2026', '').replace('breakthroughs', '').replace('advancements', '').strip()
                            if len(simple_keyword) > 3:
                                if simple_keyword in title_lower or simple_keyword in desc_lower:
                                    keyword_matches += 1

                        if keyword_matches > 0:
                            # 提取完整内容
                            content = entry.get('content', entry.get('description', ''))

                            # 提取图片
                            images = []

                            # 从media_thumbnail提取
                            if 'media_thumbnail' in entry:
                                media_thumbnail = entry.get('media_thumbnail')
                                if isinstance(media_thumbnail, list) and media_thumbnail:
                                    for item in media_thumbnail:
                                        if isinstance(item, dict) and 'url' in item:
                                            images.append(item['url'])

                            # 从enclosures提取
                            if not images and 'enclosures' in entry:
                                for enc in entry.get('enclosures', []):
                                    if enc.get('type', '').startswith('image/'):
                                        images.append(enc.get('href', ''))

                            # 从HTML内容中提取
                            if not images and content:
                                img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
                                html_images = re.findall(img_pattern, content)
                                images = html_images[:5]  # 只取前5张

                            # 构建文章数据
                            article = {
                                "title": title,
                                "content": content,
                                "url": entry.get('link', ''),
                                "author": feed.feed.get('title', 'Unknown'),
                                "publish_time": entry.get('published', ''),
                                "images": images,
                                "description": description[:500] if description else "",
                                "source": "RSS_Enhanced",
                                "source_site": feed.feed.get('title', ''),
                                "keyword_matches": keyword_matches
                            }

                            all_articles.append(article)
                            self.stats["rss_articles"] += 1

                            logger.debug(f"从RSS获取文章: {title[:50]}...")

                    except Exception as e:
                        logger.debug(f"处理RSS条目失败: {e}")
                        continue

                print(f"  从{rss_config['name']}获取了{len([a for a in all_articles if a['source_site'] == feed.feed.get('title')])}篇匹配文章")

            except Exception as e:
                logger.warning(f"获取RSS失败 ({rss_config['name']}): {e}")

        # 按关键词匹配度排序
        all_articles.sort(key=lambda x: x.get('keyword_matches', 0), reverse=True)

        # 限制数量
        all_articles = all_articles[:max_articles * 2]  # 多获取一些作为备选

        print(f"\n[成功] 从RSS获取了{len(all_articles)}篇候选文章")

        return all_articles

    def step3_content_enhancement(self, articles: List[Dict[str, Any]], max_articles: int) -> List[Dict[str, Any]]:
        """步骤3：内容增强"""
        print("\n" + "=" * 70)
        print("步骤3: 内容增强")
        print("=" * 70)

        enhanced_articles = []

        for idx, article in enumerate(articles[:max_articles * 2], 1):
            title = article.get('title', 'Unknown')
            url = article.get('url', '')

            # 检查URL是否已采集
            if url in self.collected_urls:
                print(f"{idx}. [跳过] 已采集过: {title[:50]}...")
                self.stats["duplicates_skipped"] += 1
                continue

            print(f"{idx}. 处理文章: {title[:50]}...")

            # 如果内容太短，尝试用Bright Data增强
            content = article.get('content', '')
            if len(content) < 500:
                print(f"    内容较短({len(content)}字符)，尝试Bright Data增强...")

                enhanced = self.bright_data_client.fetch_article(url)
                if enhanced and len(enhanced.get('content', '')) > len(content):
                    article = enhanced
                    print(f"    [成功] 内容增强: {len(article.get('content', ''))}字符")
                else:
                    print(f"    [失败] 增强失败，使用原内容")

            # 检查内容质量
            if len(article.get('content', '')) > 100:
                enhanced_articles.append(article)
                self.collected_urls.add(url)

                if len(enhanced_articles) >= max_articles:
                    break

        print(f"\n[成功] 内容增强完成，保留{len(enhanced_articles)}篇优质文章")

        return enhanced_articles

    def step4_quality_check(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """步骤4：质量检查"""
        print("\n" + "=" * 70)
        print("步骤4: 质量检查")
        print("=" * 70)

        quality_articles = []

        for article in articles:
            # 检查内容长度
            content_length = len(article.get('content', ''))
            if content_length < 200:
                print(f"[过滤] 内容过短: {content_length}字符")
                continue

            # 检查是否为无效内容
            content = article.get('content', '')
            if "无法提取内容" in content or content_length < 200:
                print(f"[过滤] 无效内容")
                continue

            # 检查标题重复
            title = article.get('title', '')
            title_hash = hashlib.md5(title.encode()).hexdigest()
            if title_hash in self.collected_titles:
                print(f"[过滤] 标题重复: {title[:50]}...")
                self.stats["duplicates_skipped"] += 1
                continue

            # 检查内容重复性（简单检查）
            content_hash = hashlib.md5(content[:500].encode()).hexdigest()
            if content_hash in self.collected_hashes:
                print(f"[过滤] 内容重复性太高")
                self.stats["duplicates_skipped"] += 1
                continue

            quality_articles.append(article)
            self.collected_titles.add(title_hash)
            self.collected_hashes.add(content_hash)

        print(f"\n[完成] 质量检查: {len(articles)} → {len(quality_articles)}")

        return quality_articles

    def print_stats(self):
        """打印统计信息"""
        print("\n" + "=" * 70)
        print("采集统计")
        print("=" * 70)
        print(f"AI生成关键词: {self.stats['ai_keywords']}个")
        print(f"RSS文章源: {self.stats['rss_articles']}篇")
        print(f"IQS采集成功: {self.stats['iqs_success']}篇")
        print(f"Bright Data成功: {self.stats['bright_data_success']}篇")
        print(f"跳过重复: {self.stats['duplicates_skipped']}篇")
        print(f"最终采集: {self.stats['total_collected']}篇")


def test_hybrid_collection():
    """测试混合智能采集"""
    print("混合智能采集系统测试")
    print("=" * 70)

    collector = HybridIntelligentCollector()

    # 测试采集科技类文章
    articles = collector.collect_articles_smart(
        category="technology",
        target_audience="英语，欧美人群",
        max_articles=3
    )

    print(f"\n[结果] 采集到{len(articles)}篇高质量文章:")

    for idx, article in enumerate(articles, 1):
        print(f"\n{idx}. {article.get('title', 'Unknown')[:70]}...")
        print(f"   来源: {article.get('source_site', 'Unknown')}")
        print(f"   URL: {article.get('url', 'Unknown')[:70]}...")
        print(f"   内容长度: {len(article.get('content', ''))}字符")
        print(f"   图片数量: {len(article.get('images', []))}")

        if article.get('images'):
            print(f"   图片示例:")
            for img_idx, img in enumerate(article.get('images', [])[:2], 1):
                print(f"     {img_idx}. {img[:70]}...")

    return len(articles) > 0


if __name__ == "__main__":
    try:
        success = test_hybrid_collection()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[异常] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
