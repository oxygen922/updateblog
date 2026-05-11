"""
智能文章采集系统 - 用户建议的优化方案

流程：
1. DeepSeek AI → 关键词规划和主题分析
2. IQS搜索 → 获取相关文章URL列表
3. 多源采集 → IQS + Bright Data，失败自动换下一个
4. 去重检查 → 确保文章不重复

优势：
- 利用IQS搜索能力（避免RSS源限制）
- AI智能关键词规划（更精准）
- 多源降级保障（高成功率）
- 自动去重（避免重复性高）
"""

import sys
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from datetime import datetime

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.collector.ai_processor import AIProcessor
from src.collector.iqs_client import IQSClient
from src.collector.bright_data_fixed import BrightDataClientFixed
from src.utils.logger import get_logger
from src.utils.config import config

logger = get_logger()


class IntelligentArticleCollector:
    """智能文章采集器 - 用户建议方案"""

    def __init__(self):
        """初始化智能采集器"""
        self.ai_processor = AIProcessor()
        self.iqs_client = IQSClient()
        self.bright_data_client = BrightDataClientFixed()

        # 去重集合
        self.collected_urls: Set[str] = set()
        self.collected_hashes: Set[str] = set()

        # 统计信息
        self.stats = {
            "keywords_generated": 0,
            "iqs_search_results": 0,
            "iqs_success": 0,
            "bright_data_success": 0,
            "duplicates_skipped": 0,
            "total_collected": 0
        }

    def collect_articles_intelligent(
        self,
        category: str,
        target_audience: str = None,
        max_articles: int = 5
    ) -> List[Dict[str, Any]]:
        """
        智能文章采集主流程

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

        # 步骤2：IQS搜索
        search_results = self.step2_iqs_search(keywords, max_articles * 3)
        if not search_results:
            logger.error("IQS搜索失败，采集终止")
            return []

        # 步骤3：多源采集（含去重）
        articles = self.step3_multi_source_collect(search_results, max_articles)

        # 步骤4：质量检查和去重
        final_articles = self.step4_quality_check(articles)

        self.stats["total_collected"] = len(final_articles)

        logger.info(f"智能采集完成: 采集到 {len(final_articles)} 篇文章")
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

            self.stats["keywords_generated"] = len(keywords)
            return keywords

        except Exception as e:
            logger.error(f"AI关键词规划失败: {e}")
            return []

    def step2_iqs_search(self, keywords: List[str], max_results: int) -> List[Dict[str, Any]]:
        """步骤2：IQS搜索"""
        print("\n" + "=" * 70)
        print("步骤2: IQS搜索")
        print("=" * 70)

        all_results = []

        for idx, keyword in enumerate(keywords[:3], 1):  # 只用前3个关键词
            print(f"搜索关键词 {idx}: {keyword}")

            try:
                # 使用IQS官方SDK搜索
                # 由于IQS SDK有网络问题，这里用HTTP方式
                import requests

                url = "https://cloud-iqs.aliyuncs.com/search/unified"
                headers = {
                    "Authorization": f"Bearer {config.iqs.access_key_id}:{config.iqs.access_key_secret}",
                    "Content-Type": "application/json"
                }

                payload = {
                    "query": keyword,
                    "engineType": "LiteAdvanced",
                    "contents": {
                        "summary": True,
                        "mainText": True,
                        "markdownText": False,
                        "rerankScore": True
                    },
                    "advancedParams": {
                        "numResults": max_results // len(keywords[:3]) + 2
                    }
                }

                response = requests.post(url, json=payload, headers=headers, timeout=30)

                if response.status_code == 200:
                    data = response.json()

                    if "data" in data:
                        results = data["data"]
                        print(f"  [成功] 找到{len(results)}个结果")

                        for item in results:
                            if isinstance(item, dict):
                                url = item.get("url", "")
                                title = item.get("title", "")
                                score = item.get("score", 0)

                                if url:
                                    all_results.append({
                                        "url": url,
                                        "title": title,
                                        "score": score,
                                        "keyword": keyword
                                    })

                        self.stats["iqs_search_results"] += len(results)

                else:
                    print(f"  [失败] HTTP {response.status_code}")

            except Exception as e:
                print(f"  [异常] 搜索失败: {e}")

        # 去重和排序
        seen_urls = set()
        unique_results = []

        for result in all_results:
            url = result["url"]
            if url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(result)

        # 按score排序
        unique_results.sort(key=lambda x: x.get("score", 0), reverse=True)

        # 限制数量
        unique_results = unique_results[:max_results]

        print(f"\n[成功] IQS搜索完成，找到{len(unique_results)}个唯一URL")

        return unique_results

    def step3_multi_source_collect(self, search_results: List[Dict[str, Any]], max_articles: int) -> List[Dict[str, Any]]:
        """步骤3：多源采集（含去重）"""
        print("\n" + "=" * 70)
        print("步骤3: 多源采集（含去重）")
        print("=" * 70)

        collected_articles = []

        for idx, result in enumerate(search_results[:max_articles * 2], 1):  # 多尝试一些
            url = result["url"]
            title = result.get("title", "Unknown")

            # 检查URL是否已采集
            if url in self.collected_urls:
                print(f"{idx}. [跳过] 已采集过")
                self.stats["duplicates_skipped"] += 1
                continue

            print(f"{idx}. 尝试采集: {title[:50]}...")

            # 尝试IQS采集
            article = self._try_collect_with_iqs(url)
            if article:
                # 检查重复性
                if self._check_duplicate(article):
                    print(f"    [跳过] 文章重复性太高")
                    self.collected_urls.add(url)
                    self.stats["duplicates_skipped"] += 1
                    continue

                article["_source_url"] = url
                article["_search_title"] = title
                article["_search_score"] = result.get("score", 0)

                collected_articles.append(article)
                self.collected_urls.add(url)
                self.stats["iqs_success"] += 1

                print(f"    [成功] IQS采集成功")

                if len(collected_articles) >= max_articles:
                    break
                continue

            # IQS失败，尝试Bright Data
            article = self._try_collect_with_bright_data(url)
            if article:
                # 检查重复性
                if self._check_duplicate(article):
                    print(f"    [跳过] 文章重复性太高")
                    self.collected_urls.add(url)
                    self.stats["duplicates_skipped"] += 1
                    continue

                article["_source_url"] = url
                article["_search_title"] = title
                article["_search_score"] = result.get("score", 0)

                collected_articles.append(article)
                self.collected_urls.add(url)
                self.stats["bright_data_success"] += 1

                print(f"    [成功] Bright Data采集成功")

                if len(collected_articles) >= max_articles:
                    break
                continue

            print(f"    [失败] 采集失败，尝试下一个")

        return collected_articles

    def step4_quality_check(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """步骤4：质量检查"""
        print("\n" + "=" * 70)
        print("步骤4: 质量检查")
        print("=" * 70)

        quality_articles = []

        for article in articles:
            # 检查内容长度
            content_length = len(article.get('content', ''))
            if content_length < 100:
                print(f"[过滤] 内容过短: {content_length}字符")
                continue

            # 检查是否为"无法提取内容"
            content = article.get('content', '')
            if "无法提取内容" in content:
                print(f"[过滤] 无效内容")
                continue

            quality_articles.append(article)

        print(f"[完成] 质量检查: {len(articles)} → {len(quality_articles)}")

        return quality_articles

    def _try_collect_with_iqs(self, url: str) -> Optional[Dict[str, Any]]:
        """尝试用IQS采集"""
        try:
            article = self.iqs_client.fetch_article(url)
            if article and article.get('content'):
                return article
        except Exception as e:
            logger.debug(f"IQS采集失败: {e}")
        return None

    def _try_collect_with_bright_data(self, url: str) -> Optional[Dict[str, Any]]:
        """尝试用Bright Data采集"""
        try:
            article = self.bright_data_client.fetch_article(url)
            if article and article.get('content') and len(article.get('content', '')) > 10:
                return article
        except Exception as e:
            logger.debug(f"Bright Data采集失败: {e}")
        return None

    def _check_duplicate(self, article: Dict[str, Any]) -> bool:
        """检查文章是否重复"""
        try:
            # 生成内容hash
            content = article.get('content', '')
            if len(content) > 50:
                content_hash = hashlib.md5(content[:500].encode()).hexdigest()
            else:
                content_hash = hashlib.md5(content.encode()).hexdigest()

            if content_hash in self.collected_hashes:
                return True  # 重复

            # 添加到已收集的hash集合
            self.collected_hashes.add(content_hash)
            return False  # 不重复

        except Exception as e:
            logger.debug(f"重复检查失败: {e}")
            return False

    def print_stats(self):
        """打印统计信息"""
        print("\n" + "=" * 70)
        print("采集统计")
        print("=" * 70)
        print(f"AI生成关键词: {self.stats['keywords_generated']}个")
        print(f"IQS搜索结果: {self.stats['iqs_search_results']}个")
        print(f"IQS采集成功: {self.stats['iqs_success']}篇")
        print(f"Bright Data成功: {self.stats['bright_data_success']}篇")
        print(f"跳过重复: {self.stats['duplicates_skipped']}篇")
        print(f"最终采集: {self.stats['total_collected']}篇")


def test_intelligent_collection():
    """测试智能采集系统"""
    print("智能文章采集系统测试")
    print("=" * 70)

    collector = IntelligentArticleCollector()

    # 测试采集科技类文章
    articles = collector.collect_articles_intelligent(
        category="technology",
        target_audience="英语，欧美人群",
        max_articles=3
    )

    print(f"\n[结果] 采集到{len(articles)}篇文章:")

    for idx, article in enumerate(articles, 1):
        print(f"{idx}. {article.get('title', 'Unknown')[:60]}...")
        print(f"   来源URL: {article.get('_source_url', article.get('url', 'Unknown'))[:70]}...")
        print(f"   内容长度: {len(article.get('content', ''))}字符")
        print(f"   图片数量: {len(article.get('images', []))}")
        print()

    return len(articles) > 0


if __name__ == "__main__":
    try:
        success = test_intelligent_collection()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[异常] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
