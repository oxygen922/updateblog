"""
DeepSeek AI客户端 - 用于AI文章发现
"""
from typing import Optional

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from ..utils.logger import get_logger
from ..utils.config import config

logger = get_logger()


class DeepSeekClient:
    """DeepSeek AI客户端"""

    def __init__(self):
        """初始化DeepSeek客户端"""
        if not OpenAI:
            raise ImportError("openai package is required. Run: pip install openai")

        self.api_key = config.deepseek.api_key
        self.base_url = config.deepseek.base_url

        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

        logger.info("DeepSeek AI客户端初始化完成")

    def chat(
        self,
        prompt: str,
        model: str = "deepseek-chat",
        max_tokens: int = 2000,
        temperature: float = 0.7
    ) -> Optional[str]:
        """
        发送聊天请求

        Args:
            prompt: 用户提示词
            model: 模型名称
            max_tokens: 最大token数
            temperature: 温度参数

        Returns:
            AI响应文本，失败返回None
        """
        try:
            logger.debug(f"发送DeepSeek请求 (model={model}, max_tokens={max_tokens})")

            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "你是一个专业的网页分析助手。"},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=max_tokens,
                temperature=temperature
            )

            if response and response.choices:
                result = response.choices[0].message.content.strip()
                logger.success(f"DeepSeek响应成功: {len(result)} 字符")
                return result
            else:
                logger.error("DeepSeek返回空响应")
                return None

        except Exception as e:
            logger.error(f"DeepSeek请求失败: {e}")
            return None


# 全局实例
_deepseek_client = None

def get_deepseek_client() -> DeepSeekClient:
    """获取DeepSeek客户端实例"""
    global _deepseek_client
    if _deepseek_client is None:
        _deepseek_client = DeepSeekClient()
    return _deepseek_client
