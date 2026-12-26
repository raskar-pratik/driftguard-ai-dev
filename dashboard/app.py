"""Monitoring dashboard; reported historical, generated empirical and smoke scopes stay separate."""
import json
import os
import urllib.request

import pandas as pd
import streamlit as st

API = os.environ.get("DRIFTGUARD_API", "http://127.0.0.1:8000")
st.set_page_config(page_title="DriftGuard AI", layout="wide", page_icon="🛡️")
st.title("DriftGuard AI")
st.caption("MP-12.1 · Pre-Week-11 validation · final test sealed")


def fetch(path):
    try:
        key = os.environ.get("DRIFTGUARD_API_KEY")
        request = urllib.request.Request(API+path, headers={"Authorization": "Bearer "+key} if key else {})
        # The existing tests and local no-auth mode use the simple URL interface.
        with urllib.request.urlopen(request if key else API+path, timeout=5) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return {"error": "API unavailable"}


health, summary = fetch("/health"), fetch("/v1/monitoring/summary")
artifacts = fetch("/v1/experiments/summary").get("artifacts", {})


def record(name):
    return artifacts.get(name, {}).get("records")


historic = record("replay_windows") or []
generated = record("generated")
if health.get("status") != "ok":
    st.warning("API unreachable. Start the API to load experiment results.")
if generated:
    st.info(f"Generated evidence: {generated['scope']} · config {generated['config_hash'][:12]}")
else:
    st.info("Historical validation aggregates are recorded results; generated policy replay is not yet connected.")

tabs = st.tabs(["Overview", "Drift Analysis", "Performance", "Alert Center", "Policy Comparison", "Experiment Lab", "Model Registry"])
with tabs[0]:
    cols = st.columns(3)
    cols[0].metric("API", health.get("status", "unreachable"))
    cols[1].metric("Historical validation rows", sum(w["n"] for w in historic) if historic else "—")
    if historic:
        drop = (historic[-1]["auprc"] / historic[0]["auprc"]-1)*100
        cols[2].metric("Historical AUPRC change", f"{drop:.1f}%")
        st.line_chart(pd.DataFrame(historic).set_index("window")[["auprc"]])
        st.caption("Relative-week retrospective AUPRC, not a claim that a label-free estimator detected the decline.")
    else:
        cols[2].metric("Historical AUPRC change", "—")
    st.subheader("Live prediction service · scope shown below")
    st.json(summary)

with tabs[1]:
    st.subheader("Historical natural replay · transaction amount")
    if historic:
        st.line_chart(pd.DataFrame(historic).set_index("window")[["ks_amt", "psi_amt"]])
        st.caption("These statistics cover TransactionAmt only, not all-feature drift.")
    else:
        st.info("No historical replay aggregate available.")

with tabs[2]:
    st.subheader("Reported expanded-model validation")
    expanded = record("expanded") or {}
    rows = [{"seed": seed, **v} for seed, v in expanded.items() if isinstance(v, dict) and "auprc" in v]
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch")
    else:
        st.info("No model aggregate available.")
    if generated:
        st.subheader("Generated post-tuning assessment · " + generated["scope"])
        st.json(generated["model_summary"])

with tabs[3]:
    st.subheader("Generated alert episodes")
    if generated:
        run_idx = st.selectbox("Seed", range(len(generated["runs"])), format_func=lambda i: str(generated["runs"][i]["seed"]))
        run = generated["runs"][run_idx]
        scenario = st.selectbox("Scenario", list(run["scenarios"]))
        evidence = run["scenarios"][scenario]
        st.caption(evidence["scope"] + " · simulated label delay; offline maturity cutoff")
        for policy, result in evidence["policies"].items():
            with st.expander(policy):
                st.dataframe(pd.DataFrame(result["outcomes"]))
    else:
        st.info("No generated alert episodes. Historical scenario examples are shown separately under Policy Comparison.")

with tabs[4]:
    if generated:
        data = [{"policy": policy, **{k: v for k, v in r.items() if k != "outcomes"}} for policy, r in evidence["policies"].items()]
        st.dataframe(pd.DataFrame(data), width="stretch")
        st.bar_chart(pd.DataFrame(data).set_index("policy")[["precision", "recall"]])
    old = (record("policy_comparison") or {}).get("policies", {})
    if old:
        st.subheader("Illustrative simulated scenarios (not empirical episode evaluation)")
        st.dataframe(pd.DataFrame([{"policy": p, "precision": r["precision"], "recall": r["recall"]} for p, r in old.items()]))
    if not generated:
        st.info("Run the release pipeline to populate actual episode-level evaluation.")

with tabs[5]:
    if generated:
        st.subheader("Label-free estimate versus mature-label actual accuracy")
        windows = pd.DataFrame(evidence["windows"]).set_index("window")
        st.line_chart(windows[["estimated_metric", "actual_metric"]])
        st.json({k: evidence[k] for k in ("estimate_mae", "estimate_bias", "ci_coverage", "observation_cutoff_rel_s")})
    else:
        st.info("Generated experiment unavailable; run the packaged pipeline.")

with tabs[6]:
    st.subheader("Aggregate registry")
    st.dataframe(pd.DataFrame([{"artifact": name, "scope": item["scope"], "available": item["records"] is not None} for name, item in artifacts.items()]))
