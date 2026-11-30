"""Paper content (single source for DOCX and LaTeX). All numbers are read from ml/reports/metrics_latest.json."""
import json, statistics
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
md = json.load(open(ROOT / "ml/reports/metrics_latest.json"))
T, CM, CB, SP = md["metrics_test"], md["metrics_test"]["confusion_matrix"], md["class_balance"], md["split"]
pc = lambda v, d=1: f"{v*100:.{d}f}"
zr = [z["recall"] for z in md["per_zone_test"] if "recall" in z]
NAMES = {"Baseline: rain_6h only": "Baseline (6 h rain)", "Logistic Regression": "Logistic regr.", "Random Forest": "Random forest", "HistGradientBoosting (xgboost not installed)": "Gradient boosting"}
vals = {r["model"]: r for r in md["model_comparison_validation"]}; tests = {r["model"]: r for r in md["model_comparison_test"]}
t2 = [[NAMES[m], f"{vals[m]['val_pr_auc']:.3f}", f"{tests[m]['pr_auc']:.3f}", f"{tests[m]['roc_auc']:.3f}", pc(tests[m]["recall"]), pc(tests[m]["precision"])] for m in vals]
base_pr = tests["Baseline: rain_6h only"]["pr_auc"]; best_pr = T["pr_auc"]

TITLE = "GIS-Integrated Machine Learning Framework for Urban Flood Prediction and Real-Time Alert System"
AUTHOR_BLOCKS = [
    {"name": "Sagar. P", "lines": ["20221COM0119", "Department of CSE", "Presidency University", "Bengaluru, India"]},
    {"name": "Duddukuri Sri Aditya", "lines": ["20221COM0087", "Department of CSE", "Presidency University", "Bengaluru, India"]},
]
GUIDE = "Under the guidance of: Ms. Pathan Tasneem Farhana, Assistant Professor, Department of CSE, Presidency University"
ABSTRACT = (
 "Localized waterlogging during intense monsoon rainfall is hard to anticipate at the scale of a single neighbourhood, and the tools "
 "residents can actually reach are often coarse in space and unclear about where their numbers come from. This paper presents FloodWatch AI, "
 "an open end-to-end framework that combines zone-level geospatial attributes, hourly weather data and a calibrated gradient-boosting "
 "classifier to estimate the probability of waterlogging within the next three hours for neighbourhoods of Bengaluru, and that converts those "
 "estimates into an interactive map and de-duplicated alerts. The design treats provenance as a first-class feature: every value shown to a user "
 "is tagged as live analysis, forecast, model output, sample or experimental data, and the service declines to answer instead of inventing a number "
 "when inputs are missing or stale. We describe the architecture, a leakage-aware chronological validation protocol, and a pipeline for "
 "assembling real training sets from reanalysis rainfall, elevation and OpenStreetMap layers. Because no labelled flood record was available "
 "during development, the classifier was trained and tested on a documented synthetic benchmark. On its held-out period it reached "
 f"a recall of {pc(T['recall'])}%, a precision of {pc(T['precision'])}%, a PR-AUC of {T['pr_auc']:.3f} and an expected calibration error of {T['ece']:.3f}. "
 "These figures show only that the pipeline can recover a known rule; they say nothing about skill on real floods. We discuss the limitations "
 "and the validation against observed flood events that is still required.")
KEYWORDS = "urban flooding, waterlogging, machine learning, GIS, probability calibration, early warning, data provenance"

C = []  # content blocks
def h1(t): C.append(("h1", t))
def h2(t): C.append(("h2", t))
def p(t): C.append(("p", t))

h1("Introduction")
p("Cities with extensive paved surface and stressed drainage can pass from a dry street to a flooded underpass within an hour of heavy rain. "
  "Bengaluru, whose stormwater system depends on a cascade of historic lakes and engineered channels, is one of several Indian cities where "
  "short, intense downpours repeatedly cause local waterlogging. Official warnings generally describe a district or city as a whole, whereas the "
  "decision a resident faces, such as whether to take a particular road, concerns a few hundred metres of terrain. Machine learning has been applied "
  "to flood forecasting for years [[mosavi]], but most published work stops at a model; the surrounding engineering that makes a prediction trustworthy "
  "and usable by the public is rarely described.")
