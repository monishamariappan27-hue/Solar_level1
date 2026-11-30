import pandas as pd
import altair as alt
import streamlit as st

st.set_page_config(page_title="SolarSmart Planning Dashboard", page_icon="☀️", layout="wide")
st.title("SolarSmart planning dashboard")
st.caption("Monisha M · Unique ID 19894000011564127 · Level 1, Solar Smart Hackathon")
st.markdown("**Questions answered:** 1) How much will we likely sell in P07?  2) Can our factory produce that much?  3) How are our rooftop sites performing?")

@st.cache_data
def load():
    mk = pd.read_csv("Solar Market and Sales Data.csv")
    rt = pd.read_csv("Rooftop Solar Generation Data.csv", dtype=str)
    return mk, rt
mk, rt = load()

# ------------------------------------------------------------------ Section A
st.header("Section A: Sales and capacity (MW)")
st.write("Change the assumptions in the sidebar. Gap = expected sales − factory output, so a positive gap means a possible shortfall.")
conv = st.sidebar.slider("Pipeline conversion rate", 0, 100, 35, format="%d%%") / 100
nameplate = st.sidebar.number_input("Nameplate (MW/year)", min_value=0.0, value=120.0)
util = st.sidebar.slider("Utilization", 0, 100, 75, format="%d%%") / 100

p06 = mk[mk.period_id == "P06"].set_index("state")
tbl = pd.DataFrame({
    "Six-period new installs (MW)": mk.groupby("state")["regional_new_rooftop_capacity_mw"].sum(),
    "Six-period company sales (MW)": mk.groupby("state")["company_module_sales_mw"].sum(),
    "Booked P07 orders (MW)": p06["confirmed_orders_next_month_mw"],
    "Unbooked P07 pipeline (MW)": p06["qualified_pipeline_next_month_mw"]})
tbl["Expected P07 sales (MW)"] = tbl["Booked P07 orders (MW)"] + conv * tbl["Unbooked P07 pipeline (MW)"]
tot = tbl.sum()
booked, pipe = tot["Booked P07 orders (MW)"], tot["Unbooked P07 pipeline (MW)"]
expected = booked + conv * pipe
output = nameplate * util / 12
gap = expected - output

c = st.columns(4)
c[0].metric("Regional additions (6 periods)", f"{tot.iloc[0]:.2f} MW")
c[1].metric("Historical sales (6 periods)", f"{tot.iloc[1]:.2f} MW")
c[2].metric("Confirmed P07 orders", f"{booked:.2f} MW")
c[3].metric("Qualified P07 pipeline", f"{pipe:.2f} MW")
c = st.columns(3)
c[0].metric("Expected P07 sales", f"{expected:.3f} MW", f"{booked:.1f} + {conv:.0%} × {pipe:.1f}", delta_color="off")
c[1].metric("Factory output per month", f"{output:.3f} MW", f"{nameplate:.0f} MW/yr × {util:.0%} ÷ 12", delta_color="off")
c[2].metric("Gap (sales − output)", f"{gap:+.3f} MW", "Possible shortfall" if gap > 0 else "Spare capacity", delta_color="inverse" if gap > 0 else "normal")

left, right = st.columns(2)
with left:
    st.subheader("Gap at different conversion rates")
    sens = pd.DataFrame({"Conversion rate": [0.15, 0.30, 0.35, 0.50]})
    sens["Expected sales (MW)"] = booked + sens["Conversion rate"] * pipe
    sens["Gap (MW)"] = sens["Expected sales (MW)"] - output
    sens["Meaning"] = sens["Gap (MW)"].apply(lambda g: "Shortfall" if g > 0 else "Spare capacity")
    sens["Conversion rate"] = sens["Conversion rate"].map("{:.0%}".format)
    st.dataframe(sens.round(3), hide_index=True, width='stretch')
