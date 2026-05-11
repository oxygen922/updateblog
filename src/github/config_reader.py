"""
配置文件读取器 - 解析site.config.ts
"""
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from github import GithubException

from .client import GitHubClient
from ..utils.logger import get_logger

logger = get_logger()


class SiteConfig:
    """网站配置数据类"""

    def __init__(
        self,
        name: str,
        description: str,
        url: str,
        categories: List[Dict[str, str]]
    ):
        self.name = name
        self.description = description
        self.url = url
        self.categories = categories

    def __repr__(self):
        return f"SiteConfig(name={self.name}, categories={len(self.categories)})"


class ConfigReader:
    """配置文件读取器"""

    def __init__(self, gh_client: GitHubClient):
        """
        初始化配置读取器

        Args:
            gh_client: GitHub客户端实例
        """
        self.gh_client = gh_client

    def read_site_config(self, clone_path: Path = None) -> Optional[SiteConfig]:
        """
        从GitHub仓库读取site.config.ts文件（使用API，不克隆）

        Args:
            clone_path: 忽略此参数，保留兼容性

        Returns:
            SiteConfig对象，失败返回None
        """
        config_file_path = "frontend/config/site.config.ts"

        try:
            # 直接从GitHub API读取文件（不克隆）
            logger.info(f"从GitHub API读取配置: {config_file_path}")
            content = self.gh_client.get_file_content(config_file_path)

            if not content:
                return None

            # 解析配置文件
            config = self._parse_config(content)
            return config

        except Exception as e:
            logger.error(f"读取配置文件失败: {e}")
            return None

    def _parse_config(self, content: str) -> Optional[SiteConfig]:
        """
        解析site.config.ts内容

        Args:
            content: 文件内容

        Returns:
            SiteConfig对象
        """
        try:
            # 提取网站名称
            name_match = re.search(r"name:\s*['\"]([^'\"]+)['\"]", content)
            name = name_match.group(1) if name_match else "Unknown Website"
            logger.info(f"网站名称: {name}")

            # 提取描述
            desc_match = re.search(r"description:\s*['\"]([^'\"]+)['\"]", content)
            description = desc_match.group(1) if desc_match else ""
            logger.info(f"网站描述: {description}")

            # 提取URL
            url_match = re.search(r"url:\s*['\"]([^'\"]+)['\"]", content)
            url = url_match.group(1) if url_match else ""
            logger.info(f"网站URL: {url}")

            # 提取分类数组
            categories = self._extract_categories(content)

            logger.success(f"成功解析配置: {name}, {len(categories)}个分类")
            return SiteConfig(name, description, url, categories)

        except Exception as e:
            logger.error(f"解析配置失败: {e}")
            return None

    def _extract_categories(self, content: str) -> List[Dict[str, str]]:
        """
        提取分类数组

        Args:
            content: 文件内容

        Returns:
            分类字典列表
        """
        categories = []

        try:
            # 查找categories数组
            categories_match = re.search(
                r'categories:\s*\[(.*?)\]',
                content,
                re.DOTALL
            )

            if not categories_match:
                logger.warning("未找到categories配置")
                return categories

            categories_text = categories_match.group(1)

            # 提取每个分类对象
            # 匹配 { id: '...', name: '...', slug: '...', icon: '...', description: '...' }
            category_pattern = r'\{\s*(id|name|slug|icon|description):\s*[\'"]([^\'"]+)[\'"][^}]*\}'

            matches = re.finditer(category_pattern, categories_text, re.MULTILINE)

            current_category = {}
            for match in matches:
                field = match.group(1)
                value = match.group(2)

                if field == 'id':
                    # 如果有未保存的分类，先保存
                    if current_category:
                        categories.append(current_category)
                    # 开始新分类
                    current_category = {'id': value}
                else:
                    # 添加字段到当前分类
                    if current_category:
                        current_category[field] = value

            # 保存最后一个分类
            if current_category:
                categories.append(current_category)

            logger.info(f"提取到 {len(categories)} 个分类")
            for cat in categories:
                logger.debug(f"  - {cat.get('id')}: {cat.get('name')}")

            return categories

        except Exception as e:
            logger.error(f"提取分类失败: {e}")
            return categories

    def generate_report(self, site_config: SiteConfig) -> str:
        """
        生成配置报告

        Args:
            site_config: 网站配置

        Returns:
            报告字符串
        """
        report_lines = [
            "=" * 70,
            "网站配置报告",
            "=" * 70,
            f"网站名称: {site_config.name}",
            f"网站描述: {site_config.description}",
            f"网站URL: {site_config.url}",
            "",
            f"分类数量: {len(site_config.categories)}",
            "",
            "分类列表:",
            "-" * 70
        ]

        for idx, category in enumerate(site_config.categories, 1):
            report_lines.append(
                f"{idx}. {category.get('id')} - {category.get('name')} ({category.get('icon')})"
            )
            report_lines.append(f"   描述: {category.get('description', 'N/A')}")

        report_lines.append("=" * 70)

        return "\n".join(report_lines)
