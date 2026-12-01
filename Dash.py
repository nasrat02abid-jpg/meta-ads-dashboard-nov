import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Meta Ads Monthly Dashboard", layout="wide")

INDICATOR_MAP = {
    "actions:onsite_conversion.messaging_conversation_started_7d": "Messaging Conversations",
    "reach": "Reach",
    "actions:link_click": "Link Clicks",
}


def classify_campaign(name: str) -> str:
    n = str(name).lower()
    if "traffic" in n:
        return "Traffic"
    if "awareness" in n:
        return "Awareness"
    if "message" in n:
        return "Messages"
    if "engagement" in n:
        return "Engagement"
    return "Other"


@st.cache_data
def load_and_clean_data(file_path: str) -> pd.DataFrame:
    df = pd.read_excel(file_path, sheet_name="Worksheet")
    df = df.drop(columns=["Results (initial)", "Results (initial) indicator"], errors="ignore")
    df.columns = [
        "reporting_start",
        "reporting_end",
        "campaign_name",
        "delivery_status",
        "attribution_setting",
        "results",
        "result_type_raw",
        "cost_per_result_pkr",
        "ad_set_budget",
        "budget_type",
        "amount_spent_pkr",
        "impressions",
        "reach",
        "ends",
    ]
    df["result_type"] = df["result_type_raw"].map(INDICATOR_MAP).fillna(df["result_type_raw"])
    df["campaign_category"] = df["campaign_name"].apply(classify_campaign)
    df["frequency"] = np.where(df["reach"] > 0, df["impressions"] / df["reach"], 0.0)
    df["ctr_approx_pct"] = np.where(
        (df["result_type"] == "Link Clicks") & (df["impressions"] > 0),
        (df["results"] / df["impressions"]) * 100,
        np.nan,
    )
    return df


st.title("Meta Ads Performance Dashboard (Nov 1 – Nov 30, 2026)")

default_file = "N.-A-id-Campaigns-Nov-1-2026-Nov-30-2026.xlsx"
uploaded_file = st.sidebar.file_uploader("Upload Meta Ads Excel (.xlsx)", type=["xlsx"])
source = uploaded_file if uploaded_file is not None else default_file

df = load_and_clean_data(source)

# Sidebar filters
status_filter = st.sidebar.multiselect(
    "Delivery Status",
    options=sorted(df["delivery_status"].unique()),
    default=sorted(df["delivery_status"].unique()),
)
type_filter = st.sidebar.multiselect(
    "Result Type",
    options=sorted(df["result_type"].unique()),
    default=sorted(df["result_type"].unique()),
)
category_filter = st.sidebar.multiselect(
    "Campaign Category",
    options=sorted(df["campaign_category"].unique()),
    default=sorted(df["campaign_category"].unique()),
)

filtered = df[
    df["delivery_status"].isin(status_filter)
    & df["result_type"].isin(type_filter)
    & df["campaign_category"].isin(category_filter)
].copy()

# Top KPIs
c1, c2, c3, c4, c5 = st.columns(5)
msg_results = int(filtered.loc[filtered["result_type"] == "Messaging Conversations", "results"].sum())
msg_spend = float(filtered.loc[filtered["result_type"] == "Messaging Conversations", "amount_spent_pkr"].sum())
blended_msg_cpr = msg_spend / msg_results if msg_results > 0 else 0.0

c1.metric("Total Spend (PKR)", f"{filtered['amount_spent_pkr'].sum():,.2f}")
c2.metric("Impressions", f"{int(filtered['impressions'].sum()):,}")
c3.metric("Reach", f"{int(filtered['reach'].sum()):,}")
c4.metric("Messaging Leads", f"{msg_results:,}")
c5.metric("Blended Cost / Msg (PKR)", f"{blended_msg_cpr:,.2f}" if msg_results > 0 else "N/A")

st.divider()

# Charts
col_left, col_right = st.columns(2)

with col_left:
    spend_by_camp = (
        filtered.groupby("campaign_name", as_index=False)["amount_spent_pkr"]
        .sum()
        .sort_values("amount_spent_pkr", ascending=True)
        .tail(12)
    )
    fig_spend = px.bar(
        spend_by_camp,
        x="amount_spent_pkr",
        y="campaign_name",
        orientation="h",
        title="Top Campaigns by Spend (PKR)",
        labels={"amount_spent_pkr": "Spend (PKR)", "campaign_name": "Campaign"},
    )
    st.plotly_chart(fig_spend, use_container_width=True)

with col_right:
    msg_df = filtered[filtered["result_type"] == "Messaging Conversations"].sort_values(
        "cost_per_result_pkr", ascending=True
    )
    if not msg_df.empty:
        fig_cpr = px.bar(
            msg_df.head(12),
            x="cost_per_result_pkr",
            y="campaign_name",
            orientation="h",
            title="Lowest Cost per Messaging Conversation (PKR)",
            labels={"cost_per_result_pkr": "Cost per Result (PKR)", "campaign_name": "Campaign"},
        )
        st.plotly_chart(fig_cpr, use_container_width=True)
    else:
        st.info("No Messaging Conversations campaigns in current filter.")

# Cleaned data table + CSV download
st.subheader("Cleaned Campaign Data")
display_cols = [
    "campaign_name",
    "campaign_category",
    "delivery_status",
    "result_type",
    "results",
    "cost_per_result_pkr",
    "amount_spent_pkr",
    "impressions",
    "reach",
    "frequency",
    "ctr_approx_pct",
]
st.dataframe(filtered[display_cols].round(2), use_container_width=True)

csv_bytes = filtered[display_cols].to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Filtered Cleaned CSV",
    data=csv_bytes,
    file_name="cleaned_meta_ads_nov_2026.csv",
    mime="text/csv",
)