p("Three gaps motivate this work. First, probabilities from off-the-shelf classifiers are frequently reported without any check that they are calibrated, "
  "although a risk score is only actionable if a value of 0.3 really corresponds to roughly a 30% chance. Second, evaluation protocols for hourly "
  "environmental data often mix past and future observations through random splits or through features derived from the target, which inflates results [[kaufman,roberts]]. "
  "Third, public-facing tools seldom make it explicit whether a displayed number is an observation, a forecast, a model estimate or demonstration data.")
p("This paper makes four contributions. (i) We describe a complete, reproducible framework, from data ingestion to a map-based interface and e-mail alerts, "
  "built only from open components. (ii) We specify a validation protocol that is chronological, leaves guard intervals between segments, and fits calibration and "
  "decision thresholds on validation data alone. (iii) We introduce a provenance and refusal policy under which the system labels every output by origin and returns an "
  "explicit unavailable status instead of a fabricated value. (iv) We provide a pipeline that builds training data from public rainfall, elevation and "
  "OpenStreetMap sources together with a user-supplied list of flood events. We are candid about evidence: the quantitative results reported here come from a "
  "synthetic benchmark, because no labelled flood record for the study area was available when the system was built.")
p("Section II reviews related work, Section III presents the architecture, Section IV details data and methods, Section V reports experiments, "
  "Section VI discusses limitations, and Section VII concludes.")

h1("Related Work")
p("A broad review of machine-learning flood prediction catalogues artificial neural networks, support vector machines, tree ensembles and hybrid "
  "methods, and notes that results are hard to compare because datasets and validation procedures differ [[mosavi]]. In river hydrology, recurrent networks "
  "have been shown to learn rainfall–runoff relationships from meteorological forcing [[kratzert]], and an operational system has combined such models "
  "with inundation mapping to issue alerts at very large scale [[nevo]]. Those systems rely on gauged discharge records, which urban pluvial settings usually lack: "
  "waterlogging is short-lived, local and often unmeasured.")
p("For tabular, moderately sized problems, tree ensembles remain strong baselines. Random forests average many decorrelated trees [[breiman]], and "
  "gradient-boosted trees fit additive corrections sequentially [[chen]]; histogram-based variants bin features to speed up training [[ke]]. "
  "Boosted models can be poorly calibrated, so post-hoc mappings such as isotonic regression are commonly applied to obtain usable probabilities "
  "[[niculescu,zadrozny]], and expected calibration error is a standard summary of the remaining gap [[guo]]. When events are rare, precision–recall "
  "analysis is more informative than ROC analysis alone [[saito]].")
p("Data leakage, meaning information that would be unavailable at prediction time entering the model, is a recurrent cause of over-optimistic "
  "results [[kaufman]], and random cross-validation can be misleading for data with temporal or spatial dependence [[roberts]]. Our design adopts "
  "these lessons directly. What distinguishes the present work is not a new learning algorithm but the combination of calibrated neighbourhood-scale "
  "probabilities, transparent provenance, and a delivery layer suitable for the public in a single open framework.")

h1("System Architecture")
p("Fig. 1 shows the architecture. A FastAPI back end [[fastapi]] exposes a documented REST interface. A weather service retrieves hourly precipitation, humidity "
  "and temperature from the Open-Meteo interface [[openmeteo]], whose historical series derive from reanalysis [[hersbach]]; responses are cached, retried "
  "with back-off, time-stamped and checked for freshness. A feature builder turns the hourly series and the stored static attributes of the nearest monitored zone into the model inputs. "
  "The prediction service applies the saved model and calibrator, stores each result with its inputs and model version, and passes it to an alert engine. "
  "Relational storage uses SQLite for development and PostgreSQL with PostGIS for spatial queries. A scheduler refreshes all zones at a configurable interval. "
  "“Real-time” in this paper therefore means near-real-time: results are refreshed periodically from hourly weather data rather than from continuous sensors, and “prediction” refers to the probability of waterlogging within the next three hours.")
