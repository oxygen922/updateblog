"""
仓库配置验证器
验证前端配置文件的格式和内容
"""
import json
import re
from typing import Dict, List, Any, Optional
from pathlib import Path

from ..utils.logger import get_logger

logger = get_logger()


class ConfigValidator:
    """配置验证器"""

    def __init__(self):
        self.errors = []
        self.warnings = []
        self.suggestions = []

    def validate_all(
        self,
        package_json_path: Path,
        wrangler_toml_path: Path,
        site_config_path: Path,
        articles_json_path: Path
    ) -> Dict[str, Any]:
        """
        验证所有配置文件

        Returns:
            验证结果字典
        """
        self.errors = []
        self.warnings = []
        self.suggestions = []

        logger.info("开始验证配置文件...")

        # 验证package.json
        package_result = self._validate_package_json(package_json_path)

        # 验证wrangler.toml
        wrangler_result = self._validate_wrangler_toml(wrangler_toml_path)

        # 验证site.config.ts
        site_config_result = self._validate_site_config(site_config_path)

        # 验证articles-data.json
        articles_result = self._validate_articles_json(articles_json_path)

        # 生成总体报告
        is_valid = len(self.errors) == 0

        result = {
            "valid": is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
            "details": {
                "package_json": package_result,
                "wrangler_toml": wrangler_result,
                "site_config": site_config_result,
                "articles_json": articles_result
            },
            "summary": self._generate_summary()
        }

        logger.info(f"配置验证完成: {'通过' if is_valid else '失败'}")
        return result

    def _validate_package_json(self, path: Path) -> Dict[str, Any]:
        """验证package.json"""
        result = {
            "exists": path.exists(),
            "valid": False,
            "errors": [],
            "warnings": [],
            "current_values": {}
        }

        if not path.exists():
            self.errors.append("package.json文件不存在")
            return result

        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 检查必须字段
            if 'name' not in data:
                result['errors'].append("缺少name字段")
            else:
                result['current_values']['name'] = data['name']

                # 检查项目名称格式
                if not re.match(r'^[a-z0-9-]+$', data['name']):
                    result['errors'].append(f"项目名称格式不正确: {data['name']}（应使用小写字母、数字和连字符）")
                    self.suggestions.append({
                        "file": "package.json",
                        "field": "name",
                        "current": data['name'],
                        "suggested": re.sub(r'[^a-z0-9-]', '-', data['name'].lower()),
                        "reason": "项目名称只能包含小写字母、数字和连字符"
                    })

            result['valid'] = len(result['errors']) == 0

        except Exception as e:
            result['errors'].append(f"JSON解析失败: {e}")

        return result

    def _validate_wrangler_toml(self, path: Path) -> Dict[str, Any]:
        """验证wrangler.toml"""
        result = {
            "exists": path.exists(),
            "valid": False,
            "errors": [],
            "warnings": [],
            "current_values": {},
            "needs_manual_setup": False
        }

        if not path.exists():
            self.errors.append("wrangler.toml文件不存在（Cloudflare部署必需）")
            self.suggestions.append({
                "issue": "缺少wrangler.toml",
                "solution": "需要创建wrangler.toml配置文件",
                "priority": "critical",
                "auto_fixable": False
            })
            return result

        try:
            content = path.read_text(encoding='utf-8')

            # 检查必须字段
            if 'name =' in content:
                match = re.search(r"name\s*=\s*[\"']([^\"']+)[\"']", content)
                if match:
                    name = match.group(1)
                    result['current_values']['name'] = name

                    # 检查是否使用默认名称
                    if name in ['your-project-name', 'your-unique-project-name', 'gh-auto-updater']:
                        result['errors'].append(f"项目名称未修改: {name}")
                        self.suggestions.append({
                            "file": "wrangler.toml",
                            "field": "name",
                            "current": name,
                            "suggested": f"{name}-{hash(name) % 10000:04d}",
                            "reason": "需要唯一的项目名称"
                        })
                else:
                    result['errors'].append("无法解析项目名称")
            else:
                result['errors'].append("缺少name字段")

            # 检查account_id
            if 'account_id =' in content:
                match = re.search(r"account_id\s*=\s*[\"']([^\"']+)[\"']", content)
                if match:
                    account_id = match.group(1)
                    result['current_values']['account_id'] = account_id

                    # 验证Account ID格式
                    if account_id in ['YOUR_CLOUDFLARE_ACCOUNT_ID', '']:
                        result['errors'].append("Account ID未配置")
                        result['needs_manual_setup'] = True
                        self.suggestions.append({
                            "file": "wrangler.toml",
                            "field": "account_id",
                            "instruction": "需要从Cloudflare Dashboard获取Account ID",
                            "steps": [
                                "1. 登录 https://dash.cloudflare.com/",
                                "2. 在右侧边栏找到 'Get your Account ID'",
                                "3. 复制Account ID并粘贴到wrangler.toml"
                            ]
                        })
                    elif not re.match(r'^[a-f0-9]{32,}$', account_id):
                        result['errors'].append(f"Account ID格式可能不正确: {account_id[:10]}...")
                else:
                    result['errors'].append("缺少account_id字段（Cloudflare部署必需）")

            result['valid'] = len(result['errors']) == 0

        except Exception as e:
            result['errors'].append(f"文件读取失败: {e}")

        return result

    def _validate_site_config(self, path: Path) -> Dict[str, Any]:
        """验证site.config.ts"""
        result = {
            "exists": path.exists(),
            "valid": False,
            "errors": [],
            "warnings": [],
            "current_values": {}
        }

        if not path.exists():
            self.warnings.append("site.config.ts文件不存在（网站配置文件）")
            return result

        try:
            content = path.read_text(encoding='utf-8')

            # 检查配置对象
            if 'siteConfig' not in content:
                result['errors'].append("缺少siteConfig对象")
                return result

            # 提取基本信息
            name_match = re.search(r"name:\s*['\"]([^'\"]+)['\"]", content)
            url_match = re.search(r"url:\s*['\"]([^'\"]+)['\"]", content)

            if name_match:
                result['current_values']['name'] = name_match.group(1)
                if name_match.group(1) in ['Your Website Name', '']:
                    result['warnings'].append("网站名称未修改")
                    self.suggestions.append({
                        "file": "site.config.ts",
                        "field": "name",
                        "current": name_match.group(1),
                        "suggested": "我的科技博客",
                        "reason": "需要设置实际的网站名称"
                    })

            if url_match:
                result['current_values']['url'] = url_match.group(1)
                if url_match.group(1) in ['https://your-domain.com', 'https://example.com']:
                    result['errors'].append("网站URL未配置")
                    self.suggestions.append({
                        "file": "site.config.ts",
                        "field": "url",
                        "current": url_match.group(1),
                        "suggested": "https://mysite.com",
                        "reason": "需要配置实际的网站域名"
                    })
                elif not url_match.group(1).startswith('https://'):
                    result['errors'].append(f"URL必须使用HTTPS: {url_match.group(1)}")

            # 检查categories
            categories_match = re.search(r"categories:\s*\[([^\]]+)\]", content, re.DOTALL)
            if categories_match:
                categories_str = categories_match.group(1)
                # 简单统计分类数量
                category_count = categories_str.count('id:')
                result['current_values']['categories_count'] = category_count

            result['valid'] = len(result['errors']) == 0

        except Exception as e:
            result['errors'].append(f"配置解析失败: {e}")

        return result

    def _validate_articles_json(self, path: Path) -> Dict[str, Any]:
        """验证articles-data.json"""
        result = {
            "exists": path.exists(),
            "valid": False,
            "errors": [],
            "warnings": [],
            "stats": {}
        }

        if not path.exists():
            self.warnings.append("articles-data.json文件不存在（文章数据文件，首次运行时会自动创建）")
            return result

        try:
            with open(path, 'r', encoding='utf-8') as f:
                articles = json.load(f)

            if not isinstance(articles, list):
                result['errors'].append("文章数据必须是数组格式")
                return result

            result['stats']['total'] = len(articles)

            # 验证文章格式
            required_fields = ['slug', 'title', 'date', 'category', 'author', 'content']
            invalid_count = 0

            for i, article in enumerate(articles[:5]):  # 只检查前5篇
                for field in required_fields:
                    if field not in article:
                        invalid_count += 1
                        break

            if invalid_count > 0:
                result['warnings'].append(f"前5篇文章中有{invalid_count}篇缺少必要字段")

            # 统计日期分布
            dates = {}
            for article in articles:
                date = article.get('date', 'unknown')
                dates[date] = dates.get(date, 0) + 1

            result['stats']['date_distribution'] = dates

            # 检查图片URL
            image_errors = 0
            for article in articles[:5]:
                img = article.get('featuredImage', '')
                if img and not img.startswith('http'):
                    image_errors += 1

            if image_errors > 0:
                result['errors'].append(f"{image_errors}篇文章的图片URL格式错误")

            result['valid'] = len(result['errors']) == 0

        except json.JSONDecodeError as e:
            result['errors'].append(f"JSON格式错误: {e}")
        except Exception as e:
            result['errors'].append(f"文件读取失败: {e}")

        return result

    def _generate_summary(self) -> str:
        """生成验证摘要"""
        lines = []
        lines.append("=" * 70)
        lines.append("配置验证报告")
        lines.append("=" * 70)

        if not self.errors and not self.warnings:
            lines.append("[OK] 所有配置文件验证通过！")
        else:
            if self.errors:
                lines.append(f"[ERROR] 发现 {len(self.errors)} 个错误")
            if self.warnings:
                lines.append(f"[WARNING]️  发现 {len(self.warnings)} 个警告")

            lines.append("")

            if self.errors:
                lines.append("必须修复的错误：")
                for i, error in enumerate(self.errors[:5], 1):
                    lines.append(f"  {i}. {error}")
                if len(self.errors) > 5:
                    lines.append(f"  ... 还有 {len(self.errors) - 5} 个错误")

            if self.warnings:
                lines.append("警告信息：")
                for i, warning in enumerate(self.warnings[:5], 1):
                    lines.append(f"  {i}. {warning}")

        lines.append("=" * 70)
        return "\n".join(lines)


# 便捷函数
def validate_repository_config(
    package_json_path: Path,
    wrangler_toml_path: Path,
    site_config_path: Path,
    articles_json_path: Path
) -> Dict[str, Any]:
    """
    验证仓库配置

    Args:
        package_json_path: package.json路径
        wrangler_toml_path: wrangler.toml路径
        site_config_path: site.config.ts路径
        articles_json_path: articles-data.json路径

    Returns:
        验证结果
    """
    validator = ConfigValidator()
    return validator.validate_all(
        package_json_path,
        wrangler_toml_path,
        site_config_path,
        articles_json_path
    )
