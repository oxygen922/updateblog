"""
GitHub分类获取器 - 从GitHub仓库获取网站的真实分类配置

功能：
1. 通过GitHub API获取frontend/config/site.config.ts文件
2. 解析TypeScript配置，提取categories数组
3. 提供统一的分类信息接口
"""
import re
import requests
from typing import List, Dict, Any, Optional
from ..utils.logger import get_logger

logger = get_logger()


class GitHubCategoryFetcher:
    """GitHub分类获取器"""

    def __init__(self, github_token: str):
        """
        初始化分类获取器

        Args:
            github_token: GitHub个人访问令牌
        """
        self.github_token = github_token
        self.api_base = "https://api.github.com"
        self.headers = {
            "Authorization": f"token {github_token}",
            "Accept": "application/vnd.github.v3+json"
        }

    def fetch_categories_from_repo(
        self,
        repo_owner: str,
        repo_name: str,
        branch: str = "master"
    ) -> List[Dict[str, str]]:
        """
        从GitHub仓库获取分类配置

        Args:
            repo_owner: 仓库所有者
            repo_name: 仓库名称
            branch: 分支名（默认master）

        Returns:
            分类列表 [{id, name, slug, description}]
        """
        logger.info(f"开始从仓库 {repo_owner}/{repo_name} 获取分类配置")

        # 尝试获取site.config.ts文件
        config_path = "frontend/config/site.config.ts"
        config_content = self._fetch_file_content(
            repo_owner, repo_name, config_path, branch
        )

        if not config_content:
            logger.warning(f"未找到 {config_path}，尝试其他路径...")

            # 尝试其他可能的路径
            alternative_paths = [
                "src/config/site.config.ts",
                "config/site.config.ts",
                "site.config.ts"
            ]

            for alt_path in alternative_paths:
                config_content = self._fetch_file_content(
                    repo_owner, repo_name, alt_path, branch
                )
                if config_content:
                    logger.info(f"在路径 {alt_path} 找到配置文件")
                    break

        if not config_content:
            logger.error("无法找到site.config.ts文件")
            return []

        # 解析配置文件
        categories = self._parse_categories_from_config(config_content)

        logger.info(f"成功解析 {len(categories)} 个分类")
        for cat in categories:
            logger.info(f"  - {cat['name']} ({cat['id']})")

        return categories

    def _fetch_file_content(
        self,
        repo_owner: str,
        repo_name: str,
        file_path: str,
        branch: str
    ) -> Optional[str]:
        """
        获取文件内容

        Args:
            repo_owner: 仓库所有者
            repo_name: 仓库名称
            file_path: 文件路径
            branch: 分支名

        Returns:
            文件内容（base64解码后的文本）
        """
        url = f"{self.api_base}/repos/{repo_owner}/{repo_name}/contents/{file_path}"
        params = {"ref": branch}

        try:
            logger.debug(f"请求文件: {url}")
            response = requests.get(url, headers=self.headers, params=params, timeout=10)

            if response.status_code == 404:
                logger.debug(f"文件不存在: {file_path}")
                return None

            response.raise_for_status()
            data = response.json()

            # GitHub API返回的是base64编码的内容
            import base64
            content = base64.b64decode(data['content']).decode('utf-8')
            return content

        except requests.exceptions.RequestException as e:
            logger.error(f"获取文件失败: {e}")
            return None

    def _parse_categories_from_config(self, config_content: str) -> List[Dict[str, str]]:
        """
        从TypeScript配置文件中解析分类信息

        Args:
            config_content: 配置文件内容

        Returns:
            分类列表
        """
        categories = []

        # 方法1: 查找categories数组（TypeScript对象格式）
        # 匹配 pattern: categories: [{ id: "xxx", name: "xxx", ... }]
        array_pattern = r'categories\s*:\s*\[(.*?)\]'
        array_match = re.search(array_pattern, config_content, re.DOTALL)

        if array_match:
            categories_text = array_match.group(1)
            categories = self._parse_categories_array(categories_text)
            if categories:
                return categories

        # 方法2: 查找export const siteConfig
        # 尝试提取整个siteConfig对象
        config_pattern = r'export\s+(const|let|var)\s+siteConfig\s*=\s*\{(.*?)\}'
        config_match = re.search(config_pattern, config_content, re.DOTALL)

        if config_match:
            config_body = config_match.group(2)

            # 在配置体中查找categories
            if 'categories' in config_body:
                categories_match = re.search(
                    r'categories\s*:\s*\[(.*?)\]',
                    config_body,
                    re.DOTALL
                )
                if categories_match:
                    categories = self._parse_categories_array(categories_match.group(1))
                    if categories:
                        return categories

        # 如果都没找到，返回空列表
        logger.warning("无法从配置文件中解析categories数组")
        return []

    def _parse_categories_array(self, array_content: str) -> List[Dict[str, str]]:
        """
        解析categories数组内容

        Args:
            array_content: 数组内容文本

        Returns:
            分类列表
        """
        categories = []

        # 匹配对象: { id: "xxx", name: "xxx", ... }
        # 支持多种引号格式
        object_pattern = r'\{\s*(.+?)\s*\}'

        matches = re.finditer(object_pattern, array_content, re.DOTALL)

        for match in matches:
            obj_content = match.group(1)

            category = {}

            # 提取id
            id_match = re.search(r'id\s*:\s*["\']([^"\']+)["\']', obj_content)
            if id_match:
                category['id'] = id_match.group(1)

            # 提取name
            name_match = re.search(r'name\s*:\s*["\']([^"\']+)["\']', obj_content)
            if name_match:
                category['name'] = name_match.group(1)

            # 提取slug（如果没有则使用id）
            slug_match = re.search(r'slug\s*:\s*["\']([^"\']+)["\']', obj_content)
            if slug_match:
                category['slug'] = slug_match.group(1)
            elif 'id' in category:
                category['slug'] = category['id']

            # 提取description（可选）
            desc_match = re.search(r'description\s*:\s*["\']([^"\']+)["\']', obj_content)
            if desc_match:
                category['description'] = desc_match.group(1)
            else:
                category['description'] = ''

            # 至少要有id和name
            if 'id' in category and 'name' in category:
                categories.append(category)

        return categories

    def fetch_categories_from_content_structure(
        self,
        repo_owner: str,
        repo_name: str,
        branch: str = "master"
    ) -> List[Dict[str, str]]:
        """
        从内容目录结构获取分类（备用方案）

        当site.config.ts不存在时，从frontend/content/articles/目录结构提取分类

        Args:
            repo_owner: 仓库所有者
            repo_name: 仓库名称
            branch: 分支名

        Returns:
            分类列表
        """
        logger.info("尝试从内容目录结构获取分类")

        url = f"{self.api_base}/repos/{repo_owner}/{repo_name}/contents/frontend/content/articles"
        params = {"ref": branch}

        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            categories = []

            for item in data:
                if item['type'] == 'dir':
                    dir_name = item['name']

                    # 跳过隐藏文件
                    if dir_name.startswith('.'):
                        continue

                    # 跳过通用目录名
                    if dir_name in ['category-1', 'category-2', 'category-3',
                                   'category-4', 'category-5', 'category-6',
                                   'category-7', 'category-8', 'category-9']:
                        continue

                    # 使用有意义的目录名作为分类
                    category = {
                        'id': dir_name,
                        'name': dir_name.replace('-', ' ').title(),
                        'slug': dir_name,
                        'description': f'Articles from {dir_name}'
                    }
                    categories.append(category)

            logger.info(f"从目录结构提取到 {len(categories)} 个分类")
            return categories

        except requests.exceptions.RequestException as e:
            logger.error(f"获取目录结构失败: {e}")
            return []