C.append(("fig", "fig_architecture.png", "System architecture. Shaded boxes are storage or external inputs; event labels are used only when training."))
p("The front end is a React application with an interactive Leaflet map [[leaflet]] over OpenStreetMap tiles [[osm]]. It shows zone polygons coloured by the latest model class, "
  "a rainfall layer, citizen-reported incidents, a per-location risk panel with contributing factors, forecast and historical rainfall charts, "
  "an alert list, and a model-insights page populated directly from the evaluation report. Authenticated users can report incidents with an optional "
  "photograph; moderators validate reports before they become public, and the reporter's identity is never exposed. Access control distinguishes citizen, moderator and administrator roles.")
p("<b>Provenance and refusal policy.</b> Each datum carries one of the labels <i>live</i> (recent-hours model analysis, not gauge data), <i>forecast</i>, <i>model</i>, "
  "<i>experimental</i>, <i>sample</i>, <i>cached</i>, <i>reanalysis</i> or <i>official</i>. The prediction endpoint returns an explicit unavailable response, with a machine-readable "
  "reason, when the model artefact is absent, the weather data are older than three hours, or no zone with terrain attributes lies within 5 km of the requested point. "
  "A system that silently substitutes a default in such cases would be indistinguishable from one that works, which is unacceptable for a safety-related service.")

h1("Data and Methodology")
h2("Study Area and Zones")
p("The prototype monitors twelve Bengaluru neighbourhoods. Zone centroids are approximate, and each zone is represented by a square of about 3 km on a side; "
  "these squares are placeholders, not official ward boundaries. The terrain, drainage, land-cover and flood-history attributes shipped with the prototype are illustrative "
  "values for testing and are replaced by derived values when the real-data pipeline is run.")
h2("Input Features")
p("The model uses 18 inputs (Table I). Rolling rainfall sums are strictly backward-looking and include the current hour; a row whose window is incomplete is "
  "left undefined and dropped, never padded with zeros. A time-of-day encoding and a monsoon-season flag (June to November) capture diurnal and seasonal structure, "
  "and five static attributes describe each zone.")
C.append(("table", "Input features (18)", "lL", ["Group", "Variables"], [
  ["Rainfall", "current-hour rain; rolling sums over 1, 3, 6, 12, 24 h; peak hourly rain in last 3 h; change in 3-h total"],
  ["Atmosphere", "relative humidity; air temperature"],
  ["Calendar", "hour of day (sine, cosine); monsoon flag"],
  ["Static (zone)", "elevation; slope; distance to nearest drain; impervious share; past flood frequency"]], [0.95, 2.55]))
h2("Synthetic Benchmark")
p("To exercise the entire pipeline without a labelled flood record, we built a simulator, documented in the code repository, that generates three years of hourly rainfall for the twelve zones. "
  "Storms start with probability 0.030 per hour in the monsoon months and 0.006 otherwise, last one to eight hours, have a gamma-distributed peak intensity (shape 2, scale 6 mm/h) with a half-sine profile, "
  "and are modulated per zone by a log-normal factor (σ = 0.25). A zone vulnerability index combines the static attributes,")
C.append(("eq", r"\begin{aligned} v &= 0.45\,f + 0.30\,\tfrac{I}{100} \\ &\quad + 0.15\,\mathrm{clip}\!\left(1-\tfrac{d}{2.5},0,1\right) \\ &\quad + 0.10\,\mathrm{clip}\!\left(\tfrac{905-e}{30},0,1\right), \end{aligned}",
  "v = 0.45 f + 0.30 (I/100) + 0.15 clip(1 − d/2.5, 0, 1) + 0.10 clip((905 − e)/30, 0, 1),"))
