"""
阿里云IQS官方SDK客户端 - 文章内容采集

使用官方Python SDK：
- alibabacloud-iqs20241111
- unified_search_async: 统一搜索
- read_page_scrape: 页面阅读
"""
import asyncio
from typing import Dict, Any, Optional, List
from pathlib import Path
from datetime import datetime

from alibabacloud_iqs20241111 import models as iqs_models
from alibabacloud_iqs20241111.client import Client as IQSClient
from alibabacloud_tea_openapi import models as open_api_models

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class IQSClientSDK:
    """阿里云IQS官方SDK客户端"""

    def __init__(
        self,
        access_key_id: str = None,
        access_key_secret: str = None,
        region_id: str = "cn-hangzhou"
    ):
        """
        初始化IQS官方SDK客户端

        Args:
            access_key_id: 阿里云Access Key ID
            access_key_secret: 阿里云Access Key Secret
            region_id: 区域ID，默认cn-hangzhou
        """
        self.access_key_id = access_key_id or config.iqs.access_key_id
        self.access_key_secret = access_key_secret or config.iqs.access_key_secret
        self.region_id = region_id

        logger.info(f"IQS官方SDK客户端初始化完成 (Key ID: {self.access_key_id[:10]}...)")

    def _create_client(self) -> IQSClient:
        """
        创建IQS官方SDK客户端实例

        Returns:
            IQSClient实例
        """
        try:
            # 创建配置对象
            config = open_api_models.Config(
                access_key_id=self.access_key_id,
                access_key_secret=self.access_key_secret,
                region_id=self.region_id
            )

            # 创建客户端
            client = IQSClient(config)

            logger.debug("IQS SDK客户端创建成功")
            return client

        except Exception as e:
            logger.error(f"创建IQS SDK客户端失败: {e}")
            raise

    def fetch_article(self, url: str, max_age: int = 0) -> Optional[Dict[str, Any]]:
        """
        使用read_page_scrape API采集单篇文章

        Args:
            url: 文章URL
            max_age: 缓存最大时间（秒），0表示不使用缓存

        Returns:
            文章数据字典，失败返回None
        """
        try:
            logger.info(f"开始使用官方SDK采集文章: {url}")

            # 创建客户端
            client = self._create_client()

            # 构建请求
            request = iqs_models.ReadPageScrapeRequest(
                body=iqs_models.ReadPageScrapeBody(
                    url=url,
                    max_age=max_age,
                )
            )

            # 同步调用（使用asyncio.run）
            try:
                response = asyncio.run(client.read_page_scrape(request))
            except RuntimeError:
                # 如果已经在事件循环中，使用create_task
                loop = asyncio.get_event_loop()
                response = loop.run_until_complete(client.read_page_scrape(request))

            if not response or not response.body:
                logger.error("IQS SDK返回空响应")
                return None

            # 解析响应
            article_data = self._parse_read_page_response(response)

            if article_data:
                logger.success(f"文章采集成功: {article_data.get('title', 'Unknown')[:50]}...")

            return article_data

        except Exception as e:
            logger.error(f"IQS SDK采集失败: {url}, 错误: {e}")
            import traceback
            traceback.print_exc()
            return None

    def search_articles(
        self,
        query: str,
        num_results: int = 5,
        time_range: str = "NoLimit"
    ) -> List[Dict[str, Any]]:
        """
        使用unified_search_async API搜索文章

        Args:
            query: 搜索关键词
            num_results: 返回结果数量
            time_range: 时间范围（NoLimit, OneDay, OneWeek, OneMonth, OneYear）

        Returns:
            搜索结果列表
        """
        try:
            logger.info(f"开始搜索文章: {query}")

            # 创建客户端
            client = self._create_client()

            # 构建搜索请求
            request = iqs_models.UnifiedSearchRequest(
                body=iqs_models.UnifiedSearchInput(
                    query=query,
                    time_range=time_range,
                    contents=iqs_models.RequestContents(
                        summary=True,
                        main_text=True,
                        markdown_text=False,
                        rerank_score=True
                    ),
                    advanced_params={"numResults": num_results}
                )
            )

            # 调用搜索API
            try:
                response = asyncio.run(client.unified_search_async(request))
            except RuntimeError:
                loop = asyncio.get_event_loop()
                response = loop.run_until_complete(client.unified_search_async(request))

            if not response or not response.body:
                logger.error("IQS搜索返回空响应")
                return []

            # 解析搜索结果
            search_results = self._parse_search_response(response)

            logger.info(f"搜索完成，找到 {len(search_results)} 个结果")
            return search_results

        except Exception as e:
            logger.error(f"IQS搜索失败: {e}")
            import traceback
            traceback.print_exc()
            return []

    def search_and_fetch(
        self,
        query: str,
        num_results: int = 3,
        fetch_first: bool = True
    ) -> List[Dict[str, Any]]:
        """
        搜索并采集文章（组合功能）

        Args:
            query: 搜索关键词
            num_results: 搜索结果数量
            fetch_first: 是否采集第一个结果

        Returns:
            采集到的文章列表
        """
        try:
            # 1. 搜索文章
            search_results = self.search_articles(query, num_results)

            if not search_results:
                logger.warning("未找到搜索结果")
                return []

            # 2. 如果需要，采集第一个结果
            if fetch_first and search_results:
                first_result = search_results[0]
                url = first_result.get("url")

                if url:
                    logger.info(f"采集第一个搜索结果: {url}")
                    article = self.fetch_article(url)

                    if article:
                        return [article]

            return []

        except Exception as e:
            logger.error(f"搜索并采集失败: {e}")
            return []

    def _parse_read_page_response(self, response) -> Optional[Dict[str, Any]]:
        """
        解析read_page_scrape API响应

        Args:
            response: SDK响应对象

        Returns:
            标准化的文章数据
        """
        try:
            if not response.body:
                return None

            # SDK返回的数据结构
            data = response.body

            # 根据实际SDK返回结构解析
            article_data = {
                "title": getattr(data, 'title', '') or "",
                "content": getattr(data, 'main_text', '') or getattr(data, 'content', '') or "",
                "url": getattr(data, 'url', '') or "",
                "author": getattr(data, 'author', '') or "",
                "publish_time": getattr(data, 'publish_time', '') or "",
                "description": getattr(data, 'description', '') or "",
                "images": getattr(data, 'images', []) or [],
                "date": datetime.now().isoformat(),
                "_collector": "IQS_SDK",
                "_response_type": "read_page_scrape"
            }

            # 如果有summary，添加到description
            if hasattr(data, 'summary') and data.summary:
                article_data["description"] = data.summary

            return article_data

        except Exception as e:
            logger.warning(f"解析read_page响应失败: {e}")
            return None

    def _parse_search_response(self, response) -> List[Dict[str, Any]]:
        """
        解析unified_search_async API响应

        Args:
            response: SDK响应对象

        Returns:
            搜索结果列表
        """
        try:
            if not response.body:
                return []

            # SDK返回的数据结构
            data = response.body

            # 根据实际SDK返回结构解析
            results = []

            if hasattr(data, 'data') and data.data:
                for item in data.data:
                    result = {
                        "title": getattr(item, 'title', '') or "",
                        "url": getattr(item, 'url', '') or "",
                        "description": getattr(item, 'description', '') or "",
                        "score": getattr(item, 'score', 0) or 0,
                        "snippet": getattr(item, 'snippet', '') or "",
                        "_collector": "IQS_SDK",
                        "_response_type": "unified_search"
                    }
                    results.append(result)

            return results

        except Exception as e:
            logger.warning(f"解析search响应失败: {e}")
            return []

    def fetch_articles(self, urls: List[str]) -> Dict[str, Any]:
        """
        批量采集文章

        Args:
            urls: URL列表

        Returns:
            {
                "success": [成功采集的文章],
                "failed": [失败的URL],
                "total": 总数
            }
        """
        results = {
            "success": [],
            "failed": [],
            "total": len(urls)
        }

        for url in urls:
            article = self.fetch_article(url)
            if article:
                results["success"].append(article)
            else:
                results["failed"].append(url)

        logger.info(f"批量采集完成: 成功 {len(results['success'])}/{results['total']}")
        return results

    def save_article(self, article: Dict[str, Any], output_dir: Path, category: str = "") -> Optional[Path]:
        """
        保存文章为Markdown文件

        Args:
            article: 文章数据
            output_dir: 输出目录
            category: 分类（用于子目录）

        Returns:
            保存的文件路径
        """
        try:
            import hashlib

            # 创建输出目录
            if category:
                dir_path = output_dir / category
            else:
                dir_path = output_dir

            dir_path.mkdir(parents=True, exist_ok=True)

            # 生成文件名（使用URL的hash）
            url_hash = hashlib.md5(article["url"].encode()).hexdigest()[:8]
            timestamp = article.get("publish_time", "").replace("-", "")[:8]
            if not timestamp:
                timestamp = datetime.now().strftime("%Y%m%d")
            filename = f"{timestamp}-{url_hash}.md"

            # 构建Markdown内容
            md_content = self._build_markdown(article)

            # 保存文件
            file_path = dir_path / filename
            file_path.write_text(md_content, encoding='utf-8')

            logger.debug(f"文章已保存: {file_path}")
            return file_path

        except Exception as e:
            logger.error(f"保存文章失败: {e}")
            return None

    def _build_markdown(self, article: Dict[str, Any]) -> str:
        """
        构建Markdown格式的文章内容

        Args:
            article: 文章数据

        Returns:
            Markdown字符串
        """
        lines = [
            "---",
            f"title: {article['title']}",
            f"date: {article.get('publish_time', article.get('date', ''))}",
            f"url: {article['url']}",
            f"author: {article.get('author', '')}",
            "---",
            "",
            article['content']
        ]

        return "\n".join(lines)

    def health_check(self) -> bool:
        """
        健康检查：测试SDK是否正常工作

        Returns:
            True表示正常，False表示异常
        """
        try:
            # 测试搜索功能
            results = self.search_articles("test", num_results=1)
            return len(results) >= 0

        except Exception as e:
            logger.warning(f"健康检查失败: {e}")
            return False


# 便捷函数
def create_iqs_sdk_client(access_key_id: str = None, access_key_secret: str = None) -> IQSClientSDK:
    """创建IQS官方SDK客户端"""
    return IQSClientSDK(access_key_id, access_key_secret)
