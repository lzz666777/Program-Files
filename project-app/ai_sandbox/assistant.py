"""AI 助手沙盒页面。

以用户提供的“AI对话网页[流式].py”为交互基础，改成项目内页面：
- 保留“真假大肥鱼”、大肥鱼头像、流式输出和个性设置；
- 增加项目站点数据上下文；
- 模型配置优先读 Streamlit Secrets；
- 输入框放在右侧玻璃面板内部，不再使用全局 st.chat_input。
"""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st
from openai import OpenAI

from .context import build_context, station_names
from .prompts import SYSTEM_PROMPT


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def _inject_style() -> None:
    st.html(
        """
        <style>
        .st-key-ai_panel {
          position: relative;
          isolation: isolate;
          min-height: calc(100vh - 150px);
        }
        .st-key-ai_panel::before {
          content: "";
          position: absolute;
          top: -80px;
          right: -40px;
          width: 260px;
          height: 260px;
          border-radius: 50%;
          background: radial-gradient(circle, rgba(91,155,213,.26), rgba(91,155,213,0) 68%);
          filter: blur(8px);
          pointer-events: none;
          z-index: -1;
        }
        .st-key-ai_panel h1 {
          font-weight: 800 !important;
          letter-spacing: -0.04em;
          margin-bottom: .35rem !important;
          background: linear-gradient(115deg, #12302b 8%, #1f4e79 52%, #5b9bd5 100%);
          -webkit-background-clip: text;
          background-clip: text;
          -webkit-text-fill-color: transparent;
        }
        .st-key-ai_panel .st-key-ai_model_box,
        .st-key-ai_panel .st-key-ai_scope_box {
          background: linear-gradient(135deg, rgba(255,255,255,.68), rgba(255,255,255,.40)) !important;
          border: 1px solid rgba(255,255,255,.82) !important;
          border-radius: 20px !important;
          box-shadow: 0 14px 36px rgba(18,48,43,.07), inset 0 1px 0 rgba(255,255,255,.75);
          backdrop-filter: blur(18px) saturate(160%);
          -webkit-backdrop-filter: blur(18px) saturate(160%);
          overflow: hidden;
        }
        .st-key-ai_panel .st-key-ai_model_box summary,
        .st-key-ai_panel .st-key-ai_scope_box summary {
          padding: 12px 16px !important;
          font-weight: 700 !important;
          color: #1f4e79 !important;
        }
        .st-key-ai_panel .st-key-ai_model_box [data-testid="stExpanderDetails"],
        .st-key-ai_panel .st-key-ai_scope_box [data-testid="stExpanderDetails"] {
          padding: 0 16px 14px !important;
        }
        .st-key-ai_panel [data-testid="stChatMessage"] {
          background: linear-gradient(135deg, rgba(255,255,255,.70), rgba(255,255,255,.48)) !important;
          border: 1px solid rgba(255,255,255,.80) !important;
          border-radius: 20px !important;
          box-shadow: 0 10px 28px rgba(18,48,43,.06);
          padding: 12px 16px !important;
          margin-bottom: 12px !important;
          backdrop-filter: blur(16px);
          -webkit-backdrop-filter: blur(16px);
        }
        .st-key-ai_panel [data-testid="stChatMessage"] p {
          line-height: 1.7 !important;
          color: #213b3a !important;
        }
        .st-key-ai_panel [data-testid="stForm"] {
          background: linear-gradient(135deg, rgba(255,255,255,.78), rgba(255,255,255,.54)) !important;
          border: 1px solid rgba(255,255,255,.88) !important;
          border-radius: 20px !important;
          padding: 10px 12px !important;
          box-shadow: 0 16px 38px rgba(18,48,43,.10), inset 0 1px 0 rgba(255,255,255,.8);
          backdrop-filter: blur(20px) saturate(170%);
          -webkit-backdrop-filter: blur(20px) saturate(170%);
        }
        .st-key-ai_panel [data-testid="stForm"] [data-testid="stTextInputRootElement"] {
          border-radius: 14px !important;
          background: rgba(255,255,255,.70) !important;
          border-color: rgba(31,78,121,.14) !important;
        }
        .st-key-ai_panel [data-testid="stForm"] button {
          border: 0 !important;
          border-radius: 14px !important;
          background: linear-gradient(135deg, #2f6fb0, #1f4e79) !important;
          color: #fff !important;
          font-weight: 700 !important;
          box-shadow: 0 8px 20px rgba(31,78,121,.24);
        }
        .st-key-ai_panel [data-testid="stForm"] button:hover {
          background: linear-gradient(135deg, #3b82c4, #245d91) !important;
          transform: translateY(-1px);
        }
        .ai-empty {
          height: 300px;
          display: flex;
          align-items: center;
          justify-content: center;
          position: relative;
          margin: 8px 0 2px;
        }
        .ai-empty-ring {
          width: 150px;
          height: 150px;
          border-radius: 50%;
          border: 1px solid rgba(31,78,121,.16);
          box-shadow:
            0 0 0 22px rgba(47,111,176,.045),
            0 0 0 44px rgba(47,111,176,.025);
          animation: ai-breathe 4.5s ease-in-out infinite;
        }
        .ai-empty-core {
          position: absolute;
          width: 58px;
          height: 58px;
          border-radius: 18px;
          display: flex;
          align-items: center;
          justify-content: center;
          color: #fff;
          font-size: 25px;
          background: linear-gradient(135deg, #5b9bd5, #1f4e79);
          box-shadow: 0 16px 34px rgba(31,78,121,.24);
        }
        @keyframes ai-breathe {
          0%, 100% { transform: scale(.92); opacity: .65; }
          50% { transform: scale(1.04); opacity: 1; }
        }
        @media (max-width: 700px) {
          .ai-empty { height: 220px; }
          .ai-empty-ring { width: 110px; height: 110px; }
        }
        .st-key-ai_panel .st-key-ai_sandbox_clear button {
          border-radius: 999px !important;
          border: 1px solid rgba(31,78,121,.14) !important;
          background: rgba(255,255,255,.50) !important;
          color: #1f4e79 !important;
          font-weight: 600 !important;
          box-shadow: 0 6px 18px rgba(18,48,43,.05);
        }
        .st-key-ai_panel .st-key-ai_sandbox_clear button:hover {
          background: rgba(255,255,255,.82) !important;
          border-color: rgba(31,78,121,.26) !important;
        }
        .st-key-ai_panel [data-testid="stSelectbox"] > div > div {
          border-radius: 14px !important;
        }
        </style>
        """
    )


