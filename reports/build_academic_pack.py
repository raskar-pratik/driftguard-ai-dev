#!/usr/bin/env python3
"""Generate the pre-Week-11 DriftGuard report, poster, viva guide and evidence tables.
Use only approved aggregate JSON; no access to raw CSV, per-row predictions, or test data.
Dependency: reportlab. Run from applied repository root:
  python build_academic_pack.py --repo . --release experiments/generated/release.json --out academic_output
For a historical-only pre-final draft, omit --release. No synthetic evidence accepted as real.
"""
from __future__ import annotations
import argparse, hashlib, json, math, re, statistics
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4, A1
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Circle
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

NAVY = colors.HexColor("#122947")
GOLD = colors.HexColor("#CF9D35")
GRAY = colors.HexColor("#4F5B6A")
PALE = colors.HexColor("#EAF0F5")
LINE = colors.HexColor("#C0CAD6")
TITLE = "Alert-Precision Evaluation of Drift Detection with Label-Free Performance Estimation"
POLICIES = ("threshold","statistical","performance","combined")
SCENARIOS = ("natural","covariate","missingness","confident_wrong")
FEATURES = ["TransactionAmt","addr1","addr2","dist1","dist2","card1","card2","card3","card5"] + [f"C{i}" for i in range(1,15)] + [f"D{i}" for i in range(1,16)]

def read(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def fmt(x, digits=4): return "Undefined" if x is None else f"{x:.{digits}f}"
def mean(values):
    v = [x for x in values if x is not None]
    return statistics.mean(v) if v else None
def check_hash(x): return isinstance(x,str) and bool(re.fullmatch("[0-9a-f]{64}",x))

def validate_release(path, manifest):
    if not __debug__: raise RuntimeError("Run without Python -O; integrity checks must be enabled")
    r=read(path)
    assert r["schema_version"] == "rc-1" and r["scope"]=="real_validation", "Expected guarded real validation record"
    assert r["final_test_sealed"] is True, "Final test must remain sealed"
    assert r["manifest_hash"]==manifest["config_hash_v2"] and r["dataset_sha256"]==manifest["dataset_sha256"]["train_transaction"], "Wrong manifest/dataset"
    assert check_hash(r["config_hash"]) and check_hash(r["source_sha256"])
    conf=hashlib.sha256(json.dumps(r["protocol"],sort_keys=True,allow_nan=False).encode()).hexdigest()
    assert conf==r["config_hash"], "Config hash mismatch"
    runs=r["runs"]; assert len(runs)>=3 and len({v["seed"] for v in runs})==len(runs)
    assert r["fit_partitions"]=={"model":"train","calibration":"calibration","threshold":"first_validation_window"}
    for run in runs:
        assert run["feature_names"]==FEATURES
        n=run["comparison"]["platt"]["n"]
        assert 0<n<manifest["counts"]["validation"]
        for scenario in SCENARIOS:
            s=run["scenarios"][scenario]
            assert s["scope"]==("natural_replay" if scenario=="natural" else "controlled_simulation")
            assert sum(w["metrics"]["n"] for w in s["windows"])==n
            for p in POLICIES:
                v=s["policies"][p]
                assert v["episodes"]==v["true_alerts"]+v["false_alarms"]+v["late"]+v["pending"]
                assert v["events"]==v["true_alerts"]+v["late"]+v["missed_events"]
                assert (v["precision"] is None if v["episodes"]==0 else math.isclose(v["precision"],v["true_alerts"]/v["episodes"]))
                assert (v["recall"] is None if v["events"]==0 else math.isclose(v["recall"],v["true_alerts"]/v["events"]))
    return r

def model_rows(r):
    if not r: return [["Model / calibration","AP mean ± SD","AUROC","Brier","F1"],["Awaiting guarded record","Not supplied","Not supplied","Not supplied","Not supplied"]]
    rows=[["Model / calibration","AP mean ± SD","AUROC","Brier","F1"]]
    for variant,v in r["model_summary"].items():
        def cell(m):
            x=v[m]; return fmt(x["mean"])+" ± "+fmt(x["std_sample"]) if x else "Undefined"
        rows.append([variant,cell("auprc"),cell("auroc"),cell("brier"),cell("f1")])
    return rows

def policy_rows(r,scenario):
    header=["Policy","Episodes","Events","True","False","Late","Missed","Prec.","Recall","FA / 30d"]
    if not r: return [header]+[[p,"—","—","—","—","—","—","—","—","—"] for p in POLICIES]
    out=[header]
    for p in POLICIES:
        values=[run["scenarios"][scenario]["policies"][p] for run in r["runs"]]
        sums=[sum(x[k] for x in values) for k in ["episodes","events","true_alerts","false_alarms","late","missed_events"]]
        e,v,t,f,l,m=sums
        duration=sum(x["monitored_duration_s"] for x in values)
        fa=f*r["protocol"]["equivalent_month_s"]/duration if duration else None
        out.append([p,*map(str,sums),fmt(t/e if e else None,3),fmt(t/v if v else None,3),fmt(fa,3)])
    return out

def estimator_rows(r):
    rows=[["Scope","MAE","Bias","CI coverage","Firing vs fall r"]]
    for s in SCENARIOS:
        v=[x["scenarios"][s] for x in r["runs"]] if r else []
        rows.append([s,*[fmt(mean([z[k] for z in v]),3) if v else "Not supplied" for k in ["estimate_mae","estimate_bias","ci_coverage","statistical_firing_vs_accuracy_fall_correlation"]]])
    return rows

def rows_history(repo):
    b=read(repo/"experiments/baseline.json")
    a=read(repo/"experiments/advanced.json")
    e=read(repo/"experiments/expanded.json")
    c=read(repo/"experiments/calibration_replay.json")
    vals=[["Classifier / cohort","AP","AUROC","Brier","Evidence"]]
    vals.append(["Prior, full validation",fmt(b["runs"][0]["majority"]["auprc"]),fmt(.5),fmt(b["runs"][0]["majority"]["brier"]),"baseline.json"])
    vals.append(["Logistic, 9 features",fmt(b["runs"][0]["logistic"]["auprc"]),fmt(b["runs"][0]["logistic"]["auroc"]),fmt(b["runs"][0]["logistic"]["brier"]),"baseline.json"])
    for name,records,ref in [
        ("LightGBM, 9 features",[a[f"lightgbm_{s}"]["uncal"] for s in (42,43,44)],"advanced.json"),
        ("LightGBM, 38 features",[e[str(s)] for s in (42,43,44)],"expanded.json"),
        ("38-feature Platt",[c[str(s)]["platt"] for s in (42,43,44)],"calibration_replay.json"),
        ("38-feature isotonic",[c[str(s)]["isotonic"] for s in (42,43,44)],"calibration_replay.json")]:
        vals.append([name,*[fmt(mean([z[k] for z in records])) for k in ("auprc","auroc","brier")],ref])
    return vals

# Embed a real serif face when available; PDF Base-14 Times remains the fallback.
SERIF, SERIF_BOLD, SERIF_ITALIC = "Times-Roman", "Times-Bold", "Times-Italic"
for directory in (Path("/usr/share/fonts/truetype/liberation"), Path("/usr/share/fonts/truetype/liberation2")):
    files = [directory / f"LiberationSerif-{weight}.ttf" for weight in ("Regular","Bold","Italic")]
    if all(f.is_file() for f in files):
        for font, f in zip(("DGSerif","DGSerifBold","DGSerifItalic"),files):
            pdfmetrics.registerFont(TTFont(font,str(f)))
        SERIF,SERIF_BOLD,SERIF_ITALIC="DGSerif","DGSerifBold","DGSerifItalic"
        break

styles={
    "body":ParagraphStyle("body",fontName=SERIF,fontSize=12,leading=13.8,spaceAfter=7,alignment=TA_JUSTIFY,textColor=colors.black),
    "h1":ParagraphStyle("h1",fontName=SERIF_BOLD,fontSize=20,leading=24,spaceAfter=14,textColor=NAVY,keepWithNext=True),
    "h2":ParagraphStyle("h2",fontName=SERIF_BOLD,fontSize=14,leading=17,spaceBefore=8,spaceAfter=6,textColor=NAVY,keepWithNext=True),
    "caption":ParagraphStyle("caption",fontName=SERIF_ITALIC,fontSize=11,leading=12.65,spaceBefore=6,spaceAfter=8,textColor=GRAY),
    "cell":ParagraphStyle("cell",fontName=SERIF,fontSize=10,leading=11.5,textColor=colors.black),
    "headcell":ParagraphStyle("headcell",fontName=SERIF_BOLD,fontSize=10,leading=11.5,textColor=colors.white),
    "title":ParagraphStyle("title",fontName=SERIF_BOLD,fontSize=25,leading=30,alignment=TA_CENTER,textColor=NAVY,spaceAfter=19),
    "center":ParagraphStyle("center",fontName=SERIF,fontSize=13,leading=15,alignment=TA_CENTER,spaceAfter=9),
}
def p(t,kind="body"): return Paragraph(escape(str(t)).replace("\n","<br/>"),styles[kind])
def tab(data,width=480,widths=None):
    rows=[[p(v,"headcell" if i==0 else "cell") for v in row] for i,row in enumerate(data)]
    t=Table(rows,colWidths=widths or [width/len(rows[0])]*len(rows[0]),repeatRows=1,hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),NAVY),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,PALE]),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7),("LINEBELOW",(0,-1),(-1,-1),.5,LINE)]))
    return t
