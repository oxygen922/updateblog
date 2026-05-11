"""
Bright Data API客户端 - 专业网页数据采集服务

Bright Data提供专业的网页数据采集服务，支持：
- Web Unlocker（绕过反爬虫）
- 多种输出格式（Markdown、HTML、JSON等）
- 高可靠性和稳定性
"""
import requests
import time
from typing import Dict, Any, Optional, List
from datetime import datetime

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class BrightDataClient:
    """Bright Data API客户端"""

    def __init__(
        self,
        api_key: str = None,
        zone: str = None,
        dataset_id: str = None
    ):
        """
        初始化Bright Data客户端

        Args:
            api_key: Bright Data API Key
            zone: Zone名称（如web_unlocker1）
            dataset_id: 数据集ID
        """
        self.api_key = api_key or config.bright_data.api_key
        self.zone = zone or config.bright_data.zone
        self.dataset_id = dataset_id or config.bright_data.dataset_id

        # API端点
        self.base_url = "https://api.brightdata.com"
        self.trigger_url = f"{self.base_url}/datasets/v3/trigger"
        self.status_url = f"{self.base_url}/datasets/v3/snapshot"

        # 验证配置
        if not self.api_key:
            raise ValueError("Bright Data API Key未配置")
        if not self.dataset_id:
            raise ValueError("Bright Data Dataset ID未配置")

        logger.info(f"Bright Data客户端初始化完成 (zone: {self.zone}, dataset: {self.dataset_id})")

    def fetch_article(
        self,
        url: str,
        output_format: str = "markdown",
        wait_timeout: int = 60
    ) -> Optional[Dict[str, Any]]:
        """
        采集单篇文章

        Args:
            url: 文章URL
            output_format: 输出格式 (markdown, html, ld_json, page_html)
            wait_timeout: 等待超时时间（秒）

        Returns:
            文章数据字典，失败返回None
        """
        try:
            logger.info(f"开始Bright Data采集: {url}")

            # 步骤1: 触发采集任务
            snapshot_id = self._trigger_crawl([url], output_format)
            if not snapshot_id:
                logger.error("触发采集任务失败")
                return None

            logger.info(f"采集任务已触发，snapshot_id: {snapshot_id}")

            # 步骤2: 等待采集完成
            result = self._wait_for_completion(snapshot_id, wait_timeout)
            if not result:
                logger.error("采集超时或失败")
                return None

            # 步骤3: 解析结果
            article_data = self._parse_result(result, url)
            logger.success(f"Bright Data采集成功: {article_data.get('title', 'Unknown')[:50]}")

            return article_data

        except Exception as e:
            logger.error(f"Bright Data采集失败: {url}, 错误: {e}")
            return None

    def fetch_articles(
        self,
        urls: List[str],
        output_format: str = "markdown",
        wait_timeout: int = 120
    ) -> Dict[str, Any]:
        """
        批量采集文章

        Args:
            urls: URL列表
            output_format: 输出格式
            wait_timeout: 等待超时时间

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

        try:
            logger.info(f"开始批量采集 {len(urls)} 个URL")

            # 触发批量采集
            snapshot_id = self._trigger_crawl(urls, output_format)
            if not snapshot_id:
                logger.error("触发批量采集失败")
                results["failed"] = urls
                return results

            # 等待完成
            crawl_result = self._wait_for_completion(snapshot_id, wait_timeout)
            if not crawl_result:
                logger.error("批量采集超时或失败")
                results["failed"] = urls
                return results

            # 解析批量结果
            if isinstance(crawl_result, list):
                for idx, result in enumerate(crawl_result):
                    if result and not result.get("error"):
                        try:
                            article_data = self._parse_result(result, urls[idx])
                            results["success"].append(article_data)
                        except Exception as e:
                            logger.warning(f"解析结果失败 ({urls[idx]}): {e}")
                            results["failed"].append(urls[idx])
                    else:
                        results["failed"].append(urls[idx])
            else:
                # 单个结果
                article_data = self._parse_result(crawl_result, urls[0])
                results["success"].append(article_data)

            logger.info(f"批量采集完成: 成功 {len(results['success'])}/{results['total']}")

        except Exception as e:
            logger.error(f"批量采集异常: {e}")
            results["failed"] = urls

        return results

    def _trigger_crawl(
        self,
        urls: List[str],
        output_format: str
    ) -> Optional[str]:
        """
        触发采集任务

        Args:
            urls: URL列表
            output_format: 输出格式

        Returns:
            snapshot_id，失败返回None
        """
        try:
            # 构建请求数据
            payload = [{"url": url} for url in urls]

            # 构建查询参数
            params = {
                "dataset_id": self.dataset_id,
                "include_errors": "true",
                "custom_output_fields": output_format
            }

            # 发送请求
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            logger.debug(f"触发采集任务: {len(urls)}个URL, 格式: {output_format}")

            response = requests.post(
                self.trigger_url,
                params=params,
                json=payload,
                headers=headers,
                timeout=30
            )

            if response.status_code not in [200, 201]:
                logger.error(f"Bright Data API错误: {response.status_code} - {response.text}")
                return None

            # 解析响应
            result = response.json()

            # Bright Data返回格式：{"snapshot_id": "..."}
            snapshot_id = result.get("snapshot_id")
            if not snapshot_id:
                # 可能有其他返回格式
                logger.warning(f"未找到snapshot_id，响应: {result}")
                # 尝试从其他字段获取
                snapshot_id = result.get("id") or result.get("task_id")

            if snapshot_id:
                logger.debug(f"采集任务触发成功，ID: {snapshot_id}")
                return snapshot_id
            else:
                logger.error(f"无法获取snapshot_id: {result}")
                return None

        except Exception as e:
            logger.error(f"触发采集任务异常: {e}")
            return None

    def _wait_for_completion(
        self,
        snapshot_id: str,
        timeout: int
    ) -> Optional[Dict[str, Any]]:
        """
        等待采集完成

        Args:
            snapshot_id: 快照ID
            timeout: 超时时间（秒）

        Returns:
            采集结果，失败返回None
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                # 查询状态
                result = self._get_snapshot_status(snapshot_id)

                if result:
                    # 检查状态
                    status = result.get("status", "").lower()

                    if status in ["completed", "success", "done"]:
                        logger.success(f"采集完成: {snapshot_id}")
                        return result
                    elif status in ["failed", "error"]:
                        logger.error(f"采集失败: {result.get('error', 'Unknown error')}")
                        return None
                    else:
                        # 还在处理中
                        logger.debug(f"采集状态: {status}, 继续等待...")
                        time.sleep(2)  # 等待2秒后重试
                else:
                    logger.warning("获取状态失败，重试...")
                    time.sleep(2)

            except Exception as e:
                logger.warning(f"检查状态异常: {e}, 继续等待...")
                time.sleep(2)

        logger.error(f"采集超时 ({timeout}秒)")
        return None

    def _get_snapshot_status(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        """
        获取快照状态

        Args:
            snapshot_id: 快照ID

        Returns:
            状态信息，失败返回None
        """
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }

            # 构建状态查询URL
            url = f"{self.status_url}/{snapshot_id}"

            response = requests.get(
                url,
                headers=headers,
                timeout=10
            )

            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(f"获取状态失败: {response.status_code}")
                return None

        except Exception as e:
            logger.warning(f"获取状态异常: {e}")
            return None

    def _parse_result(
        self,
        result: Dict[str, Any],
        url: str
    ) -> Dict[str, Any]:
        """
        解析采集结果

        Args:
            result: Bright Data返回的结果
            url: 原始URL

        Returns:
            标准化的文章数据
        """
        # 根据不同的输出格式解析
        if "markdown" in result:
            content = result["markdown"]
        elif "html" in result:
            content = result["html"]
        elif "page_html" in result:
            content = result["page_html"]
        else:
            content = str(result)

        # 提取标题
        title = result.get("title", "")
        if not title and "markdown" in result:
            # 从Markdown中提取标题
            lines = result["markdown"].split("\n")
            for line in lines:
                line = line.strip()
                if line.startswith("#"):
                    title = line.lstrip("#").strip()
                    break

        # 提取图片
        images = []
        if "images" in result:
            images = result["images"]
        else:
            # 从内容中提取图片链接
            import re
            img_pattern = r'!\[.*?\]\((.*?)\)|<img[^>]+src=["\']([^"\']+)["\']'
            images = re.findall(img_pattern, content)
            images = [img[0] if img[0] else img[1] for img in images]

        # 构建标准数据结构
        article_data = {
            "url": url,
            "title": title or "Untitled",
            "content": content,
            "description": result.get("description", "")[:200],
            "images": images,
            "date": datetime.now().isoformat(),
            "authors": result.get("authors", []),
            "tags": result.get("tags", []),
            "meta": {
                "collector": "bright_data",
                "zone": self.zone,
                "dataset_id": self.dataset_id,
                "raw_data": result
            }
        }

        return article_data

    def health_check(self) -> bool:
        """
        健康检查

        Returns:
            是否可用
        """
        try:
            # 尝试触发一个简单的测试任务
            test_url = "https://example.com"
            snapshot_id = self._trigger_crawl([test_url], "markdown")

            if snapshot_id:
                logger.info("Bright Data健康检查通过")
                return True
            else:
                logger.warning("Bright Data健康检查失败：无法获取snapshot_id")
                return False

        except Exception as e:
            logger.error(f"Bright Data健康检查异常: {e}")
            return False
