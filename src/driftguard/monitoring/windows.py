from __future__ import annotations


def tumbling_windows(rows, size, min_n=1):
    rows=sorted(rows,key=lambda r:r["event_time_rel_s"]); out=[]
    for i in range(0,len(rows),size):
        chunk=rows[i:i+size]
        out.append({"window_id":f"w{i//size}","start_rel_s":chunk[0]["event_time_rel_s"],
                    "end_rel_s":chunk[-1]["event_time_rel_s"],"n":len(chunk),"eligible":len(chunk)>=min_n,"rows":chunk})
    return out
def monitored_duration_s(windows):
    # union of [start,end) intervals, no double-counting overlaps
    iv=sorted((w["start_rel_s"],w["end_rel_s"]) for w in windows); total=0.0; cs=ce=None
    for s,e in iv:
        if cs is None: cs,ce=s,e
        elif s<=ce: ce=max(ce,e)
        else: total+=ce-cs; cs,ce=s,e
    if cs is not None: total+=ce-cs
    return total
def match_episodes(episodes,events,horizon_s,late_horizon_s):
    """Per-policy independent one-to-one matching, deterministic greedy earliest-eligible."""
    eps=sorted(episodes,key=lambda e:(e["alert_time_rel_s"],e["policy_episode_id"]))
    evs=sorted(events,key=lambda e:e["start_rel_s"]); used=set(); out=[]
    for ep in eps:
        match=None; outcome="false_alarm"
        for ev in evs:  # true-alert priority over late, regardless of scan order
            if ev["event_id"] in used: continue
            if ev["start_rel_s"]-horizon_s <= ep["alert_time_rel_s"] < ev["start_rel_s"]:
                match=ev; outcome="true_alert"; break
        if match is None:
            for ev in evs:
                if ev["event_id"] in used: continue
                if ev["start_rel_s"] <= ep["alert_time_rel_s"] <= ev["start_rel_s"]+late_horizon_s:
                    match=ev; outcome="late_detection"; break
        if match: used.add(match["event_id"])
        out.append({**ep,"matched_event_id":match["event_id"] if match else None,"outcome":outcome,
                    "lead_time_s":(match["start_rel_s"]-ep["alert_time_rel_s"]) if match and outcome=="true_alert" else None})
    true_matched={o["matched_event_id"] for o in out if o["outcome"]=="true_alert"}
    missed=[e["event_id"] for e in evs if e["event_id"] not in true_matched]
    return out,missed

def match_episodes_v2(episodes,events,horizon_s,late_horizon_s,label_maturity_rel_s=None):
    """Pending events (labels not mature) excluded from denominators; latency/lead-to-maturity."""
    mature=[e for e in events if e.get("labels_mature",True)]
    pend=[e for e in events if not e.get("labels_mature",True)]
    pending=[e["event_id"] for e in pend]
    out,missed=match_episodes(episodes,mature,horizon_s,late_horizon_s)
    claimed=set(); freed=set()
    for o in out:
        for e in pend:
            if e["event_id"] in claimed: continue
            if e["start_rel_s"]-horizon_s<=o["alert_time_rel_s"]<=e["start_rel_s"]+late_horizon_s and o["outcome"] in ("false_alarm","late_detection"):
                if o["matched_event_id"]: freed.add(o["matched_event_id"])
                o["outcome"]="pending_labels"; o["pending_event_id"]=e["event_id"]; o["matched_event_id"]=None; claimed.add(e["event_id"]); break
    # freed mature matches re-offered to remaining false alarms (deterministic)
    for o in out:
        if o["outcome"]!="false_alarm": continue
        for want in ("true_alert","late_detection"):
            for ev in sorted(mature,key=lambda e:e["start_rel_s"]):
                if ev["event_id"] not in freed: continue
                if want=="true_alert" and ev["start_rel_s"]-horizon_s<=o["alert_time_rel_s"]<ev["start_rel_s"]:
                    o["outcome"]=want; o["matched_event_id"]=ev["event_id"]; o["lead_time_s"]=ev["start_rel_s"]-o["alert_time_rel_s"]; freed.discard(ev["event_id"]); break
                if want=="late_detection" and ev["start_rel_s"]<=o["alert_time_rel_s"]<=ev["start_rel_s"]+late_horizon_s:
                    o["outcome"]=want; o["matched_event_id"]=ev["event_id"]; freed.discard(ev["event_id"]); break
            if o["outcome"]!="false_alarm": break
    missed=[e["event_id"] for e in mature if e["event_id"] not in {o["matched_event_id"] for o in out if o["outcome"]=="true_alert"}]
    starts={e["event_id"]:e["start_rel_s"] for e in mature}
    for o in out:
        o["detection_latency_s"]=(o["alert_time_rel_s"]-starts[o["matched_event_id"]]) if o["outcome"]=="late_detection" else None
        o["lead_to_maturity_s"]=(label_maturity_rel_s-o["alert_time_rel_s"]) if label_maturity_rel_s is not None and o["outcome"]=="true_alert" else None
    return out,missed,pending
