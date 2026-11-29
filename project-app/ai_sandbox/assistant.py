"""AI 助手沙盒页面。

主程序只调用 render_ai_sandbox()，本文件负责：
- 模型配置（Secrets / 当前会话临时覆盖）
- 站点范围选择
- 聊天记录
- 上下文拼装
- 调用模型 / 演示模式
"""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from .client import AIConfig, AIError, chat_completion
from .context import build_context, station_names
from .prompts import QUICK_PROMPTS, SYSTEM_PROMPT


DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def _inject_layout_css() -> None:
    """把 Streamlit 的底部聊天框固定到右侧玻璃面板内部。

    主程序的 stMainBlockContainer 是 fixed 的右侧面板；st.chat_input 默认
    挂在页面底部的 stBottom 上，宽度会横跨整个视口。这里只约束 AI 页面的
    聊天框，不影响其他页面。
    """
    st.html(
        """
        <style>
        [data-testid="stBottom"] {
          position: fixed !important;
          left: auto !important;
          right: 22px !important;
          bottom: 18px !important;
          width: min(720px, calc(100vw - 340px)) !important;
          max-width: none !important;
          padding: 0 !important;
          background: transparent !important;
          z-index: 4 !important;
        }
        [data-testid="stBottomBlockContainer"] {
          width: 100% !important;
          max-width: 100% !important;
          padding: 0 22px 14px !important;
          background: transparent !important;
        }
        [data-testid="stChatInput"] {
          width: 100% !important;
          max-width: 100% !important;
        }
        [data-testid="stMainBlockContainer"]:has([data-testid="stChatInput"]) {
          padding-bottom: 100px !important;
        }
        body.hide-right [data-testid="stBottom"],
        body.panels-collapsed:not(.show-right) [data-testid="stBottom"] {
          opacity: 0 !important;
          pointer-events: none !important;
        }
        @media (max-width: 900px) {
          [data-testid="stBottom"] {
            left: 12px !important;
            right: 12px !important;
            bottom: 12px !important;
            width: auto !important;
          }
          [data-testid="stBottomBlockContainer"] {
            padding: 0 16px 12px !important;
          }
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


def _station_default(df: pd.DataFrame, names: list[str]) -> int:
    try:
        query = st.query_params.get("station")
        if isinstance(query, list):
            query = query[0] if query else None
        if query in names:
            return names.index(query) + 1
    except Exception:
        pass
    return 0


def _fmt(value, digits: int = 1) -> str:
    try:
        return f"{float(value):.{digits}f}"
    except Exception:
        return str(value)


def _station_row(df: pd.DataFrame, station: str):
    if df is None or df.empty or "station_name" not in df.columns:
        return None
    hit = df[df["station_name"] == station]
    return None if hit.empty else hit.iloc[0]


def _demo_answer(df: pd.DataFrame, station: str, question: str) -> str:
    """没有 API Key 时的确定性回答，方便先演示、调试 UI。"""
    if df is None or df.empty:
        return "当前没有站点数据。请先在侧边栏上传 CSV，或使用示例数据。"

    if "反馈" in question:
        return (
            "演示模式暂不读取反馈表；配置模型后，AI 可以结合反馈数据做分类和总结。\n\n"
            "当前可以先在“反馈中心”查看结构化反馈，再回到这里提问。"
        )

    if station and station != "全部站点":
        row = _station_row(df, station)
        if row is None:
            return f"当前数据中没有找到站点：{station}。"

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
        cols = [c for c in ["station_name", "full_cost_60", "price_deviation", "queue", "fake_idle"] if c in df.columns]
        if not cols:
            return "当前数据缺少全成本或价格字段，无法做推荐。"
        view = df.copy()
        want_quality = any(k in question for k in ("偏差", "误判", "可靠"))
        if want_quality and {"price_deviation", "fake_idle"}.issubset(view.columns):
            # 演示模式的综合排序：偏差越小、误判率越低越靠前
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


def _answer(df: pd.DataFrame, station: str, question: str, config: AIConfig) -> None:
    history = st.session_state.setdefault("ai_sandbox_messages", [])
    history.append({"role": "user", "content": question})

    if not config.api_key:
        answer = _demo_answer(df, station, question)
        history.append({"role": "assistant", "content": answer})
        return

    context = build_context(df, station)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n\n当前数据：\n" + context},
        *history[-8:],
    ]

    try:
        with st.spinner("AI 正在读取当前站点数据..."):
            answer = chat_completion(config, messages)
    except AIError as exc:
        st.error(str(exc))
        history.pop()  # 回滚本轮用户消息，允许重试
        return

    history.append({"role": "assistant", "content": answer})


def render_ai_sandbox() -> None:
    _inject_layout_css()
    st.title("AI 助手沙盒")
    st.caption("只读数据分析：解释账单、推荐站点、说明指标口径；不改数据库、不编造数据。")

    df = st.session_state.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        st.warning("当前没有站点数据。请先在侧边栏上传 CSV，或使用示例数据。")
        return

    secret = _secret_ai()
    names = station_names(df)

    with st.expander("模型配置（可选）", expanded=not bool(secret.get("api_key") or os.getenv("DEEPSEEK_API_KEY"))):
        st.caption("优先读取 Streamlit Secrets 的 [ai] 配置；这里填写的 Key 只保存在当前浏览器会话。")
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

    api_key = _pick_api_key(secret)
    base_url = str(st.session_state.get("ai_sandbox_base_url_input", secret.get("base_url", DEFAULT_BASE_URL)) or DEFAULT_BASE_URL)
    model = str(st.session_state.get("ai_sandbox_model_input", secret.get("model", DEFAULT_MODEL)) or DEFAULT_MODEL)
    config = AIConfig(api_key=api_key, base_url=base_url, model=model)

    left, right = st.columns([3, 1])
    with left:
        station = st.selectbox(
            "分析范围",
            ["全部站点", *names],
            index=_station_default(df, names),
            key="ai_sandbox_station",
        )
    with right:
        st.write("")
        st.caption("已配置模型" if api_key else "演示模式，无需 Key")

    if st.button("清空对话", key="ai_sandbox_clear", width="content"):
        st.session_state.ai_sandbox_messages = []
        st.rerun()

    pending = st.session_state.pop("ai_sandbox_pending", None)
    if pending:
        _answer(df, station, pending, config)

    messages = st.session_state.setdefault("ai_sandbox_messages", [])
    if not messages:
        with st.chat_message("assistant"):
            st.markdown(
                "你好，我是充电设施数据分析助手。\n\n"
                "你可以问我：**哪个站更便宜、某个站为什么贵、全成本怎么算、空闲误判率怎么看。**\n\n"
                "当前回答只基于本页提供的站点数据；没有数据的地方我会直接说明。"
            )

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if messages:
        st.caption("数据口径：价格为示例/当前数据；回答不构成实时价格承诺。")

    st.markdown("**可以这样问：**")
    cols = st.columns(2)
    for i, prompt in enumerate(QUICK_PROMPTS):
        if cols[i % 2].button(prompt, key=f"ai_sandbox_prompt_{i}", width="stretch"):
            st.session_state.ai_sandbox_pending = prompt
            st.rerun()

    question = st.chat_input("请输入你的问题")
    if question:
        _answer(df, station, question, config)
        st.rerun()