def _secret_ai() -> dict:
    try:
        cfg = st.secrets["ai"]
        return {k: str(v) for k, v in dict(cfg).items()}
    except Exception:
        return {}


def _pick_api_key(secret: dict) -> str:
    typed = str(st.session_state.get("ai_sandbox_api_key_input", "") or "").strip()
    return typed or secret.get("api_key", "") or os.getenv("DEEPSEEK_API_KEY", "")


def _query_station() -> str | None:
    try:
        value = st.query_params.get("station")
        if isinstance(value, list):
            return value[0] if value else None
        return value
    except Exception:
        return None


def _fmt(value, digits: int = 1) -> str:
    try:
        return f"{float(value):.{digits}f}"
    except Exception:
        return str(value)


def _demo_answer(df: pd.DataFrame, station: str, question: str) -> str:
    if df is None or df.empty:
        return "当前没有站点数据。请先在侧边栏上传 CSV，或使用示例数据。"

    if "反馈" in question:
        return (
            "演示模式暂不读取反馈表；配置模型后，AI 可以结合反馈数据做分类和总结。\n\n"
            "当前可以先在“反馈中心”查看结构化反馈，再回到这里提问。"
        )

    if any(k in question for k in ("选中站点", "当前站点")) and (
        not station or station == "全部站点"
    ):
        return "请先在“分析范围”里选择一个具体站点，我再解释它的价格、账单和全成本。"

    if station and station != "全部站点":
        hit = df[df["station_name"] == station] if "station_name" in df.columns else df.iloc[0:0]
        if hit.empty:
            return f"当前数据中没有找到站点：{station}。"
        row = hit.iloc[0]

        if any(k in question for k in ("账单", "贵", "价格", "成本", "偏差")):
            return (
                f"**{station}** 的价格情况：\n\n"
                f"- 平台价：¥{_fmt(row.get('platform_price', 0), 2)}/度\n"
                f"- 实地实付：¥{_fmt(row.get('field_price', 0), 2)}/度\n"
                f"- 价格偏差：{_fmt(row.get('price_deviation', 0), 1)}%\n"
                f"- 全成本：约 ¥{_fmt(row.get('full_cost_60', 0), 0)}\n"
                f"- 证据等级：{row.get('evidence', '未标注')}\n\n"
                "偏差为正表示现场比平台标价更贵。建议结合电费、服务费、停车费分项核对；"
                "全成本按充 60 度、停车 1 小时估算。"
            )

        return (
            f"**{station}** 的关键指标：\n\n"
            f"- 区域：{row.get('district', '未标注')}\n"
            f"- 运营商：{row.get('operator', '未标注')}\n"
            f"- 桩数：{row.get('piles', '未标注')}\n"
            f"- 价格偏差：{_fmt(row.get('price_deviation', 0), 1)}%\n"
            f"- 全成本：约 ¥{_fmt(row.get('full_cost_60', 0), 0)}\n"
            f"- 等待时间：{_fmt(row.get('queue', 0), 1)} 分钟\n"
            f"- 空闲误判率：{_fmt(float(row.get('fake_idle', 0)) * 100, 1)}%\n"
            f"- 证据等级：{row.get('evidence', '未标注')}\n\n"
            "数据口径：空闲误判率是显示空闲但实际不可用的比例。"
        )

    if any(k in question for k in ("推荐", "哪个", "便宜", "等待", "找")):
        cols = [
            c
            for c in ["station_name", "full_cost_60", "price_deviation", "queue", "fake_idle"]
            if c in df.columns
        ]
        if not cols:
            return "当前数据缺少全成本或价格字段，无法做推荐。"
        view = df.copy()
        want_quality = any(k in question for k in ("偏差", "误判", "可靠"))
        if want_quality and {"price_deviation", "fake_idle"}.issubset(view.columns):
            view["_demo_score"] = (
                pd.to_numeric(view["price_deviation"], errors="coerce").fillna(999)
                + pd.to_numeric(view["fake_idle"], errors="coerce").fillna(1) * 100
            )
            view = view.sort_values("_demo_score", ascending=True)
        elif "full_cost_60" in view.columns:
            view = view.sort_values("full_cost_60", ascending=True)
        view = view.head(3)
        if want_quality:
            lines = ["按价格偏差和空闲误判率综合排序，先看这三个站：\n"]
        else:
            lines = ["按全成本从低到高，先看这三个站：\n"]
        for _, row in view.iterrows():
            lines.append(
                f"- **{row.get('station_name', '未命名')}**："
                f"全成本 ¥{_fmt(row.get('full_cost_60', 0), 0)}，"
                f"偏差 {_fmt(row.get('price_deviation', 0), 1)}%，"
                f"等待 {_fmt(row.get('queue', 0), 1)} 分钟，"
                f"空闲误判率 {_fmt(float(row.get('fake_idle', 0)) * 100, 1)}%。"
            )
        lines.append("\n这是演示模式下的简单排序；配置模型后可结合等待、可靠性和用户偏好做解释。")
        return "\n".join(lines)

    return (
        "当前是演示模式，可以回答：\n\n"
        "- 某个站点的价格、全成本、等待时间；\n"
        "- 按全成本排序的站点推荐；\n"
        "- 价格偏差、空闲误判率的口径解释。\n\n"
        "在“模型配置”里填入 API Key 后，会用大模型结合当前数据做更自然的解释。"
    )


