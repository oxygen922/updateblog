"""
AI文章处理器 - 使用DeepSeek AI改写文章
"""
import re
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None
    print("[WARNING] openai package not installed. Run: pip install openai")

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class AIProcessor:
    """DeepSeek AI文章处理器"""

    def __init__(
        self,
        api_key: str = None,
        base_url: str = None,
        target_year: int = None,
        target_audience: str = None
    ):
        """
        初始化AI处理器

        Args:
            api_key: DeepSeek API Key
            base_url: API Base URL
            target_year: 目标年份
            target_audience: 目标受众
        """
        if not OpenAI:
            raise ImportError("openai package is required. Run: pip install openai")

        self.api_key = api_key or config.deepseek.api_key
        self.base_url = base_url or config.deepseek.base_url
        self.target_year = target_year or config.collector.target_year
        self.target_audience = target_audience or config.deepseek.target_audience

        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

        # 年份配置
        self.current_year = self.target_year
        self.previous_year = self.target_year - 1
        self.next_year = self.target_year + 1

        logger.info(f"AI处理器初始化完成 (目标年份: {self.target_year}, 受众: {self.target_audience})")

    def process_article(self, article: Dict[str, Any], site_name: str = "") -> Dict[str, Any]:
        """
        AI处理单篇文章

        Args:
            article: 文章数据
            site_name: 网站名称（用于替换品牌）

        Returns:
            处理后的文章数据
        """
        try:
            logger.info(f"开始AI处理文章: {article.get('title', 'Unknown')}")

            # 构建Prompt
            prompt = self._build_rewrite_prompt(article, site_name)

            # 调用DeepSeek API
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个专业的内容编辑，擅长改写和优化文章。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=8000
            )

            # 解析AI响应
            ai_content = response.choices[0].message.content

            # 提取处理后的内容
            processed = self._parse_ai_response(ai_content, article)

            logger.success(f"文章AI处理完成: {processed.get('title', 'Unknown')}")
            return processed

        except Exception as e:
            logger.error(f"AI处理失败: {e}")
            return article  # 返回原文

    def process_articles(self, articles: list[Dict[str, Any]], site_name: str = "") -> list[Dict[str, Any]]:
        """
        批量处理文章

        Args:
            articles: 文章列表
            site_name: 网站名称

        Returns:
            处理后的文章列表
        """
        results = []

        for idx, article in enumerate(articles, 1):
            logger.info(f"处理进度: {idx}/{len(articles)}")

            try:
                processed = self.process_article(article, site_name)
                results.append(processed)
            except Exception as e:
                logger.error(f"处理文章失败 ({idx}): {e}")
                results.append(article)  # 保留原文

        logger.info(f"批量处理完成: {len(results)}/{len(articles)}")
        return results

    def _build_rewrite_prompt(self, article: Dict[str, Any], site_name: str) -> str:
        """
        构建改写Prompt

        Args:
            article: 文章数据
            site_name: 网站名称

        Returns:
            Prompt字符串
        """
        prompt = f"""请改写和优化以下文章，要求：

**目标受众**：{self.target_audience}

**改写原则**：
1. 保留90%以上的核心内容和信息
2. 删除广告、推广等垃圾内容
3. 优化语言表达，使其更通顺
4. 更新时间引用，使用 {self.previous_year}、{self.current_year}、{self.next_year}
5. 保持文章的结构和逻辑
6. 替换品牌名称为 "{site_name or '网站'}"
7. 根据目标受众调整语言风格和表达方式

**输出格式**：
请严格按照以下格式输出：

```
TITLE: 新的文章标题

CONTENT:
这里是改写后的文章内容...
```

**原文内容**：

标题：{article.get('title', '')}

作者：{article.get('author', '')}

内容：
{article.get('content', '')[:4000]}  # 限制长度避免超出token限制

现在请开始改写：
"""

        return prompt

    def _parse_ai_response(self, ai_content: str, original_article: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析AI响应

        Args:
            ai_content: AI返回的内容
            original_article: 原始文章数据

        Returns:
            处理后的文章数据
        """
        try:
            # 提取标题
            title_match = re.search(r'TITLE:\s*(.+?)(?:\n|$)', ai_content, re.IGNORECASE)
            title = title_match.group(1).strip() if title_match else original_article.get('title', '')

            # 提取内容
            content_match = re.search(r'CONTENT:\s*(.+)', ai_content, re.DOTALL | re.IGNORECASE)
            content = content_match.group(1).strip() if content_match else ai_content

            return {
                "title": title,
                "content": content,
                "author": original_article.get('author', ''),
                "url": original_article.get('url', ''),
                "images": original_article.get('images', []),
                "publish_time": datetime.now().strftime("%Y-%m-%d"),
                "site_name": original_article.get('site_name', ''),
                "processed": True
            }

        except Exception as e:
            logger.error(f"解析AI响应失败: {e}")
            return original_article

    def generate_cover_keywords(self, title: str, content: str) -> str:
        """
        生成封面图关键词

        Args:
            title: 文章标题
            content: 文章内容

        Returns:
            Unsplash搜索关键词
        """
        try:
            prompt = f"""根据这篇文章的标题和内容，生成3-5个英文关键词，用于在Unsplash搜索合适的封面图。

标题：{title}

内容摘要：{content[:500]}

要求：
1. 关键词必须是英文
2. 适合搜索风景/旅行类图片
3. 用逗号分隔

直接输出关键词即可，不要解释。"""

            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=50
            )

            keywords = response.choices[0].message.content.strip()
            logger.info(f"生成封面关键词: {keywords}")
            return keywords

        except Exception as e:
            logger.error(f"生成封面关键词失败: {e}")
            return "travel,nature"  # 默认关键词

    def save_processed_article(self, article: Dict[str, Any], output_dir: Path) -> Path:
        """
        保存处理后的文章

        Args:
            article: 处理后的文章数据
            output_dir: 输出目录

        Returns:
            保存的文件路径
        """
        try:
            output_dir.mkdir(parents=True, exist_ok=True)

            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d")
            title_slug = re.sub(r'[^\w\s-]', '', article['title'][:30]).strip().replace(' ', '-')
            filename = f"{timestamp}-{title_slug}.md"

            # 构建Markdown
            md_content = self._build_article_markdown(article)

            # 保存
            file_path = output_dir / filename
            file_path.write_text(md_content, encoding='utf-8')

            logger.debug(f"处理后的文章已保存: {file_path}")
            return file_path

        except Exception as e:
            logger.error(f"保存文章失败: {e}")
            return None

    def _build_article_markdown(self, article: Dict[str, Any]) -> str:
        """
        构建文章Markdown

        Args:
            article: 文章数据

        Returns:
            Markdown字符串
        """
        lines = [
            "---",
            f"title: {article['title']}",
            f"date: {article.get('publish_time', datetime.now().strftime('%Y-%m-%d'))}",
            f"author: {article.get('author', 'Admin')}",
            f"url: {article.get('url', '')}",
            "featuredImage: '',",  # 后续会填充
            "excerpt: ''",  # 后续会生成
            "---",
            "",
            article['content']
        ]

        return "\n".join(lines)
