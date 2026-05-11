"""
AI驱动的文章发现器 - 用DeepSeek AI从网站HTML提取文章链接

流程：
1. RSS失败（403/404）
2. 用Bright Data获取网站首页原始HTML
3. 用DeepSeek AI分析HTML，提取最新文章URL
4. 用Bright Data采集这些文章
"""
import re
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
from datetime import datetime

from .bright_data_fixed import BrightDataClientFixed
from ..ai.deepseek_client import DeepSeekClient
from ..utils.logger import get_logger

logger = get_logger()


class AIArticleDiscovery:
    """AI驱动的文章发现器"""

    def __init__(self):
        self.bright_data = BrightDataClientFixed()
        self.deepseek = DeepSeekClient()

        logger.info("AI文章发现器初始化完成")

    def extract_main_domain(self, rss_url: str) -> str:
        """从RSS URL提取主域名"""
        try:
            parsed = urlparse(rss_url)
            domain = parsed.netloc

            if not domain.startswith('www.'):
                domain = 'www.' + domain

            return f'https://{domain}'
        except:
            return rss_url

    def fetch_homepage_html(self, main_url: str) -> Optional[str]:
        """
        获取首页原始HTML（优先用Bright Data，失败则降级）

        Args:
            main_url: 网站首页URL

        Returns:
            原始HTML字符串
        """
        try:
            logger.info(f"获取首页HTML: {main_url}")

            # 方案1：尝试用Bright Data获取（可能失败）
            html = self.bright_data.fetch_raw_html(main_url)
            if html and len(html) > 100:
                logger.success(f"成功获取HTML (Bright Data): {len(html)} 字符")
                return html

            logger.warning("Bright Data返回空内容，降级到直接请求")

            # 方案2：降级到直接请求（不用代理）
            import requests
            response = requests.get(main_url, timeout=10, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })

            if response.status_code == 200:
                html = response.text
                logger.success(f"成功获取HTML (直接请求): {len(html)} 字符")
                return html
            else:
                logger.error(f"直接请求失败: HTTP {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"获取首页失败: {e}")
            return None

    def discover_articles_with_ai(
        self,
        html: str,
        main_url: str,
        max_articles: int = 20  # 增加到20个
    ) -> List[str]:
        """
        用DeepSeek AI从HTML中提取文章URL（优化版）

        Args:
            html: 网站HTML内容
            main_url: 网站主URL
            max_articles: 最多提取多少个URL（默认20）

        Returns:
            文章URL列表
        """
        try:
            # 截取HTML（避免token过多）
            # 优先提取<head>和<body>前部分
            html_sample = self._extract_relevant_html(html, max_chars=10000)

            # 构建优化的AI提示词（V2 - 更精准的URL提取）
            prompt = f"""你是一个专业的网页内容提取专家。请从HTML中提取所有文章页面的完整URL。

**网站信息**：
主域名: {main_url}

**核心任务**：找到所有<a>标签的href属性，筛选出真正的文章页面URL

**文章URL的判断标准**：
1. ✅ 真正的文章页面：
   - 新闻报道、产品评测、技术教程、深度分析
   - URL包含文章标题（通常是英文短横线分隔的单词）
   - URL包含日期（如 /2025/05/10/article-title）
   - URL在 /news/, /article/, /post/, /review/, /story/ 等路径下

2. ❌ 必须排除的页面：
   - 列表类：/page/, /archive/, /category/, /tag/, /author/, /column/
   - 功能类：/contact, /register, /login, /search, /about
   - 产品类：/product/, /products/, /shop/, /store/（重要：不是文章！）
   - 资源类：.xml, .rss, .css, .js, .jpg, .png, .gif
   - 分页类：?page=, ?p=, &offset=

**URL格式要求**：
- 必须返回完整的URL（以https://开头，包含完整域名）
- 不能只返回路径（如 /2025/05/article-title 是错的）
- 必须是绝对路径（如 https://example.com/2025/05/article-title）

**示例**：
- ✅ 正确格式：https://www.theverge.com/2025/5/9/24123456/iphone-16-review
- ❌ 错误格式：/2025/5/9/24123456/iphone-16-review（缺少域名）
- ✅ 正确格式：https://www.androidauthority.com/iphone-16-review
- ❌ 错误格式：https://www.androidauthority.com/category/news（列表页）
- ❌ 错误格式：https://www.example.com/product/2（产品页，不是文章）

**输出格式**：
- 只返回完整URL列表，每行一个
- 不要编号、不要markdown格式、不要解释
- 能提取多少就提取多少（最多{max_articles}个）

HTML内容（重点看<a href="...">）：
{html_sample}

请开始提取文章URL（必须是完整的https://开头，排除产品页）："""

            logger.info(f"用DeepSeek AI分析HTML并提取文章链接（目标：{max_articles}个）...")

            # 调用DeepSeek AI（增加max_tokens）
            response = self.deepseek.chat(
                prompt,
                max_tokens=3000,  # 增加token限制
                temperature=0.3  # 降低温度，更确定性
            )

            if not response:
                logger.error("DeepSeek AI返回空响应")
                return []

            # 解析AI返回的URL
            urls = self._parse_ai_response(response, main_url)

            logger.success(f"AI提取到{len(urls)}个文章链接")
            return urls[:max_articles]

        except Exception as e:
            logger.error(f"AI提取链接失败: {e}")
            return []

    def _extract_relevant_html(self, html: str, max_chars: int = 8000) -> str:
        """
        提取HTML中最重要的部分（用于AI分析）

        优先级：
        1. <head>部分（包含网站结构信息）
        2. <body>的前5000字符（通常包含最新文章）
        """
        try:
            # 提取<head>
            head_match = re.search(r'<head[^>]*>.*?</head>', html, re.DOTALL | re.IGNORECASE)
            head_content = head_match.group(0) if head_match else ""

            # 提取<body>的前部分
            body_match = re.search(r'<body[^>]*>(.*?)</body>', html, re.DOTALL | re.IGNORECASE)
            body_content = body_match.group(1) if body_match else ""

            # 组合（优先head，然后body前部分）
            relevant = head_content + "\n" + body_content[:max_chars]

            return relevant[:max_chars]

        except Exception as e:
            logger.warning(f"提取HTML失败: {e}")
            return html[:max_chars]

    def _parse_ai_response(self, response: str, base_url: str) -> List[str]:
        """
        解析AI返回的URL列表

        Args:
            response: AI返回的文本
            base_url: 基础URL（用于拼接相对路径）

        Returns:
            完整URL列表
        """
        try:
            urls = []

            for line in response.split('\n'):
                line = line.strip()

                # 跳过空行和注释
                if not line or line.startswith('#') or line.startswith('//'):
                    continue

                # 清理可能的markdown格式
                line = re.sub(r'^\d+[\.\)]\s*', '', line)  # 移除序号
                line = re.sub(r'^-\s*', '', line)  # 移除列表符号
                line = line.strip()

                # 拼接相对URL
                if line.startswith('/'):
                    full_url = urljoin(base_url, line)
                elif not line.startswith('http'):
                    full_url = urljoin(base_url, '/' + line)
                else:
                    full_url = line

                # 验证URL格式
                if full_url.startswith('http') and len(full_url) < 300:
                    urls.append(full_url)

            return urls

        except Exception as e:
            logger.error(f"解析AI响应失败: {e}")
            return []

    def _is_category_page(self, url: str) -> bool:
        """
        判断URL是否是分类页

        分类页特征：
        - 包含 /category/, /tag/, /section/, /topic/
        - 包含 .php3, .php (常见的分类页后缀)
        - 包含 reviews, news, videos 等关键词（但不是具体文章）
        """
        category_keywords = [
            '/category/', '/tag/', '/section/', '/topic/',
            'reviews.php3', 'news.php3', 'videos.php3',
            'deals.php3', 'network-bands.php3',
            '/reviews/', '/news/', '/videos/'
        ]

        url_lower = url.lower()
        return any(keyword in url_lower for keyword in category_keywords)

    def collect_articles_with_ai_discovery(
        self,
        rss_url: str,
        max_articles: int = 10
    ) -> List[Dict[str, Any]]:
        """
        一站式：AI发现 + 分类页深度挖掘 + Bright Data采集

        优化策略：
        1. 从首页提取URL
        2. 识别分类页（如/reviews.php3）
        3. 访问分类页，再次用AI提取文章URL
        4. 合并所有URL后采集

        Args:
            rss_url: 失败的RSS URL
            max_articles: 最多采集多少篇文章

        Returns:
            完整文章列表
        """
        try:
            logger.info(f"开始AI驱动的文章发现（V2 - 深度挖掘）: {rss_url}")

            # 1. 提取主域名
            main_url = self.extract_main_domain(rss_url)
            logger.info(f"主域名: {main_url}")

            # 2. 获取首页HTML
            html = self.fetch_homepage_html(main_url)
            if not html:
                logger.error("无法获取首页HTML")
                return []

            # 3. 用AI提取URL（可能包含分类页）
            all_urls = self.discover_articles_with_ai(html, main_url, max_articles * 3)

            if not all_urls:
                logger.error("AI未能提取到任何URL")
                return []

            logger.info(f"AI提取到{len(all_urls)}个URL")

            # 4. 识别分类页和文章页
            category_urls = []
            article_urls = []

            for url in all_urls:
                if self._is_category_page(url):
                    category_urls.append(url)
                    logger.info(f"  识别为分类页: {url[:70]}")
                else:
                    article_urls.append(url)

            logger.info(f"分类页: {len(category_urls)}个, 文章页: {len(article_urls)}个")

            # 5. 如果有分类页，深度挖掘（从分类页再提取文章URL）
            if category_urls:
                logger.info(f"发现分类页，开始深度挖掘...")
                max_category_pages = min(3, len(category_urls))  # 最多访问3个分类页

                for i, category_url in enumerate(category_urls[:max_category_pages], 1):
                    logger.info(f"[{i}/{max_category_pages}] 访问分类页: {category_url[:70]}")

                    try:
                        # 获取分类页HTML
                        category_html = self.fetch_homepage_html(category_url)
                        if not category_html:
                            logger.warning(f"  无法访问分类页")
                            continue

                        # 从分类页用AI提取文章URL
                        category_article_urls = self.discover_articles_with_ai(
                            category_html,
                            main_url,
                            max_articles * 2
                        )

                        logger.info(f"  从分类页提取到{len(category_article_urls)}个URL")

                        # 过滤掉分类页，只保留文章页
                        for url in category_article_urls:
                            if not self._is_category_page(url) and url not in article_urls:
                                article_urls.append(url)

                    except Exception as e:
                        logger.error(f"  挖掘分类页失败: {e}")
                        continue

                logger.info(f"深度挖掘完成，共有{len(article_urls)}个文章URL")

            # 6. 采集文章URL
            if not article_urls:
                logger.error("没有找到任何文章URL")
                return []

            logger.info(f"开始采集{len(article_urls)}个文章URL...")

            collected = []
            for i, url in enumerate(article_urls, 1):
                try:
                    logger.info(f"[{i}/{len(article_urls)}] 采集: {url[:70]}...")

                    # 直接采集（不做HEAD验证，避免被拦截）
                    article = self.bright_data.fetch_article(url)

                    if article and 'content' in article and len(article['content']) > 500:
                        article['_collector'] = 'AI_Discovery_Deep'
                        article['_discovery_method'] = 'deepseek_ai_with_category_deep_mining'
                        article['_source_rss'] = rss_url
                        collected.append(article)

                        logger.success(f"  成功: {article.get('title', 'Untitled')[:50]}")
                    else:
                        logger.warning(f"  失败: 内容不足或为空")

                except Exception as e:
                    logger.error(f"  异常: {e}")
                    continue

                # 达到目标数量就停止
                if len(collected) >= max_articles:
                    logger.info(f"已达到目标数量({max_articles}篇)，停止采集")
                    break

            logger.success(f"AI驱动采集完成: 获得了{len(collected)}篇有效文章")
            return collected

        except Exception as e:
            logger.error(f"AI驱动采集失败: {e}")
            return []


# 全局实例
_ai_discovery = None

def get_ai_discovery() -> AIArticleDiscovery:
    """获取AI文章发现器实例"""
    global _ai_discovery
    if _ai_discovery is None:
        _ai_discovery = AIArticleDiscovery()
    return _ai_discovery
