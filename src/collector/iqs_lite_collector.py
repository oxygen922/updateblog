"""
阿里云IQS智能采集系统 - 基于LiteAdvanced引擎

优化流程：
1. DeepSeek AI → 关键词规划和主题分析
2. IQS LiteAdvanced → 语义搜索，获取500字摘要
3. 直接使用搜索结果作为文章内容（500字摘要已足够丰富）
4. 智能去重 → 避免重复性太高

优势：
- 避开RSS源限制
- 利用IQS语义搜索能力
- 500字摘要足够丰富（无需二次采集）
- 多语言全球化内容
"""

import sys
import hashlib
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from datetime import datetime

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.collector.ai_processor import AIProcessor
from src.utils.logger import get_logger
from src.utils.config import config

logger = get_logger()


class IQSLiteAdvancedCollector:
    """基于IQS LiteAdvanced的智能采集器"""

    def __init__(self):
        """初始化采集器"""
        self.ai_processor = AIProcessor()

        # IQS配置
        self.access_key_id = config.iqs.access_key_id
        self.access_key_secret = config.iqs.access_key_secret
        self.search_url = "https://cloud-iqs.aliyuncs.com/search/unified"

        # 去重集合
        self.collected_urls: Set[str] = set()
        self.collected_hashes: Set[str] = set()
        self.collected_titles: Set[str] = set()

        # 统计信息
        self.stats = {
            "ai_keywords": 0,
            "iqs_search_success": 0,
            "articles_collected": 0,
            "duplicates_skipped": 0,
            "total_collected": 0
        }

    def collect_articles_with_iqs(
        self,
        category: str,
        target_audience: str = None,
        max_articles: int = 5
    ) -> List[Dict[str, Any]]:
        """
        使用IQS LiteAdvanced智能采集文章

        Args:
            category: 文章分类
            target_audience: 目标受众
            max_articles: 最大采集数量

        Returns:
            采集到的文章列表
        """
        logger.info(f"开始IQS智能采集: 分类={category}, 受众={target_audience}")

        # 步骤1：AI关键词规划
        search_queries = self.step1_ai_search_planning(category, target_audience)
        if not search_queries:
            logger.error("AI搜索规划失败，使用默认查询")
            search_queries = [f"{category} technology news"]

        # 步骤2：IQS LiteAdvanced搜索
        search_results = self.step2_iqs_lite_advanced_search(search_queries, max_articles * 2)

        # 步骤3：文章处理和去重
        articles = self.step3_process_and_deduplicate(search_results, max_articles)

        # 步骤4：质量检查
        final_articles = self.step4_quality_check(articles)

        self.stats["total_collected"] = len(final_articles)

        logger.info(f"IQS智能采集完成: 采集到 {len(final_articles)} 篇文章")
        self.print_stats()

        return final_articles

    def step1_ai_search_planning(self, category: str, target_audience: str) -> List[str]:
        """步骤1：AI搜索规划"""
        print("\n" + "=" * 70)
        print("步骤1: AI搜索规划（DeepSeek IQS优化）")
        print("=" * 70)

        try:
            prompt = f"""请为阿里云IQS搜索引擎生成搜索查询。

**要求**：
- 分类: {category}
- 目标受众: {target_audience or config.deepseek.target_audience}
- 目标年份: {config.collector.target_year}

**IQS LiteAdvanced特点**：
- 支持语义化检索（自然语言查询）
- 平均时延500ms
- 返回500字左右摘要
- 多语言全球化内容

**输出要求**：
1. 提供5-8个搜索查询
2. 每个查询用自然语言描述（30字符以内）
3. 针对性强，符合受众习惯
4. 避免过于宽泛的查询
5. 每个查询一行
6. 只输出查询，不要解释

**示例格式**：
AI人工智能技术发展趋势2025
机器学习在企业中的应用
云计算和数字化转型
...

现在请为'{category}'分类生成IQS搜索查询：
"""

            response = self.ai_processor.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是阿里云IQS搜索引擎优化专家。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )

            queries_text = response.choices[0].message.content.strip()

            # 解析查询
            queries = [
                line.strip() for line in queries_text.split('\n')
                if line.strip() and len(line.strip()) > 5
            ]

            queries = queries[:8]  # 限制数量

            print(f"[成功] AI生成了{len(queries)}个IQS搜索查询:")
            for idx, query in enumerate(queries, 1):
                print(f"  {idx}. {query}")

            self.stats["ai_keywords"] = len(queries)
            return queries

        except Exception as e:
            logger.error(f"AI搜索规划失败: {e}")
            return []

    def step2_iqs_lite_advanced_search(self, queries: List[str], max_results: int) -> List[Dict[str, Any]]:
        """步骤2：IQS LiteAdvanced搜索"""
        print("\n" + "=" * 70)
        print("步骤2: IQS LiteAdvanced语义搜索")
        print("=" * 70)

        all_results = []

        for idx, query in enumerate(queries[:3], 1):  # 只用前3个查询
            print(f"\n搜索查询 {idx}: {query}")

            try:
                headers = {
                    "Authorization": f"Bearer {self.access_key_id}:{self.access_key_secret}",
                    "Content-Type": "application/json"
                }

                payload = {
                    "query": query,
                    "engineType": "LiteAdvanced",
                    "contents": {
                        "summary": True,
                        "mainText": True,
                        "markdownText": False,
                        "rerankScore": True
                    },
                    "advancedParams": {
                        "numResults": max_results // len(queries[:3]) + 3,
                        "timeRange": "OneMonth"  # 最近一个月的文章
                    }
                }

                print(f"  参数: engineType=LiteAdvanced, numResults={payload['advancedParams']['numResults']}")

                response = requests.post(
                    self.search_url,
                    json=payload,
                    headers=headers,
                    timeout=30
                )

                if response.status_code == 200:
                    data = response.json()

                    if "data" in data:
                        results = data["data"]
                        print(f"  [成功] 找到{len(results)}个结果")

                        for item in results:
                            if isinstance(item, dict):
                                result = {
                                    "title": item.get("title", ""),
                                    "url": item.get("url", ""),
                                    "snippet": item.get("snippet", ""),
                                    "score": item.get("score", 0),
                                    "query": query,
                                    "engine": "IQS_LiteAdvanced"
                                }
                                all_results.append(result)

                        self.stats["iqs_search_success"] += len(results)
                else:
                    print(f"  [失败] HTTP {response.status_code}")
                    print(f"  错误: {response.text[:200]}")

            except Exception as e:
                print(f"  [异常] 搜索失败: {e}")

        print(f"\n[成功] IQS搜索完成，找到{len(all_results)}个结果")

        # 按score排序
        all_results.sort(key=lambda x: x.get("score", 0), reverse=True)

        # 限制数量
        all_results = all_results[:max_results]

        return all_results

    def step3_process_and_deduplicate(self, search_results: List[Dict[str, Any]], max_articles: int) -> List[Dict[str, Any]]:
        """步骤3：处理和去重"""
        print("\n" + "=" * 70)
        print("步骤3: 处理和去重")
        print("=" * 70)

        processed_articles = []

        for idx, result in enumerate(search_results, 1):
            url = result["url"]
            title = result.get("title", "")
            snippet = result.get("snippet", "")

            # 检查URL是否已采集
            if url in self.collected_urls:
                print(f"{idx}. [跳过] 已采集: {title[:50]}...")
                self.stats["duplicates_skipped"] += 1
                continue

            # 检查标题重复
            title_hash = hashlib.md5(title.encode()).hexdigest()
            if title_hash in self.collected_titles:
                print(f"{idx}. [跳过] 标题重复: {title[:50]}...")
                self.stats["duplicates_skipped"] += 1
                continue

            print(f"{idx}. 处理文章: {title[:50]}...")
            print(f"    URL: {url[:70]}...")
            print(f"    摘要长度: {len(snippet)}字符")
            print(f"    搜索评分: {result.get('score', 0):.2f}")

            # 构建文章数据（使用IQS的500字摘要作为内容）
            article = {
                "title": title,
                "content": snippet,  # IQS的500字摘要
                "url": url,
                "author": "IQS_LiteAdvanced",
                "publish_time": datetime.now().strftime("%Y-%m-%d"),
                "description": snippet[:200] if len(snippet) > 200 else snippet,
                "source": "IQS_LiteAdvanced",
                "_source_url": url,
                "_search_score": result.get("score", 0),
                "_search_query": result.get("query", ""),
                "images": []  # IQS搜索不包含图片，后续补充
            }

            processed_articles.append(article)
            self.collected_urls.add(url)
            self.collected_titles.add(title_hash)

            print(f"    [成功] 处理完成")

            if len(processed_articles) >= max_articles:
                print(f"\n已达到目标数量({max_articles}篇)，停止处理")
                break

        print(f"\n[成功] 处理完成，得到{len(processed_articles)}篇文章")

        return processed_articles

    def step4_quality_check(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """步骤4：质量检查"""
        print("\n" + "=" * 70)
        print("步骤4: 质量检查")
        print("=" * 70)

        quality_articles = []

        for article in articles:
            content_length = len(article.get('content', ''))
            title = article.get('title', '')

            # 检查内容长度
            if content_length < 100:
                print(f"[过滤] 内容过短: {content_length}字符 - {title[:40]}...")
                continue

            # 检查内容质量（避免无效内容）
            content = article.get('content', '')
            if "无法提取内容" in content or "无相关结果" in content:
                print(f"[过滤] 无效内容 - {title[:40]}...")
                continue

            # 检查标题质量
            if not title or title == "Unknown" or len(title) < 5:
                print(f"[过滤] 标题无效 - {title[:40]}...")
                continue

            quality_articles.append(article)

        print(f"\n[完成] 质量检查: {len(articles)} → {len(quality_articles)}")

        return quality_articles

    def print_stats(self):
        """打印统计信息"""
        print("\n" + "=" * 70)
        print("采集统计")
        print("=" * 70)
        print(f"AI生成查询: {self.stats['ai_keywords']}个")
        print(f"IQS搜索成功: {self.stats['iqs_search_success']}个结果")
        print(f"文章处理: {self.stats['articles_collected']}篇")
        print(f"跳过重复: {self.stats['duplicates_skipped']}篇")
        print(f"最终采集: {self.stats['total_collected']}篇")


def test_iqs_lite_advanced_collection():
    """测试IQS LiteAdvanced采集"""
    print("阿里云IQS LiteAdvanced智能采集测试")
    print("=" * 70)

    collector = IQSLiteAdvancedCollector()

    # 测试采集科技类文章
    articles = collector.collect_articles_with_iqs(
        category="technology",
        target_audience="英语，欧美人群",
        max_articles=3
    )

    print(f"\n[结果] 采集到{len(articles)}篇高质量文章:")

    for idx, article in enumerate(articles, 1):
        print(f"\n{idx}. {article.get('title', 'Unknown')[:70]}...")
        print(f"   URL: {article.get('url', 'Unknown')[:70]}...")
        print(f"   搜索查询: {article.get('_search_query', 'Unknown')}")
        print(f"   搜索评分: {article.get('_search_score', 0):.2f}")
        print(f"   内容长度: {len(article.get('content', ''))}字符")
        print(f"   内容摘要: {article.get('content', '')[:150]}...")

    return len(articles) > 0


if __name__ == "__main__":
    try:
        success = test_iqs_lite_advanced_collection()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n[异常] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