p("where <i>f</i> is past flood frequency, <i>I</i> impervious percentage, <i>d</i> drain distance in km and <i>e</i> elevation in metres. A latent flood intensity is then")
C.append(("eq", r"\begin{aligned} z_t &= \left(\tfrac{R_{3,t}}{25}+\tfrac{R_{24,t}}{90}\right)(0.6+1.2\,v)+\varepsilon_t, \\ \varepsilon_t &\sim \mathcal{N}(0,\,0.12^2), \end{aligned}",
  "z_t = (R₃,t/25 + R₂₄,t/90)(0.6 + 1.2 v) + ε_t,   ε_t ~ N(0, 0.12²),"))
p("with <i>R</i><sub>3</sub> and <i>R</i><sub>24</sub> the 3-h and 24-h rainfall totals. The target for hour <i>t</i> is the occurrence of an event in the following three hours,")
C.append(("eq", r"y_t=\max_{k\in\{1,2,3\}}\mathbb{1}\!\left[z_{t+k}>1.15\right].",
  "y_t = max over k ∈ {1, 2, 3} of 1[ z_t+k > 1.15 ]."))
p("Because the label is a noisy function of rainfall quantities that also appear among the features, high scores on this benchmark are expected; its purpose is to test the machinery, "
  "including leakage control and calibration, in a setting where the ground truth is known.")
h2("Real-Data Pipeline")
p("For real training sets the pipeline downloads hourly precipitation, humidity and temperature from the Open-Meteo archive [[openmeteo]] and samples elevation at each centroid and at four "
  "neighbouring points about 550 m away to obtain slope. From OpenStreetMap [[osm]] it derives the distance to the nearest waterway or water body within 4 km (using polyline vertices as an approximation) "
  "and the share of a 1 km disc covered by residential, commercial, industrial or retail land use. Flood labels come from a user-supplied event file with dates in Indian Standard Time, which are converted to UTC. "
  "A row is positive when an event interval overlaps the following three hours. Events reported without hours are centred on that day's rainfall peak in the zone and flagged as approximate. "
  "Past flood frequency is computed only from events preceding the end of the training period, so that later events cannot leak into a feature. If no event file is available, the pipeline instead "
  "builds a clearly named heavy-rain nowcast label (rain total above a threshold in the next three hours), which is not a flood label. This pipeline is implemented and its label construction is unit-tested, "
  "but its download stage has not yet been run at scale, so no real-data results are reported here.")
h2("Models and Validation")
p("We compare four classifiers using scikit-learn [[pedregosa]]: a one-feature baseline (logistic regression on 6-h rainfall), standardised logistic regression, a random forest "
  "(120 trees, depth 12, minimum leaf size 30) and histogram gradient boosting (depth 5, 250 iterations); the code uses XGBoost [[chen]] when it is installed, which it was not in the evaluation environment. "
  f"Rows are split chronologically into training ({pc(0.6,0)}%), validation (20%) and test (20%) segments, with 24-h gaps so that rolling windows and forward-looking labels cannot straddle a boundary. "
  "The selected model is the one with the highest validation PR-AUC, and the test segment is touched only for final reporting.")
h2("Calibration and Decision Threshold")
p("Probabilities from the chosen model are mapped through isotonic regression [[zadrozny]] fitted on the validation segment only. Since a missed flood is costlier than a false alarm, "
  "the operating threshold maximises the F<sub>2</sub> score on validation data,")
C.append(("eq", r"F_2=\frac{5PR}{4P+R},", "F₂ = 5PR / (4P + R),"))
p("where <i>P</i> and <i>R</i> are precision and recall. Calibration quality is measured by the expected calibration error [[guo]],")
C.append(("eq", r"\mathrm{ECE}=\sum_{b=1}^{B}\frac{n_b}{n}\,\bigl|\bar{y}_b-\bar{p}_b\bigr|,", "ECE = Σ_b (n_b/n) | ȳ_b − p̄_b |,"))
p("computed over ten equal-width probability bins, together with the Brier score. Predicted probabilities are reported to users as a 0–100 score and grouped into Low (below 10), Moderate (10–30), High (30–60) "
  "and Severe (60 or more); these bands serve communication and have not been validated against flood impacts.")
