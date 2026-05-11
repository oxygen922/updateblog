"""
GitHub导航分类提取器 - 从网站导航组件中提取真实的分类名称

原理：
1. 读取首页或导航组件文件
2. 解析导航菜单中的分类链接
3. 提取分类ID、名称、URL等信息
"""
import re
import requests
from typing import List, Dict, Any, Optional
from ..utils.logger import get_logger

logger = get_logger()


class NavigationCategoryFetcher:
    """导航分类提取器"""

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

    def fetch_categories_from_navigation(
        self,
        repo_owner: str,
        repo_name: str,
        branch: str = "master"
    ) -> List[Dict[str, str]]:
        """
       从导航组件提取分类

        Args:
            repo_owner: 仓库所有者
            repo_name: 仓库名称
            branch: 分支名

        Returns:
            分类列表 [{id, name, slug, url}]
        """
        logger.info(f"开始从导航组件提取分类: {repo_owner}/{repo_name}")

        # 尝试多个可能的导航组件路径
        nav_paths = [
            "frontend/app/components/Navigation.tsx",
            "frontend/app/components/Nav.tsx",
            "frontend/app/components/Header.tsx",
            "frontend/components/Navigation.tsx",
            "frontend/components/Nav.tsx",
            "frontend/components/Header.tsx",
            "frontend/app/layout.tsx",  # Next.js布局文件可能包含导航
            "frontend/app/page.tsx",    # 首页可能包含导航
        ]

        for nav_path in nav_paths:
            logger.debug(f"尝试读取文件: {nav_path}")
            content = self._fetch_file_content(repo_owner, repo_name, nav_path, branch)

            if content:
                categories = self._extract_categories_from_nav_component(content)

                if categories:
                    logger.info(f"从 {nav_path} 提取到 {len(categories)} 个分类")
                    return categories

        # 如果所有导航组件都没找到，尝试读取category页面
        logger.info("尝试从category页面路由提取分类")
        return self._fetch_categories_from_category_routes(repo_owner, repo_name, branch)

    def _fetch_file_content(
        self,
        repo_owner: str,
        repo_name: str,
        file_path: str,
        branch: str
    ) -> Optional[str]:
        """获取文件内容"""
        url = f"{self.api_base}/repos/{repo_owner}/{repo_name}/contents/{file_path}"
        params = {"ref": branch}

        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=10)

            if response.status_code == 404:
                return None

            response.raise_for_status()
            data = response.json()

            import base64
            content = base64.b64decode(data['content']).decode('utf-8')
            return content

        except Exception as e:
            logger.debug(f"获取文件失败 {file_path}: {e}")
            return None

    def _extract_categories_from_nav_component(self, content: str) -> List[Dict[str, str]]:
        """
        从导航组件内容提取分类

        解析策略：
        1. 查找/category/xxx格式的链接
        2. 查找导航菜单中的分类名称
        3. 提取分类ID和显示名称
        """
        categories = []

        # 策略1: 查找Next.js Link组件中的category路由
        # 格式: <Link href="/category/xxx">分类名称</Link>
        link_pattern = r'<Link\s+href=["\']/category/([^"\']+)["\'][^>]*>([^<]+)</Link>'
        matches = re.finditer(link_pattern, content, re.IGNORECASE)

        for match in matches:
            category_slug = match.group(1)
            category_name = match.group(2).strip()

            # 过滤掉通用链接
            if category_slug.lower() not in ['about', 'contact', 'privacy', 'terms']:
                categories.append({
                    'id': category_slug,
                    'name': category_name,
                    'slug': category_slug,
                    'url': f'/category/{category_slug}',
                    'description': f'{category_name}相关文章'
                })

        if categories:
            logger.info(f"从Link组件提取到 {len(categories)} 个分类")
            return categories

        # 策略2: 查找导航菜单配置（可能在config或常量中）
        # 格式: categories: [{ id: "xxx", name: "xxx" }]
        config_pattern = r'categories\s*[:=]\s*\[(.*?)\]'
        config_match = re.search(config_pattern, content, re.DOTALL)

        if config_match:
            config_content = config_match.group(1)
            categories = self._parse_categories_array(config_content)

            if categories:
                logger.info(f"从配置数组提取到 {len(categories)} 个分类")
                return categories

        # 策略3: 查找导航菜单中的<a>标签
        # 格式: <a href="/category/xxx">分类名称</a>
        link_pattern = r'<a\s+href=["\']/category/([^"\']+)["\'][^>]*>([^<]+)</a>'
        matches = re.finditer(link_pattern, content, re.IGNORECASE)

        for match in matches:
            category_slug = match.group(1)
            category_name = match.group(2).strip()

            if category_slug.lower() not in ['about', 'contact', 'privacy', 'terms']:
                categories.append({
                    'id': category_slug,
                    'name': category_name,
                    'slug': category_slug,
                    'url': f'/category/{category_slug}',
                    'description': f'{category_name}相关文章'
                })

        if categories:
            logger.info(f"从<a>标签提取到 {len(categories)} 个分类")
            return categories

        return []

    def _parse_categories_array(self, array_content: str) -> List[Dict[str, str]]:
        """解析categories数组"""
        categories = []

        # 匹配对象: { id: "xxx", name: "xxx" }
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
                category['url'] = f"/category/{category['slug']}"
                categories.append(category)

        return categories

    def _fetch_categories_from_category_routes(
        self,
        repo_owner: str,
        repo_name: str,
        branch: str
    ) -> List[Dict[str, str]]:
        """
        从category路由页面提取分类

        通过列出frontend/app/category目录，获取所有分类路由
        """
        url = f"{self.api_base}/repos/{repo_owner}/{repo_name}/contents/frontend/app/category"
        params = {"ref": branch}

        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=10)

            if response.status_code == 404:
                logger.warning("未找到category路由目录")
                return []

            response.raise_for_status()
            data = response.json()

            categories = []

            for item in data:
                if item['type'] == 'dir' or (item['type'] == 'file' and item['name'].endswith('.tsx')):
                    # 从目录名或文件名提取分类slug
                    category_slug = item['name'].replace('.tsx', '').replace('[slug]', '').strip()

                    if category_slug and not category_slug.startswith('['):
                        # 智能推测分类名称（将slug转为可读格式）
                        category_name = self._slug_to_name(category_slug)

                        categories.append({
                            'id': category_slug,
                            'name': category_name,
                            'slug': category_slug,
                            'url': f'/category/{category_slug}',
                            'description': f'{category_name}相关文章'
                        })

            logger.info(f"从category路由提取到 {len(categories)} 个分类")
            return categories

        except Exception as e:
            logger.error(f"获取category路由失败: {e}")
            return []

    def _slug_to_name(self, slug: str) -> str:
        """
        将slug转换为可读的分类名称

        Examples:
            "news-analysis" -> "News Analysis"
            "tech" -> "Tech"
            "ai-machine-learning" -> "Ai Machine Learning"
        """
        # 替换连字符为空格，标题化每个单词
        name = slug.replace('-', ' ').replace('_', ' ')
        name = ' '.join(word.capitalize() for word in name.split())
        return name


def test_navigation_fetcher():
    """测试导航分类提取器"""
    print("=" * 70)
    print("测试导航分类提取器")
    print("=" * 70)

    # 从环境变量获取GitHub Token
    import os
    github_token = os.getenv("GITHUB_TOKEN")
    if not github_token:
        print("[ERROR] GITHUB_TOKEN环境变量未设置")
        return False

    fetcher = NavigationCategoryFetcher(github_token)

    # 从GitHub仓库提取分类
    categories = fetcher.fetch_categories_from_navigation("oxygen922", "testsitetem")

    print("\n提取到的分类:")
    for cat in categories:
        print(f"  ID: {cat['id']}")
        print(f"  名称: {cat['name']}")
        print(f"  Slug: {cat['slug']}")
        print(f"  URL: {cat.get('url', 'N/A')}")
        print(f"  描述: {cat.get('description', 'N/A')}")
        print()

    return len(categories) > 0


if __name__ == "__main__":
    try:
        success = test_navigation_fetcher()
        print("\n测试" + ("成功" if success else "失败"))
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
