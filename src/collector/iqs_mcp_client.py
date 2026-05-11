"""
阿里云IQS MCP客户端 - 使用MCP协议接入

支持轻量版搜索工具（iqs-mcp-server-litesearch）
通过web_search接口进行语义搜索
"""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Dict, Any, List, Optional
import json
import ssl
import urllib3

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class IQSMCPClient:
    """阿里云IQS MCP客户端 - 轻量版搜索工具"""

    def __init__(
        self,
        api_key: str = None
    ):
        """
        初始化IQS MCP客户端

        Args:
            api_key: 阿里云IPAAS API Key (X-API-Key)
        """
        # 使用新的MCP API Key
        self.api_key = api_key or "ogRfiXK6hOvvyodPoDimKFPbE2XjMwQ2OWZlYjRmMQ"

        # MCP服务器地址（轻量版搜索工具）
        self.mcp_url = "https://iqs-mcp.aliyuncs.com/mcp-servers/iqs-mcp-server-litesearch"

        # 创建session并配置重试策略
        self.session = self._create_session()

        logger.info("IQS MCP客户端初始化完成（轻量版搜索工具）")

    def _create_session(self) -> requests.Session:
        """
        创建配置好的requests Session

        Returns:
            配置好的Session对象
        """
        session = requests.Session()

        # 禁用SSL警告
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        # 创建自定义SSL上下文（使用TLSv1.2）
        try:
            ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLSv1_2)
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

            # 创建自定义HTTPAdapter
            class SSLAdapter(HTTPAdapter):
                def init_poolmanager(self, *args, **kwargs):
                    kwargs['ssl_context'] = ssl_context
                    return super().init_poolmanager(*args, **kwargs)

            adapter = SSLAdapter()
        except Exception as e:
            logger.warning(f"创建SSL上下文失败: {e}，使用默认配置")
            adapter = HTTPAdapter()

        # 配置重试策略
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"]
        )

        adapter.max_retries = retry_strategy
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        # 设置默认headers
        session.headers.update({
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })

        # 设置SSL选项
        session.verify = False

        return session

    def web_search(
        self,
        query: str,
        num_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        使用web_search接口进行语义搜索

        Args:
            query: 搜索问题（长度：>=2 and <=500）
            num_results: 期望返回的结果数量（MCP服务器可能会返回更多）

        Returns:
            搜索结果列表
        """
        try:
            logger.info(f"开始IQS MCP web_search: {query}")

            # 验证查询长度
            if len(query) < 2 or len(query) > 500:
                logger.error(f"查询长度无效: {len(query)}，要求：2-500字符")
                return []

            # 构建MCP请求
            # MCP协议格式：调用web_search工具
            payload = {
                "name": "web_search",
                "arguments": {
                    "query": query
                }
            }

            # 发送请求到MCP服务器（使用HTTP POST）
            response = self.session.post(
                self.mcp_url,
                json=payload,
                timeout=30
            )

            # 记录原始响应用于调试
            logger.debug(f"HTTP状态码: {response.status_code}")
            logger.debug(f"响应头: {dict(response.headers)}")
            logger.debug(f"响应体长度: {len(response.content)}字节")
            logger.debug(f"响应体内容: {response.text[:500]}")

            # MCP服务器可能返回202（Accepted）
            if response.status_code not in [200, 202]:
                logger.error(f"IQS MCP请求失败: HTTP {response.status_code}")
                logger.error(f"响应内容: {response.text[:500]}")
                return []

            # 检查响应体是否为空
            if not response.content or len(response.content) == 0:
                logger.error("MCP服务器返回空响应体（可能是异步处理）")
                return []

            # 解析MCP响应
            try:
                response_data = response.json()
            except json.JSONDecodeError as e:
                logger.error(f"JSON解析失败: {e}")
                logger.error(f"原始响应文本: {response.text}")
                return []

            # MCP响应格式检查
            if "content" not in response_data:
                logger.error(f"MCP响应格式错误: {response_data}")
                return []

            # 提取搜索结果（从MCP的content字段中）
            content = response_data["content"]

            # MCP返回的content通常是文本格式（markdown）
            if isinstance(content, list):
                # 如果是列表，取第一个元素
                content_text = content[0].get("text", "") if content else ""
            elif isinstance(content, str):
                content_text = content
            elif isinstance(content, dict):
                content_text = content.get("text", "")
            else:
                content_text = str(content)

            # 解析markdown格式的搜索结果
            results = self._parse_markdown_results(content_text)

            # 限制结果数量
            results = results[:num_results]

            logger.info(f"IQS MCP web_search成功: 找到{len(results)}个结果")
            return results

        except requests.exceptions.SSLError as e:
            logger.error(f"SSL连接错误: {e}")
            return []
        except requests.exceptions.Timeout:
            logger.error("请求超时")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            logger.error(f"响应内容: {response.text[:500]}")
            return []
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

    def _parse_markdown_results(self, markdown_text: str) -> List[Dict[str, Any]]:
        """
        解析markdown格式的搜索结果

        Args:
            markdown_text: MCP返回的markdown文本

        Returns:
            解析后的搜索结果列表
        """
        results = []

        try:
            # 按标题分割（markdown标题格式：## 或 ###）
            import re

            # 移除多余的空行
            lines = [line.strip() for line in markdown_text.split('\n') if line.strip()]

            current_result = {}
            content_lines = []

            for line in lines:
                # 检测标题（### 或 ## 开头）
                if line.startswith('###') or line.startswith('##'):
                    # 保存上一个结果
                    if current_result:
                        if content_lines:
                            current_result['snippet'] = '\n'.join(content_lines)
                        results.append(current_result)

                    # 开始新结果
                    title = line.lstrip('#').strip()
                    current_result = {'title': title}
                    content_lines = []

                # 检测URL（http开头）
                elif line.startswith('http') or line.startswith('['):
                    # 提取URL
                    url_match = re.search(r'https?://[^\s\]]+', line)
                    if url_match:
                        current_result['url'] = url_match.group()

                # 检测其他元数据（如发布时间、来源等）
                elif ':' in line and not line.startswith('http'):
                    key_value = line.split(':', 1)
                    if len(key_value) == 2:
                        key = key_value[0].strip()
                        value = key_value[1].strip()
                        current_result[key] = value

                # 其他内容作为摘要
                else:
                    content_lines.append(line)

            # 保存最后一个结果
            if current_result:
                if content_lines:
                    current_result['snippet'] = '\n'.join(content_lines)
                results.append(current_result)

            # 添加默认值
            for result in results:
                if 'title' not in result:
                    result['title'] = 'Unknown'
                if 'url' not in result:
                    result['url'] = ''
                if 'snippet' not in result:
                    result['snippet'] = ''
                result['score'] = 1.0  # MCP不返回评分，使用默认值
                result['engine'] = 'IQS_MCP'

            logger.debug(f"解析了{len(results)}个搜索结果")

        except Exception as e:
            logger.error(f"解析markdown结果失败: {e}")
            # 解析失败时返回原始文本作为一个结果
            results = [{
                'title': 'Search Results',
                'url': '',
                'snippet': markdown_text,
                'score': 1.0,
                'engine': 'IQS_MCP'
            }]

        return results

    def search_multiple_queries(
        self,
        queries: List[str],
        num_results_per_query: int = 5
    ) -> List[Dict[str, Any]]:
        """
        批量搜索多个查询

        Args:
            queries: 搜索查询列表
            num_results_per_query: 每个查询返回的结果数量

        Returns:
            合并后的搜索结果列表（去重）
        """
        all_results = []

        for idx, query in enumerate(queries, 1):
            logger.info(f"搜索查询 {idx}/{len(queries)}: {query}")

            results = self.web_search(
                query=query,
                num_results=num_results_per_query
            )

            # 添加查询信息
            for result in results:
                result["query"] = query

            all_results.extend(results)

        # 去重（按URL）
        unique_results = self._deduplicate_by_url(all_results)

        logger.info(f"批量搜索完成: {len(unique_results)}个唯一结果")
        return unique_results

    def _deduplicate_by_url(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        按URL去重

        Args:
            results: 搜索结果列表

        Returns:
            去重后的结果列表
        """
        seen_urls = set()
        unique_results = []

        for result in results:
            url = result.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(result)
            elif not url:
                # 没有URL的结果也保留
                unique_results.append(result)

        return unique_results

    def close(self):
        """关闭session"""
        if self.session:
            self.session.close()


def test_iqs_mcp():
    """测试IQS MCP客户端"""
    print("=" * 70)
    print("测试IQS MCP客户端（轻量版搜索工具）")
    print("=" * 70)

    client = IQSMCPClient()

    # 测试单个查询
    print("\n[测试1] 单个查询搜索")
    results = client.web_search(
        query="AI artificial intelligence trends 2026",
        num_results=3
    )

    print(f"找到{len(results)}个结果:")
    for idx, result in enumerate(results, 1):
        print(f"\n{idx}. {result.get('title', 'Unknown')[:70]}...")
        if result.get('url'):
            print(f"   URL: {result.get('url', 'Unknown')[:70]}...")
        print(f"   摘要长度: {len(result.get('snippet', ''))}字符")
        if result.get('snippet'):
            print(f"   摘要: {result.get('snippet', '')[:100]}...")

    # 测试批量查询
    print("\n" + "=" * 70)
    print("[测试2] 批量查询搜索")
    queries = [
        "machine learning applications",
        "cloud computing trends"
    ]

    results = client.search_multiple_queries(
        queries=queries,
        num_results_per_query=2
    )

    print(f"找到{len(results)}个唯一结果:")
    for idx, result in enumerate(results[:5], 1):
        print(f"\n{idx}. {result.get('title', 'Unknown')[:60]}...")
        print(f"   查询: {result.get('query', 'Unknown')}")

    client.close()

    return len(results) > 0


if __name__ == "__main__":
    try:
        success = test_iqs_mcp()
        print(f"\n测试{'成功' if success else '失败'}")
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
