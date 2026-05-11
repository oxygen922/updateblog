"""
备用文章采集器 - 使用newspaper3k（开源免费）
"""
from typing import Dict, Any, Optional
from datetime import datetime

try:
    import newspaper
    from newspaper import Article, Config
except ImportError:
    newspaper = None
    Article = None
    print("[WARNING] newspaper3k not installed. Run: pip install newspaper3k")

from ..utils.logger import get_logger

logger = get_logger()


class BackupCollector:
    """备用文章采集器 - 使用newspaper3k"""

    def __init__(self):
        """初始化备用采集器"""
        if not Article:
            raise ImportError("newspaper3k package is required. Run: pip install newspaper3k")

        # 配置newspaper
        self.config = Config()
        self.config.browser_user_agent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        self.config.request_timeout = 30
        self.config.memoize_articles = False

    def fetch_article(self, url: str) -> Optional[Dict[str, Any]]:
        """
        采集单篇文章

        Args:
            url: 文章URL

        Returns:
            文章数据字典，失败返回None
        """
        try:
            logger.info(f"开始采集文章: {url}")

            # 创建文章对象
            article = Article(url, config=self.config)

            # 下载并解析
            article.download()
            article.parse()

            # 检查是否成功下载
            if not article.download_state == 2:  # ARTICLE_DOWNLOAD_SUCCESS
                logger.error(f"文章下载失败: {url}")
                return None

            # 获取HTML内容（保留图片标签） - 老王修复：使用article.html而不是article.article_html
            html_content = article.html if hasattr(article, 'html') and article.html else ""
            text_content = article.text or ""

            # 检查是否有内容
            if not text_content or len(text_content.strip()) < 100:
                logger.error(f"文章内容为空或过短: {url}")
                return None

            # 提取所有图片（newspaper3k的article.images包含所有图片）
            all_images = list(article.images) if article.images else []
            # 如果有top_image且不在列表中，添加到开头
            if article.top_image and article.top_image not in all_images:
                all_images.insert(0, article.top_image)

            # 从HTML中提取额外的图片URL（img标签）
            if html_content:
                import re
                img_pattern = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.IGNORECASE)
                html_images = img_pattern.findall(html_content)
                # 添加不重复的图片
                for img_url in html_images:
                    if img_url not in all_images:
                        all_images.append(img_url)

            # 构建文章数据 - 优先使用HTML内容以保留图片
            article_data = {
                "url": url,
                "title": article.title or "Untitled",
                "content": html_content if html_content else text_content,  # 老王修复：优先使用HTML
                "date": article.publish_date.isoformat() if article.publish_date else datetime.now().isoformat(),
                "authors": article.authors or [],
                "images": all_images,  # 老王修复：使用所有图片，不只是top_image
                "tags": [tag.get_string() for tag in article.tags] if article.tags else [],
                "summary": article.summary or "",
                "meta": {
                    "keywords": article.keywords,
                    "meta_description": article.meta_description,
                    "meta_keywords": article.meta_keywords,
                    "canonical_link": article.canonical_link
                }
            }

            logger.success(f"文章采集成功: {article_data['title'][:50]}...")
            return article_data

        except Exception as e:
            logger.error(f"采集失败: {url}, 错误: {e}")
            return None

    def fetch_articles(self, urls: list) -> Dict[str, Any]:
        """
        批量采集文章

        Args:
            urls: URL列表

        Returns:
            采集结果字典 {success: [], failed: []}
        """
        results = {
            "success": [],
            "failed": []
        }

        for url in urls:
            try:
                article = self.fetch_article(url)
                if article:
                    results["success"].append(article)
                else:
                    results["failed"].append(url)
            except Exception as e:
                logger.error(f"采集异常: {url}, 错误: {e}")
                results["failed"].append(url)

        logger.info(f"批量采集完成: 成功 {len(results['success'])}/{len(urls)}")
        return results
