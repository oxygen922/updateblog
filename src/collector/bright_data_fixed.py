"""
Bright Data客户端 - 修正版（基于成功的API测试）

正确的API调用方式：
- 端点：https://api.brightdata.com/request
- 参数：zone, url, format
- 认证：Bearer token
"""
import requests
import json
import re
from typing import Dict, Any, Optional
from datetime import datetime

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class BrightDataClientFixed:
    """修正后的Bright Data客户端"""

    def __init__(self, api_key: str = None):
        """
        初始化Bright Data客户端

        Args:
            api_key: Bright Data API Key
        """
        self.api_key = api_key or "69d28b06-c97e-4075-9534-4082fe7501fd"
        self.base_url = "https://api.brightdata.com/request"
        self.default_zone = "web_unlocker1"

        logger.info(f"Bright Data客户端初始化完成 (API Key: {self.api_key[:20]}...)")

    def fetch_article(
        self,
        url: str,
        zone: str = None,
        format_type: str = "raw"
    ) -> Optional[Dict[str, Any]]:
        """
        采集单篇文章

        Args:
            url: 目标URL
            zone: Zone名称（默认web_unlocker1）
            format_type: 返回格式（raw, json等）

        Returns:
            文章数据字典，失败返回None
        """
        try:
            logger.info(f"开始Bright Data采集: {url}")

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "zone": zone or self.default_zone,
                "url": url,
                "format": format_type
            }

            logger.debug(f"请求参数: zone={data['zone']}, format={data['format']}")

            response = requests.post(
                self.base_url,
                json=data,
                headers=headers,
                timeout=60
            )

            if response.status_code == 200:
                logger.success(f"Bright Data采集成功: {url[:50]}...")
                return self._parse_response(response, url)
            else:
                logger.error(f"Bright Data API错误: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            logger.error(f"Bright Data采集失败: {url}, 错误: {e}")
            return None

    def fetch_raw_html(
        self,
        url: str,
        zone: str = None
    ) -> Optional[str]:
        """
        获取原始HTML（不清理）

        Args:
            url: 目标URL
            zone: Zone名称

        Returns:
            原始HTML字符串，失败返回None
        """
        try:
            logger.info(f"获取原始HTML: {url}")

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "zone": zone or self.default_zone,
                "url": url,
                "format": "raw"
            }

            response = requests.post(
                self.base_url,
                json=data,
                headers=headers,
                timeout=60
            )

            if response.status_code == 200:
                html = response.text
                logger.success(f"成功获取原始HTML: {len(html)} 字符")
                return html
            else:
                logger.error(f"Bright Data API错误: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"获取原始HTML失败: {e}")
            return None
            logger.error(f"Bright Data采集失败: {url}, 错误: {e}")
            return None

    def fetch_articles(
        self,
        urls: list,
        zone: str = None
    ) -> Dict[str, Any]:
        """
        批量采集文章

        Args:
            urls: URL列表
            zone: Zone名称

        Returns:
            采集结果字典
        """
        results = {
            "success": [],
            "failed": [],
            "total": len(urls)
        }

        for url in urls:
            try:
                article = self.fetch_article(url, zone)
                if article:
                    results["success"].append(article)
                else:
                    results["failed"].append(url)
            except Exception as e:
                logger.error(f"采集异常: {url}, 错误: {e}")
                results["failed"].append(url)

        logger.info(f"批量采集完成: 成功 {len(results['success'])}/{results['total']}")
        return results

    def _parse_response(self, response, url: str) -> Dict[str, Any]:
        """
        解析Bright Data响应

        Args:
            response: 响应对象
            url: 原始URL

        Returns:
            文章数据字典
        """
        try:
            content = response.text

            # 尝试解析为JSON
            try:
                result = json.loads(content)
                # 根据实际API响应格式解析
                if isinstance(result, dict):
                    return self._parse_json_response(result, url)
                else:
                    # 不是预期的JSON格式
                    return self._parse_html_response(content, url)
            except json.JSONDecodeError:
                # 不是JSON，当作HTML处理
                return self._parse_html_response(content, url)

        except Exception as e:
            logger.warning(f"响应解析失败: {e}")
            # 返回原始内容
            return {
                "url": url,
                "content": response.text,
                "title": "",
                "images": [],
                "_collector": "BrightData",
                "_raw": True
            }

    def _parse_json_response(self, result: Dict, url: str) -> Dict[str, Any]:
        """解析JSON格式响应"""
        # 根据实际API响应格式进行解析
        title = result.get("title", "")
        content = result.get("content", result.get("mainText", ""))

        # 提取图片
        images = []
        if "images" in result:
            images = result["images"]
        else:
            # 从HTML内容中提取图片
            if content:
                images = self._extract_images_from_html(content)

        return {
            "url": url,
            "title": title or self._extract_title_from_html(content),
            "content": content,
            "description": content[:200] if len(content) > 200 else content,
            "images": images,
            "date": datetime.now().isoformat(),
            "_collector": "BrightData",
            "_response_type": "json"
        }

    def _parse_html_response(self, html_content: str, url: str) -> Dict[str, Any]:
        """解析HTML格式响应"""
        # 提取标题
        title = self._extract_title_from_html(html_content)

        # 提取图片
        images = self._extract_images_from_html(html_content)

        # 清理HTML标签（可选）
        clean_content = self._clean_html(html_content)

        return {
            "url": url,
            "title": title,
            "content": clean_content,
            "description": clean_content[:200] if len(clean_content) > 200 else clean_content,
            "images": images,
            "date": datetime.now().isoformat(),
            "_collector": "BrightData",
            "_response_type": "html"
        }

    def _extract_title_from_html(self, html: str) -> str:
        """从HTML中提取标题"""
        # 尝试提取<title>标签
        title_match = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
        if title_match:
            return title_match.group(1).strip()

        # 尝试提取<h1>标签
        h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.IGNORECASE)
        if h1_match:
            return h1_match.group(1).strip()

        return "Untitled"

    def _extract_images_from_html(self, html: str) -> list:
        """从HTML中提取图片链接"""
        images = []

        # 提取<img>标签的src属性
        img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
        for match in re.finditer(img_pattern, html, re.IGNORECASE):
            img_url = match[1]
            if img_url and img_url not in images:
                images.append(img_url)

        return images

    def _clean_html(self, html: str) -> str:
        """清理HTML标签，保留文本内容"""
        try:
            # 移除script和style标签
            html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<nav[^>]*>.*?</nav>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<header[^>]*>.*?</header>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<footer[^>]*>.*?</footer>', '', html, flags=re.DOTALL | re.IGNORECASE)

            # 提取主要内容区域
            # 尝试提取article标签
            article_match = re.search(r'<article[^>]*>(.*?)</article>', html, re.DOTALL | re.IGNORECASE)
            if article_match:
                html = article_match.group(1)

            # 或者提取main标签
            main_match = re.search(r'<main[^>]*>(.*?)</main>', html, re.DOTALL | re.IGNORECASE)
            if main_match:
                html = main_match.group(1)

            # 移除所有HTML标签，但保留换行
            html = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
            html = re.sub(r'</p>', '\n\n', html, flags=re.IGNORECASE)
            html = re.sub(r'</div>', '\n', html, flags=re.IGNORECASE)
            html = re.sub(r'<[^>]+>', '', html)

            # 清理多余的空白
            html = re.sub(r'\n\s*\n\s*\n', '\n\n', html)
            html = re.sub(r' +', ' ', html)

            # 只返回前5000个字符（避免过长）
            content = html.strip()[:5000]

            return content if content else "无法提取内容"

        except Exception as e:
            logger.warning(f"HTML清理失败: {e}")
            return html[:1000] if len(html) > 1000 else html  # 返回部分原文

    def fetch_raw_html(
        self,
        url: str,
        zone: str = None
    ) -> Optional[str]:
        """
        获取原始HTML（不清理，保留所有标签）

        用于从首页提取链接等场景

        Args:
            url: 目标URL
            zone: Zone名称

        Returns:
            原始HTML字符串，失败返回None
        """
        try:
            logger.info(f"获取原始HTML: {url}")

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "zone": zone or self.default_zone,
                "url": url,
                "format": "raw"
            }

            response = requests.post(
                self.base_url,
                json=data,
                headers=headers,
                timeout=60
            )

            if response.status_code == 200:
                html = response.text
                logger.success(f"成功获取原始HTML: {len(html)} 字符")
                return html
            else:
                logger.error(f"Bright Data API错误: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"获取原始HTML失败: {e}")
            return None

    def health_check(self) -> bool:
        """健康检查"""
        try:
            # 使用官方测试URL
            test_url = "https://geo.brdtest.com/welcome.txt?product=unlocker&method=api"

            result = self.fetch_article(test_url)

            return result is not None

        except Exception as e:
            logger.warning(f"健康检查失败: {e}")
            return False


# 便捷函数
def create_bright_data_client(api_key: str = None) -> BrightDataClientFixed:
    """创建Bright Data客户端"""
    return BrightDataClientFixed(api_key)
