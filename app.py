import io
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

st.set_page_config(page_title="FTF Insight Dashboard", layout="wide")

# -----------------------------
# Helper data
# -----------------------------
SAMPLE_CSV = """country,region,last_update,data_departed_available,data_returned_available,data_nonreturned_available,preventive_measures,criminal_measures,reintegration_measures,repatriation_measures,data_completeness_score,policy_focus,key_insight,relevance_for_bnpt,source_note
Indonesia,SEA,2025-11,Yes,Yes,Yes,Yes,Yes,Yes,Yes,4,Mixed,"Pendekatan kombinasi pencegahan dan penegakan hukum","Bahan benchmark kebijakan dan penyusunan brief komparatif","Open source; cek pembaruan berkala"
Malaysia,SEA,2025-08,Yes,No,No,Yes,Yes,Partial,Partial,2,Legal-heavy,"Data terbuka terbatas pada beberapa aspek","Pembanding regional untuk struktur kebijakan","Open source; definisi data bisa berbeda"
France,Europe,2025-10,Yes,Yes,Yes,Yes,Yes,Yes,Yes,5,Integrated,"Pendekatan relatif komprehensif lintas aspek","Bahan pembelajaran komparatif kebijakan","Open source; perlu verifikasi konteks nasional"
United Kingdom,Europe,2025-09,Yes,Yes,Yes,Yes,Yes,Yes,Yes,5,Integrated,"Memiliki kombinasi pencegahan dan penanganan lanjutan","Pembanding praktik kebijakan dan tata kelola","Open source"
Morocco,MENA,2025-07,Yes,Yes,No,Yes,Yes,Yes,Partial,3,Preventive-leaning,"Fokus tertentu pada pencegahan dan rehabilitasi","Menambah variasi model pendekatan","Open source"
Tunisia,MENA,2025-06,Yes,Partial,No,Yes,Yes,Partial,Partial,2,Criminal-leaning,"Kelengkapan data bervariasi","Contoh keterbatasan data antarnegara","Open source"
"""

CATEGORY_COLS = [
    "preventive_measures",
    "criminal_measures",
    "reintegration_measures",
    "repatriation_measures",
]

CATEGORY_LABELS = {
    "preventive_measures": "Preventive",
    "criminal_measures": "Criminal/LE",
    "reintegration_measures": "Reintegration",
    "repatriation_measures": "Repatriation",
}

VALUE_MAP = {
    "Yes": 1.0,
    "Partial": 0.5,
    "No": 0.0,
    "": 0.0
}

DISPLAY_MAP = {
    "Yes": "✓",
    "Partial": "~",
    "No": "x"
}

def load_data(uploaded_file):
    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_csv(io.StringIO(SAMPLE_CSV))
    return df

def normalize_value(v):
    if pd.isna(v):
        return "No"
    text = str(v).strip()
    if text.lower() in ["yes", "y", "1", "true"]:
        return "Yes"
    if text.lower() in ["partial", "partly", "some"]:
        return "Partial"
    if text.lower() in ["no", "n", "0", "false"]:
        return "No"
    return text

def prep_df(df):
    # Normalisasi kolom wajib jika ada
    for col in CATEGORY_COLS + [
        "data_departed_available",
        "data_returned_available",
        "data_nonreturned_available"
    ]:
        if col in df.columns:
            df[col] = df[col].apply(normalize_value)

    # Numeric score chart per kategori
    for col in CATEGORY_COLS:
        if col in df.columns:
            df[col + "_score"] = df[col].map(VALUE_MAP).fillna(0.0)

    # Parse month-ish string safely (YYYY-MM)
    if "last_update" in df.columns:
        try:
            df["last_update_parsed"] = pd.to_datetime(df["last_update"], format="%Y-%m", errors="coerce")
        except Exception:
            df["last_update_parsed"] = pd.NaT

    return df

# -----------------------------
# UI Header
# -----------------------------
st.title("FTF Insight Dashboard (Open Source)")
st.caption("Benchmark Kebijakan Antarnegara | Prototype Latsar CPNS | Fokus pembelajaran kebijakan & knowledge management (non-operasional)")

with st.sidebar:
    st.header("Data")
    uploaded = st.file_uploader("Upload CSV (opsional)", type=["csv"])
    st.markdown("Jika tidak upload, aplikasi akan memakai **data contoh**.")
    st.divider()
    st.header("Filter")

df = prep_df(load_data(uploaded))

# Validasi minimal kolom
required_cols = ["country", "region", "last_update", "data_completeness_score", "policy_focus"]
missing = [c for c in required_cols if c not in df.columns]
if missing:
    st.error(f"Kolom wajib belum ada: {missing}")
    st.stop()

# Sidebar filters
regions = ["All"] + sorted(df["region"].dropna().astype(str).unique().tolist())
selected_region = st.sidebar.selectbox("Region", regions)

filtered = df.copy()
if selected_region != "All":
    filtered = filtered[filtered["region"].astype(str) == selected_region]

countries = ["All"] + sorted(filtered["country"].dropna().astype(str).unique().tolist())
selected_country = st.sidebar.selectbox("Country", countries)

if selected_country != "All":
    filtered = filtered[filtered["country"].astype(str) == selected_country]

min_score, max_score = 1, 5
score_range = st.sidebar.slider("Data Completeness Score", min_value=min_score, max_value=max_score, value=(min_score, max_score))
filtered = filtered[
    (pd.to_numeric(filtered["data_completeness_score"], errors="coerce").fillna(0) >= score_range[0]) &
    (pd.to_numeric(filtered["data_completeness_score"], errors="coerce").fillna(0) <= score_range[1])
]

