# AI 助手沙盒（ai_sandbox）

这是从主程序拆出来的独立 AI 模块，主程序只调用：

```python
from ai_sandbox import render_ai_sandbox

def page_ai():
    render_ai_sandbox()
```

## 页面来源

页面以 `AI对话网页[流式].py` 为交互基础，保留：

- “真假大肥鱼”标题和 logo；
- 大肥鱼个性设置；
- OpenAI SDK 流式输出；
- 聊天气泡。

同时做了项目化改造：

- 增加站点数据上下文；
- 模型配置优先读 Streamlit Secrets；
- 输入框放在右侧玻璃面板内部，不再使用全局 `st.chat_input`；
- 没有 API Key 时进入演示模式，不崩溃。

## 文件结构

```text
ai_sandbox/
├── __init__.py      对外只暴露 render_ai_sandbox
├── assistant.py     页面、聊天记录、流式输出、模型配置
├── context.py       把站点数据整理成模型上下文
├── prompts.py       项目系统提示词与示例问题
├── client.py        旧的 urllib 非流式客户端（保留作参考）
├── assets/
│   └── 大肥鱼.png   页面 logo
└── README.md
```

## 依赖

主项目 `requirements.txt` 需要：

```text
openai>=1.0
```

`assistant.py` 使用：

```python
from openai import OpenAI
client = OpenAI(api_key=..., base_url=...)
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

- 只保存在当前浏览器会话；
- 不写入文件；
- 刷新后清空；
- Secrets 优先作为默认值。

## 设计边界

- 只读数据：不写数据库、不改治理沙盘参数；
- 没有 API Key 时自动进入演示模式；
- 演示模式只做确定性计算和解释，不编造数据；
- 模型回答必须基于 `context.py` 提供的站点数据；
- 不联网、不抓取、不执行 SQL。

## 修改入口

- 改页面、聊天逻辑、提示词：`assistant.py`
- 改传入模型的字段：`context.py`
- 改项目系统规则：`prompts.py`
- 换模型/加流式细节：`assistant.py` 里的 `OpenAI` 调用
- 换 logo：替换 `assets/大肥鱼.png`
