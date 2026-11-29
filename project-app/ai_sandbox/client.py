"""OpenAI 兼容接口的最小客户端。

不依赖 openai SDK，直接用标准库 urllib 发 POST。
这样主项目不需要新增第三方依赖，也方便单独调试 AI 模块。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass


class AIError(RuntimeError):
    """调用模型失败时抛出，UI 可以直接展示 message。"""


@dataclass(frozen=True)
class AIConfig:
    api_key: str
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    timeout: int = 60


def _endpoint(base_url: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    if not base:
        base = "https://api.deepseek.com"
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def chat_completion(config: AIConfig, messages: list[dict]) -> str:
    """调用 /chat/completions，返回 assistant 文本。"""
    if not config.api_key:
        raise AIError("未配置 API Key，当前只能使用演示模式。")

    payload = {
        "model": config.model,
        "messages": messages,
        "temperature": 0.25,
        "stream": False,
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _endpoint(config.base_url),
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=config.timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise AIError(f"模型接口返回 HTTP {exc.code}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:
        raise AIError(f"模型接口连接失败：{exc.reason}") from exc
    except TimeoutError as exc:
        raise AIError("模型接口超时，请稍后重试。") from exc

    try:
        payload = json.loads(body)
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise AIError(f"模型返回格式无法解析：{body[:500]}") from exc

    content = (content or "").strip()
    if not content:
        raise AIError("模型返回了空内容，请重试或换一个模型。")
    return content