keyword = st.sidebar.text_input("Search (policy focus / insight / relevance)")
if keyword:
    k = keyword.lower()
    mask = (
        filtered["policy_focus"].astype(str).str.lower().str.contains(k, na=False) |
        filtered.get("key_insight", pd.Series("", index=filtered.index)).astype(str).str.lower().str.contains(k, na=False) |
        filtered.get("relevance_for_bnpt", pd.Series("", index=filtered.index)).astype(str).str.lower().str.contains(k, na=False)
    )
    filtered = filtered[mask]

# -----------------------------
# KPI Cards
# -----------------------------
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Negara Dipantau", int(filtered["country"].nunique()))
with col2:
    lengkap = (pd.to_numeric(filtered["data_completeness_score"], errors="coerce").fillna(0) >= 4).sum()
    st.metric("Data Lengkap (score ≥4)", int(lengkap))
with col3:
    recent = 0
    if "last_update_parsed" in filtered.columns:
        recent = filtered["last_update_parsed"].notna().sum()
    st.metric("Record dengan Tanggal Update", int(recent))
with col4:
    kategori_aktif = 0
    for c in CATEGORY_COLS:
        if c in filtered.columns and (filtered[c].isin(["Yes", "Partial"]).any()):
            kategori_aktif += 1
    st.metric("Kategori Kebijakan Aktif", kategori_aktif)

st.divider()

# -----------------------------
# Chart: Perbandingan Kategori Kebijakan
# -----------------------------
st.subheader("Perbandingan Kategori Kebijakan per Negara")

chart_df = filtered.copy()
if chart_df.empty:
    st.warning("Tidak ada data sesuai filter.")
else:
    # Ambil max 15 agar chart tetap rapi
    chart_df = chart_df.sort_values(by="country").head(15)

    for c in CATEGORY_COLS:
        score_col = c + "_score"
        if score_col not in chart_df.columns:
            chart_df[score_col] = 0.0

    x = range(len(chart_df))
    countries_plot = chart_df["country"].astype(str).tolist()

    # Stacked bar (matplotlib default colors)
    fig, ax = plt.subplots(figsize=(12, 5))
    bottom = [0] * len(chart_df)

    for c in CATEGORY_COLS:
        vals = chart_df[c + "_score"].tolist()
        ax.bar(x, vals, bottom=bottom, label=CATEGORY_LABELS[c])
        bottom = [b + v for b, v in zip(bottom, vals)]

    ax.set_xticks(list(x))
    ax.set_xticklabels(countries_plot, rotation=30, ha="right")
    ax.set_ylabel("Skor kategori (Yes=1, Partial=0.5, No=0)")
    ax.set_xlabel("Negara")
    ax.legend()
    ax.set_title("Sebaran Pendekatan Kebijakan (Open Source, Deskriptif)")
    st.pyplot(fig)

# -----------------------------
# Tabel ringkas
# -----------------------------
st.subheader("Tabel Ringkas Negara")

display_cols = [
    "country", "region", "last_update", "policy_focus", "data_completeness_score"
] + [c for c in CATEGORY_COLS if c in filtered.columns]

table_df = filtered[display_cols].copy()

for c in CATEGORY_COLS:
    if c in table_df.columns:
        table_df[c] = table_df[c].map(lambda x: DISPLAY_MAP.get(str(x), str(x)))

st.dataframe(table_df, use_container_width=True)

# -----------------------------
# Detail Negara
# -----------------------------
st.divider()
st.subheader("Detail Negara")

detail_country_options = sorted(filtered["country"].astype(str).unique().tolist()) if not filtered.empty else []
if detail_country_options:
    detail_country = st.selectbox("Pilih negara untuk detail", detail_country_options)
    row = filtered[filtered["country"].astype(str) == detail_country].iloc[0]

    c1, c2 = st.columns([1, 1])

    with c1:
        st.markdown("**Identitas & Update**")
        st.write(f"- Country: {row.get('country', '-')}")
        st.write(f"- Region: {row.get('region', '-')}")
        st.write(f"- Last update: {row.get('last_update', '-')}")
        st.write(f"- Policy focus: {row.get('policy_focus', '-')}")

        st.markdown("**Ketersediaan Data (Open Source)**")
        for dc in ["data_departed_available", "data_returned_available", "data_nonreturned_available"]:
            if dc in row.index:
                st.write(f"- {dc.replace('_', ' ').title()}: {row.get(dc, '-')}")
    with c2:
        st.markdown("**Profil Kategori Kebijakan**")
        for c in CATEGORY_COLS:
            if c in row.index:
                st.write(f"- {CATEGORY_LABELS[c]}: {row.get(c, '-')}")
        st.write(f"- Data completeness score: {row.get('data_completeness_score', '-')}")

    st.markdown("**Key Insight**")
    st.info(str(row.get("key_insight", "-")))

    st.markdown("**Relevansi Pembelajaran bagi BNPT (High-level, Non-operasional)**")
    st.success(str(row.get("relevance_for_bnpt", "-")))

    st.markdown("**Catatan Sumber / Keterbatasan**")
    st.caption(str(row.get("source_note", "Open source only; definisi antarnegara dapat berbeda.")))
else:
    st.info("Belum ada data untuk ditampilkan pada bagian detail.")

st.divider()
st.caption(
    "Catatan: Prototype ini untuk pembelajaran, benchmarking kebijakan, dan knowledge management berbasis sumber terbuka. "
    "Bukan untuk analisis operasional/penindakan."
)
