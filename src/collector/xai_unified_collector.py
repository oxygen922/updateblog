"""
xAI统一采集器 - 整合Web Search + X Search

功能：
1. XAI Web Search - 搜索网站新闻文章
2. XAI X Search - 搜索推特讨论和配图
3. 爬虫采集 - 采集完整内容
4. 图片下载 - 下载推特配图
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import re

from .xai_search_client import XAISearchClient
from ..utils.logger import get_logger

logger = get_logger()


class XAIUnifiedCollector:
    """xAI统一采集器 - Web + X双渠道"""

    def __init__(self, api_key: str = None):
        """
        初始化采集器

        Args:
            api_key: xAI API Key
        """
        self.xai_client = XAISearchClient(api_key)
        logger.info("xAI统一采集器初始化完成（Web Search + X Search）")

    def collect_articles_from_web(
        self,
        query: str,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        从网站搜索采集文章

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            文章列表
        """
        logger.info(f"[Web Search] 开始搜索: {query}")

        articles = self.xai_client.search_articles(
            query=query,
            max_results=max_results
        )

        # 标记来源
        for article in articles:
            article['_search_type'] = 'web'
            article['_collected_at'] = datetime.now().isoformat()

        logger.success(f"[Web Search] 采集到{len(articles)}篇文章")
        return articles

    def collect_posts_from_x(
        self,
        query: str,
        max_results: int = 10,
        enable_image_understanding: bool = True
    ) -> List[Dict[str, Any]]:
        """
        从X（推特）搜索采集讨论

        Args:
            query: 搜索关键词
            max_results: 最大结果数
            enable_image_understanding: 是否启用图片理解

        Returns:
            推文列表
        """
        logger.info(f"[X Search] 开始搜索推特: {query}")

        try:
            from openai import OpenAI

            # 使用相同的客户端
            response = self.xai_client.client.responses.create(
                model="grok-4.3",
                input=[
                    {
                        "role": "user",
                        "content": f"搜索关于'{query}'的最新推文讨论，返回{max_results}条热门推文。请包含推文内容、作者、发布时间、以及相关链接和图片。"
                    }
                ],
                tools=[
                    {
                        "type": "x_search",
                        "enable_image_understanding": enable_image_understanding
                    }
                ],
            )

            posts = []

            # 从响应中提取推文信息
            if hasattr(response, 'output_text') and response.output_text:
                content = response.output_text
                logger.info(f"推文搜索响应: {content[:200]}...")

                # 简单解析推文内容（实际应该用更复杂的解析）
                # 这里假设AI返回的是格式化的文本

                # 尝试提取URL（推文链接）
                url_pattern = r'https?://[^\s\)]+'
                urls = re.findall(url_pattern, content)

                for idx, url in enumerate(urls[:max_results], 1):
                    post = {
                        'title': f"推文讨论 {idx}",
                        'url': url,
                        'summary': content[:200],
                        '_search_type': 'x',
                        '_has_images': enable_image_understanding,
                        '_collected_at': datetime.now().isoformat()
                    }
                    posts.append(post)

            logger.success(f"[X Search] 采集到{len(posts)}条推文")
            return posts

        except Exception as e:
            logger.error(f"[X Search] 搜索失败: {e}")
            return []

    def collect_with_fallback(
        self,
        query: str,
        target_count: int = 10,
        enable_x_images: bool = True
    ) -> Dict[str, Any]:
        """
        采集策略：Web Search优先，X Search作为备选

        Args:
            query: 搜索关键词
            target_count: 目标文章数
            enable_x_images: 是否启用X的图片理解

        Returns:
            包含文章和统计的字典
        """
        logger.info(f"[智能采集] 开始采集: {query}")
        logger.info(f"  目标数量: {target_count}篇")
        logger.info(f"  策略: Web Search优先，X Search备选")

        start_time = datetime.now()

        # 步骤1: 优先使用Web Search
        logger.info(f"[步骤1] 使用Web Search采集")
        web_articles = self.collect_articles_from_web(
            query=query,
            max_results=target_count
        )

        all_articles = web_articles.copy()
        used_x_search = False

        # 步骤2: 如果Web Search结果不足，使用X Search补充
        if len(web_articles) < target_count:
            needed = target_count - len(web_articles)
            logger.info(f"[步骤2] Web Search仅获得{len(web_articles)}篇，不足{target_count}篇")
            logger.info(f"[步骤2] 启用X Search补充{needed}条")

            x_posts = self.collect_posts_from_x(
                query=query,
                max_results=needed,
                enable_image_understanding=enable_x_images
            )

            # 将X推文转换为文章格式
            for post in x_posts:
                post['content_type'] = 'social_post'
                post['is_fallback'] = True
                all_articles.append(post)

            used_x_search = True
            logger.success(f"[步骤2] X Search补充了{len(x_posts)}条")
        else:
            logger.success(f"[步骤2] Web Search已满足需求，无需使用X Search")

        elapsed = (datetime.now() - start_time).total_seconds()

        # 统计
        web_count = len(web_articles)
        x_count = len(all_articles) - web_count
        image_count = sum(1 for a in all_articles if a.get('_has_images'))

        logger.success(f"[智能采集] 完成！")
        logger.info(f"  总耗时: {elapsed:.1f}秒")
        logger.info(f"  Web文章: {web_count}篇")
        logger.info(f"  X补充: {x_count}条" if used_x_search else f"  X补充: 未使用")
        logger.info(f"  包含图片: {image_count}条")

        return {
            'articles': all_articles[:target_count],  # 返回目标数量
            'stats': {
                'total_time': elapsed,
                'target_count': target_count,
                'actual_count': len(all_articles),
                'web_count': web_count,
                'x_count': x_count,
                'image_count': image_count,
                'used_x_search': used_x_search
            }
        }

    def collect_with_full_content(
        self,
        query: str,
        web_results: int = 3,
        x_results: int = 2
    ) -> List[Dict[str, Any]]:
        """
        采集并获取完整内容（包含爬虫）

        Args:
            query: 搜索关键词
            web_results: Web Search结果数
            x_results: X Search结果数

        Returns:
            完整内容列表
        """
        logger.info(f"[完整采集] 开始采集并爬取完整内容")

        # 步骤1: 搜索URL
        unified_result = self.collect_unified(
            query=query,
            web_results=web_results,
            x_results=x_results
        )

        # 步骤2: 爬取完整内容（这里可以调用现有的爬虫）
        # 暂时返回搜索结果
        all_items = []

        for article in unified_result['web_articles']:
            article['content_type'] = 'article'
            all_items.append(article)

        for post in unified_result['x_posts']:
            post['content_type'] = 'social_post'
            all_items.append(post)

        logger.success(f"[完整采集] 获取到{len(all_items)}条内容")
        return all_items


# 全局实例
_xai_unified_collector = None

def get_xai_unified_collector() -> XAIUnifiedCollector:
    """获取xAI统一采集器实例"""
    global _xai_unified_collector
    if _xai_unified_collector is None:
        _xai_unified_collector = XAIUnifiedCollector()
    return _xai_unified_collector
