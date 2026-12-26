import streamlit as st

st.set_page_config(page_title="DriftGuard AI",layout="wide")
st.title("DriftGuard AI — Drift Detection That Alerts Only When It Matters")
st.caption("Synthetic fixture data only until dataset/guide gates pass. No fabricated metrics.")
tab=st.tabs(["Overview","Drift Analysis","Performance","Alert Center","Policy Comparison","Experiment Lab","Model Registry"])
with tab[0]:
    st.metric("Model","synthetic-baseline-v0"); st.metric("Status","Monitoring (synthetic)"); st.metric("Active alerts","—")
    st.info("Connect FastAPI /v1/monitoring/summary for live synthetic counts.")
for i,name in enumerate(["Drift Analysis","Performance Monitoring","Alert Center","Policy Comparison","Experiment Lab","Model Registry"],1):
    with tab[i]: st.write(f"{name}: awaiting real dataset / backend records. Synthetic fixtures labelled.")
