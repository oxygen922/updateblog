"""
Crawl API客户端 - 批量抓取文章

Bright Data Crawl API文档：
https://docs.brightdata.com/api-reference/rest-api/scraper/asynchronous-requests
"""
import time
import requests
from typing import List, Dict, Any, Optional
from ..utils.logger import get_logger

logger = get_logger()


class CrawlAPIClient:
    """Crawl API客户端 - 批量抓取文章"""

    def __init__(self, api_key: str = None, dataset_id: str = None):
        """
        初始化Crawl API客户端

        Args:
            api_key: Bright Data API Key
            dataset_id: Dataset ID（如 gd_m6gjtfmeh43we6cqc）
        """
        # 优先使用传入的参数，其次从环境变量读取
        if not api_key or not dataset_id:
            import os
            from dotenv import load_dotenv
            load_dotenv()

            api_key = api_key or os.getenv('BRIGHT_DATA_API_KEY')
            dataset_id = dataset_id or os.getenv('BRIGHT_DATA_DATASET_ID')

        self.api_key = api_key
        self.dataset_id = dataset_id

        if not self.api_key or not self.dataset_id:
            logger.warning("Bright Data API Key或Dataset ID未配置")

        self.base_url = "https://api.brightdata.com/datasets/v3"

        logger.info("Crawl API客户端初始化完成")

    def trigger_crawl_job(
        self,
        urls: List[str],
        output_format: str = "markdown",
        include_errors: bool = False
    ) -> Optional[str]:
        """
        触发批量抓取任务

        Args:
            urls: 待抓取的URL列表
            output_format: 输出格式（markdown, html, ld_json）
            include_errors: 是否包含错误日志

        Returns:
            snapshot_id（用于后续查询结果）
        """
        try:
            if not self.api_key or not self.dataset_id:
                logger.error("缺少API Key或Dataset ID")
                return None

            logger.info(f"触发Crawl API任务：{len(urls)}个URL")

            # 构建请求数据
            request_data = [{"url": url} for url in urls]

            # 构建URL参数
            params = {
                "dataset_id": self.dataset_id,
                "include_errors": str(include_errors).lower(),
                "custom_output_fields": output_format
            }

            # 发送请求
            response = requests.post(
                f"{self.base_url}/trigger",
                params=params,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json=request_data,
                timeout=30
            )

            if response.status_code != 200:
                logger.error(f"Crawl API请求失败: HTTP {response.status_code}")
                logger.error(f"响应内容: {response.text}")
                return None

            # 解析响应
            result = response.json()
            snapshot_id = result.get('snapshot_id')

            if snapshot_id:
                logger.success(f"Crawl任务已触发: snapshot_id={snapshot_id}")
                return snapshot_id
            else:
                logger.error("响应中没有snapshot_id")
                return None

        except Exception as e:
            logger.error(f"触发Crawl任务失败: {e}")
            return None

    def get_crawl_results(
        self,
        snapshot_id: str,
        wait_for_completion: bool = True,
        max_wait_seconds: int = 300,
        poll_interval: int = 10
    ) -> List[Dict[str, Any]]:
        """
        获取抓取结果

        Args:
            snapshot_id: 快照ID
            wait_for_completion: 是否等待任务完成
            max_wait_seconds: 最长等待时间（秒）
            poll_interval: 轮询间隔（秒）

        Returns:
            抓取结果列表
        """
        try:
            logger.info(f"获取Crawl结果: snapshot_id={snapshot_id}")

            if wait_for_completion:
                # 等待任务完成
                results = self._poll_until_complete(
                    snapshot_id,
                    max_wait_seconds,
                    poll_interval
                )
            else:
                # 直接获取结果
                results = self._fetch_results(snapshot_id)

            logger.success(f"获取到{len(results)}条结果")
            return results

        except Exception as e:
            logger.error(f"获取Crawl结果失败: {e}")
            return []

    def _poll_until_complete(
        self,
        snapshot_id: str,
        max_wait_seconds: int,
        poll_interval: int
    ) -> List[Dict[str, Any]]:
        """轮询直到任务完成"""
        start_time = time.time()

        while True:
            elapsed = time.time() - start_time

            if elapsed > max_wait_seconds:
                logger.error(f"等待超时: {elapsed}秒")
                return []

            logger.debug(f"轮询进度: {elapsed:.0f}秒")

            # 检查状态
            status = self._get_status(snapshot_id)

            if status == "completed":
                logger.success("任务已完成")
                return self._fetch_results(snapshot_id)
            elif status == "failed":
                logger.error("任务失败")
                return []
            elif status in ["running", "pending"]:
                logger.debug(f"任务状态: {status}，继续等待...")
                time.sleep(poll_interval)
            else:
                logger.warning(f"未知状态: {status}")
                time.sleep(poll_interval)

    def _get_status(self, snapshot_id: str) -> str:
        """获取任务状态"""
        try:
            response = requests.get(
                f"{self.base_url}/status/{snapshot_id}",
                headers={
                    "Authorization": f"Bearer {self.api_key}"
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                return data.get('status', 'unknown')
            else:
                return 'unknown'

        except Exception as e:
            logger.debug(f"获取状态失败: {e}")
            return 'unknown'

    def _fetch_results(self, snapshot_id: str) -> List[Dict[str, Any]]:
        """获取结果数据"""
        try:
            response = requests.get(
                f"{self.base_url}/download/{snapshot_id}",
                headers={
                    "Authorization": f"Bearer {self.api_key}"
                },
                timeout=30
            )

            if response.status_code == 200:
                # 假设返回JSON格式
                data = response.json()

                # 根据实际返回格式解析
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict) and 'results' in data:
                    return data['results']
                else:
                    logger.warning(f"未知返回格式: {type(data)}")
                    return []
            else:
                logger.error(f"下载失败: HTTP {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"获取结果失败: {e}")
            return []

    def batch_crawl_articles(
        self,
        urls: List[str],
        output_format: str = "markdown",
        max_wait_seconds: int = 300
    ) -> List[Dict[str, Any]]:
        """
        一站式：批量抓取文章

        Args:
            urls: 待抓取的URL列表
            output_format: 输出格式
            max_wait_seconds: 最长等待时间

        Returns:
            抓取结果列表
        """
        try:
            logger.info(f"开始批量抓取: {len(urls)}个URL")

            # 步骤1: 触发任务
            snapshot_id = self.trigger_crawl_job(urls, output_format)
            if not snapshot_id:
                logger.error("触发任务失败")
                return []

            # 步骤2: 等待并获取结果
            results = self.get_crawl_results(
                snapshot_id,
                wait_for_completion=True,
                max_wait_seconds=max_wait_seconds
            )

            # 步骤3: 解析结果
            articles = self._parse_crawl_results(results)

            logger.success(f"批量抓取完成: {len(articles)}篇文章")
            return articles

        except Exception as e:
            logger.error(f"批量抓取失败: {e}")
            return []

    def _parse_crawl_results(self, results: List[Dict]) -> List[Dict[str, Any]]:
        """解析Crawl API返回的结果"""
        articles = []

        for result in results:
            try:
                # 根据实际返回格式解析
                article = {
                    'url': result.get('url', ''),
                    'title': result.get('title', ''),
                    'content': result.get('content', result.get('markdown', result.get('html', ''))),
                    'published_date': result.get('date', result.get('published_date', '')),
                    '_collector': 'Crawl_API',
                    '_snapshot_id': result.get('snapshot_id', '')
                }

                if article['url'] and article['content']:
                    articles.append(article)

            except Exception as e:
                logger.warning(f"解析结果失败: {e}")
                continue

        return articles


# 全局实例
_crawl_api_client = None

def get_crawl_api_client() -> CrawlAPIClient:
    """获取Crawl API客户端实例"""
    global _crawl_api_client
    if _crawl_api_client is None:
        _crawl_api_client = CrawlAPIClient()
    return _crawl_api_client