h2("Explanations and Alerting")
p("For each prediction the service reports the features with the largest influence, computed by occlusion: the change in predicted probability when one input is replaced by its training median,")
C.append(("eq", r"c_j(x)=p(x)-p\bigl(x^{(j\leftarrow\mathrm{med})}\bigr).", "c_j(x) = p(x) − p(x with feature j set to its median)."))
p("This is a local sensitivity measure rather than a causal attribution. Global importance is assessed by permutation importance on validation data [[breiman,fisher]]. "
  "The alert engine evaluates configurable rules on the risk score or on rainfall totals; an alert is suppressed if the same rule and zone fired within a cooldown (six hours by default). "
  "Each alert states its source type: official advisory, weather threshold or model prediction. Administrators may republish an official warning only with a source link. "
  "Subscribers confirm their e-mail address and can unsubscribe in one step, and alerts that originate from an experimental model are never sent to subscribers.")

h1("Experimental Results")
h2("Setup")
p(f"The simulator produced {SP['train_rows']+SP['val_rows']+SP['test_rows']:,} usable hourly rows after warm-up removal and guard gaps "
  f"({SP['train_rows']:,} training, {SP['val_rows']:,} validation, {SP['test_rows']:,} test), covering {SP['train_start'][:10]} to {SP['test_end'][:10]}. "
  f"The positive rate was {pc(CB['train_prevalence'])}% in training, {pc(CB['val_prevalence'])}% in validation and {pc(CB['test_prevalence'])}% in test, so the chronological split leaves the test period wetter than the training period, which exercises robustness to a shift in event frequency.")
h2("Model Comparison")
p("Table II lists validation and test results. Every learned model with the full feature set clearly outperforms the single-feature baseline, "
  f"which reaches a test PR-AUC of {base_pr:.3f} compared with {best_pr:.3f} for the selected gradient-boosting model. The random forest and gradient boosting differ by little on validation data (the "
  "latter is selected by a small margin), and both exceed logistic regression, suggesting that interactions between rainfall windows and zone attributes matter.")
C.append(("table", "Model comparison on raw (uncalibrated) probabilities; recall and precision in %, thresholds set on validation data.", "lrrrrr", ["Model", "Val PR", "Test PR", "Test ROC", "Rec.", "Prec."], t2, [1.12, 0.46, 0.50, 0.52, 0.45, 0.45]))
h2("Selected Model on the Held-Out Period")
p(f"After isotonic calibration and thresholding at {md['threshold']:.3f}, the selected model attains the results in Table III. Of {CM['tp']+CM['fn']:,} positive hours in the test period, "
  f"{CM['tp']:,} were detected and {CM['fn']:,} missed (a miss rate of {pc(T['false_negative_rate'])}%), at the cost of {CM['fp']:,} false-alarm hours. "
  f"The uncalibrated gradient-boosting probabilities were already close to reliable (ECE {md['uncalibrated_test_ece']:.4f}, Brier {md['uncalibrated_test_brier']:.4f}); isotonic calibration changed these only marginally, to {T['ece']:.4f} and {T['brier']:.4f}, so on this benchmark it acts as a safeguard rather than a measurable improvement. "
  f"Fig. 2 shows the precision–recall curve and the reliability diagram. Recall across zones that contain test positives ranged from {pc(min(zr))}% to {pc(max(zr))}% (median {pc(statistics.median(zr))}%).")
C.append(("table", "Selected model, held-out test period (synthetic data)", "lr", ["Metric", "Value"], [
  ["Precision", f"{pc(T['precision'])}%"], ["Recall", f"{pc(T['recall'])}%"], ["F1 score", f"{pc(T['f1'])}%"],
  ["Miss rate (FNR)", f"{pc(T['false_negative_rate'])}%"], ["False-positive rate", f"{pc(T['false_positive_rate'],2)}%"],
  ["ROC-AUC / PR-AUC", f"{T['roc_auc']:.3f} / {T['pr_auc']:.3f}"],
  ["Brier (raw → calibrated)", f"{md['uncalibrated_test_brier']:.4f} → {T['brier']:.4f}"],
  ["ECE (raw → calibrated)", f"{md['uncalibrated_test_ece']:.4f} → {T['ece']:.4f}"],
  ["Confusion (TN/FP/FN/TP)", f"{CM['tn']:,}/{CM['fp']:,}/{CM['fn']:,}/{CM['tp']:,}"]], [2.0, 1.5]))
