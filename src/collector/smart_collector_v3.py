"""
智能采集器 - 方案1（新闻网站）优先，方案2（推特）备选

完整流程：
1. 生成2026年资讯关键词
2. 方案1：XAI Web Search → Bright Data采集
3. 方案2（备选）：XAI X Search → 推文直接改写
4. AI改写为原创文章
"""
from typing import List, Dict, Any, Optional
from datetime import datetime

from .xai_unified_collector import XAIUnifiedCollector
from .bright_data_request import BrightDataRequestClient
from ..ai.deepseek_client import DeepSeekClient
from ..utils.logger import get_logger

logger = get_logger()


class SmartCollectorV3:
    """智能采集器V3 - XAI优先方案"""

    def __init__(self):
        """初始化采集器"""
        self.xai_collector = XAIUnifiedCollector()
        self.bd_client = BrightDataRequestClient()
        self.ai_client = DeepSeekClient()
        logger.info("智能采集器V3初始化完成（方案1：新闻，方案2：推特）")

    def collect_by_category_with_keywords(
        self,
        category_name: str,
        category_desc: str,
        target_articles: int = 3
    ) -> Dict[str, Any]:
        """
        按分类采集文章（带关键词生成）

        Args:
            category_name: 分类名称
            category_desc: 分类描述
            target_articles: 目标文章数

        Returns:
            采集结果字典
        """
        logger.info(f"[智能采集] 开始采集分类: {category_name}")

        try:
            # 步骤1: 生成2026年资讯关键词
            logger.info(f"[步骤1] 生成2026年资讯关键词")

            from ..automation.news_keyword_generator import NewsKeywordGenerator
            keyword_gen = NewsKeywordGenerator()

            keywords = keyword_gen.generate_news_keywords(
                category=category_name,
                category_desc=category_desc,
                days_back=7
            )

            if not keywords:
                logger.warning("关键词生成失败，使用默认关键词")
                keywords = [f"{category_name} May 2026"]

            niche = keywords[0]
            logger.success(f"生成关键词: {niche}")

            # 步骤2: 方案1 - 新闻网站采集
            logger.info(f"[步骤2] 尝试方案1：新闻网站采集")

            result = self._collect_news_articles(
                niche=niche,
                target_count=target_articles
            )

            if result['articles']:
                logger.success(f"方案1成功！采集到{len(result['articles'])}篇文章")
                return result
            else:
                logger.warning("方案1失败，启用方案2：推特采集")
                return self._collect_twitter_posts(
                    niche=niche,
                    target_count=target_articles
                )

        except Exception as e:
            logger.error(f"采集失败: {e}")
            return {'articles': [], 'error': str(e)}

    def _collect_news_articles(
        self,
        niche: str,
        target_count: int = 3
    ) -> Dict[str, Any]:
        """
        方案1：采集新闻网站文章

        Args:
            niche: 关键词
            target_count: 目标数量

        Returns:
            采集结果
        """
        try:
            # 1. XAI Web Search搜索URL
            logger.info(f"[方案1-步骤1] XAI Web Search搜索")

            search_result = self.xai_collector.collect_articles_from_web(
                query=niche,
                max_results=target_count
            )

            if not search_result:
                return {'articles': [], 'error': 'XAI搜索失败'}

            logger.info(f"搜索到{len(search_result)}个URL")

            # 2. Bright Data采集内容
            logger.info(f"[方案1-步骤2] Bright Data采集内容")

            full_articles = []

            for idx, article in enumerate(search_result[:target_count], 1):
                url = article.get('url')
                logger.info(f"  [{idx}/{len(search_result)}] 采集: {url[:60]}")

                article_data = self.bd_client.extract_article_content(url)

                if article_data and article_data.get('word_count', 0) > 100:
                    article_data['_source'] = 'news_website'
                    article_data['_search_keyword'] = niche
                    full_articles.append(article_data)
                    logger.success(f"    成功！{article_data['word_count']}字")
                else:
                    logger.warning(f"    失败：内容不足")

            return {
                'articles': full_articles,
                'method': 'news_website',
                'keyword': niche
            }

        except Exception as e:
            logger.error(f"方案1执行失败: {e}")
            return {'articles': [], 'error': str(e)}

    def _collect_twitter_posts(
        self,
        niche: str,
        target_count: int = 5
    ) -> Dict[str, Any]:
        """
        方案2（备选）：采集推文

        Args:
            niche: 关键词
            target_count: 目标数量

        Returns:
            采集结果
        """
        try:
            logger.info(f"[方案2] XAI X Search搜索推文")

            tweets = self.xai_collector.collect_posts_from_x(
                query=niche,
                max_results=target_count,
                enable_image_understanding=True
            )

            if not tweets:
                return {'articles': [], 'error': 'X搜索失败'}

            # 转换为文章格式
            articles = []
            for tweet in tweets[:target_count]:
                article_data = {
                    'url': tweet.get('url', ''),
                    'title': f"Twitter Discussion: {tweet.get('title', '')[:50]}",
                    'content': tweet.get('summary', ''),
                    'word_count': len(tweet.get('summary', '').split()),
                    'images': [],
                    '_source': 'twitter',
                    '_search_keyword': niche
                }
                articles.append(article_data)

            logger.success(f"方案2成功！采集到{len(articles)}条推文")

            return {
                'articles': articles,
                'method': 'twitter',
                'keyword': niche
            }

        except Exception as e:
            logger.error(f"方案2执行失败: {e}")
            return {'articles': [], 'error': str(e)}

    def rewrite_article(
        self,
        article: Dict[str, Any],
        target_audience: str = "欧美受众"
    ) -> Optional[str]:
        """
        AI改写文章

        Args:
            article: 原文章数据
            target_audience: 目标受众

        Returns:
            改写后的文章
        """
        try:
            logger.info(f"[AI改写] 开始改写文章")

            original_title = article.get('title', '')
            original_content = article.get('content', '')[:3000]  # 限制长度

            source_type = article.get('_source', 'unknown')

            if source_type == 'twitter':
                prompt = f"""请将以下推特讨论整合改写为一篇完整的新闻文章：

主题：{article.get('_search_keyword', '')}

推特讨论内容：
{original_content}

要求：
1. 按新闻文章结构组织（吸引人的标题、导语、正文、结语）
2. 提炼核心信息和热点
3. 添加专业分析和背景
4. 面向{target_audience}
5. 800-1000字
6. 英文写作
7. 标题要吸引眼球"""
            else:
                prompt = f"""请将以下新闻文章改写为原创内容：

原标题：{original_title}

原文内容：
{original_content}

要求：
1. 保持核心信息，但完全重新表述
2. 添加专业分析和见解
3. 使用不同的角度和例子
4. 面向{target_audience}
5. 800-1000字
6. 英文写作
7. 新标题要吸引人"""

            rewritten = self.ai_client.chat(
                prompt=prompt,
                temperature=0.7,
                max_tokens=2000
            )

            if rewritten:
                logger.success(f"AI改写完成！{len(rewritten)}字符")
                return rewritten
            else:
                logger.error("AI改写失败")
                return None

        except Exception as e:
            logger.error(f"AI改写失败: {e}")
            return None

    def collect_and_rewrite(
        self,
        category_name: str,
        category_desc: str,
        target_articles: int = 3
    ) -> Dict[str, Any]:
        """
        完整流程：采集 + AI改写

        Args:
            category_name: 分类名称
            category_desc: 分类描述
            target_articles: 目标文章数

        Returns:
            包含原始文章和改写文章的字典
        """
        logger.info("=" * 70)
        logger.info(f"完整采集流程: {category_name}")
        logger.info("=" * 70)

        from datetime import datetime
        start_time = datetime.now()

        # 采集文章
        collection_result = self.collect_by_category_with_keywords(
            category_name=category_name,
            category_desc=category_desc,
            target_articles=target_articles
        )

        if not collection_result['articles']:
            logger.error("采集失败，没有文章")
            return {'error': '采集失败'}

        # AI改写第一篇
        first_article = collection_result['articles'][0]

        logger.info(f"\n[AI改写] 改写第一篇文章")
        logger.info(f"原标题: {first_article['title'][:60]}")
        logger.info(f"原文字数: {first_article.get('word_count', 0)}")

        rewritten_content = self.rewrite_article(first_article)

        elapsed = (datetime.now() - start_time).total_seconds()

        result = {
            'original_articles': collection_result['articles'],
            'rewritten_article': {
                'title': first_article['title'],
                'content': rewritten_content,
                'word_count': len(rewritten_content) if rewritten_content else 0
            },
            'method': collection_result['method'],
            'keyword': collection_result['keyword'],
            'total_time': elapsed,
            'article_count': len(collection_result['articles'])
        }

        logger.success(f"\n完整流程完成！")
        logger.info(f"  采集方式: {collection_result['method']}")
        logger.info(f"  关键词: {collection_result['keyword']}")
        logger.info(f"  文章数: {len(collection_result['articles'])}")
        logger.info(f"  总耗时: {elapsed:.1f}秒")
        logger.info(f"  改写文章: {result['rewritten_article']['word_count']}字")

        return result


# 全局实例
_smart_collector_v3 = None

def get_smart_collector_v3() -> SmartCollectorV3:
    """获取智能采集器V3实例"""
    global _smart_collector_v3
    if _smart_collector_v3 is None:
        _smart_collector_v3 = SmartCollectorV3()
    return _smart_collector_v3
