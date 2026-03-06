# MAIN.py  ── mini-dashboard for “worst” ASA keywords
# Run with:  streamlit run MAIN.py

import pandas as pd
import plotly.express as px
import streamlit as st
from datetime import date
from google.cloud import bigquery

# Configure your BigQuery source with Streamlit secrets or environment variables.
# Streamlit secrets take precedence.
DEFAULT_PROJECT = st.secrets.get("BQ_PROJECT", None)
DEFAULT_DATASET = st.secrets.get("BQ_DATASET", None)
DEFAULT_TABLE = st.secrets.get("BQ_TABLE", None)

# ── FUNCTIONS ───────────────────────────────────────────────────────────────────
@st.cache_data
def load_and_score(
    project_id: str,
    dataset_id: str,
    table_id: str,
    start_date: date,
    end_date: date,
    app_id: str,
) -> pd.DataFrame:
    if start_date > end_date:
        raise ValueError("Start date must be before or equal to end date.")

    client = bigquery.Client(project=project_id)
    table_ref = f"`{project_id}.{dataset_id}.{table_id}`"

    query = f"""
    SELECT
      *
    FROM {table_ref}
    WHERE DATE(Date) BETWEEN @start_date AND @end_date
      AND app_id = @app_id
    """

    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("start_date", "DATE", start_date.isoformat()),
            bigquery.ScalarQueryParameter("end_date", "DATE", end_date.isoformat()),
            bigquery.ScalarQueryParameter("app_id", "STRING", app_id),
        ]
    )

    df = client.query(query, job_config=job_config).to_dataframe()

    required_cols = {"CPI", "CVR", "Country", "keyword"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        missing = ", ".join(sorted(missing_cols))
        raise ValueError(f"Missing required columns from BigQuery result: {missing}")

    # High CPI + low CVR  → worst_score
    cpi_range = df["CPI"].max() - df["CPI"].min()
    cvr_range = df["CVR"].max() - df["CVR"].min()

    if cpi_range == 0 or cvr_range == 0:
        raise ValueError(
            "CPI/CVR values do not vary in this filtered selection, so ranking cannot be computed."
        )

    df["CPI_norm"] = (df["CPI"] - df["CPI"].min()) / cpi_range
    df["CVR_inv_norm"] = (df["CVR"].max() - df["CVR"]) / cvr_range
    df["worst_score"] = (df["CPI_norm"] + df["CVR_inv_norm"]) / 2
    df["worst_rank_country"] = (
        df.groupby("Country")["worst_score"].rank(method="first", ascending=False)
    )
    return df


# ── UI ──────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="ASA Keyword Mini-Report", layout="wide")
st.title("Worst-Performing ASA Keywords")

st.sidebar.header("BigQuery source")
project_id = st.sidebar.text_input("Project ID", value=DEFAULT_PROJECT or "")
dataset_id = st.sidebar.text_input("Dataset ID", value=DEFAULT_DATASET or "")
table_id = st.sidebar.text_input("Table ID", value=DEFAULT_TABLE or "")

st.sidebar.header("Report filters")
default_start = date.today().replace(day=1)
default_end = date.today()
start_date = st.sidebar.date_input("Start date", value=default_start)
end_date = st.sidebar.date_input("End date", value=default_end)
app_id = st.sidebar.text_input("App ID")

if not project_id or not dataset_id or not table_id:
    st.info("Please provide BigQuery project, dataset, and table IDs in the sidebar.")
    st.stop()

if not app_id:
    st.info("Please provide an App ID filter in the sidebar.")
    st.stop()

try:
    df = load_and_score(project_id, dataset_id, table_id, start_date, end_date, app_id)
except Exception as exc:
    st.error(f"Unable to load report data: {exc}")
    st.stop()

if df.empty:
    st.warning("No rows returned for the selected filters.")
    st.stop()

# Country selector
country = st.selectbox("Select a country", sorted(df["Country"].unique()))

# Filter & Top-10
country_df = df[df["Country"] == country]
top10 = (
    country_df.sort_values("worst_score", ascending=False)
    .head(10)  # You can change the number of keywords you want to show 20 or 50
    .reset_index(drop=True)
)

# Show table
st.subheader(f"Top 10 worst keywords in {country}")
st.dataframe(top10[["keyword", "CPI", "CVR", "worst_score"]])

# Scatter plot (all points, highlight Top-10)
fig = px.scatter(
    country_df,
    x="CPI",
    y="CVR",
    hover_data=["keyword"],
    title=f"CVR vs CPI — {country}",
    height=600,
)
fig.add_scatter(
    x=top10["CPI"],
    y=top10["CVR"],
    mode="markers+text",
    marker=dict(symbol="x", size=13, color="red"),
    text=top10["keyword"],
    textposition="top center",
    name="Top 10 worst",
)
st.plotly_chart(fig, use_container_width=True)

# Optional CSV download
csv_bytes = top10.to_csv(index=False).encode("utf-8")
st.download_button(
    "Download Top-10 as CSV",
    csv_bytes,
    file_name=f"Top10_{country}_{app_id}_{start_date}_{end_date}.csv",
)