C.append(("fig", "fig_pr_calibration.png", "Held-out test period. (a) Precision–recall curve; the circle marks the operating point and the dotted line the positive rate. (b) Reliability diagram of the calibrated probabilities."))
h2("Importance and Behaviour")
p("Permutation importance (Fig. 3) is dominated by the 24-h rainfall total and the current-hour rain, with the 12-h total, peak intensity and 3-h total next. Static attributes score low when permuted one at a time, "
  "which is likely because they are constant within a zone and partly redundant with each other, so single-feature permutation understates their joint effect; the zone-dependent behaviour in Fig. 4 shows they are used. "
  "Fig. 4 shows model output for scenario inputs in a high-exposure and a low-exposure zone: for the same 3-h rainfall, the high-exposure zone crosses the Severe band at a markedly lower total. "
  "Because the simulator encodes this dependence, the figure verifies that the model recovered it, not that real Bengaluru terrain behaves this way.")
C.append(("fig", "fig_importance.png", "Permutation importance (top ten features, validation segment)."))
C.append(("fig", "fig_risk_curves.png", "Model risk score versus 3-h rainfall for two zones (scenario inputs; humidity 88%, monsoon season). Dotted lines mark class boundaries."))

h1("Discussion and Limitations")
p("<b>What the results show.</b> The framework reproduces a known data-generating rule with high recall, well-calibrated probabilities and a small miss rate under a chronological split and a "
  "prevalence shift. This confirms that feature construction, guard intervals, calibration and thresholding behave as intended. It does not show that the model can forecast real floods.")
p("<b>Circularity.</b> The benchmark labels depend on the same rainfall windows used as features, so the task is easier than real forecasting, where drainage failure, blockage, tide-like backwater effects and "
  "local microclimate are unobserved. Real performance should be expected to be substantially lower, and the gap to the one-feature baseline may shrink.")
p("<b>Data limitations.</b> Open-Meteo values for recent hours are model analysis, not gauge observations, and reanalysis grids under-represent local convective extremes. "
  "Terrain and drainage attributes in the prototype are illustrative; the OpenStreetMap-derived distances are approximations, and zone polygons are not official boundaries. "
  "Event reports are incomplete, so unreported floods will appear as negatives in real label sets.")
p("<b>Engineering status.</b> The machine-learning core is covered by unit tests of leakage, label construction, metrics and refusal behaviour, which pass in the development environment. "
  "The prototype interface has been run on a local workstation, and the weather client has been confirmed to retrieve live data. Container deployment, the PostGIS layer, the e-mail pathway and large-scale downloads "
  "have not yet been exercised end to end, and no usability study has been conducted.")
p("<b>Responsible use.</b> The system is an educational prototype and not an official warning service. Because public alerts can influence behaviour, alerts from experimental models are excluded from subscriber "
  "e-mails, official advisories require a source link, and the interface carries a visible notice. A real deployment would require review with the responsible municipal and state agencies, a privacy notice "
  "for stored e-mail addresses and incident photographs, and monitoring of false alarms and misses.")

h1("Conclusion and Future Work")
p("We presented FloodWatch AI, an open framework for neighbourhood-scale, short-term waterlogging risk estimation that emphasises calibrated probabilities, leakage-aware validation and transparent provenance. "
  "On a synthetic benchmark the selected model achieved high recall with low calibration error, demonstrating the pipeline but not real predictive skill. The next steps are to assemble a verified event record "
  "from municipal reports and incident submissions, to retrain with gauge-corrected rainfall where available, to add terrain features such as flow accumulation and wetness index, to evaluate by leaving "
  "whole zones out so that spatial generalisation is measured, to add uncertainty intervals, and to test the interface and alert wording with residents.")

