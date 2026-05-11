"""
xAI Web Search客户端 - 快速实时搜索采集

使用xAI的Web Search功能快速获取相关文章URL和内容
"""
import os
from typing import List, Dict, Any, Optional
from openai import OpenAI
from ..utils.logger import get_logger

logger = get_logger()


class XAISearchClient:
    """xAI Web Search客户端"""

    def __init__(self, api_key: str = None):
        """
        初始化xAI客户端

        Args:
            api_key: xAI API Key
        """
        # 优先使用传入的api_key，其次从环境变量读取
        if not api_key:
            import os
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.getenv('XAI_API_KEY')

        self.api_key = api_key

        if not self.api_key:
            raise ValueError("xAI API Key未配置，请在.env文件中设置XAI_API_KEY")

        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://api.x.ai/v1",
        )

        logger.info("xAI Web Search客户端初始化完成")

    def search_articles(
        self,
        query: str,
        max_results: int = 10,
        enable_image_understanding: bool = False
    ) -> List[Dict[str, Any]]:
        """
        使用xAI Web Search搜索文章

        Args:
            query: 搜索查询
            max_results: 最大结果数
            enable_image_understanding: 是否启用图片理解

        Returns:
            文章列表（包含URL、标题、摘要）
        """
        try:
            logger.info(f"开始xAI Web Search: {query}")

            response = self.client.responses.create(
                model="grok-4.3",
                input=[
                    {
                        "role": "user",
                        "content": f"搜索以下主题的最新文章，返回{max_results}个相关结果：{query}\n\n请确保返回最新的文章（2026年的优先），每个结果包含：\n1. 标题\n2. URL\n3. 简短摘要\n\n请以结构化的方式返回，方便提取URL列表。"
                    }
                ],
                tools=[
                    {
                        "type": "web_search",
                        "enable_image_understanding": enable_image_understanding
                    }
                ],
            )

            # 提取搜索结果
            articles = []

            # 打印完整响应用于调试
            logger.info(f"响应ID: {response.id}")
            logger.info(f"响应状态: {response.status}")

            # 尝试多种方式获取内容
            content = None

            # 方法1: 使用output_text属性
            if hasattr(response, 'output_text') and response.output_text:
                content = response.output_text
                logger.info(f"从output_text获取内容")

            # 方法2: 使用text属性
            elif hasattr(response, 'text') and response.text:
                content = response.text
                logger.info(f"从text属性获取内容")

            # 方法3: 从output字段获取
            elif response.output:
                logger.info(f"Output类型: {type(response.output)}")
                if response.output and len(response.output) > 0:
                    first_output = response.output[0]
                    logger.info(f"First output类型: {type(first_output)}")
                    logger.info(f"First output内容: {first_output}")

                    if hasattr(first_output, 'content') and first_output.content:
                        if len(first_output.content) > 0:
                            content_item = first_output.content[0]
                            if hasattr(content_item, 'text'):
                                content = content_item.text
                                logger.info(f"从output[0].content[0].text获取内容")

            if content:
                logger.info(f"xAI响应内容: {content[:200]}...")
            else:
                logger.warning("未能获取响应内容")

            # 从citations提取URL和标题
            citations = None

            # 尝试获取citations
            if hasattr(response, 'citations'):
                citations = response.citations
                logger.info(f"从citations属性获取: {len(citations) if citations else 0}个")

            # 如果citations是None，尝试从output中提取
            if not citations and response.output:
                logger.info("尝试从output中提取citations...")
                for output_item in response.output:
                    if hasattr(output_item, 'citations') and output_item.citations:
                        citations = output_item.citations
                        break

            if citations:
                logger.success(f"获取到{len(citations)}个搜索结果")

                for citation in citations:
                    logger.info(f"处理citation: {citation}")

                    # citation可能是字典或对象
                    if isinstance(citation, dict):
                        title = citation.get('title', '')
                        url = citation.get('url', '')
                        text = citation.get('text', '')
                    else:
                        title = getattr(citation, 'title', '')
                        url = getattr(citation, 'url', '')
                        text = getattr(citation, 'text', '')

                    article = {
                        'title': title,
                        'url': url,
                        'summary': text,
                        '_collector': 'xAI_Web_Search'
                    }

                    # 只保留有效的URL
                    if article['url'] and article['title']:
                        articles.append(article)
                        logger.info(f"  - {article['title'][:60]}")
            else:
                logger.warning("未找到citations")

            # 如果没有从citations获取到结果，尝试解析文本内容
            if not articles and content:
                logger.info("尝试从文本内容中提取URL...")
                # 简单的正则表达式提取URL
                import re
                url_pattern = r'https?://[^\s\)]+'
                urls = re.findall(url_pattern, content)

                logger.info(f"从文本中提取到{len(urls)}个URL")

                for idx, url in enumerate(urls[:10], 1):
                    article = {
                        'title': f"搜索结果 {idx}",
                        'url': url,
                        'summary': content[:100],
                        '_collector': 'xAI_Web_Search_Extracted'
                    }
                    articles.append(article)

            logger.success(f"xAI Web Search完成: {len(articles)}篇文章")
            return articles

        except Exception as e:
            logger.error(f"xAI Web Search失败: {e}")
            return []

    def search_and_analyze(
        self,
        query: str,
        max_results: int = 10,
        analysis_prompt: str = None
    ) -> Dict[str, Any]:
        """
        搜索并分析文章

        Args:
            query: 搜索查询
            max_results: 最大结果数
            analysis_prompt: 分析提示词

        Returns:
            包含搜索结果和分析的字典
        """
        try:
            # 步骤1: 搜索文章
            articles = self.search_articles(query, max_results)

            if not articles:
                return {
                    'articles': [],
                    'analysis': '未找到相关文章'
                }

            # 步骤2: 分析文章（如果提供了分析提示词）
            analysis = None
            if analysis_prompt:
                # 构建文章列表文本
                articles_text = "\n\n".join([
                    f"{i+1}. {article['title']}\n   URL: {article['url']}\n   摘要: {article['summary']}"
                    for i, article in enumerate(articles[:5])
                ])

                full_prompt = f"""{analysis_prompt}

搜索到的文章：
{articles_text}

请分析这些文章的质量和相关性。"""

                analysis_response = self.client.chat.completions.create(
                    model="grok-4.3",
                    messages=[
                        {"role": "user", "content": full_prompt}
                    ]
                )

                analysis = analysis_response.choices[0].message.content

            return {
                'articles': articles,
                'analysis': analysis
            }

        except Exception as e:
            logger.error(f"搜索和分析失败: {e}")
            return {
                'articles': [],
                'analysis': f'错误: {e}'
            }


# 全局实例
_xai_client = None

def get_xai_client() -> XAISearchClient:
    """获取xAI客户端实例"""
    global _xai_client
    if _xai_client is None:
        _xai_client = XAISearchClient()
    return _xai_client
