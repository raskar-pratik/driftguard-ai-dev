import json
import os
import urllib.request

import streamlit as st

API=os.environ.get("DRIFTGUARD_API","http://127.0.0.1:8000")
st.set_page_config(page_title="DriftGuard AI",layout="wide")
st.title("DriftGuard AI")
st.caption("SYNTHETIC MODE — no empirical results until guide/allotment approval. Test partition sealed.")
def fetch(path):
    try:
        with urllib.request.urlopen(API+path,timeout=2) as r: return json.loads(r.read())
    except (OSError,ValueError) as e: return {"error":str(e),"empty_state":True}
health=fetch("/health"); summary=fetch("/v1/monitoring/summary")
tabs=st.tabs(["Overview","Drift Analysis","Performance","Alert Center","Policy Comparison","Experiment Lab","Model Registry"])
with tabs[0]:
    st.metric("API health",health.get("status","unreachable")); st.json(summary)
    if st.button("Synthetic replay (labelled)"): st.info("Replay via POST /v1/predictions with synthetic fixture rows.")
for i,name in enumerate(["Drift Analysis","Performance","Alert Center","Policy Comparison","Experiment Lab","Model Registry"],1):
    with tabs[i]:
        st.write(f"{name} — synthetic fixture only; real outputs after academic approval.")
        st.json(summary)
