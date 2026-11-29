"""把当前页面数据整理成模型可读的上下文。

这里只读数据，不写数据库。模型回答必须以下面这些字段为准。
"""

from __future__ import annotations

import pandas as pd


CONTEXT_COLUMNS = [
    "station_name",
    "district",
    "operator",
    "grid_company",
    "piles",
    "platform_price",
    "field_price",
    "price_deviation",
    "full_cost_60",
    "queue",
    "fake_idle",
    "evidence",
]


def station_names(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty or "station_name" not in df.columns:
        return []
    return sorted(str(v) for v in df["station_name"].dropna().unique())


def build_context(df: pd.DataFrame, station: str | None = None, max_rows: int = 20) -> str:
    """生成紧凑的 Markdown 表格上下文。"""
    if df is None or df.empty:
        return "当前没有站点数据。"

    view = df.copy()
    if station and station != "全部站点" and "station_name" in view.columns:
        view = view[view["station_name"] == station]

    cols = [c for c in CONTEXT_COLUMNS if c in view.columns]
    view = view[cols].head(max_rows) if cols else view.head(max_rows)

    header = [
        "站点数据（示例/当前数据，价格单位：元/度；等待单位：分钟；fake_idle 是空闲误判率小数）",
        f"当前筛选：{'全部站点' if not station or station == '全部站点' else station}",
        f"行数：{len(view)}（最多展示 {max_rows} 行）",
        "",
    ]
    return "\n".join(header) + view.to_csv(index=False)


def describe_schema(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "无字段。"
    cols = [c for c in CONTEXT_COLUMNS if c in df.columns]
    return "、".join(cols) if cols else "、".join(map(str, df.columns))