REFS = {
 "mosavi": "A. Mosavi, P. Ozturk, and K. Chau, “Flood prediction using machine learning models: Literature review,” <i>Water</i>, vol. 10, no. 11, Art. no. 1536, 2018.",
 "kaufman": "S. Kaufman, S. Rosset, C. Perlich, and O. Stitelman, “Leakage in data mining: Formulation, detection, and avoidance,” <i>ACM Trans. Knowl. Discov. Data</i>, vol. 6, no. 4, Art. no. 15, 2012.",
 "roberts": "D. R. Roberts <i>et al.</i>, “Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure,” <i>Ecography</i>, vol. 40, no. 8, pp. 913–929, 2017.",
 "kratzert": "F. Kratzert, D. Klotz, C. Brenner, K. Schulz, and M. Herrnegger, “Rainfall–runoff modelling using long short-term memory (LSTM) networks,” <i>Hydrol. Earth Syst. Sci.</i>, vol. 22, no. 11, pp. 6005–6022, 2018.",
 "nevo": "S. Nevo <i>et al.</i>, “Flood forecasting with machine learning models in an operational framework,” <i>Hydrol. Earth Syst. Sci.</i>, vol. 26, pp. 4013–4032, 2022.",
 "breiman": "L. Breiman, “Random forests,” <i>Mach. Learn.</i>, vol. 45, no. 1, pp. 5–32, 2001.",
 "chen": "T. Chen and C. Guestrin, “XGBoost: A scalable tree boosting system,” in <i>Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discovery Data Mining</i>, 2016, pp. 785–794.",
 "ke": "G. Ke <i>et al.</i>, “LightGBM: A highly efficient gradient boosting decision tree,” in <i>Adv. Neural Inf. Process. Syst. 30</i>, 2017, pp. 3146–3154.",
 "niculescu": "A. Niculescu-Mizil and R. Caruana, “Predicting good probabilities with supervised learning,” in <i>Proc. 22nd Int. Conf. Mach. Learn.</i>, 2005, pp. 625–632.",
 "zadrozny": "B. Zadrozny and C. Elkan, “Transforming classifier scores into accurate multiclass probability estimates,” in <i>Proc. 8th ACM SIGKDD Int. Conf. Knowl. Discovery Data Mining</i>, 2002, pp. 694–699.",
 "guo": "C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, “On calibration of modern neural networks,” in <i>Proc. 34th Int. Conf. Mach. Learn.</i>, 2017, pp. 1321–1330.",
 "saito": "T. Saito and M. Rehmsmeier, “The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets,” <i>PLoS ONE</i>, vol. 10, no. 3, Art. no. e0118432, 2015.",
 "fastapi": "S. Ramírez, “FastAPI documentation.” [Online]. Available: https://fastapi.tiangolo.com (accessed Oct. 30, 2026).",
 "openmeteo": "Open-Meteo, “Open-Meteo weather API documentation.” [Online]. Available: https://open-meteo.com/en/docs (accessed Oct. 30, 2026).",
 "hersbach": "H. Hersbach <i>et al.</i>, “The ERA5 global reanalysis,” <i>Q. J. R. Meteorol. Soc.</i>, vol. 146, no. 730, pp. 1999–2049, 2020.",
 "leaflet": "V. Agafonkin, “Leaflet: An open-source JavaScript library for mobile-friendly interactive maps.” [Online]. Available: https://leafletjs.com (accessed Oct. 30, 2026).",
 "osm": "OpenStreetMap contributors, “OpenStreetMap.” [Online]. Available: https://www.openstreetmap.org (accessed Oct. 30, 2026).",
 "pedregosa": "F. Pedregosa <i>et al.</i>, “Scikit-learn: Machine learning in Python,” <i>J. Mach. Learn. Res.</i>, vol. 12, pp. 2825–2830, 2011.",
 "fisher": "A. Fisher, C. Rudin, and F. Dominici, “All models are wrong, but many are useful: Learning a variable’s importance by studying an entire class of prediction models simultaneously,” <i>J. Mach. Learn. Res.</i>, vol. 20, no. 177, pp. 1–81, 2019.",
}
