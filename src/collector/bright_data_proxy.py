"""
使用Bright Data代理服务器直接抓取
"""
import requests
from typing import Dict, Any, Optional
from ..utils.logger import get_logger

logger = get_logger()


class BrightDataProxyClient:
    """Bright Data代理客户端"""

    def __init__(self, zone: str = None, password: str = None):
        """
        初始化代理客户端

        Args:
            zone: Zone名称
            password: Zone密码
        """
        # 读取环境变量
        import os
        from dotenv import load_dotenv
        load_dotenv()

        self.zone = zone or os.getenv('BRIGHT_DATA_ZONE', 'web_unlocker1')
        self.password = password or os.getenv('BRIGHT_DATA_ZONE_PASSWORD')

        # Bright Data代理配置
        self.proxy_host = "brd.superproxy.io"
        self.proxy_port = 22225
        self.proxy_username = f"brd-customer-hl_{self.zone}-{self.password}"
        self.proxy_password = self.password

        # 构建代理URL
        self.proxy_url = f"http://{self.proxy_username}:{self.proxy_password}@{self.proxy_host}:{self.proxy_port}"

        logger.info(f"Bright Data代理客户端初始化完成（Zone: {self.zone}）")

    def fetch_url(self, url: str, timeout: int = 30) -> Optional[str]:
        """
        通过代理抓取URL

        Args:
            url: 目标URL
            timeout: 超时时间（秒）

        Returns:
            页面内容
        """
        try:
            logger.info(f"通过代理抓取: {url[:60]}")

            proxies = {
                "http": self.proxy_url,
                "https": self.proxy_url
            }

            response = requests.get(
                url,
                proxies=proxies,
                timeout=timeout,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
            )

            if response.status_code != 200:
                logger.error(f"代理请求失败: HTTP {response.status_code}")
                return None

            content = response.text
            logger.success(f"抓取成功！内容长度: {len(content)}字符")

            return content

        except Exception as e:
            logger.error(f"代理抓取失败: {e}")
            return None

    def extract_article_content(self, url: str) -> Optional[Dict[str, Any]]:
        """
        抓取并提取文章内容

        Args:
            url: 文章URL

        Returns:
            文章数据字典
        """
        try:
            # 获取HTML
            html = self.fetch_url(url, timeout=30)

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

            # 提取正文
            content_text = ""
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
                    for script in content_elem(["script", "style"]):
                        script.decompose()
                    content_text = content_elem.get_text(separator='\n', strip=True)
                    if len(content_text) > 200:
                        break

            if not content_text or len(content_text) < 200:
                paragraphs = soup.find_all('p')
                content_text = '\n\n'.join([p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True)])

            # 提取图片
            images = []
            for img in soup.find_all('img')[:10]:
                img_url = img.get('src') or img.get('data-src')
                if img_url:
                    if not img_url.startswith('http'):
                        from urllib.parse import urljoin
                        img_url = urljoin(url, img_url)
                    images.append(img_url)

            article_data = {
                'url': url,
                'title': title,
                'content': content_text[:10000],
                'html': html,
                'images': images,
                'word_count': len(content_text.split())
            }

            logger.success(f"文章提取成功！标题: {title[:50]}")
            logger.info(f"  字数: {article_data['word_count']}")
            logger.info(f"  图片: {len(images)}张")

            return article_data

        except Exception as e:
            logger.error(f"提取文章失败: {e}")
            return None


# 全局实例
_bright_data_proxy_client = None

def get_bright_data_proxy_client() -> BrightDataProxyClient:
    """获取Bright Data代理客户端实例"""
    global _bright_data_proxy_client
    if _bright_data_proxy_client is None:
        _bright_data_proxy_client = BrightDataProxyClient()
    return _bright_data_proxy_client