with right:
    st.subheader("Booked orders and pipeline by state (MW)")
    long = tbl.drop(columns=[c for c in tbl.columns if c not in ["Booked P07 orders (MW)", "Unbooked P07 pipeline (MW)"]]).reset_index().melt("state", var_name="Type", value_name="MW")
    st.altair_chart(alt.Chart(long).mark_bar().encode(x="state:N", y="MW:Q", color="Type:N"), width='stretch')
st.subheader("State comparison")
st.dataframe(pd.concat([tbl, tot.to_frame("TOTAL").T]).round(3), width='stretch')

# ------------------------------------------------------------------ Section B
st.header("Section B: Rooftop performance (kWh)")
dups = rt.duplicated(["site_id", "day_index"]).sum()
rt = rt.drop_duplicates(["site_id", "day_index"]).copy()
bad_state = (rt["state"] != rt["state"].str.strip().str.title()).sum()
rt["state"] = rt["state"].str.strip().str.title()
raw = rt["generation_kwh"].fillna("").str.strip()
rt["kwh"] = pd.to_numeric(rt["generation_kwh"], errors="coerce")
neg = (rt["kwh"] < 0).sum()
rt.loc[rt["kwh"] < 0, "kwh"] = float("nan")     # missing stays missing, NOT zero
rt["day"] = rt["day_index"].astype(int); rt["kw"] = rt["installed_capacity_kw"].astype(float)

site = st.selectbox("Select site", sorted(rt.site_id.unique()))
s = rt[rt.site_id == site].sort_values("day")
valid = s["kwh"].dropna()
c = st.columns(6)
c[0].metric("Installed capacity", f"{s.kw.iloc[0]:.1f} kW")
c[1].metric("Valid days", f"{len(valid)} of 120")
c[2].metric("Total energy", f"{valid.sum():,.2f} kWh")
c[3].metric("Average valid day", f"{valid.mean():.2f} kWh/day")
c[4].metric("Missing days (blank, not zero)", int(s["kwh"].isna().sum()))
c[5].metric("True zero days (kept as 0)", int((s["kwh"] == 0).sum()))
st.subheader(f"{site}: daily generation (kWh/day). Gaps are missing readings, not zeros")
st.altair_chart(alt.Chart(s).mark_bar().encode(x=alt.X("day:Q", title="Relative day"),
                y=alt.Y("kwh:Q", title="Generation (kWh/day)"), tooltip=["day", "kwh"]), width='stretch')

left, right = st.columns(2)
with left:
    st.subheader("Average daily yield by site (kWh per kW per day)")
    ys = rt.groupby("site_id").agg(kw=("kw", "first"), avg=("kwh", "mean")).reset_index()
    ys["yield"] = ys["avg"] / ys["kw"]
    st.altair_chart(alt.Chart(ys).mark_bar().encode(x="site_id:N", y=alt.Y("yield:Q", title="kWh/kW/day")), width='stretch')
with right:
    st.subheader("Data checks (whole rooftop file)")
    st.table(pd.DataFrame({"Check": ["Duplicate site/day records removed", "Rows after cleaning (12 sites × 120 days)",
        "State labels standardised", "Missing/invalid readings (kept missing)", "Genuine zero readings kept"],
        "Count": [int(dups), len(rt), int(bad_state), int(rt["kwh"].isna().sum()), int((rt["kwh"] == 0).sum())]}).astype(str))

st.header("Assumptions and decision note")
st.info(f"""**Result.** At {conv:.0%} conversion, expected P07 sales are {expected:.3f} MW against {output:.3f} MW monthly output, a gap of {gap:+.3f} MW.
**Assumptions.** Conversion is a planning assumption, not a forecast. Output is spread evenly over 12 months. Regional additions are market-wide and not added to sales. Pipeline is not booked orders.
**Data issues handled.** Duplicates removed, state labels standardised, invalid readings kept missing (not zero), genuine zero kept.
**Limits.** A first look, not a final decision. A real factory decision also needs order timing, cancellations, inventory, pricing, yield, costs and financing.""")
