"""OpenAI 兼容 LLM 客户端 — 支持 DeepSeek、Qwen、OpenAI 等"""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # 加载当前工作目录下的 .env
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))  # 也尝试 backend/.env


class OpenAIClient:
    """OpenAI 兼容的 LLM 客户端

    通过环境变量配置：
        LLM_API_KEY  — API 密钥（必填）
        LLM_BASE_URL — API 地址（可选，默认 OpenAI）
        LLM_MODEL    — 模型名称（可选，默认 gpt-4o-mini）

    支持的 API 示例：
        DeepSeek:  LLM_BASE_URL=https://api.deepseek.com  LLM_MODEL=deepseek-chat
        Qwen:      LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1  LLM_MODEL=qwen-plus
        OpenAI:    LLM_API_KEY=sk-xxx  LLM_MODEL=gpt-4o-mini
    """

    def __init__(self):
        api_key = os.environ.get("LLM_API_KEY", "")
        if not api_key:
            raise ValueError("请设置环境变量 LLM_API_KEY")

        base_url = os.environ.get("LLM_BASE_URL", None)
        self._model = os.environ.get("LLM_MODEL", "gpt-4o-mini")

        self._client = OpenAI(
            api_key=api_key,
            base_url=base_url,
        )

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.7) -> str:
        """调用 LLM 返回回复文本"""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=512,
        )
        return response.choices[0].message.content or ""
