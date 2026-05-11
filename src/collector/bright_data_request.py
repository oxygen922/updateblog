"""
Bright Data Request API - 单页面抓取

使用Web Unlocker代理抓取单个网页内容
"""
import requests
from typing import Dict, Any, Optional
from ..utils.logger import get_logger

logger = get_logger()


class BrightDataRequestClient:
    """Bright Data Request API客户端"""

    def __init__(self, api_key: str = None, zone: str = None, password: str = None):
        """
        初始化客户端

        Args:
            api_key: Bright Data API Key
            zone: Zone名称（如 web_unlocker1）
            password: Zone密码
        """
        # 优先使用传入的参数，其次从环境变量读取
        if not api_key or not zone:
            import os
            from dotenv import load_dotenv
            load_dotenv()

            api_key = api_key or os.getenv('BRIGHT_DATA_API_KEY')
            zone = zone or os.getenv('BRIGHT_DATA_ZONE', 'web_unlocker1')
            password = password or os.getenv('BRIGHT_DATA_ZONE_PASSWORD')

        self.api_key = api_key
        self.zone = zone
        self.password = password
        self.base_url = "https://api.brightdata.com/request"

        if not self.api_key:
            logger.warning("Bright Data API Key未配置")

        if self.password:
            logger.info(f"Bright Data Request客户端初始化完成（Zone: {zone}）")
        else:
            logger.warning("Bright Data Zone密码未配置")

    def fetch_url(
        self,
        url: str,
        format: str = "raw"
    ) -> Optional[str]:
        """
        抓取单个URL内容

        Args:
            url: 目标URL
            format: 返回格式（raw, json）

        Returns:
            页面内容字符串
        """
        try:
            logger.info(f"抓取URL: {url[:60]}")

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "zone": self.zone,
                "url": url,
                "format": format
            }

            response = requests.post(
                self.base_url,
                json=data,
                headers=headers,
                timeout=60
            )

            if response.status_code != 200:
                logger.error(f"Request API失败: HTTP {response.status_code}")
                logger.error(f"响应内容: {response.text}")
                return None

            content = response.text
            logger.success(f"抓取成功！内容长度: {len(content)}字符")

            return content

        except Exception as e:
            logger.error(f"抓取URL失败: {e}")
            return None

    def fetch_url_json(
        self,
        url: str
    ) -> Optional[Dict[str, Any]]:
        """
        抓取URL并返回JSON格式

        Args:
            url: 目标URL

        Returns:
            JSON数据字典
        """
        try:
            content = self.fetch_url(url, format="json")

            if content:
                import json
                return json.loads(content)

            return None

        except Exception as e:
            logger.error(f"抓取JSON失败: {e}")
            return None

    def extract_article_content(self, url: str) -> Optional[Dict[str, Any]]:
        """
        抓取URL并提取文章内容

        Args:
            url: 文章URL

        Returns:
            包含标题、内容、图片的字典
        """
        try:
            # 获取HTML内容
            html = self.fetch_url(url, format="raw")

            if not html:
                return None

            # 使用BeautifulSoup解析
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')

            # 提取标题
            title = ""
            if soup.find('h1'):
                title = soup.find('h1').get_text(strip=True)
            elif soup.find('title'):
                title = soup.find('title').get_text(strip=True)

            # 提取正文内容
            content_text = ""
            # 尝试常见的内容容器
            content_selectors = [
                'article',
                '[class*="content"]',
                '[class*="article"]',
                'main',
                '.post-content',
                '.entry-content'
            ]

            for selector in content_selectors:
                content_elem = soup.select_one(selector)
                if content_elem:
                    # 移除script和style标签
                    for script in content_elem(["script", "style"]):
                        script.decompose()
                    content_text = content_elem.get_text(separator='\n', strip=True)
                    if len(content_text) > 200:  # 至少200字符
                        break

            # 如果没找到内容容器，提取所有段落
            if not content_text or len(content_text) < 200:
                paragraphs = soup.find_all('p')
                content_text = '\n\n'.join([p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)])

            # 提取图片
            images = []
            for img in soup.find_all('img')[:10]:  # 最多10张图片
                img_url = img.get('src') or img.get('data-src')
                if img_url:
                    # 处理相对路径
                    if not img_url.startswith('http'):
                        from urllib.parse import urljoin
                        img_url = urljoin(url, img_url)
                    images.append(img_url)

            article_data = {
                'url': url,
                'title': title,
                'content': content_text[:10000],  # 限制10000字符
                'html': html,
                'images': images,
                'word_count': len(content_text.split())
            }

            logger.success(f"文章提取成功！标题: {title[:50]}")
            logger.info(f"  内容长度: {len(content_text)}字符")
            logger.info(f"  图片数量: {len(images)}张")

            return article_data

        except Exception as e:
            logger.error(f"提取文章内容失败: {e}")
            import traceback
            traceback.print_exc()
            return None


# 全局实例
_bright_data_request_client = None

def get_bright_data_request_client() -> BrightDataRequestClient:
    """获取Bright Data Request客户端实例"""
    global _bright_data_request_client
    if _bright_data_request_client is None:
        _bright_data_request_client = BrightDataRequestClient()
    return _bright_data_request_client
