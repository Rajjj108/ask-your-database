"""Run with: streamlit run app.py"""
import sqlite3
import tempfile
from pathlib import Path

import pandas as pd
import requests
import streamlit as st
from streamlit_echarts import st_echarts

from ask import DB_PATH, MAX_ROWS, MODEL, SCHEMA, ask

COLORS = ["#0F766E", "#F59E0B", "#4F46E5", "#E11D48", "#0EA5E9", "#65A30D"]
st.set_page_config(page_title="Ask Your Database", layout="wide")


def quote(name):
    return '"' + str(name).replace('"', '""') + '"'


def load_upload(file):
    """Turns an uploaded CSV or SQLite file into a temporary database."""
    folder = Path(tempfile.mkdtemp())
    path = folder / "upload.db"
    if file.name.lower().endswith(".csv"):
        data = pd.read_csv(file)
        conn = sqlite3.connect(path)
        data.to_sql("data", conn, index=False)
        conn.close()
    else:
        path.write_bytes(file.getvalue())
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        lines = []
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                              "AND name NOT LIKE 'sqlite_%'").fetchall()
        for (table,) in tables:
            columns = conn.execute(f"PRAGMA table_info({quote(table)})").fetchall()
            lines.append(f"{quote(table)}(" + ", ".join(f"{quote(c[1])} {c[2]}" for c in columns) + ")")
    finally:
        conn.close()
    if not lines:
        raise ValueError("No tables found in this file.")
    return path, "\n".join(lines)


def draw_chart(table):
    numbers = [c for c in table.columns if pd.api.types.is_numeric_dtype(table[c])]
    labels = [c for c in table.columns if c not in numbers]
    if not numbers or not labels or len(table) < 2:
        st.info("A chart needs at least 2 rows, one text column and one number column.")
        return
    a, b, c = st.columns(3)
    x = a.selectbox("Labels", labels)
    y = b.selectbox("Values", numbers)
    kind = c.selectbox("Chart", ["Bar", "Line", "Donut"])
    data = table[[x, y]].dropna().head(30)
    names = data[x].astype(str).tolist()
    values = data[y].round(2).tolist()
    options = {"color": COLORS, "animationDuration": 1200, "animationEasing": "cubicOut",
               "toolbox": {"feature": {"saveAsImage": {}}}}
    if kind == "Donut":
        options["tooltip"] = {"trigger": "item"}
        options["series"] = [{"type": "pie", "radius": ["45%", "70%"],
                              "label": {"formatter": "{b}: {c}"},
                              "data": [{"name": n, "value": v} for n, v in zip(names, values)]}]
    else:
        options["tooltip"] = {"trigger": "axis"}
        options["grid"] = {"containLabel": True, "left": 20, "right": 20, "bottom": 20}
        options["xAxis"] = {"type": "category", "data": names, "axisLabel": {"rotate": 30}}
        options["yAxis"] = {"type": "value", "name": str(y)}
        options["series"] = [{"type": kind.lower(), "data": values, "smooth": True,
                              "label": {"show": len(data) <= 12, "position": "top"},
                              "itemStyle": {"borderRadius": [6, 6, 0, 0]}}]
    st_echarts(options, height="420px", key=f"chart-{kind}-{x}-{y}")
    if len(table) > 30:
        st.caption("The chart shows the first 30 rows.")


st.title("Ask Your Database")
st.write("Ask in plain English. See the SQL, the table and the chart.")

with st.sidebar:
    model = st.text_input("Ollama model", MODEL)
    upload = st.file_uploader("Your own file (optional)", type=["csv", "db", "sqlite"])

db_path, schema = DB_PATH, None
if upload:
    if st.session_state.get("file_id") != upload.file_id:
        try:
            st.session_state.loaded = load_upload(upload)
        except Exception as problem:
            st.error(f"Could not read this file: {problem}")
            st.stop()
        st.session_state.file_id = upload.file_id
        st.session_state.pop("result", None)
    db_path, schema = st.session_state.loaded
elif st.session_state.pop("file_id", None):
    st.session_state.pop("result", None)

if not Path(db_path).exists():
    st.error("shop.db is missing. Run: python create_db.py")
    st.stop()

with st.sidebar:
    st.subheader("Tables")
    st.code(schema or SCHEMA.strip(), language=None, wrap_lines=True)

with st.form("question_form"):
    question = st.text_input("Your question",
                             placeholder="How many rows are there?" if schema else "Total revenue by category")
    submitted = st.form_submit_button("Ask", type="primary")

if submitted and question.strip():
    st.session_state.pop("result", None)
    try:
        with st.spinner("Writing SQL..."):
            st.session_state.result = ask(question.strip(), model=model, db_path=db_path, schema=schema)
    except requests.RequestException as problem:
        st.error(f"Could not get an answer from Ollama: {problem}")

result = st.session_state.get("result")  # kept, so changing the chart does not call the model again
if result:
    if result["error"]:
        st.error(f"Could not answer: {result['error']}")
    elif not result["rows"]:
        st.warning("The query worked but found no rows.")
    else:
        table = pd.DataFrame(result["rows"], columns=result["columns"])
        if table.shape == (1, 1):
            st.metric(str(table.columns[0]), str(table.iloc[0, 0]))
        elif table.columns.is_unique:
            chart_tab, table_tab = st.tabs(["Chart", "Table"])
            with table_tab:
                st.dataframe(table, hide_index=True)
            with chart_tab:
                draw_chart(table)
        else:
            st.dataframe(table, hide_index=True)
        if len(table) == MAX_ROWS:
            st.caption(f"Showing the first {MAX_ROWS} rows only.")
    with st.expander("SQL used", expanded=bool(result["error"])):
        st.code(result["sql"], language="sql", wrap_lines=True)