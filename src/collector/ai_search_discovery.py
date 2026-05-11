"""
AI驱动的智能文章发现系统

结合DeepSeek AI + Bing Search API，实现：
1. AI生成搜索查询（针对不同分类和受众）
2. 搜索API实时发现最新文章
3. 自动提取文章URL
4. 批量采集 + 降级策略

优势：
- 不依赖固定RSS源
- 实时发现最新内容
- AI生成精准搜索词
- 覆盖面更广
"""
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import re

from .ai_processor import AIProcessor
from .bright_data_fixed import BrightDataClientFixed
from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class AISearchDiscovery:
    """AI驱动的智能文章发现系统"""

    def __init__(self):
        """初始化发现系统"""
        self.ai_processor = AIProcessor()
        self.bright_data_client = BrightDataClientFixed()

        # Bing Search API配置（需要申请）
        self.bing_api_key = config.bing.api_key if hasattr(config, 'bing') else None
        self.bing_endpoint = "https://api.bing.microsoft.com/v7.0/search"

        # 备用：Google Custom Search API
        self.google_api_key = config.google.api_key if hasattr(config, 'google') else None
        self.google_search_engine_id = config.google.search_engine_id if hasattr(config, 'google') else None

        logger.info("AI搜索发现系统初始化完成")

    def discover_articles_by_ai_search(
        self,
        category: str,
        target_audience: str = None,
        max_articles: int = 10,
        days_back: int = 7
    ) -> List[Dict[str, Any]]:
        """
        使用AI驱动的搜索发现文章

        Args:
            category: 文章分类
            target_audience: 目标受众
            max_articles: 最大发现数量
            days_back: 查找最近几天的文章

        Returns:
            发现的文章列表（含URL、标题、摘要）
        """
        logger.info(f"开始AI搜索发现: 分类={category}, 受众={target_audience}")

        # 步骤1：AI生成搜索查询
        search_queries = self.step1_generate_search_queries(category, target_audience)

        if not search_queries:
            logger.error("AI生成搜索查询失败")
            return []

        # 步骤2：执行搜索获取文章URL
        article_urls = self.step2_search_articles(search_queries, max_articles * 3)

        if not article_urls:
            logger.error("搜索未找到文章")
            return []

        # 步骤3：采集文章内容
        articles = self.step3_collect_articles(article_urls, max_articles)

        logger.info(f"AI搜索发现完成: 发现{len(articles)}篇文章")
        return articles

    def step1_generate_search_queries(
        self,
        category: str,
        target_audience: str
    ) -> List[str]:
        """步骤1：AI生成搜索查询"""
        print("\n" + "=" * 70)
        print("步骤1: AI生成搜索查询")
        print("=" * 70)

        try:
            prompt = f"""请为搜索引擎生成精准的搜索查询。

**背景**：
- 分类: {category}
- 目标受众: {target_audience or config.deepseek.target_audience}
- 目标年份: {config.collector.target_year}

**要求**：
1. 生成5-8个搜索查询
2. 使用高级搜索语法提高精准度
3. 结合时间过滤（最近的文章）
4. 避免过于宽泛的查询
5. 每个查询一行
6. 只输出查询，不要解释

**搜索查询示例**：
intitle:"AI artificial intelligence" trends 2026..2027
allintext:machine learning applications site:techcrunch.com OR site:theverge.com
"cloud computing" (innovation OR transformation) after:2025-01-01
...

现在请为'{category}'分类生成搜索查询：
"""

            response = self.ai_processor.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是搜索引擎优化专家，精通高级搜索语法。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )

            queries_text = response.choices[0].message.content.strip()

            # 解析查询
            queries = [
                line.strip() for line in queries_text.split('\n')
                if line.strip() and len(line.strip()) > 3
            ]

            queries = queries[:8]  # 限制数量

            print(f"[成功] AI生成了{len(queries)}个搜索查询:")
            for idx, query in enumerate(queries, 1):
                print(f"  {idx}. {query}")

            return queries

        except Exception as e:
            logger.error(f"AI生成搜索查询失败: {e}")
            return []

    def step2_search_articles(
        self,
        queries: List[str],
        max_results: int
    ) -> List[Dict[str, Any]]:
        """步骤2：搜索文章URL"""
        print("\n" + "=" * 70)
        print("步骤2: 搜索文章URL")
        print("=" * 70)

        all_results = []

        # 优先使用Bing Search API
        if self.bing_api_key:
            print("使用Bing Search API...")
            all_results = self._search_with_bing(queries, max_results)
        elif self.google_api_key and self.google_search_engine_id:
            print("使用Google Custom Search API...")
            all_results = self._search_with_google(queries, max_results)
        else:
            print("[警告] 没有配置搜索API，使用模拟数据")
            all_results = self._mock_search_results(queries, max_results)

        # 去重
        seen_urls = set()
        unique_results = []

        for result in all_results:
            url = result.get('url', '')
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(result)

        print(f"\n[成功] 搜索完成，找到{len(unique_results)}个唯一URL")

        return unique_results[:max_results]

    def step3_collect_articles(
        self,
        article_urls: List[Dict[str, Any]],
        max_articles: int
    ) -> List[Dict[str, Any]]:
        """步骤3：采集文章内容"""
        print("\n" + "=" * 70)
        print("步骤3: 采集文章内容")
        print("=" * 70)

        collected_articles = []

        for idx, url_info in enumerate(article_urls[:max_articles * 2], 1):
            url = url_info.get('url', '')
            title = url_info.get('title', 'Unknown')

            print(f"{idx}. 采集: {title[:50]}...")

            # 使用Bright Data采集
            article = self.bright_data_client.fetch_article(url)

            if article and article.get('content'):
                print(f"    [成功] 内容长度: {len(article.get('content', ''))}字符")

                # 添加搜索信息
                article['_search_url'] = url
                article['_search_title'] = title
                article['_search_snippet'] = url_info.get('snippet', '')

                collected_articles.append(article)

                if len(collected_articles) >= max_articles:
                    break
            else:
                print(f"    [失败] 采集失败")

        print(f"\n[成功] 采集完成，得到{len(collected_articles)}篇文章")

        return collected_articles

    def _search_with_bing(
        self,
        queries: List[str],
        max_results: int
    ) -> List[Dict[str, Any]]:
        """使用Bing Search API搜索"""
        all_results = []

        for idx, query in enumerate(queries[:3], 1):  # 只用前3个查询
            print(f"搜索查询 {idx}: {query[:60]}...")

            try:
                headers = {"Ocp-Apim-Subscription-Key": self.bing_api_key}
                params = {
                    "q": query,
                    "count": max_results // len(queries[:3]) + 2,
                    "offset": 0,
                    "mkt": "en-US",
                    "safeSearch": "Moderate"
                }

                response = requests.get(
                    self.bing_endpoint,
                    headers=headers,
                    params=params,
                    timeout=10
                )

                if response.status_code == 200:
                    data = response.json()

                    # 解析搜索结果
                    if "webPages" in data and "value" in data["webPages"]:
                        results = data["webPages"]["value"]
                        print(f"  [成功] 找到{len(results)}个结果")

                        for item in results:
                            all_results.append({
                                "url": item.get("url", ""),
                                "title": item.get("name", ""),
                                "snippet": item.get("snippet", ""),
                                "date": item.get("datePublished", "")
                            })
                else:
                    print(f"  [失败] HTTP {response.status_code}")

            except Exception as e:
                print(f"  [异常] 搜索失败: {e}")

        return all_results

    def _search_with_google(
        self,
        queries: List[str],
        max_results: int
    ) -> List[Dict[str, Any]]:
        """使用Google Custom Search API搜索"""
        all_results = []

        for idx, query in enumerate(queries[:3], 1):
            print(f"搜索查询 {idx}: {query[:60]}...")

            try:
                params = {
                    "key": self.google_api_key,
                    "cx": self.google_search_engine_id,
                    "q": query,
                    "num": max_results // len(queries[:3]) + 2
                }

                response = requests.get(
                    "https://www.googleapis.com/customsearch/v1",
                    params=params,
                    timeout=10
                )

                if response.status_code == 200:
                    data = response.json()

                    if "items" in data:
                        results = data["items"]
                        print(f"  [成功] 找到{len(results)}个结果")

                        for item in results:
                            all_results.append({
                                "url": item.get("link", ""),
                                "title": item.get("title", ""),
                                "snippet": item.get("snippet", ""),
                                "date": ""
                            })
                else:
                    print(f"  [失败] HTTP {response.status_code}")

            except Exception as e:
                print(f"  [异常] 搜索失败: {e}")

        return all_results

    def _mock_search_results(
        self,
        queries: List[str],
        max_results: int
    ) -> List[Dict[str, Any]]:
        """模拟搜索结果（用于演示）"""
        print("[模拟] 生成模拟搜索结果...")

        mock_results = []

        # 基于查询生成模拟URL
        for query in queries[:3]:
            # 提取查询中的关键词
            keywords = re.findall(r'\w+', query.lower())[:3]

            # 生成模拟结果
            for i in range(2):
                mock_url = f"https://example.com/article-{'-'.join(keywords)}-{i+1}"
                mock_title = f"Article about {' '.join(keywords).title()} {i+1}"
                mock_snippet = f"This is a mock article about {', '.join(keywords)}..."

                mock_results.append({
                    "url": mock_url,
                    "title": mock_title,
                    "snippet": mock_snippet,
                    "date": datetime.now().isoformat()
                })

        return mock_results[:max_results]


def test_ai_search_discovery():
    """测试AI搜索发现系统"""
    print("=" * 70)
    print("AI搜索发现系统测试")
    print("=" * 70)

    discovery = AISearchDiscovery()

    # 测试发现科技类文章
    articles = discovery.discover_articles_by_ai_search(
        category="technology",
        target_audience="英语，欧美人群",
        max_articles=3
    )

    print(f"\n[结果] 发现{len(articles)}篇文章:")

    for idx, article in enumerate(articles, 1):
        print(f"\n{idx}. {article.get('title', 'Unknown')[:70]}...")
        print(f"   URL: {article.get('_search_url', article.get('url', 'Unknown'))[:70]}...")
        print(f"   内容长度: {len(article.get('content', ''))}字符")

    return len(articles) > 0


if __name__ == "__main__":
    try:
        success = test_ai_search_discovery()
        print(f"\n测试{'成功' if success else '失败'}")
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
