# =================================================================
# HOW TO RUN THIS APP:
# 1. Open your terminal (or the 'Terminal' tab in PyCharm).
# 2. Type: streamlit run windrose_app.py
# 3. If it's your first time, you may need to install requirements:
#    pip install streamlit pandas numpy matplotlib windrose openpyxl pyxlsb
# =================================================================

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from windrose import WindroseAxes
import matplotlib.patches as patches
import io
from typing import cast

# Set page configuration
st.set_page_config(
    page_title="SkyFlow | Advanced Wind & Runway Analyzer",
    page_icon="🌬️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced Custom CSS for Polish and Animations
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .main {
        background-color: #f8fafc;
    }

    /* Card Styling */
    .st-emotion-cache-12w0qpk, .st-emotion-cache-6qob1n {
        background-color: white;
        padding: 2rem;
        border-radius: 16px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    }

    /* Button Animations */
    .stButton>button {
        width: 100%;
        border-radius: 12px;
        height: 3.5em;
        background: #1e293b;
        color: white;
        font-weight: 700;
        border: none;
        transition: all 0.2s ease-in-out;
    }

    .stButton>button:hover {
        transform: scale(1.01);
        background: #0f172a;
        color: white;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
    }

    [data-testid="stMetricValue"] {
        color: #2563eb;
        font-weight: 800;
    }

    h1 { color: #0f172a; font-weight: 800; letter-spacing: -0.02em; }
    h3 { color: #475569; font-weight: 600; }

    /* Animation for tabs */
    .stTabs [data-baseweb="tab-panel"] {
        animation: fadeIn 0.5s ease-in-out;
    }

    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }
    </style>
    """, unsafe_allow_html=True)

st.title("🌬️ SkyFlow Pro")
st.markdown("### Aeronautical Wind Engineering Dashboard")
st.markdown("---")


# ===============================
# Helper Functions
# ===============================
def clean_direction(val):
    """Safely converts string or numeric direction to degrees."""
    if pd.isna(val): return np.nan
    try:
        num = float(val)
        return num % 360
    except (ValueError, TypeError):
        pass
    if isinstance(val, str):
        val = val.strip().upper()
        mapping = {
            'N': 0, 'NNE': 22.5, 'NE': 45, 'ENE': 67.5,
            'E': 90, 'ESE': 112.5, 'SE': 135, 'SSE': 157.5,
            'S': 180, 'SSW': 202.5, 'SW': 225, 'WSW': 247.5,
            'W': 270, 'WNW': 292.5, 'NW': 315, 'NNW': 337.5
        }
        return mapping.get(val, np.nan)
    return np.nan


def detect_columns(df_obj):
    """Intelligently identifies direction and speed columns."""
    dir_col, spd_col = None, None
    dir_keywords = ["dir", "direction", "wd", "deg", "degree", "heading", "angle", "bearing", "drct"]
    spd_keywords = ["speed", "spd", "velocity", "ws", "mag", "magnitude", "v_10m", "knots", "ms", "sknt"]
    cols = df_obj.columns.tolist()

    for col in cols:
        low_name = str(col).lower()
        if not dir_col and any(kw in low_name for kw in dir_keywords):
            dir_col = col
        if not spd_col and any(kw in low_name for kw in spd_keywords):
            spd_col = col

    if not dir_col or not spd_col:
        for col in cols:
            try:
                sample = pd.to_numeric(df_obj[col].head(20), errors='coerce').dropna()
                if sample.empty: continue
                if not dir_col and sample.max() <= 360 and sample.min() >= 0 and sample.mean() > 10:
                    dir_col = col
                elif not spd_col and col != dir_col and sample.max() < 150:
                    spd_col = col
            except:
                continue
    return dir_col, spd_col


# ===============================
# Main Sidebar
# ===============================
with st.sidebar:
    st.header("1. Data Source")
    uploaded_file = st.file_uploader("Upload CSV/Excel", type=["csv", "xlsx", "xlsm", "xlsb"])

    st.markdown("---")
    st.header("2. Analysis Mode")
    chart_style = st.selectbox("Rose Type",
                               ["Type I: Frequency Polygon",
                                "Type II: Numeric Grid",
                                "Stacked Polar Wind Rose",
                                "Contour Filled"])
    num_bins = st.slider("Speed Segments", 3, 10, 4)

    st.markdown("---")
    st.header("3. Runway Config")
    show_runway = st.toggle("Overlay Active Runway", value=True)
    runway_heading = st.slider("Heading (°)", 0, 180, 45)
    crosswind_limit = st.number_input("Crosswind Limit", value=13.0)

# ===============================
# Processing & Dashboard
# ===============================
if uploaded_file is not None:
    file_ext = uploaded_file.name.split('.')[-1].lower()
    try:
        if file_ext == 'csv':
            df = cast(pd.DataFrame, pd.read_csv(uploaded_file))
        elif file_ext in ['xlsx', 'xlsm']:
            df = pd.read_excel(uploaded_file)
        elif file_ext == 'xlsb':
            df = pd.read_excel(uploaded_file, engine='pyxlsb')
        else:
            st.stop()
    except Exception as e:
        st.error(f"Error loading file: {e}")
        st.stop()

    # Column Detection & Mapping
    auto_dir, auto_spd = detect_columns(df)
    st.markdown("### 🎚️ Column Mapping")
    c1, c2 = st.columns(2)
    with c1:
        dir_col = st.selectbox("Direction Column", df.columns,
                               index=list(df.columns).index(auto_dir) if auto_dir in df.columns else 0)
    with c2:
        spd_col = st.selectbox("Speed Column", df.columns,
                               index=list(df.columns).index(auto_spd) if auto_spd in df.columns else (
                                   1 if len(df.columns) > 1 else 0))

    # Clean Data
    df["Speed_clean"] = df[spd_col].astype(str).str.extract(r'([-+]?\d*\.?\d+)', expand=False).astype(float)
    df["Dir_clean"] = df[dir_col].apply(clean_direction)
    clean_df = df.dropna(subset=["Dir_clean", "Speed_clean"])
    clean_df = clean_df[np.isfinite(clean_df["Dir_clean"]) & np.isfinite(clean_df["Speed_clean"])]

    if clean_df.empty:
        st.error("No valid data remains after cleaning. Please check your file columns.")
        st.stop()

    # Coverage Metrics
    rad_h = np.radians(runway_heading)
    rad_w = np.radians(clean_df["Dir_clean"])
    cross_comp = clean_df["Speed_clean"] * np.abs(np.sin(rad_w - rad_h))
    coverage = (cross_comp <= crosswind_limit).mean() * 100

    m1, m2, m3 = st.columns(3)
    m1.metric("Samples", f"{len(clean_df):,}")
    m2.metric("Runway Coverage", f"{coverage:.2f}%")
    m3.metric("Avg Speed", f"{clean_df['Speed_clean'].mean():.1f}")

    # Tabs
    t1, t2 = st.tabs(["📊 Visualization", "📄 Raw Data"])

    with t1:
        fig = plt.figure(figsize=(10, 10), facecolor='white')
        ax = WindroseAxes.from_ax(fig=fig)
        fig.canvas.draw()

        # ---------------------------------------------------------
        # AUTO-DISCOVERY ALIGNMENT ENGINE
        # Fixes internal discrepancies across windrose library versions
        # ---------------------------------------------------------
        compass_cw = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE',
                      'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']

        labels_8 = [t.get_text().replace('-', '').upper().strip() for t in ax.get_xticklabels()]
        if not labels_8 or len(labels_8) < 2:
            labels_8 = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']  # Fallback

        lbl_0 = labels_8[0]
        lbl_45 = labels_8[1]

        start_idx = compass_cw.index(lbl_0) if lbl_0 in compass_cw else 0
        idx_45 = compass_cw.index(lbl_45) if lbl_45 in compass_cw else 2
        step = 1 if (idx_45 - start_idx) % 16 == 2 else -1

        labels_16_idx = [(start_idx + step * i) % 16 for i in range(16)]
        compass_labels_16 = [compass_cw[idx] for idx in labels_16_idx]

        # Generator for exact Runway mappings
        math_idx_N = compass_labels_16.index('N')
        math_idx_E = compass_labels_16.index('E')
        theta_N = math_idx_N * np.pi / 8
        theta_E = math_idx_E * np.pi / 8
        diff = (theta_E - theta_N) % (2 * np.pi)
        math_dir = 1 if diff < np.pi else -1


        def meteo_to_math(meteo_deg):
            meteo_rad = np.radians(meteo_deg)
            return (theta_N + math_dir * meteo_rad) % (2 * np.pi)


        # Lock in the aligned 16-point axis
        ax.set_xticks(np.radians(np.linspace(0, 360, 16, endpoint=False)))
        ax.set_xticklabels(compass_labels_16, color='#1e293b', fontsize=10)
        ax.grid(True, linestyle='--', alpha=0.6, color='#cbd5e1')
        # ---------------------------------------------------------

        max_spd = clean_df["Speed_clean"].max()
        if pd.isna(max_spd) or max_spd <= 0: max_spd = 1.0
        bins = np.linspace(0, max_spd, num_bins + 1)
        calm_pct = (clean_df["Speed_clean"] < 1.0).mean() * 100

        # Plotting Logic
        if chart_style == "Type I: Frequency Polygon":
            shifted_dirs = (clean_df["Dir_clean"] + 11.25) % 360
            bin_edges = np.linspace(0, 360, 17)
            counts, _ = np.histogram(shifted_dirs, bins=bin_edges)
            pcts = (counts / counts.sum()) * 100

            # Map meteorological percentages to exact mathematical axis layout
            math_pcts = np.zeros(16)
            for meteo_idx, label in enumerate(compass_cw):
                math_idx = compass_labels_16.index(label)
                math_pcts[math_idx] = pcts[meteo_idx]

            angles = np.radians(np.linspace(0, 360, 16, endpoint=False))
            plot_angles = np.append(angles, angles[0])
            plot_pcts = np.append(math_pcts, math_pcts[0])

            ax.plot(plot_angles, plot_pcts, color='#F59E0B', lw=3, zorder=5)  # Orange stroke
            ax.fill(plot_angles, plot_pcts, color='#FCD34D', alpha=0.4, zorder=4)  # Yellow fill

            ax.text(0, 0, f"Calm\n{calm_pct:.1f}%", ha='center', va='center', fontsize=9, fontweight='bold',
                    color='#0f172a',
                    bbox=dict(facecolor='white', edgecolor='#cbd5e1', boxstyle='circle', pad=0.6), zorder=20)
            ax.set_yticklabels([f"{int(x)}%" for x in ax.get_yticks()], color='#64748b')

        elif chart_style == "Type II: Numeric Grid":
            ax.set_xticklabels(compass_labels_16, color='#b91c1c', fontweight='bold')

            grey_palette = ['#e2e8f0'] * len(bins)
            ax.bar(clean_df["Dir_clean"].values, clean_df["Speed_clean"].values,
                   normed=True, bins=bins, colors=tuple(grey_palette), alpha=0.6, edgecolor='#cbd5e1', opening=1.0,
                   nsector=16)

            shifted_dirs = (clean_df["Dir_clean"] + 11.25) % 360
            dir_bins = np.linspace(0, 360, 17)
            hist, _, _ = np.histogram2d(shifted_dirs, clean_df["Speed_clean"], bins=[dir_bins, bins])
            hist_pct = (hist / len(clean_df)) * 100

            theta_centers = np.radians(np.linspace(0, 360, 16, endpoint=False))

            for meteo_idx, label in enumerate(compass_cw):
                math_idx = compass_labels_16.index(label)
                theta = theta_centers[math_idx]

                cum_r = 0
                for j in range(num_bins):
                    val = hist_pct[meteo_idx, j]
                    if val > 0.05:
                        r_pos = cum_r + (val / 2)
                        ax.text(theta, r_pos, f"{val:.1f}", ha='center', va='center', fontsize=8, color='#0f172a',
                                fontweight='500')
                    cum_r += val

            ax.text(0, 0, f"Calm\n{calm_pct:.1f}%", ha='center', va='center', fontsize=9, fontweight='bold',
                    color='#0f172a',
                    bbox=dict(facecolor='white', edgecolor='#cbd5e1', boxstyle='circle', pad=0.6), zorder=20)

        elif chart_style == "Stacked Polar Wind Rose":
            base_palette = ['#FDE047', '#F43F5E', '#10B981', '#0EA5E9', '#8B5CF6', '#F97316']
            selected_colors = [base_palette[i % len(base_palette)] for i in range(len(bins))]

            ax.bar(clean_df["Dir_clean"].values, clean_df["Speed_clean"].values,
                   normed=True, bins=bins, colors=tuple(selected_colors), edgecolor='#1e293b', lw=0.8, opening=0.85,
                   nsector=16)

            ax.text(0, 0, f"Calm\n{calm_pct:.1f}%", ha='center', va='center', fontsize=9, fontweight='bold',
                    color='#0f172a',
                    bbox=dict(facecolor='white', edgecolor='#cbd5e1', boxstyle='circle', pad=0.6), zorder=20)
            ax.set_yticklabels([f"{int(x)}%" for x in ax.get_yticks()], color='#64748b')

        elif chart_style == "Contour Filled":
            # Passing a callable colormap object instead of a string to avoid 'str' object is not callable error
            cmap_obj = plt.get_cmap('viridis')
            ax.contourf(clean_df["Dir_clean"].values, clean_df["Speed_clean"].values, bins=bins, cmap=cmap_obj,
                        nsector=16)
            ax.text(0, 0, f"Calm\n{calm_pct:.1f}%", ha='center', va='center', fontsize=9, fontweight='bold',
                    color='#0f172a',
                    bbox=dict(facecolor='white', edgecolor='#cbd5e1', boxstyle='circle', pad=0.6), zorder=20)

        # Apply standard Legend
        if chart_style != "Type II: Numeric Grid":
            ax.set_legend(title="SPEED BINS", loc='lower right', bbox_to_anchor=(1.2, 0), fontsize=10)

        # Runway Overlay
        if show_runway:
            theta_r = meteo_to_math(runway_heading)
            rmax = ax.get_rmax()
            rect_w = 0.45
            r1 = patches.Rectangle((theta_r - rect_w / 2, 0), rect_w, rmax, transform=ax.transProjectionAffine,
                                   color='#1e40af', alpha=0.15, zorder=15, linewidth=2, edgecolor='#1e40af')
            r2 = patches.Rectangle((theta_r + np.pi - rect_w / 2, 0), rect_w, rmax, transform=ax.transProjectionAffine,
                                   color='#1e40af', alpha=0.15, zorder=15, linewidth=2, edgecolor='#1e40af')
            ax.add_patch(r1);
            ax.add_patch(r2)

            label_dist = rmax * 1.15
            ax.text(theta_r, label_dist, f"RWY {runway_heading // 10:02d}", ha='center', va='center', fontweight='bold',
                    color='#1d4ed8', fontsize=11)
            ax.text(theta_r + np.pi, label_dist, f"RWY {(runway_heading + 180) // 10:02d}", ha='center', va='center',
                    fontweight='bold', color='#1d4ed8', fontsize=11)

        st.pyplot(fig)

        # Download Logic
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=300, bbox_inches='tight')
        st.download_button("📥 Download Report Image", buf.getvalue(), f"SkyFlow_Report_{uploaded_file.name}.png",
                           "image/png")

    with t2:
        st.dataframe(clean_df.head(100), use_container_width=True)

else:
    st.info("### Please upload a data file in the sidebar to generate analysis.")
    st.image(
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a0/Wind_rose_plot.svg/1200px-Wind_rose_plot.svg.png",
        width=300)

st.markdown("---")
st.caption("SkyFlow Engine v3.0 | Auto-Calibrating Data-driven aeronautical wind analysis.")