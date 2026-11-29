"""AI 助手沙盒。

主程序只需要：

    from ai_sandbox import render_ai_sandbox

    def page_ai():
        render_ai_sandbox()

把 AI 页面交给这个包，主程序不需要关心模型调用、上下文和聊天状态。
"""

from .assistant import render_ai_sandbox

__all__ = ["render_ai_sandbox"]