def pipeline_diagram():
    d=Drawing(480,155)
    lst=[("Frozen CSV / manifest",30,92),("Model training",180,92),("Held-out calibration",330,92),("Windowed replay",330,18),("Policy evaluation",180,18),("API / dashboard",30,18)]
    for text,x,y in lst:
        d.add(Rect(x,y,126,44,rx=5,ry=5,strokeColor=LINE,fillColor=PALE))
        d.add(String(x+63,y+17,text,fontName=SERIF_BOLD,fontSize=10,textAnchor="middle",fillColor=NAVY))
    for x1,y1,x2,y2 in [(156,114,180,114),(306,114,330,114),(393,92,393,62),(330,40,306,40),(180,40,156,40)]:
        d.add(Line(x1,y1,x2,y2,strokeColor=GOLD,strokeWidth=2))
        d.add(Circle(x2,y2,2.5,fillColor=GOLD,strokeColor=GOLD))
    return d

def replay_chart(w):
    d=Drawing(480,230); l,b,width,height=49,36,405,165
    for val in (.3,.4,.5,.6):
        y=b+(val-.3)/.35*height
        d.add(Line(l,y,l+width,y,strokeColor=LINE,strokeWidth=.6))
        d.add(String(l-7,y-3,f"{val:.1f}",fontName=SERIF,fontSize=10,textAnchor="end",fillColor=GRAY))
    pts=[(l+i*width/(len(w)-1),b+(q["auprc"]-.3)/.35*height) for i,q in enumerate(w)]
    for i,(x,y) in enumerate(pts):
        if i: d.add(Line(*pts[i-1],x,y,strokeColor=GOLD,strokeWidth=3))
        d.add(Circle(x,y,4,fillColor=NAVY,strokeColor=NAVY))
        d.add(String(x,y+10,f'{w[i]["auprc"]:.3f}',fontName=SERIF_BOLD,fontSize=10,textAnchor="middle",fillColor=NAVY))
        d.add(String(x,b-15,str(w[i]["window"]),fontName=SERIF,fontSize=10,textAnchor="middle"))
    d.add(String(l+width/2,6,"Relative-week index",fontName=SERIF,fontSize=11,textAnchor="middle"))
    return d

