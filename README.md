# Mini-Reports

Scripts that answer deep questions fast.

## Reports
- **ASA Keyword Mini Report**: identifies low-performing ASA keywords based on CVR and CPI.

## BigQuery migration (v2)
The Streamlit report now reads data directly from **BigQuery** (instead of CSV), and requires:
- `start_date`
- `end_date`
- `app_id`

These filters are applied in the SQL query before ranking calculations.

## Run
```bash
pip install streamlit pandas plotly google-cloud-bigquery db-dtypes
streamlit run "ASA_Keyword_Mini_Report _2.py"
```

## BigQuery configuration
Provide these in the Streamlit sidebar (or via Streamlit secrets):
- `BQ_PROJECT`
- `BQ_DATASET`
- `BQ_TABLE`

The queried table is expected to include at least:
- `Date` (date or timestamp-compatible)
- `app_id`
- `Country`
- `keyword`
- `CPI`
- `CVR`

Example filter behavior:
- `DATE(Date) BETWEEN start_date AND end_date`
- `app_id = <selected app id>`
