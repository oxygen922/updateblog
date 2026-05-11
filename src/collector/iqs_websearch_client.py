"""
阿里云IQS WebSearch客户端 - LiteAdvanced引擎

专门用于处理WebSearch UnifiedSearch接口的SSL连接问题
"""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from urllib3.util.ssl_ import create_urllib3_context
from typing import Dict, Any, List, Optional
import ssl
import urllib3

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class IQSWebSearchClient:
    """阿里云IQS WebSearch客户端 - LiteAdvanced引擎"""

    def __init__(
        self,
        access_key_id: str = None,
        access_key_secret: str = None
    ):
        """
        初始化IQS WebSearch客户端

        Args:
            access_key_id: 阿里云Access Key ID
            access_key_secret: 阿里云Access Key Secret
        """
        self.access_key_id = access_key_id or config.iqs.access_key_id
        self.access_key_secret = access_key_secret or config.iqs.access_key_secret

        # WebSearch API地址
        self.search_url = "https://cloud-iqs.aliyuncs.com/search/unified"

        # 创建session并配置重试策略
        self.session = self._create_session()

        logger.info("IQS WebSearch客户端初始化完成")

    def _create_session(self) -> requests.Session:
        """
        创建配置好的requests Session

        Returns:
            配置好的Session对象
        """
        session = requests.Session()

        # 禁用SSL警告（仅用于测试网络连通性）
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        # 创建自定义SSL上下文（尝试使用TLSv1.2）
        try:
            ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLSv1_2)
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

            # 创建自定义HTTPAdapter
            class SSLAdapter(HTTPAdapter):
                def init_poolmanager(self, *args, **kwargs):
                    kwargs['ssl_context'] = ssl_context
                    return super().init_poolmanager(*args, **kwargs)

            adapter = SSLAdapter(max_retries=3)
        except Exception as e:
            logger.warning(f"创建SSL上下文失败: {e}，使用默认配置")
            adapter = HTTPAdapter(max_retries=3)

        # 配置重试策略
        retry_strategy = Retry(
            total=3,  # 总共重试3次
            backoff_factor=1,  # 重试间隔：1, 2, 4秒
            status_forcelist=[429, 500, 502, 503, 504],  # 这些状态码会重试
            allowed_methods=["POST"]  # 只对POST请求重试
        )

        adapter.max_retries = retry_strategy
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        # 设置默认headers
        session.headers.update({
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.access_key_id}:{self.access_key_secret}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })

        # 设置SSL选项
        session.verify = False

        return session

    def search_lite_advanced(
        self,
        query: str,
        num_results: int = 10,
        time_range: str = "OneMonth"
    ) -> List[Dict[str, Any]]:
        """
        使用LiteAdvanced引擎进行语义搜索

        Args:
            query: 搜索查询（支持自然语言）
            num_results: 返回结果数量
            time_range: 时间范围（OneWeek, OneMonth, OneYear, All）

        Returns:
            搜索结果列表
        """
        try:
            logger.info(f"开始IQS WebSearch: {query}")

            # 构建请求参数
            payload = {
                "query": query,
                "engineType": "LiteAdvanced",
                "contents": {
                    "summary": True,       # 返回摘要（500字左右）
                    "mainText": True,      # 返回正文
                    "markdownText": False,  # 不需要Markdown格式
                    "rerankScore": True    # 返回相关性评分
                },
                "advancedParams": {
                    "numResults": num_results,
                    "timeRange": time_range
                }
            }

            # 发送请求（使用session，自动重试）
            response = self.session.post(
                self.search_url,
                json=payload,
                timeout=30
            )

            if response.status_code != 200:
                logger.error(f"IQS WebSearch失败: HTTP {response.status_code}")
                logger.error(f"响应内容: {response.text[:200]}")
                return []

            data = response.json()

            if "data" not in data:
                logger.error(f"IQS返回数据格式错误: {data}")
                return []

            results = data["data"]

            # 解析搜索结果
            parsed_results = []
            for item in results:
                if isinstance(item, dict):
                    parsed_results.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "snippet": item.get("snippet", ""),
                        "score": item.get("score", 0),
                        "engine": "IQS_LiteAdvanced"
                    })

            logger.info(f"IQS WebSearch成功: 找到{len(parsed_results)}个结果")
            return parsed_results

        except requests.exceptions.SSLError as e:
            logger.error(f"SSL连接错误: {e}")
            logger.error("建议检查网络环境或联系阿里云技术支持")
            return []
        except requests.exceptions.Timeout:
            logger.error("请求超时")
            return []
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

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
            合并后的搜索结果列表（按score排序）
        """
        all_results = []

        for idx, query in enumerate(queries, 1):
            logger.info(f"搜索查询 {idx}/{len(queries)}: {query}")

            results = self.search_lite_advanced(
                query=query,
                num_results=num_results_per_query
            )

            # 添加查询信息
            for result in results:
                result["query"] = query

            all_results.extend(results)

        # 按score排序并去重
        unique_results = self._deduplicate_and_sort(all_results)

        logger.info(f"批量搜索完成: {len(unique_results)}个唯一结果")
        return unique_results

    def _deduplicate_and_sort(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        去重并按score排序

        Args:
            results: 搜索结果列表

        Returns:
            去重排序后的结果列表
        """
        # 去重（按URL）
        seen_urls = set()
        unique_results = []

        for result in results:
            url = result.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append(result)

        # 按score排序（高分在前）
        unique_results.sort(key=lambda x: x.get("score", 0), reverse=True)

        return unique_results

    def close(self):
        """关闭session"""
        if self.session:
            self.session.close()


def test_iqs_websearch():
    """测试IQS WebSearch功能"""
    print("=" * 70)
    print("测试IQS WebSearch客户端")
    print("=" * 70)

    client = IQSWebSearchClient()

    # 测试单个查询
    print("\n[测试1] 单个查询搜索")
    results = client.search_lite_advanced(
        query="AI人工智能技术发展趋势2026",
        num_results=3
    )

    print(f"找到{len(results)}个结果:")
    for idx, result in enumerate(results, 1):
        print(f"\n{idx}. {result.get('title', 'Unknown')[:60]}...")
        print(f"   URL: {result.get('url', 'Unknown')[:60]}...")
        print(f"   摘要长度: {len(result.get('snippet', ''))}字符")
        print(f"   评分: {result.get('score', 0):.2f}")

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
        print(f"   评分: {result.get('score', 0):.2f}")

    client.close()

    return len(results) > 0


if __name__ == "__main__":
    try:
        success = test_iqs_websearch()
        print(f"\n测试{'成功' if success else '失败'}")
    except Exception as e:
        print(f"\n测试异常: {e}")
        import traceback
        traceback.print_exc()