def report(repo,out,r,args):
    doc=SimpleDocTemplate(str(out/"DriftGuard_Report_PreFinal.pdf"),pagesize=A4,leftMargin=20*mm,rightMargin=20*mm,topMargin=20*mm,bottomMargin=18*mm,title=TITLE,author="DriftGuard AI project team (draft)")
    story=[]; pages=[]
    w=read(repo/"experiments/replay_windows.json")
    historical=rows_history(repo)
    status="Guarded real-validation record loaded and structurally checked; independent review pending." if r else "Guarded real-validation execution is owner-reported; the aggregate record was not available to this report generator."
    def page(title,blocks):
        if story: story.append(PageBreak())
        pages.append(title)
        story.append(p(title,"h1"))
        for item in blocks:
            if isinstance(item,str): story.append(p(item[2:],"h2") if item.startswith("§ ") else p(item))
            else: story.append(item)
    def table(cap,rows,widths=None):
        return KeepTogether([p(cap,"caption"),tab(rows,widths=widths),Spacer(1,8)])
    def caption(t): return p(t,"caption")
    def sig(label): return [Spacer(1,38),p("____________________________________________"),p(label)]
    story.extend([Spacer(1,55),p("SANJIVANI UNIVERSITY","center"),p("Department of Artificial Intelligence & Data Science","center"),Spacer(1,13),p("MINI PROJECT REPORT","center"),p(TITLE,"title"),p("DriftGuard AI  |  MP-12.1  |  AY 2026–27","center"),Spacer(1,12),p("Submitted in partial fulfilment of the requirements for TY B.Tech (AI & DS)","center"),Spacer(1,25),p("Student: Pratik Raskar","center"),p("Additional team members: [verified names and identifiers]","center"),p("Division, team number, project guide: [verify before submission]","center"),Spacer(1,35),p("PRE-FINAL WORKING DRAFT — WEEK 11 TEST SEALED","center"),p("Not a signed, accepted or final evaluation report.","center")]); pages.append("Title")
    page("Certificate and declaration",[
        "Certificate template — for the designated guide and university authorities only. The undersigned may certify the work only after reviewing the actual contribution log, evidence and handbook requirements. This unsigned template is not evidence of approval.",
        *sig("Project guide (name, signature, date)"),*sig("Department / evaluator (name, signature, date)"),
        "Declaration template — each student is responsible for the original work they can explain, truthful record of AI assistance, dataset permissions and precise attribution. Sign only after the student has reviewed the final report and contribution matrix.",
        *sig("Student signatures and dates (attach genuine signed declaration)"),
        "Acknowledgement: Add the names and contributions of the actual guide, collaborators and support staff after verification. No fabricated names or endorsements are included."])
    page("Abstract",[
        "Deployed machine-learning models can become unreliable when operating conditions change. Input distribution monitors may identify changes that do not harm predictive performance and can miss changes in the relationship between inputs and outcomes. DriftGuard AI investigates whether confidence-based performance estimation, with calibrated probabilities, can complement statistical drift detection and prioritize alerts that precede meaningful degradation.",
        "The case study uses IEEE-CIS fraud training transactions, separated chronologically into 354,324 training, 59,054 calibration, 88,581 validation and 88,581 sealed final-test records. Historical validation artifacts report average precision (AP) of 0.0343 for the prior baseline, 0.0907 for nine-feature logistic regression and 0.4684 for a 38-feature LightGBM model averaged across three seeds. Reported isotonic calibration lowers expanded-model Brier score to 0.0237. In a historical five-window replay AP falls from 0.5960 to 0.3832 while TransactionAmt KS and PSI remain small. These observations motivate a stronger monitoring experiment, but do not demonstrate a winning alert policy.",
        "The reproducible release verifies frozen split membership, trains and calibrates on separate partitions, and evaluates statistical, threshold, performance and combined policies over chronological windows. Controlled perturbations are separately labelled. Alert precision, event recall, false alarms per equivalent thirty days, lead time and estimator error complement classifier metrics. A served interface presents scoped aggregate evidence; the final partition is withheld until Week 11.",
        status,
        "Keywords: concept drift, covariate shift, performance estimation, MLOps, calibration, alert episodes, temporal validation, IEEE-CIS."])
    page("Contents and evidence legend",[
        "This report follows the handbook's ordered sections. Page numbers below refer to this generated PDF. The university may require its own certificate and title template.",
        table("Table 1. Evidence categories",[["Scope","Meaning"],["Historical validation","Previously committed results JSON; not the guarded rerun"],["Guarded real validation","Loaded only from the rc-1 real_validation aggregate with matching manifest"],["Controlled simulation","Interventions on copied validation records; not observed fraud conditions"],["Synthetic smoke","Engineering exercise only"],["Final test","Sealed; no metric yet"]],[145,335]),
        table("Report navigation",[["Pages","Section"],["1–4","Front matter and evidence legend"],["5–7","Problem, objectives and related work"],["8–10","Data, temporal split and leakage"],["11–16","Architecture, prediction, detectors, estimation and policies"],["17–18","Implementation, reproducibility and validation"],["19–24","Historical and guarded results, cost and failure taxonomy"],["25–26","Discussion, ethics, conclusion, next steps"],["27–28","References, tooling, individual contribution and submission gates"]],[84,396]),
        "All metric tables identify the scope; undefined denominators must not be replaced with perfect precision or recall."])
    page("1. Introduction and problem",[
        "The university problem card MP-12.1 asks for a monitoring system that distinguishes ordinary input drift from changes that actually damage a model's effectiveness [1]. Its central output is an alert evaluation, not a fraud-classification leaderboard ranking. An alert needs enough evidence to justify the operator's time; a delayed alert can be less valuable even if it eventually identifies a problem.",
        "Temporal shifts are a natural setting in which fixed training distributions no longer describe future observations [2], [3]. In a fraud example, customer behavior, payment channels and the relation between signals and outcomes can change. The problem is especially challenging when outcome labels arrive with delays. Transaction time in the IEEE-CIS dataset is a relative coordinate, not a date [4].",
        "A model can continue issuing high-confidence predictions despite inaccurate outputs. Monitoring only visible input changes then has limited power. A performance estimate based on predicted probabilities offers a second signal, but requires a demanding calibration assumption [5], [6]. This project evaluates both signal types and their combined behavior rather than claiming that confidence always reveals error.",
        "The operational question is whether a frozen, interpretable alert policy can identify degradation in time while suppressing noise. The evaluation must distinguish a data shift, an accuracy fall, an alert firing and a scored alert episode. A detector can be scientifically useful even when the best policy is not the combined policy originally hypothesized."])
    page("1.1 Objectives, scope and contributions",[
        "Research objective: compare four alert policies using common eligible windows and independent mature-label degradation events. The primary measure is early alert-episode precision, constrained by event recall and false-alarm frequency. Secondary outputs are lead time to degradation, late detection, misses and estimation quality.",
        table("Table 2. Scope and evaluation commitments",[["In scope","Explicit non-goal"],["Offline chronological replay and local service","Production fraud decisions or financial-loss prevention claims"],["IEEE-CIS transaction data, explicit 38-feature schema","Automatic discovery of features using the final test"],["KS, PSI, MMD, CBPE and four policies","A universal detector of all forms of concept drift"],["Simulated missingness, amount shift and label relation shift","Claim that simulated delays are real fraud-confirmation timings"],["One reproducible runner and aggregate dashboard","Unbounded model search or a new dataset"]],[240,240]),
        "Engineering contributions are a verified split loader, import-safe training CLI, versioned experiment record, confidence estimator, policy episode matcher, tests and dashboard. Research contributions remain conditional on actual guarded outputs, evaluation constraints and independent review. The Level 3 goal adds a served system, an ablation and characterized failure modes [1].",
        "Acceptance requires traceable commit and environment evidence. A record that looks complete but is not generated by executable code is insufficient. The final internal test is prohibited until the university's Week 11 gate."])
    page("2. Background and related work",[
        "Concept drift concerns the underlying relation between inputs and outcomes; an observable difference in input distributions is a distinct phenomenon [2]. WILDS provides a broader example of evaluating models in shifted settings [3]. This project uses temporally ordered fraud records rather than the WILDS benchmark.",
        table("Table 3. Comparison of relevant methods and limitations",[["Source or approach","Use in DriftGuard","Important limitation"],["Gama et al. [2]","Concept drift framing","No single observable signal guarantees correct detection"],["Gretton et al. [7]","Multivariate discrepancy","Our bounded statistic is not a formal significance test"],["SciPy KS [8]","Marginal distribution difference","One feature cannot represent all changes"],["NannyML CBPE [5]","Confidence-based estimate","Calibration and relationship shift can invalidate estimate"],["Calibration [6], [9]","Platt and isotonic comparison","Accuracy and ranking are different objectives"],["Saito and Rehmsmeier [10]","Precision-recall in imbalance","AP depends on prevalence"]],[145,155,180]),
        "LightGBM is used as a strong tabular baseline inspired by efficient gradient-boosted decision tree implementations [11]. The research objective is not to improve the boosting algorithm. Model cards and data documentation provide a complementary framework for declaring intended use, provenance and limitations [12], [13]."])
    page("3. Data source and data card",[
        "The IEEE-CIS competition data are distributed through Kaggle and are governed by the competition's applicable rules [4]. The team reports completing access and downloading only the two labelled training files. No competition test file is required for this experiment. The internal chronological hold-out is formed within the labelled training data.",
        table("Table 4. Dataset characteristics",[["File / role","Reported size","Purpose"],["train_transaction.csv","590,540 × 394","Primary feature and target source"],["train_identity.csv","144,233 × 41","Documented data source; not joined into the guarded model"],["isFraud","Binary","Positive outcome for classifier and retrospective metric truth"],["TransactionID","Unique transaction key","Ordered membership verification; not customer identity"],["TransactionDT","Relative seconds","Window alignment; no calendar interpretation"]],[175,135,170]),
        "A data card should record the original collection context, the competition licence restrictions, access decision, hash, feature selection, split rules and redistribution restrictions [13]. The anonymized source does not justify inferring individual characteristics or real-time fraud investigation processes.",
        "Raw data and private model artifacts are intentionally outside the public repository. The new guarded runner uses transaction data only and avoids implicit join-expanded rows. Any future identity-table experiment needs a separate preregistered cohort and eligibility audit."])
    page("3.1 Chronological partition protocol",[
        "Splitting before target-aware analysis limits future-information leakage [1]. The frozen v2 manifest defines four chronological partitions. Each uses TransactionDT and ordered TransactionID hashing. Boundary convention is exact integer relative seconds; the declared embargo is zero.",
        table("Table 5. Frozen partitions",[["Partition","n","Fraction","Permitted use"],["Train","354,324","60%","Fit model and reference profile"],["Calibration","59,054","10%","Fit Platt/isotonic mappings"],["Validation","88,581","15%","First window tune; later windows assess"],["Final test","88,581","15%","Sealed until Week 11"]],[115,75,75,215]),
        "Split boundaries (exclusive upper edge) are 8,745,798, 10,438,003 and 13,151,880 relative seconds. Manifest SHA256/config hash: 0d34dec59f0dc3ba3fbfc29b0490011e73848278895b3a8cc9ecc993b81f3754.",
        "The release first verifies the full file hash and reads metadata only; it checks membership hashes for every split. Test records are skipped before feature and target parsing. The final partition's labels are not needed to verify its metadata membership.",
        "Historical validation results use the full validation partition. The guarded release reserves its first validation window for threshold choice, so its assessment cohort is smaller. Direct numeric equality between these two cohorts is not an appropriate reproduction criterion."])
    page("3.2 Leakage and integrity audit",[
        table("Table 6. Leakage safeguards and remaining limitations",[["Risk","Guard / evidence"],["Wrong file or changed bytes","Dataset SHA256 before/after loading; fail closed"],["Recomputed split or membership drift","Manifest config and ordered partition-ID hashes"],["Target or ID included in model","Explicit 38-feature allowlist; target and metadata excluded"],["Sealed hold-out accessed for tuning","Metadata-only check and test rows skipped during feature/label parsing"],["Calibration on evaluation labels","Fit only on designated calibration partition"],["Threshold fitted on assessment","First validation window tuning; remaining windows assess"],["Cross-customer identity leakage","Not fully auditable from TransactionID alone"],["Delayed labels near boundaries","Zero embargo recorded; offline simulation is not actual maturity time"]],[160,320]),
        "Transaction identity is not the same as person identity. Duplicate ID checks alone cannot guarantee independence of customer histories, and temporal autocorrelation may narrow the effective sample size. The code must never silently exchange the sealed and permitted partitions.",
        "Any manifest change must have a justified version upgrade and recorded effect. The implementation currently rejects unsupported embargo changes rather than pretending that a proposed purge has been applied. Data/source hashes are integrity evidence, not authorization or independent academic acceptance."])
    page("4. Methodology and system architecture",[
        "Figure 1 shows the guarded release architecture. It separates model training, calibration, evaluation truth and operations presentation. The model/policy code does not depend on the Streamlit interface; the interface reads aggregate results via FastAPI.",
        pipeline_diagram(),caption("Figure 1. Data-to-dashboard workflow. The sealed test partition is absent from training and replay."),
        "The monitored classifier returns a probability and a thresholded label. Reference distributions are constructed from training records. Each chronological window produces statistical drift measurements and a confidence-derived accuracy estimate; actual labelled metrics are computed for offline scoring only.",
        "The persistence layer handles prediction idempotency and returns structured errors. A native model plus metadata may be exported privately. The aggregate files are separate from serving records, versioned and immutable at creation. The API's default synthetic mode is not an empirical deployment.",
        "The design is a modular monolith rather than separate distributed services. A local SQLite store and two container services are proportionate to a third-year project. Substitutions for the handbook's example registry/dashboard stack are intentional; the guide should confirm suitability."])
    page("4.1 Model fitting and calibration",[
        "The expanded numeric schema includes TransactionAmt, addr1/addr2, dist1/dist2, card1/2/3/5, C1–C14, D1–D15. This is 38 features. No target, transaction identifier or time coordinate is supplied to the model. Missing values are handled by tree splits.",
        "The historical prior and logistic models establish interpretable baselines. The expanded model uses class-balanced LightGBM with 300 trees, learning rate 0.05, 31 leaves, two workers and seeds 42, 43, 44. Historical parameters and exact cohort are documented independently. The guarded default model is a new reproducible configuration, not a claim of identical historical hyperparameters.",
        "Raw probabilities can be biased by the classifier's weighting. Platt scaling fits a logistic transformation to clipped log-odds on the calibration cohort. Isotonic regression estimates a monotone mapping and can introduce ties. Probability quality and ranking quality are therefore measured separately [6], [9].",
        "The default release uses Platt. A fixed candidate threshold grid of 0.10, 0.20, 0.30, 0.40 and 0.50 is evaluated by F1 on the first validation window only. Ties follow deterministic iteration order. Other windows are not used to select thresholds.",
        "AUPRC in experiment records is average precision, the weighted stepwise precision-recall summary, rather than trapezoidal PR area [14]. The report provides AUROC and Brier alongside AP and reports prevalence for interpretation."])
    page("4.2 Statistical detectors",[
        "KS measures the maximum absolute difference between empirical CDFs for finite samples. The guarded implementation computes this statistic feature by feature, excluding non-finite observations and separately tracking missingness [8]. Fixed thresholds are alerts rather than familywise significance tests.",
        "PSI uses reference quantile bins expanded with infinite outer edges. With reference and current bin proportions r and c, the statistic sums (c-r) log(c/r). Additive smoothing avoids undefined logs in empty bins. Repeated cutpoints are removed. Changes outside reference support count in outer bins; missingness magnitude is recorded separately.",
        "MMD compares distributions by their kernel averages. Reference/current samples are normalized using reference median and scale, clipped and compared via a bounded RBF kernel statistic. Kernel length scale is fixed from reference distances, with an epsilon lower bound. The selected 256-point cap limits quadratic storage and compute, at the cost of sampling noise [7].",
        table("Table 7. Proposed detector settings",[["Signal","Default fired when"],["KS per feature","statistic > 0.20"],["PSI per feature","statistic > 0.25"],["Missingness difference","absolute fraction change > 0.15"],["MMD","biased RBF statistic > 0.10"]],[210,270]),
        "These are proposed protocol constants, not claimed universally optimal thresholds. A high-dimensional maximum can fire more often than individual thresholds suggest. No adjusted p-value interpretation is implied."])
    page("4.3 Label-free performance estimation",[
        "For a probability p and threshold t, predict class one when p ≥ t. Given a calibrated probability, expected correctness is p for a positive decision and 1-p for a negative decision. Averaging the expected correctness within an eligible window estimates accuracy without observing current labels.",
        "For example, if predicted probabilities are 0.80 and 0.10 at threshold 0.50, the expected correctness values are 0.80 and 0.90, yielding estimated accuracy 0.85. This illustrative calculation is an educational example, not a reported experiment result.",
        "The approach follows the confidence-based estimation family [5]. The confidence estimator does not infer hidden concept changes from nothing: it requires that output probabilities remain meaningful after shift. Ovadia et al. illustrate the broader difficulty of maintaining uncertainty quality under shift [15].",
        "The implementation includes an approximate conditional sampling interval. It is not a full model-drift uncertainty bound. It does not account for correlation, misspecification or calibration deterioration. In retrospective scoring the actual thresholded accuracy is computed from labels and compared to the same metric estimate.",
        "AP is an independent classification metric. A decrease in AP is not numerically equivalent to a decrease in thresholded accuracy. Imbalanced fraud data can show unacceptable minority-class degradation while overall accuracy remains high. The project reports that limitation explicitly."])
    page("4.4 Ground truth and label delay",[
        "Tumbling windows use integer division of TransactionDT by seven days in relative seconds. A window is eligible when it contains at least 100 records. The first validation window sets the threshold and accuracy baseline. A degradation floor subtracts an absolute accuracy drop of 0.04 from that baseline.",
        "An event begins at the first of at least two consecutive eligible below-floor windows. A continued below-floor run forms a single event. The scoring routine treats events as independent of policy firing. If there are no confirmed events, recall is undefined.",
        table("Table 8. Proposed evaluation protocol (not guide-approved by default)",[["Parameter","Default"],["Event delta / consecutive","0.04 absolute accuracy / 2 windows"],["Early / late match horizons","14 days before event / 7 days after start"],["Label delay","7 relative days, simulated"],["Equivalent monitoring month","30 relative days"],["Recall and false-alarm constraints","≥ 0.50 early event recall; ≤ 2 FA / 30 days"],["Protocol version","rc-v1-proposed; approved_by is null unless explicitly recorded"]],[195,285]),
        "The label-delay mechanism is a retrospective fixed schedule. The observation cutoff is one simulated week after the last window; all included evaluation labels are treated as mature by that time. This design does not claim measured label availability or live pending-label handling. The final test remains out of scope."])
    page("4.5 Alert policies and matching",[
        table("Table 9. Compared policies",[["Policy","Firing definition"],["Threshold","Absolute calibrated mean probability deviation > 0.08 from train reference"],["Statistical","Any KS, PSI, missingness or MMD threshold crossed"],["Performance","CBPE estimated accuracy below degradation floor"],["Combined","Statistical AND performance condition true"]],[130,350]),
        "Continuous firing forms a single episode, closed by a non-firing/ineligible window. Episodes are distinct across policies. Each episode receives a dataset-relative timestamp at the close of its triggering window. A true alert occurs within the preregistered early horizon before the event begins; a late match occurs after onset within the late horizon.",
        "Match early episodes before late ones. Each event and episode is used at most once per policy. Unmatched episodes are false alarms; unmatched events are misses. Both early and late matches are separate outcomes. Late alerts are not early successes in precision or recall. Zero alerts yield undefined precision, not one.",
        "The strict conjunction policy is an ablation: a comparison with its two constituents shows whether combining conditions changes the alert behavior. It can suppress useful performance-only alerts and is not automatically preferred. No policy is declared superior unless the predefined constraints and evidence justify it."])
    page("5. Implementation and service design",[
        table("Table 10. Repository map",[["Path","Responsibility"],["src/driftguard/data","Feature schema, chronology and manifest checks"],["src/driftguard/pipeline/release.py","Guarded CLI, calibration, detectors, replay and record creation"],["src/driftguard/monitoring","Detector and confidence-estimation routines"],["src/driftguard/serve/app.py","FastAPI factory, readiness, prediction and aggregate endpoints"],["dashboard/app.py","Scoped Streamlit visualization"],["configs/release.yaml","Proposed fixed protocol"],["tests/","Regression and integration tests"],["Dockerfile / docker-compose.yml","Local API and dashboard services"],[".github/workflows/ci.yml","Hosted test and smoke checks"]],[210,270]),
        "The API implements structured health/readiness routes and prediction idempotency. A request payload conflict can return HTTP 409 instead of reusing unrelated results. Optional private model export uses native LightGBM serialization and hash/schema validation.",
        "The aggregate endpoint and dashboard distinguish historical examples, guarded real-validation output and synthetic runs. Missing output files are represented by an empty/fallback state; they must not be described as successful empirical integration. The final examiner demo must use the actual locally authorized model and aggregate when available."])
    page("5.1 Reproducibility and software verification",[
        "The frozen workflow begins with a clean clone and a pinned Python environment. The existing Makefile exposes setup, data, train, eval, test and lint. Each newly generated experiment uses a fresh output filename; existing records are retained.",
        table("Table 11. Commands and evidence",[["Action","Example / expected evidence"],["Setup","make setup; pinned packages install"],["Check code","make test; make lint"],["Validate data","make data MODE=real"],["Train and replay","make train MODE=real OUTPUT=experiments/generated/release.json"],["Read aggregate","make eval OUTPUT=experiments/generated/release.json"],["Containers","docker compose up --build -d --wait; actual service probes"],["Review","Exact commit, CI links, Ember review and fresh-clone evidence"]],[125,355]),
        "ChatGPT verified 34 tests against the implementation patch and in a clean patched baseline, including split integrity, sealed label/feature skipping, import safety, PSI bounds, scoring and API/dashboard integration. The project owner reports the integrated local commit aef3105 also passes 34 tests and finished the real three-seed run.",
        "The local commit and new record are not independently visible here. Hosted CI and Docker success must refer to the integrated code, not earlier PR #1 or a patch-only commit. The guide's final protocol approval and human-authored contribution evidence are separate gates."])
    page("6. Results: historical classifier evidence",[
        "The numbers in Table 12 come from prior committed full-validation aggregate records. They contextualize the later guarded experiment, not its exact expected outputs.",
        table("Table 12. Historical validation means (AP / AUROC / Brier)",historical,[155,75,75,75,100]),
        "The historical nine-feature logistic classifier obtained precision 0.1139, recall 0.4329 and F1 0.1803 at its evaluated operating point. Validation prevalence was 0.03434 (3,042 positive out of 88,581). Prior-only performance illustrates the imbalance: rejecting all transactions has high accuracy but zero positive recall.",
        "Historical expanded AP values by seed were 0.4678, 0.4688 and 0.4686; the mean is 0.4684 with sample standard deviation approximately 0.00053. Nine-feature LightGBM AP was 0.1479, 0.1466 and 0.1493. Different feature sets make this a feature-cohort comparison rather than a pure architecture effect.",
        "Isotonic Brier improved substantially in earlier runs, but AP also changed through probability ties. Platt preserved the reported ranking. Guarded results, assessed on later validation windows, are in Table 14."])
    page("6.1 Results: retrospective temporal replay",[
        "The five historical validation windows total 88,581 records. Figure 2 displays the AP series from replay_windows.json. AP decreases by approximately 35.7% relative to its first window.",
        replay_chart(w),caption("Figure 2. Historical AP by relative-week index (not calendar weeks and not final-test results)."),
        table("Table 13. Historical amount-only drift measurements",[["Window","n","Prevalence","AP","Amount KS","Amount PSI"]]+[[str(a["window"]),str(a["n"]),fmt(a["prev"]),fmt(a["auprc"]),fmt(a["ks_amt"]),fmt(a["psi_amt"])] for a in w],[65,80,85,80,85,85]),
        "Small amount-only drift coincides with declining AP. This does not establish that full-feature KS/PSI/MMD policies would miss the same event, nor prove CBPE detects it. AP is prevalence-sensitive, and temporal observations are not independent randomized replicates."])
    page("6.2 Results: guarded real-validation model",[
        status,
        table("Table 14. New guarded assessment metrics; mean ± sample SD across valid seeds",model_rows(r),[112,92,92,92,92]),
        table("Table 15. Run-specific operating points",[["Seed","Assessment n","Threshold","Accuracy floor","Training s"]]+([[str(x["seed"]),str(x["comparison"]["platt"]["n"]),fmt(x["threshold"],3),fmt(x["degradation_floor"]),fmt(x["training_runtime_s"],2)] for x in r["runs"]] if r else [["42/43/44 (reported)","Not supplied","Not supplied","Not supplied","Not supplied"]]),[85,95,100,115,85]),
        "Each calibration variant is compared on the same later-window cohort. The result must not include the first validation tuning window or any final-test rows. Seed-level metrics, library versions, config and data hashes are generated by the runner; they are the authoritative evidence.",
        "A small sample standard deviation does not measure temporal uncertainty or external generalization. The new assessment partition differs from historical full-validation runs, so comparisons across Table 12 and Table 14 are descriptive."])
    page("6.3 Results: natural and controlled alert policies",[
        "Tables 16–19 pool episode and event counts over the recorded seeds within each named scenario. Precision and recall are ratios of pooled counts; FA per 30 days divides total false alarms by total eligible monitored duration across runs. Repeated seeds use the same underlying temporal cohort, not independent deployments. Undefined values remain explicit.",
        table("Table 16. Natural chronological replay (real validation)",policy_rows(r,"natural"),[75,43,43,40,40,40,45,52,52,50]),
        table("Table 17. Controlled amount scaling (simulated)",policy_rows(r,"covariate"),[75,43,43,40,40,40,45,52,52,50]),
        "The amount intervention doubles TransactionAmt on copies of assessment records without changing labels. It is not necessarily harmless; the actual accuracy of each window determines whether the event definition is met. Do not give a policy credit merely because the scenario is named covariate.",
        "Any policy that never alerts cannot establish useful precision. A late match is counted in the late column and excluded from early precision and event recall. The new result must be interpreted even if no candidate satisfies both constraints."])
    page("6.4 Results: ablation, estimator and failure modes",[
        table("Table 18. Controlled missingness (simulated)",policy_rows(r,"missingness"),[75,43,43,40,40,40,45,52,52,50]),
        table("Table 19. Controlled label relation change (simulated)",policy_rows(r,"confident_wrong"),[75,43,43,40,40,40,45,52,52,50]),
        table("Table 20. Accuracy estimate errors (mean across available seeds)",estimator_rows(r),[145,85,85,85,80]),
        "The missingness scenario independently masks 35% of entries in the first nine features. The confident-wrong scenario flips 30% of copied labels without modifying inputs or model scores. These are deliberate stress tests, not measured real fraud behavior. An unchanged confidence distribution can remain misleading under the latter.",
        "The four-policy component ablation exposes whether the AND condition loses performance-only detections or suppresses statistical false alarms. The older six-case illustrative result had combined precision 2/2 and recall 2/3; that example is not included in Tables 16–20."])
    page("6.5 Cost, alert timing and failure taxonomy",[
        table("Table 21. Resource evidence",[["Measure","Historical evidence","New guarded report"],["Baseline training runtime","12.2 s (nine-feature run)",fmt(r["runtime_s"],2)+" s total" if r else "Not supplied"],["Peak memory","522 MB baseline",fmt(r["peak_rss_mb"],1)+" MB" if r else "Not supplied"],["Model training","Historical OOM on full feature set",", ".join(fmt(x["training_runtime_s"],2) for x in r["runs"])+" s" if r else "Not supplied"],["Inference latency","No comparable historical figure",", ".join(fmt(x["inference_ms_per_row"],4) for x in r["runs"])+" ms / row" if r else "Not supplied"]],[140,170,170]),
        table("Table 22. Early-alert lead times and late latency (pooled seeds)",[["Scenario","Policy","Early median days","Late median days"]]+[[s,pname,fmt(statistics.median(leads)/86400,2) if leads else "Undefined",fmt(statistics.median(lates)/86400,2) if lates else "Undefined"] for s in SCENARIOS for pname in POLICIES for leads,lates in [([o["lead_time_s"] for u in (r["runs"] if r else []) for o in u["scenarios"][s]["policies"][pname]["outcomes"] if o.get("lead_time_s") is not None],[o["latency_s"] for u in (r["runs"] if r else []) for o in u["scenarios"][s]["policies"][pname]["outcomes"] if o.get("latency_s") is not None])]], [140,125,110,105]),
        "Batch inference latency is not online API p95 latency. A full production cost claim requires system benchmarks and hardware documentation. No rupee operating cost or actual fraud savings are estimated."])
    page("7. Discussion and scientific limits",[
        "The historical AP improvement strengthens classifier selection and the observed temporal decline motivates monitoring. Neither finding alone establishes alert-policy precision. The guarded result explicitly compares statistical and performance signals with accuracy events and separate controlled scenarios.",
        "The weakest scientific assumption is that confidence remains calibrated in the assessment distribution. An estimator may confidently overestimate accuracy during concept shift. Label relation changes with identical inputs and scores demonstrate why label-free monitoring cannot universally replace label-based audits.",
        "The thresholded accuracy event definition follows the handbook's label-free accuracy requirement but is insensitive to some minority-class errors. Thus AP, recall, F1 and prevalence should be inspected alongside the accuracy signal. A future release can add a carefully validated minority-class estimand without retroactively changing this protocol.",
        "A limited temporal horizon yields very few events, which makes precision unstable. Model-seed replication is useful but does not create additional independent temporal events. Lead times depend on weekly resolution and the strict early matching convention. Reporting a false-alarm count and denominator is more informative than only a percentage.",
        "The evaluation can legitimately return no winning policy. Review should examine event IDs, matching outcomes and false-alarm durations, not optimize the protocol after seeing its assessment results. The current version is proposed; guide approval and independent review must be recorded before the final test."])
    page("8. Ethics, privacy, sustainability and conclusion",[
        "The classifier is a research prototype, not an automated transaction-blocking or customer-risk decision system. False alerts can create unnecessary investigation effort, while missed degradation can harm users if model performance is assumed stable. Human investigation and actual outcome audits remain necessary for deployment.",
        "Identity data are excluded from the guarded classifier. Anonymized features may encode proxies for sensitive characteristics. The dataset does not provide sufficient verified demographic provenance for strong subgroup fairness claims. Avoid extrapolating to populations or organizations that were not represented.",
        "Private records, passwords, row-level predictions and weights cannot be published in this repository. Aggregate exports require the applicable competition permissions. Responsible model reporting specifies intended use and limitations [12], and dataset transparency requires documentation [13].",
        "CPU-first training and a fixed sample cap restrain compute. Runtime and memory, not speculative environmental savings, are recorded. Future work could examine better calibration under shift, richer label maturity models, more temporal data and controlled deployment safety.",
        "Conclusion: the guarded architecture and empirical evaluation support a meaningful mini-project investigation of alert quality under drift. The recorded historic results are promising. Complete research acceptance is conditional on independent review, actual verified release evidence, the Week 11 frozen evaluation and the final academic submission."])
    references=[
        "[1] Sanjivani University, AI & DS, Mini Project Handbook 2026–27, §§2.3–2.4, 3.2–3.5, MP-12.1, pp. 10–12, 35.",
        "[2] J. Gama et al., “A survey on concept drift adaptation,” ACM Computing Surveys, vol. 46, no. 4, art. 44, 2014, doi: 10.1145/2523813.",
        "[3] P. W. Koh et al., “WILDS: A Benchmark of in-the-Wild Distribution Shifts,” ICML, PMLR 139, pp. 5637–5664, 2021. https://proceedings.mlr.press/v139/koh21a.html",
        "[4] IEEE Computational Intelligence Society, IEEE-CIS Fraud Detection, Kaggle, data description and competition rules. https://www.kaggle.com/competitions/ieee-fraud-detection/data",
        "[5] NannyML, Estimation of Performance of the Monitored Model, documentation. https://nannyml.readthedocs.io/en/main/how_it_works/performance_estimation.html",
        "[6] A. Niculescu-Mizil and R. Caruana, “Predicting Good Probabilities With Supervised Learning,” ICML, 2005. https://icml.cc/Conferences/2005/proceedings/papers/079_GoodProbabilities_NiculescuMizilCaruana.pdf",
        "[7] A. Gretton et al., “A Kernel Two-Sample Test,” Journal of Machine Learning Research, vol. 13, pp. 723–773, 2012. https://www.jmlr.org/papers/v13/gretton12a.html",
        "[8] SciPy, scipy.stats.ks_2samp, documentation. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html",
        "[9] scikit-learn, Probability calibration, user guide. https://scikit-learn.org/stable/modules/calibration.html",
        "[10] T. Saito and M. Rehmsmeier, “The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets,” PLOS ONE, vol. 10, e0118432, 2015, doi: 10.1371/journal.pone.0118432.",
        "[11] G. Ke et al., “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” NeurIPS, 2017. https://proceedings.neurips.cc/paper_files/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html",
        "[12] M. Mitchell et al., “Model Cards for Model Reporting,” FAT*, 2019, doi: 10.1145/3287560.3287596.",
        "[13] T. Gebru et al., “Datasheets for Datasets,” Communications of the ACM, vol. 64, no. 12, pp. 86–92, 2021, doi: 10.1145/3458723.",
        "[14] scikit-learn, average_precision_score, documentation. https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html",
        "[15] Y. Ovadia et al., “Can You Trust Your Model's Uncertainty? Evaluating Predictive Uncertainty Under Dataset Shift,” NeurIPS, 2019. https://arxiv.org/abs/1906.02530"
    ]
    page("References",references)
    page("Appendices: tooling, contributions and gates",[
        "AI tooling declaration: Muse (ML lead) handled project development and reported empirical runs; Ember (engineering reviewer) provided cross-review; ChatGPT reviewed prior code and authored the guarded-release implementation patch, tests, dashboard integration and this report builder. The actual student team must confirm the allocation, record verified generated components and understand the code they submit.",
        table("Table 23. Individual human contributions (complete from evidence)",[["Student","Verified work / PR","Teammate review","Viva responsibility"],["Pratik Raskar","[Actual commit/PR]","[Actual reviewer]","[Verify]"],["[Team member 2]","[Actual commit/PR]","[Actual reviewer]","[Verify]"],["[Team member 3]","[Actual commit/PR]","[Actual reviewer]","[Verify]"]],[120,120,120,120]),
        table("Table 24. Final evidence ledger",[["Gate","Status"],["Guarded run","Aggregate validated by builder" if r else "Owner-reported; aggregate not supplied"],["Latest remote SHA / PR","[Record actual implementation PR, not patch SHA]"],["Independent Ember review","[Record exact SHA and review findings]"],["Docker + hosted CI / fresh clone","[Insert real evidence links/probes]"],["Protocol and Week 11 final test","[Guide approval]; test sealed"],["Weekly logs and academic signatures","[Actual dated/signature evidence, at least 10/12]"],["Demo recording","[Record live system and fallback video]"]],[205,275]),
        "Artifact integrity: "+(f"guarded JSON SHA256 {sha(args.release)}; code SHA256 {r['source_sha256']}; config hash {r['config_hash']}" if r else "No guarded JSON attached; historical aggregate scope retained."),
        "This draft must be updated after the Week 11 evaluation using a separately authorized immutable final-test record and the required academic evidence."])
    def footer(c,doc):
        W,H=A4
        c.saveState(); c.setStrokeColor(GOLD); c.line(20*mm,H-14*mm,W-20*mm,H-14*mm)
        c.setFillColor(GRAY); c.setFont(SERIF,9); c.drawString(20*mm,H-11*mm,"DRIFTGUARD AI   /   MP-12.1   /   PRE-FINAL WORKING DRAFT")
        c.drawString(20*mm,12*mm,"Sanjivani University  •  Week 11 final test sealed")
        c.drawRightString(W-20*mm,12*mm,str(doc.page)); c.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return pages

