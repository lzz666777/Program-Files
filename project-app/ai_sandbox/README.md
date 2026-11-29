# AI 助手沙盒（ai_sandbox）

这是从主程序拆出来的独立 AI 模块，主程序只调用：

```python
from ai_sandbox import render_ai_sandbox
```

页面入口：

```python
def page_ai():
    render_ai_sandbox()
```

## 文件结构

```text
ai_sandbox/
├── __init__.py      对外只暴露 render_ai_sandbox
├── assistant.py     Streamlit 页面、聊天状态、配置
├── client.py        OpenAI 兼容 /chat/completions 客户端
├── context.py       把站点数据整理成模型上下文
├── prompts.py       系统提示词与示例问题
└── README.md
```

## 配置

### 方式一：Streamlit Secrets（推荐）

```toml
[ai]
api_key = "sk-..."
base_url = "https://api.deepseek.com"
model = "deepseek-chat"
```

通义千问示例：

```toml
[ai]
api_key = "sk-..."
base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
model = "qwen-plus"
```

### 方式二：页面里的“模型配置”

在 AI 助手页面的“模型配置”里临时填写 API Key、Base URL、模型名。

- 只保存在当前浏览器会话；
- 不写入文件；
- 刷新后清空；
- Secrets 优先作为默认值。

## 设计边界

- 只读数据：不写数据库、不改治理沙盘参数；
- 没有 API Key 时自动进入演示模式；
- 演示模式只做确定性计算和解释，不编造数据；
- 模型回答必须基于 `context.py` 提供的站点数据；
- 不具备联网、抓取、执行 SQL 的能力。

## 扩展建议

1. **账单解释**：在 `assistant.py` 增加专门的 prompt，把电费/服务费/停车费分项传入。
2. **反馈总结**：在 `context.py` 增加反馈数据读取；反馈量大时再接 Supabase。
3. **工具调用**：在 `assistant.py` 里先做 Python 筛选/计算，再把结果交给模型解释；不要让模型直接算数。
4. **流式输出**：`client.py` 目前是非流式；要流式可增加 SSE 解析。
5. **数据导入**：建议单独做 `data_import` 模块，不要和 AI 聊天混在一起。

## 独立调试

主程序运行时，Streamlit 会自动把 `C:\电脑应用\Python\Program files` 加入模块路径，所以：

```python
from ai_sandbox import render_ai_sandbox
```

可以直接使用。

如果以后把包移动到别处，需要保证包目录在 Python 路径中，或把 `ai_sandbox` 复制到项目根目录。
