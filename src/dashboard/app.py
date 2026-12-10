"""4-page Business Dashboard for Omnichannel E-commerce Orders."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.dashboard.bq_client import run_query  # noqa: E402

st.set_page_config(
    page_title="Báo cáo Đơn hàng Đa kênh (Shopee & TikTok Shop)",
    page_icon="📊",
    layout="wide",
)

CHANNEL_LABELS = {"shopee": "Shopee", "tiktok": "TikTok Shop"}
CHANNEL_COLORS = {"Shopee": "#EE4D2D", "TikTok Shop": "#111111"}


def _fmt_vnd(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    if abs(value) >= 1_000_000_000:
        return f"{value / 1_000_000_000:,.2f} tỷ ₫"
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:,.1f} tr ₫"
    return f"{value:,.0f} ₫"


def _truncate_label(text: str, max_len: int = 30) -> str:
    if len(text) <= max_len:
        return text
    return f"{text[: max_len - 3]}..."


def _normalize_month_col(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "order_month" in out.columns:
        out["order_month"] = pd.to_datetime(out["order_month"]).dt.strftime("%Y-%m")
    if "channel_code" in out.columns:
        out["Kênh bán"] = out["channel_code"].map(CHANNEL_LABELS).fillna(out["channel_code"])
    return out


def _apply_filters(
    df: pd.DataFrame,
    channels: list[str],
    month_range: tuple[str, str],
) -> pd.DataFrame:
    out = _normalize_month_col(df)
    if "channel_code" in out.columns:
        out = out[out["channel_code"].isin(channels)]
    if "order_month" in out.columns:
        out = out[(out["order_month"] >= month_range[0]) & (out["order_month"] <= month_range[1])]
    return out


def render_sidebar(months: list[str]) -> tuple[str, list[str], tuple[str, str]]:
    """Render sidebar navigation, shared filters, and business data notes."""
    st.sidebar.title("Đơn hàng Đa kênh")
    st.sidebar.caption("Shopee & TikTok Shop")

    page = st.sidebar.radio(
        "Chuyên mục báo cáo",
        [
            "1. Tổng quan điều hành",
            "2. Doanh thu, Phí sàn & Giảm giá",
            "3. Hiệu suất giao hàng & Hủy/Hoàn",
            "4. Đối soát & Chất lượng dữ liệu",
        ],
    )

    st.sidebar.divider()
    st.sidebar.subheader("Bộ lọc dữ liệu")
    selected_channels = st.sidebar.multiselect(
        "Kênh bán",
        options=["shopee", "tiktok"],
        default=["shopee", "tiktok"],
        format_func=lambda c: CHANNEL_LABELS.get(c, c),
    )

    if len(months) >= 2:
        month_range = st.sidebar.select_slider(
            "Khoảng thời gian (Tháng)",
            options=months,
            value=(months[0], months[-1]),
        )
    elif len(months) == 1:
        month_range = (months[0], months[0])
    else:
        month_range = ("2026-01", "2026-12")

    st.sidebar.divider()
    st.sidebar.info(
        "**Lưu ý phạm vi dữ liệu:**\n"
        "- Thông tin định danh đơn hàng và khách hàng đã được ẩn danh để bảo mật.\n"
        "- TikTok Shop hiện chưa có dữ liệu phí sàn và tiền quyết toán.\n"
        "- 93.2% đơn TikTok Shop chưa ghi nhận mốc cam kết giao hàng tới tay khách."
    )
    return page, selected_channels, month_range


def page_overview(df_fee: pd.DataFrame) -> None:
    """Page 1: Executive Overview."""
    st.header("1. Tổng quan điều hành (Shopee & TikTok Shop)")
    st.info(
        "Số liệu đã được khử trùng lặp và chuẩn hóa ở cấp đơn hàng để đảm bảo doanh thu, "
        "phí sàn và tỷ lệ hủy không bị đếm trùng trên các đơn có nhiều sản phẩm."
    )

    if df_fee.empty:
        st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
        return

    total_orders = int(df_fee["total_orders"].sum())
    non_cancel = int(df_fee["non_cancelled_orders"].sum())
    total_buyer = float(df_fee["buyer_total_amount"].sum())
    gmv_non_cancel = float(df_fee["gmv_non_cancelled"].sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tổng số đơn hàng", f"{total_orders:,}")
    c2.metric("Đơn không hủy", f"{non_cancel:,}", f"{non_cancel / total_orders:.1%}")
    c3.metric("Tổng tiền khách thanh toán", _fmt_vnd(total_buyer))
    c4.metric("Tổng giá trị hàng hóa (GMV)", _fmt_vnd(gmv_non_cancel))

    monthly = (
        df_fee.groupby(["order_month", "Kênh bán"], as_index=False)[
            ["total_orders", "gmv_non_cancelled", "buyer_total_amount"]
        ]
        .sum()
        .sort_values("order_month")
    )

    col_left, col_right = st.columns(2)
    with col_left:
        fig_orders = px.line(
            monthly,
            x="order_month",
            y="total_orders",
            color="Kênh bán",
            markers=True,
            color_discrete_map=CHANNEL_COLORS,
            title="Xu hướng số lượng đơn hàng theo tháng",
            labels={"order_month": "Tháng", "total_orders": "Số đơn"},
        )
        st.plotly_chart(fig_orders, width="stretch")

    with col_right:
        fig_gmv = px.bar(
            monthly,
            x="order_month",
            y="gmv_non_cancelled",
            color="Kênh bán",
            barmode="group",
            color_discrete_map=CHANNEL_COLORS,
            title="Giá trị hàng hóa (Đơn không hủy) theo tháng",
            labels={"order_month": "Tháng", "gmv_non_cancelled": "Giá trị hàng hóa (VND)"},
        )
        st.plotly_chart(fig_gmv, width="stretch")


def page_fees_discounts(df_fee: pd.DataFrame, df_disc: pd.DataFrame) -> None:
    """Page 2: Revenue, Platform Fees & Discount Funding."""
    st.header("2. Doanh thu thực nhận, Phí sàn & Tài trợ giảm giá")

    if df_fee.empty or df_disc.empty:
        st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
        return

    q1_chan = df_fee.groupby("channel_code", as_index=False).agg(
        non_cancelled_orders=("non_cancelled_orders", "sum"),
        buyer_total_non_cancel=("buyer_total_amount_non_cancelled", "sum"),
        gmv_non_cancel=("gmv_non_cancelled", "sum"),
        net_merch_non_cancel=("net_merchandise_value_non_cancelled", "sum"),
        commission_fee=("commission_fee", "sum"),
        service_fee=("service_fee", "sum"),
        transaction_fee=("transaction_fee", "sum"),
        total_platform_fees=("total_platform_fees", "sum"),
        net_payout_amount=("net_payout_amount", "sum"),
    )

    shopee_df = q1_chan[q1_chan["channel_code"] == "shopee"]
    tiktok_df = q1_chan[q1_chan["channel_code"] == "tiktok"]

    col1, col2, col3, col4 = st.columns(4)
    if not shopee_df.empty:
        sp = shopee_df.iloc[0]
        take_rate = (
            sp["total_platform_fees"] / sp["buyer_total_non_cancel"]
            if sp["buyer_total_non_cancel"] > 0
            else 0.0
        )
        col1.metric("Shopee Thực nhận về ví", _fmt_vnd(sp["net_payout_amount"]))
        col2.metric("Tỷ lệ phí sàn Shopee", f"{take_rate:.2%}")
    else:
        col1.metric("Shopee Thực nhận về ví", "—")
        col2.metric("Tỷ lệ phí sàn Shopee", "—")

    if not tiktok_df.empty:
        tk = tiktok_df.iloc[0]
        col3.metric("TikTok Doanh thu hàng ròng", _fmt_vnd(tk["net_merch_non_cancel"]))
        col4.metric("Phí sàn TikTok Shop", "N/A")
        col4.caption("Thiếu dữ liệu phí sàn")
    else:
        col3.metric("TikTok Doanh thu hàng ròng", "—")
        col4.metric("Phí sàn TikTok Shop", "—")

    st.caption(
        "Phí sàn và tiền thực nhận của TikTok Shop được giữ trống (N/A) thay vì quy về 0 "
        "để đảm bảo tỷ lệ phí sàn trung bình phản ánh đúng thực tế."
    )

    c_left, c_right = st.columns(2)
    with c_left:
        if not shopee_df.empty:
            sp = shopee_df.iloc[0]
            fig_wf = go.Figure(
                go.Waterfall(
                    name="Phí sàn Shopee",
                    orientation="v",
                    measure=["absolute", "relative", "relative", "relative", "total"],
                    x=[
                        "Khách trả",
                        "Phí cố định",
                        "Phí dịch vụ",
                        "Phí thanh toán",
                        "Sau trừ 3 phí",
                    ],
                    y=[
                        sp["buyer_total_non_cancel"],
                        -sp["commission_fee"],
                        -sp["service_fee"],
                        -sp["transaction_fee"],
                        0,
                    ],
                    connector={"line": {"color": "rgb(63, 63, 63)"}},
                )
            )
            fig_wf.update_layout(
                title=f"Cơ cấu phí sàn Shopee (Thực nhận về ví: "
                f"{_fmt_vnd(sp['net_payout_amount'])})",
                yaxis_title="VND",
            )
            st.plotly_chart(fig_wf, width="stretch")
        else:
            st.info("Chọn kênh Shopee ở bộ lọc bên trái để xem biểu đồ cơ cấu phí sàn.")

    with c_right:
        q2_chan = df_disc.groupby("Kênh bán", as_index=False)[
            ["total_seller_discount", "total_platform_discount", "total_discount"]
        ].sum()
        q2_chan["Shop chịu (%)"] = (
            q2_chan["total_seller_discount"] / q2_chan["total_discount"] * 100
        )
        q2_chan["Sàn trợ giá (%)"] = (
            q2_chan["total_platform_discount"] / q2_chan["total_discount"] * 100
        )

        rows_pct: list[dict[str, object]] = []
        for _, r in q2_chan.iterrows():
            rows_pct.append(
                {
                    "Kênh bán": r["Kênh bán"],
                    "Bên tài trợ": "Shop chịu",
                    "Tỷ trọng (%)": r["Shop chịu (%)"],
                    "Giá trị": _fmt_vnd(r["total_seller_discount"]),
                    "Nhãn": f"{r['Shop chịu (%)']:.1f}%",
                }
            )
            rows_pct.append(
                {
                    "Kênh bán": r["Kênh bán"],
                    "Bên tài trợ": "Sàn trợ giá",
                    "Tỷ trọng (%)": r["Sàn trợ giá (%)"],
                    "Giá trị": _fmt_vnd(r["total_platform_discount"]),
                    "Nhãn": f"{r['Sàn trợ giá (%)']:.1f}%",
                }
            )
        q2_plot = pd.DataFrame(rows_pct)
        fig_disc = px.bar(
            q2_plot,
            x="Kênh bán",
            y="Tỷ trọng (%)",
            color="Bên tài trợ",
            text="Nhãn",
            barmode="stack",
            hover_data={"Giá trị": True, "Tỷ trọng (%)": ":.2f"},
            title="Tỷ trọng tài trợ giảm giá: Shop vs Sàn (100%)",
            color_discrete_map={"Shop chịu": "#2563EB", "Sàn trợ giá": "#F59E0B"},
        )
        fig_disc.update_traces(textposition="inside", textfont_size=13)
        fig_disc.update_layout(yaxis_range=[0, 100], yaxis_title="Tỷ trọng (%)")
        st.plotly_chart(fig_disc, width="stretch")


def page_sla_cancel(df_sla: pd.DataFrame, df_cancel: pd.DataFrame) -> None:
    """Page 3: Fulfillment SLA & Cancel/Return Analysis."""
    st.header("3. Hiệu suất giao hàng (SLA) & Tỷ lệ hủy/hoàn đơn")

    if df_sla.empty or df_cancel.empty:
        st.warning("Không có dữ liệu phù hợp với bộ lọc hiện tại.")
        return

    sla_chan = df_sla.groupby("channel_code", as_index=False)[
        ["ship_sla_eligible_orders", "ship_sla_breached_orders"]
    ].sum()
    sla_chan["breach_rate"] = (
        sla_chan["ship_sla_breached_orders"] / sla_chan["ship_sla_eligible_orders"]
    )

    cancel_chan = df_cancel.groupby("channel_code", as_index=False)[
        ["order_count", "cancelled_orders", "returning_orders"]
    ].sum()
    cancel_chan["cancel_rate"] = cancel_chan["cancelled_orders"] / cancel_chan["order_count"]

    c1, c2, c3, c4 = st.columns(4)
    sp_sla = sla_chan.loc[sla_chan["channel_code"] == "shopee", "breach_rate"]
    tk_sla = sla_chan.loc[sla_chan["channel_code"] == "tiktok", "breach_rate"]
    sp_can = cancel_chan.loc[cancel_chan["channel_code"] == "shopee", "cancel_rate"]
    tk_can = cancel_chan.loc[cancel_chan["channel_code"] == "tiktok", "cancel_rate"]

    c1.metric("Shopee Trễ hạn giao vận", f"{sp_sla.iloc[0]:.2%}" if not sp_sla.empty else "—")
    c2.metric("TikTok Trễ hạn giao vận", f"{tk_sla.iloc[0]:.2%}" if not tk_sla.empty else "—")
    c3.metric("Shopee Tỷ lệ hủy đơn", f"{sp_can.iloc[0]:.2%}" if not sp_can.empty else "—")
    c4.metric("TikTok Tỷ lệ hủy đơn", f"{tk_can.iloc[0]:.2%}" if not tk_can.empty else "—")

    st.caption(
        "Lưu ý: 93.2% đơn TikTok Shop chưa có mốc cam kết giao hàng tới tay khách; "
        "tỷ lệ trễ hạn chỉ đánh giá trên các đơn có ghi nhận đầy đủ thời hạn cam kết."
    )

    col_l, col_r = st.columns(2)
    with col_l:
        carrier_agg = df_sla.groupby(["Kênh bán", "shipping_carrier"], as_index=False)[
            ["ship_sla_eligible_orders", "ship_sla_breached_orders"]
        ].sum()
        carrier_agg = carrier_agg[carrier_agg["ship_sla_eligible_orders"] >= 50].copy()
        carrier_agg["Tỷ lệ trễ (%)"] = (
            carrier_agg["ship_sla_breached_orders"] / carrier_agg["ship_sla_eligible_orders"] * 100
        ).round(2)
        carrier_agg["ĐVVC (rút gọn)"] = carrier_agg["shipping_carrier"].apply(
            lambda x: _truncate_label(str(x), 28)
        )
        carrier_agg = carrier_agg.sort_values("Tỷ lệ trễ (%)", ascending=False).head(10)

        fig_sla = px.bar(
            carrier_agg,
            x="Tỷ lệ trễ (%)",
            y="ĐVVC (rút gọn)",
            color="Kênh bán",
            orientation="h",
            hover_name="shipping_carrier",
            color_discrete_map=CHANNEL_COLORS,
            title="Top 10 ĐVVC có tỷ lệ giao trễ cao nhất (từ 50 đơn)",
            labels={"Tỷ lệ trễ (%)": "Tỷ lệ trễ (%)", "ĐVVC (rút gọn)": "Đơn vị vận chuyển"},
        )
        fig_sla.update_yaxes(autorange="reversed")
        st.plotly_chart(fig_sla, width="stretch")

    with col_r:
        top_reasons = (
            df_cancel[df_cancel["unified_order_status"].isin(["cancelled", "returning"])]
            .groupby(["Kênh bán", "cancel_reason_clean"], as_index=False)["order_count"]
            .sum()
            .sort_values("order_count", ascending=False)
            .head(10)
        )
        top_reasons["Lý do (rút gọn)"] = top_reasons["cancel_reason_clean"].apply(
            lambda x: _truncate_label(str(x), 30)
        )
        # Ensure unique Y-axis labels if two distinct full reasons collide after truncation
        counts = top_reasons["Lý do (rút gọn)"].value_counts()
        if (counts > 1).any():
            seen: dict[str, int] = {}
            unique_labels: list[str] = []
            for lbl in top_reasons["Lý do (rút gọn)"]:
                idx = seen.get(lbl, 0) + 1
                seen[lbl] = idx
                unique_labels.append(lbl if counts[lbl] == 1 else f"{lbl} ({idx})")
            top_reasons["Lý do (rút gọn)"] = unique_labels

        fig_can = px.bar(
            top_reasons,
            x="order_count",
            y="Lý do (rút gọn)",
            color="Kênh bán",
            orientation="h",
            hover_name="cancel_reason_clean",
            hover_data={"order_count": ":,", "Lý do (rút gọn)": False},
            color_discrete_map=CHANNEL_COLORS,
            title="Top 10 lý do hủy / hoàn đơn (rê chuột để xem đầy đủ)",
            labels={"order_count": "Số đơn", "Lý do (rút gọn)": "Lý do hủy"},
        )
        fig_can.update_yaxes(autorange="reversed")
        st.plotly_chart(fig_can, width="stretch")


def page_data_quality(df_dq: pd.DataFrame) -> None:
    """Page 4: Data Quality & Financial Reconciliation."""
    st.header("4. Đối soát số liệu & Chất lượng dữ liệu")
    st.markdown(
        "Tổng hợp kết quả kiểm định tự động xuyên suốt từ dữ liệu nguồn đến báo cáo "
        "(**74 đạt, 1 cảnh báo theo dõi, 0 lỗi nghiêm trọng**)."
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Khớp số lượng đơn xuyên tầng", "100.00% (Lệch 0 đơn)")
    c2.metric("Khớp phương trình giá TikTok Shop", "100.00% (85,259/85,259)")
    c3.metric("Khớp thực nhận Shopee (±1₫)", "4.23% (Cảnh báo theo dõi)")

    check_labels = {
        "order_count_stg_vs_core": "Đối soát số lượng đơn (Đầu vào vs Kho chuẩn)",
        "buyer_amount_core_vs_marts": "Đối soát tổng tiền thanh toán (Kho chuẩn vs Báo cáo)",
        "tiktok_price_equation": "Kiểm tra công thức tiền cấp đơn TikTok Shop",
        "shopee_escrow_reconciliation": "Kiểm tra tiền thực nhận Shopee (Escrow)",
        "tiktok_delivery_sla_completeness": "Độ đầy đủ mốc cam kết giao hàng TikTok Shop",
    }
    display_df = df_dq.copy()
    display_df["Hạng mục kiểm định"] = display_df["check_name"].map(check_labels).fillna(
        display_df["check_name"]
    )
    display_df["Kênh bán"] = display_df["channel_code"].map(CHANNEL_LABELS).fillna(
        display_df["channel_code"]
    )
    display_df = display_df[
        [
            "Hạng mục kiểm định",
            "Kênh bán",
            "expected_value",
            "actual_value",
            "diff_value",
            "match_rate_pct",
            "status",
        ]
    ].rename(
        columns={
            "expected_value": "Giá trị chuẩn",
            "actual_value": "Giá trị thực tế",
            "diff_value": "Chênh lệch",
            "match_rate_pct": "Tỷ lệ khớp (%)",
            "status": "Trạng thái",
        }
    )
    st.dataframe(display_df, width="stretch", hide_index=True)

    st.info(
        "**Ghi chú đối soát tài chính:**\n"
        "- **TikTok Shop:** 100% đơn hàng (`85,259 / 85,259`) khớp chính xác công thức "
        "tổng thanh toán (`Giá gốc - Giảm giá Shop - Giảm giá Sàn + Phí ship = "
        "Tổng tiền khách trả`). Trong đó 98.79% khớp trực tiếp ở mức tạm tính, "
        "1.21% còn lại áp dụng mã giảm giá sàn ở bước thanh toán cuối.\n"
        "- **Shopee (Cảnh báo theo dõi):** Khoảng 4.23% đơn không hủy khớp chính xác "
        "trong biên độ ±1₫ khi chỉ trừ 3 loại phí sàn cơ bản; phần chênh lệch còn lại "
        "đến từ trợ giá vận chuyển, hoàn tiền một phần và điều chỉnh xu.\n"
        "- **Kiểm định dữ liệu đầu vào:** 0 dòng lỗi định dạng bị loại bỏ ở bước kiểm định."
    )


def main() -> None:
    """Run the Streamlit application."""
    df_fee_raw = run_query("q1_fee_breakdown.sql")
    months = sorted(_normalize_month_col(df_fee_raw)["order_month"].dropna().unique().tolist())

    page, selected_channels, month_range = render_sidebar(months)

    if not selected_channels and not page.startswith("4."):
        st.warning("Vui lòng chọn ít nhất một kênh bán ở thanh bên trái để xem báo cáo.")
        return

    if page.startswith("1."):
        df_fee = _apply_filters(df_fee_raw, selected_channels, month_range)
        page_overview(df_fee)
    elif page.startswith("2."):
        df_fee = _apply_filters(df_fee_raw, selected_channels, month_range)
        df_disc = _apply_filters(
            run_query("q2_discount_funding.sql"), selected_channels, month_range
        )
        page_fees_discounts(df_fee, df_disc)
    elif page.startswith("3."):
        df_sla = _apply_filters(run_query("q3_sla.sql"), selected_channels, month_range)
        df_cancel = _apply_filters(
            run_query("q4_cancel_return.sql"), selected_channels, month_range
        )
        page_sla_cancel(df_sla, df_cancel)
    else:
        df_dq = run_query("q5_reconciliation.sql")
        page_data_quality(df_dq)


if __name__ == "__main__":
    main()