def poster(repo,out,r):
    W,H=A1; c=Canvas(str(out/"DriftGuard_A1_PreFinal_Poster.pdf"),pagesize=A1)
    margin=75
    def para(t,x,y,width,size=29,bold=False,color=NAVY):
        st=ParagraphStyle("poster",fontName="Helvetica-Bold" if bold else "Helvetica",fontSize=size,leading=size*1.22,textColor=color)
        q=Paragraph(escape(t),st); _,h=q.wrap(width,H);q.drawOn(c,x,y-h);return y-h
    def card(title,body,x,y,width,height):
        c.setFillColor(PALE); c.roundRect(x,y-height,width,height,17,fill=1,stroke=0)
        z=para(title,x+28,y-26,width-56,35,True); para(body,x+28,z-18,width-56,25)
    c.setFillColor(NAVY);c.rect(0,H-338,W,338,fill=1,stroke=0)
    c.setFillColor(GOLD);c.rect(0,H-344,W,6,fill=1,stroke=0)
    para("DriftGuard AI",margin,H-55,W-2*margin,82,True,colors.white)
    para(TITLE,margin,H-168,W-2*margin,35,False,colors.white)
    para("SANJIVANI UNIVERSITY   /   TY B.TECH AI & DS   /   MP-12.1",margin,H-275,W-2*margin,24,True,GOLD)
    y=H-385; para("PRE-FINAL VALIDATION  |  WEEK 11 SEALED  |  TEAM / GUIDE DETAILS TO VERIFY",margin,y,W-2*margin,25,True)
    half=(W-2*margin-34)/2; y-=65
    card("Problem","Input shift can be harmless; concept shift can make a model confidently wrong. Compare alert precision, early recall and false alarms, not just classification accuracy.",margin,y,half,245)
    card("Data","IEEE-CIS transactions, 590,540 records. Frozen train 354,324 / calibration 59,054 / validation 88,581 / sealed test 88,581. Relative seconds, no calendar interpretation.",margin+half+34,y,half,245)
    y-=278
    c.setFillColor(NAVY);c.roundRect(margin,y-112,W-2*margin,112,15,fill=1,stroke=0)
    para("Frozen manifest  →  LightGBM  →  Calibration  →  KS / PSI / MMD and CBPE  →  Episodes",margin+28,y-32,W-2*margin-56,27,True,colors.white)
    y-=155
    y=para("Guarded validation results" if r else "Historical validation results",margin,y,W-2*margin,42,True)-17
    historical=rows_history(repo)
    if r: vals=[["Model / calibration","AP mean ± SD","AUROC mean ± SD","Brier mean ± SD","F1 mean ± SD"],*model_rows(r)[1:]]
    else: vals=historical[:-2]
    if r:
        y=para("Guarded real-validation results (assessment windows; separate from historical full-validation)",margin,y,W-2*margin,25,True)-15
    else:
        y=para("Historical full-validation aggregates only; newly guarded real output not provided to this export.",margin,y,W-2*margin,25)-15
    cellw=(W-2*margin)/len(vals[0]); rh=72
    for i,row in enumerate(vals):
        c.setFillColor(NAVY if i==0 else (PALE if i%2 else colors.white)); c.rect(margin,y-rh,(W-2*margin),rh,fill=1,stroke=0)
        for j,x in enumerate(row): para(str(x),margin+j*cellw+12,y-12,cellw-24,20,True if not i else False,colors.white if not i else NAVY)
        y-=rh
    y-=38
    chart=replay_chart(read(repo/"experiments/replay_windows.json"))
    c.saveState(); c.translate(margin+18,y-395); c.scale(1.45,1.45); chart.drawOn(c,0,0);c.restoreState()
    para("Historical AP: 0.596 → 0.383",margin+half+40,y-20,half-25,35,True)
    para("A 35.7% relative drop with small TransactionAmt KS/PSI. This motivates monitoring; it does not prove full-feature detectors miss or that CBPE wins.",margin+half+40,y-87,half-25,27)
    if r:
        row=policy_rows(r,"natural")
        note="Natural replay pooled seeds: "+"; ".join(f"{v[0]} {v[4]}/{v[1]} early alerts" for v in row[1:])+". Counts are not independent deployments."
    else: note="Actual episode outcomes, estimator error and ablation will populate from the guarded release JSON. Historical six-case comparisons are illustrative, not empirical policy superiority."
    y-=425
    if y>300:
        card("Policy evidence",note,margin,y,half,min(270,y-115))
        card("Limitations & gates","Calibration can fail under concept shift. Independent review, exact-head CI/Docker, actual fresh clone, genuine signatures and Week 11 final evaluation remain required.",margin+half+34,y,half,min(270,y-115))
    c.setFillColor(NAVY); c.rect(0,0,W,95,fill=1,stroke=0)
    para("Source: MP-12.1 p.35; project experiment aggregates.  PRE-FINAL: no final-test numbers or fabricated approvals.",margin,65,W-2*margin,22,True,colors.white)
    c.save()

def main():
    a=argparse.ArgumentParser();a.add_argument("--repo",type=Path,default=Path("."));a.add_argument("--release",type=Path);a.add_argument("--out",type=Path,required=True);args=a.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    manifest=read(args.repo/"data/split_manifest.json")
    r=validate_release(args.release,manifest) if args.release else None
    report(args.repo,args.out,r,args);poster(args.repo,args.out,r)
    audit={"scope":"real_validation" if r else "historical_validation_only","final_test_sealed":True,"independent_review":"pending",
           "generated_record_sha256":sha(args.release) if r else None,"model_table":model_rows(r),"policy_tables":{s:policy_rows(r,s) for s in SCENARIOS},"estimation":estimator_rows(r)}
    (args.out/"ACADEMIC_EVIDENCE_TABLES.json").write_text(json.dumps(audit,indent=2,allow_nan=False))
    demo=args.repo/"docs/DEMO_VIVA.md"
    if demo.exists(): (args.out/"DEMO_VIVA.md").write_text(demo.read_text())
    print("Created pre-final academic report, A1 poster and evidence tables:",args.out)
if __name__=="__main__": main()
