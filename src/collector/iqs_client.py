"""
阿里云IQS客户端 - 文章内容采集
"""
import requests
import hashlib
import json
from typing import Dict, Any, Optional
from pathlib import Path

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class IQSClient:
    """阿里云IQS智能网页解析客户端"""

    def __init__(
        self,
        access_key_id: str = None,
        access_key_secret: str = None,
        endpoint: str = None
    ):
        """
        初始化IQS客户端

        Args:
            access_key_id: 阿里云Access Key ID
            access_key_secret: 阿里云Access Key Secret
            endpoint: IQS服务端点
        """
        self.access_key_id = access_key_id or config.iqs.access_key_id
        self.access_key_secret = access_key_secret or config.iqs.access_key_secret
        self.endpoint = endpoint or config.iqs.endpoint

        # API接口地址
        self.api_url = f"{self.endpoint}/api/v1/web/info"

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

            # 构建请求参数
            payload = {
                "url": url,
                "needHtml": False,
                "needMd": True
            }

            # 发送请求
            response = requests.post(
                self.api_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._generate_token()}"
                },
                timeout=30
            )

            if response.status_code != 200:
                logger.error(f"IQS请求失败: {response.status_code}")
                return None

            data = response.json()

            if data.get("code") != 200:
                logger.error(f"IQS返回错误: {data.get('msg')}")
                return None

            # 解析文章数据
            article_data = self._parse_article_data(data.get("data", {}))

            logger.success(f"文章采集成功: {article_data.get('title', 'Unknown')}")
            return article_data

        except requests.exceptions.Timeout:
            logger.error(f"采集超时: {url}")
            return None
        except Exception as e:
            logger.error(f"采集失败: {url}, 错误: {e}")
            return None

    def fetch_articles(self, urls: list[str]) -> Dict[str, Any]:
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
                article["source_url"] = url
                results["success"].append(article)
            else:
                results["failed"].append(url)

        logger.info(f"批量采集完成: 成功 {len(results['success'])}/{results['total']}")
        return results

    def _parse_article_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析IQS返回的文章数据

        Args:
            data: IQS返回的原始数据

        Returns:
            标准化的文章数据
        """
        return {
            "title": data.get("title", ""),
            "content": data.get("mdContent", data.get("content", "")),
            "author": data.get("author", ""),
            "publish_time": data.get("publishTime", ""),
            "images": data.get("images", []),
            "url": data.get("url", ""),
            "description": data.get("description", ""),
        }

    def _generate_token(self) -> str:
        """
        生成API认证Token

        Returns:
            Token字符串
        """
        # 这里简化处理，实际应该按照阿里云IQS的签名规则
        # 由于IQS的签名比较复杂，这里直接使用Access Key
        return f"{self.access_key_id}:{self.access_key_secret}"

    def save_article(self, article: Dict[str, Any], output_dir: Path, category: str = "") -> Path:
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
            # 创建输出目录
            if category:
                dir_path = output_dir / category
            else:
                dir_path = output_dir

            dir_path.mkdir(parents=True, exist_ok=True)

            # 生成文件名（使用URL的hash）
            url_hash = hashlib.md5(article["url"].encode()).hexdigest()[:8]
            timestamp = article.get("publish_time", "").replace("-", "")[:8]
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
            f"date: {article.get('publish_time', '')}",
            f"url: {article['url']}",
            f"author: {article.get('author', '')}",
            "---",
            "",
            article['content']
        ]

        return "\n".join(lines)