def test_category_fetcher():
    """测试分类获取器"""
    print("=" * 70)
    print("测试GitHub分类获取器")
    print("=" * 70)

    # 从环境变量获取GitHub Token
    import os
    github_token = os.getenv("GITHUB_TOKEN")
    if not github_token:
        print("[ERROR] GITHUB_TOKEN环境变量未设置")
        return False

    fetcher = GitHubCategoryFetcher(github_token)

    # 从GitHub仓库获取分类
    categories = fetcher.fetch_categories_from_repo("oxygen922", "testsitetem")

    print("\n获取到的分类:")
    for cat in categories:
        print(f"  ID: {cat['id']}")
        print(f"  名称: {cat['name']}")
        print(f"  Slug: {cat.get('slug', 'N/A')}")
        print(f"  描述: {cat.get('description', 'N/A')}")
        print()

    # 如果没有获取到，尝试从目录结构
    if not categories:
        print("尝试从内容目录结构获取分类...")
        categories = fetcher.fetch_categories_from_content_structure(
            "oxygen922", "testsitetem"
        )

        print("\n从目录结构获取到的分类:")
        for cat in categories:
            print(f"  {cat}")

    return len(categories) > 0


if __name__ == "__main__":
    try:
        success = test_category_fetcher()
        print("\n测试" + ("成功" if success else "失败"))
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
