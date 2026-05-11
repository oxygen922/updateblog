"""
Sitemap文章提取器 - 从网站sitemap.xml提取文章URL

优势：
- sitemap.xml包含网站所有文章URL
- 比首页更可靠、更完整
- 不需要JavaScript渲染
- 支持sitemap索引（递归下载子sitemap）
"""
import re
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
from datetime import datetime
import requests

from .bright_data_fixed import BrightDataClientFixed
from ..utils.logger import get_logger

logger = get_logger()


class SitemapExtractor:
    """Sitemap文章提取器"""

    def __init__(self):
        self.bright_data = BrightDataClientFixed()

        logger.info("Sitemap提取器初始化完成")

    def get_sitemap_url(self, main_url: str) -> str:
        """
        推导sitemap URL

        Args:
            main_url: 网站主URL

        Returns:
            sitemap.xml URL
        """
        # 常见sitemap位置
        possible_sitemaps = [
            "/sitemap.xml",
            "/sitemap_index.xml",
            "/post-sitemap.xml",
            "/news-sitemap.xml",
            "/article-sitemap.xml",
        ]

        for sitemap_path in possible_sitemaps:
            sitemap_url = urljoin(main_url, sitemap_path)
            logger.debug(f"尝试sitemap: {sitemap_url}")
            return sitemap_url

        # 默认返回sitemap.xml
        return urljoin(main_url, "/sitemap.xml")

    def fetch_sitemap(self, main_url: str) -> Optional[str]:
        """
        获取sitemap.xml内容（直接请求，不依赖Bright Data）

        Args:
            main_url: 网站主URL

        Returns:
            sitemap XML内容
        """
        try:
            # 推导sitemap URL
            sitemap_url = self.get_sitemap_url(main_url)

            logger.info(f"获取sitemap: {sitemap_url}")

            # 直接用requests获取（Bright Data对sitemap支持不好）
            response = requests.get(
                sitemap_url,
                timeout=15,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )

            if response.status_code == 200 and response.text:
                logger.success(f"成功获取sitemap: {len(response.text)} 字符")
                return response.text
            else:
                logger.error(f"获取sitemap失败: HTTP {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"获取sitemap异常: {e}")
            return None

    def is_sitemap_index(self, sitemap_xml: str) -> bool:
        """
        判断是否是sitemap索引

        Args:
            sitemap_xml: sitemap XML内容

        Returns:
            True表示是sitemap索引
        """
        try:
            root = ET.fromstring(sitemap_xml)
            namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

            # 检查是否有sitemap子元素
            sitemaps = root.findall('.//ns:sitemap', namespaces)
            return len(sitemaps) > 0

        except:
            return False

    def fetch_child_sitemaps(self, sitemap_xml: str, max_children: int = 5) -> List[str]:
        """
        从sitemap索引获取子sitemap URL

        Args:
            sitemap_xml: sitemap索引XML内容
            max_children: 最多获取多少个子sitemap

        Returns:
            子sitemap URL列表
        """
        try:
            root = ET.fromstring(sitemap_xml)
            namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

            child_urls = []
            for sitemap_elem in root.findall('.//ns:sitemap', namespaces):
                loc_elem = sitemap_elem.find('ns:loc', namespaces)
                if loc_elem is not None and loc_elem.text:
                    child_urls.append(loc_elem.text)

                if len(child_urls) >= max_children:
                    break

            logger.info(f"发现{len(child_urls)}个子sitemap")
            return child_urls

        except Exception as e:
            logger.error(f"解析子sitemap失败: {e}")
            return []

    def fetch_all_sitemaps(self, main_url: str, max_children: int = 5) -> List[str]:
        """
        递归获取所有sitemap内容（包括子sitemap）

        Args:
            main_url: 网站主URL
            max_children: 最多获取多少个子sitemap

        Returns:
            所有sitemap的XML内容列表
        """
        try:
            # 1. 获取主sitemap
            main_sitemap = self.fetch_sitemap(main_url)
            if not main_sitemap:
                return []

            sitemaps_content = [main_sitemap]

            # 2. 检查是否是sitemap索引
            if self.is_sitemap_index(main_sitemap):
                logger.info("这是sitemap索引，开始获取子sitemap...")

                # 3. 获取子sitemap URL
                child_urls = self.fetch_child_sitemaps(main_sitemap, max_children)

                # 4. 下载子sitemap内容
                for i, child_url in enumerate(child_urls, 1):
                    logger.info(f"[{i}/{len(child_urls)}] 下载子sitemap: {child_url[:70]}")

                    try:
                        response = requests.get(
                            child_url,
                            timeout=15,
                            headers={
                                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                            }
                        )

                        if response.status_code == 200 and response.text:
                            sitemaps_content.append(response.text)
                            logger.success(f"  成功: {len(response.text)} 字符")
                        else:
                            logger.warning(f"  失败: HTTP {response.status_code}")

                    except Exception as e:
                        logger.error(f"  异常: {e}")
                        continue

                logger.success(f"成功获取{len(sitemaps_content)}个sitemap文件")

            return sitemaps_content

        except Exception as e:
            logger.error(f"获取sitemap失败: {e}")
            return []

    def parse_sitemap(
        self,
        sitemap_xml: str,
        max_urls: int = 20
    ) -> List[str]:
        """
        解析sitemap.xml，提取文章URL

        Args:
            sitemap_xml: sitemap XML内容
            max_urls: 最多提取多少个URL

        Returns:
            文章URL列表
        """
        try:
            # 解析XML
            root = ET.fromstring(sitemap_xml)

            # 命名空间
            namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

            # 提取所有URL
            urls = []

            # 标准sitemap格式
            for url_elem in root.findall('.//ns:url', namespaces):
                loc_elem = url_elem.find('ns:loc', namespaces)
                if loc_elem is not None:
                    url = loc_elem.text
                    if url:
                        urls.append(url)

                if len(urls) >= max_urls:
                    break

            # 如果没找到，尝试不带命名空间
            if not urls:
                for url_elem in root.findall('.//url'):
                    loc_elem = url_elem.find('loc')
                    if loc_elem is not None:
                        url = loc_elem.text
                        if url:
                            urls.append(url)

                    if len(urls) >= max_urls:
                        break

            return urls[:max_urls]

        except Exception as e:
            logger.error(f"解析sitemap失败: {e}")
            return []

    def filter_article_urls(
        self,
        urls: List[str],
        main_url: str
    ) -> List[str]:
        """
        过滤出文章URL（排除分类页、标签页等）

        Args:
            urls: 所有URL列表
            main_url: 主URL（用于判断域名）

        Returns:
            文章URL列表
        """
        try:
            article_urls = []

            # 文章URL模式
            article_patterns = [
                r'/\d{4}/\d{2}/\d{2}/',  # /2026/05/10/xxx
                r'/articles/',          # /articles/xxx
                r'/posts/',             # /posts/xxx
                r'/news/',              # /news/xxx
                r'/reviews/',           # /reviews/xxx
                r'/blog/',              # /blog/xxx
            ]

            # 排除模式（不是文章）
            exclude_patterns = [
                r'/category/',
                r'/tag/',
                r'/page/',
                r'/author/',
                r'/archive/',
                r'.xml$',              # sitemap文件
                r'.rss$',
            ]

            for url in urls:
                # 检查排除模式
                exclude = False
                for pattern in exclude_patterns:
                    if re.search(pattern, url):
                        exclude = True
                        break

                if exclude:
                    continue

                # 检查文章模式
                is_article = False
                for pattern in article_patterns:
                    if re.search(pattern, url):
                        is_article = True
                        break

                # 如果没有文章模式，但有域名，可能是文章
                if not is_article:
                    parsed = urlparse(url)
                    if parsed.netloc and parsed.path and len(parsed.path) > 1:
                        # 简单的启发式：路径包含3个以上段
                        segments = [s for s in parsed.path.split('/') if s]
                        if len(segments) >= 3:
                            is_article = True

                if is_article:
                    article_urls.append(url)

            logger.info(f"过滤后剩余{len(article_urls)}个文章URL")
            return article_urls

        except Exception as e:
            logger.error(f"过滤URL失败: {e}")
            return urls[:10]  # 返回前10个

    def collect_articles_from_sitemap(
        self,
        main_url: str,
        max_articles: int = 5
    ) -> List[Dict[str, Any]]:
        """
        一站式：从sitemap采集文章（支持sitemap索引）

        Args:
            main_url: 网站主URL
            max_articles: 最多采集多少篇文章

        Returns:
            完整文章列表
        """
        try:
            logger.info(f"从sitemap采集: {main_url}")

            # 1. 递归获取所有sitemap（包括子sitemap）
            sitemaps_content = self.fetch_all_sitemaps(main_url, max_children=10)

            if not sitemaps_content:
                logger.error("无法获取sitemap")
                return []

            logger.info(f"成功获取{len(sitemaps_content)}个sitemap文件")

            # 2. 从所有sitemap解析URL
            all_urls = []
            for i, sitemap_xml in enumerate(sitemaps_content, 1):
                logger.debug(f"解析sitemap {i}/{len(sitemaps_content)}")
                urls = self.parse_sitemap(sitemap_xml, max_articles * 2)
                all_urls.extend(urls)

            logger.success(f"从sitemap解析到{len(all_urls)}个URL")

            if not all_urls:
                logger.error("sitemap为空")
                return []

            # 3. 过滤文章URL
            article_urls = self.filter_article_urls(all_urls, main_url)

            if not article_urls:
                logger.warning("未找到文章URL，使用前几个URL")
                article_urls = all_urls[:max_articles]

            # 限制数量
            article_urls = article_urls[:max_articles]

            logger.info(f"开始采集{len(article_urls)}篇文章...")

            # 4. 用Bright Data采集文章
            collected = []
            for i, url in enumerate(article_urls, 1):
                try:
                    logger.info(f"[{i}/{len(article_urls)}] {url[:70]}...")

                    article = self.bright_data.fetch_article(url)

                    if article and 'content' in article:
                        article['_collector'] = 'Sitemap_Extractor_Index'
                        collected.append(article)

                        logger.success(f"  成功: {article.get('title', 'Untitled')[:50]}")
                    else:
                        logger.warning(f"  失败")

                except Exception as e:
                    logger.error(f"  异常: {e}")
                    continue

            logger.success(f"sitemap采集完成: 获得了{len(collected)}篇文章")
            return collected

        except Exception as e:
            logger.error(f"sitemap采集失败: {e}")
            return []


# 全局实例
_sitemap_extractor = None

def get_sitemap_extractor() -> SitemapExtractor:
    """获取sitemap提取器实例"""
    global _sitemap_extractor
    if _sitemap_extractor is None:
        _sitemap_extractor = SitemapExtractor()
    return _sitemap_extractor