def _messages() -> list[dict]:
    return st.session_state.setdefault("ai_sandbox_messages", [])


def _render_history() -> None:
    for msg in _messages():
        avatar = ":material/account_circle:" if msg["role"] == "user" else ":material/psychology:"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])


def _stream_answer(df: pd.DataFrame, station: str, question: str, config: dict) -> None:
    messages = _messages()
    messages.append({"role": "user", "content": question})

    with st.chat_message("user", avatar=":material/account_circle:"):
        st.markdown(question)

    if not config["api_key"]:
        with st.spinner("大肥鱼正在翻数据..."):
            answer = _demo_answer(df, station, question)
        with st.chat_message("assistant", avatar=":material/psychology:"):
            st.markdown(answer)
        messages.append({"role": "assistant", "content": answer})
        return

    context = build_context(df, station)
    system = (
        f"{SYSTEM_PROMPT}\n\n"
        f"当前数据：\n{context}"
    )

    try:
        client = OpenAI(api_key=config["api_key"], base_url=config["base_url"])
        response = client.chat.completions.create(
            model=config["model"],
            messages=[
                {"role": "system", "content": system},
                *messages[-10:],
            ],
            stream=True,
        )

        placeholder = st.empty()
        full_message = ""
        for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                full_message += delta
                placeholder.chat_message(
                    "assistant", avatar=":material/psychology:"
                ).markdown(full_message)

        if not full_message:
            raise RuntimeError("模型返回了空内容。")

        messages.append({"role": "assistant", "content": full_message})

    except Exception as exc:
        st.error(f"模型调用失败：{exc}")
        # 本轮用户消息保留，方便用户直接重试
        st.caption("可以检查 API Key、Base URL、模型名，或稍后重试。")


def render_ai_sandbox() -> None:
    _inject_style()
    with st.container(key="ai_panel"):
        _render_ai_content()


def _render_ai_content() -> None:
    st.title("真假大肥鱼", icon="👾")

    df = st.session_state.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        st.warning("当前没有站点数据。请先在侧边栏上传 CSV，或使用示例数据。")
        return
    names = station_names(df)

    secret = _secret_ai()

    with st.expander("模型配置", key="ai_model_box", expanded=not bool(secret.get("api_key") or os.getenv("DEEPSEEK_API_KEY"))):
        st.text_input(
            "API Key",
            type="password",
            key="ai_sandbox_api_key_input",
            placeholder="已从 Secrets 读取，留空使用 Secrets" if secret.get("api_key") else "sk-...",
        )
        c1, c2 = st.columns(2)
        with c1:
            st.text_input(
                "Base URL",
                value=secret.get("base_url", DEFAULT_BASE_URL),
                key="ai_sandbox_base_url_input",
            )
        with c2:
            st.text_input(
                "模型名",
                value=secret.get("model", DEFAULT_MODEL),
                key="ai_sandbox_model_input",
            )

    with st.expander("分析范围", key="ai_scope_box", expanded=False):
        default_index = 0
        query = _query_station()
        if query and query in names:
            default_index = names.index(query) + 1
        station = st.selectbox(
            "分析范围",
            ["全部站点", *names],
            index=default_index,
            key="ai_sandbox_station",
        )

    api_key = _pick_api_key(secret)
    base_url = str(
        st.session_state.get("ai_sandbox_base_url_input", secret.get("base_url", DEFAULT_BASE_URL))
        or DEFAULT_BASE_URL
    )
    model = str(
        st.session_state.get("ai_sandbox_model_input", secret.get("model", DEFAULT_MODEL))
        or DEFAULT_MODEL
    )
    config = {"api_key": api_key, "base_url": base_url, "model": model}

    _, top_right = st.columns([4, 1])
    with top_right:
        if st.button("清空对话", key="ai_sandbox_clear", width="stretch"):
            st.session_state.ai_sandbox_messages = []
            st.rerun()

    if not _messages():
        st.html(
            """
            <div class="ai-empty">
              <div class="ai-empty-ring"></div>
              <div class="ai-empty-core">✦</div>
            </div>
            """
        )

    _render_history()

    with st.form("ai_sandbox_ask_form", clear_on_submit=True, border=False):
        q_col, send_col = st.columns([5, 1])
        question = q_col.text_input(
            "你的问题",
            placeholder="快来投喂大肥鱼：问站点、价格、等待或指标",
            label_visibility="collapsed",
        )
        submitted = send_col.form_submit_button("投喂", width="stretch")

    if submitted and question.strip():
        _stream_answer(df, station, question.strip(), config)
        st.rerun()
