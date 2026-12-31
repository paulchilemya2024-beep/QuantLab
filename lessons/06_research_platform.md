# Lesson 6: From notebooks to a reproducible research platform

## 1. Separation of concerns

The research code calculates quantities independently of the interface. The pipeline runs existing modules as explicit subprocess commands; the database records metadata, and the output directory stores data artifacts. The HTTP API exposes the run registry and completed results to an interactive dashboard. This makes mathematical code testable without a browser, and the dashboard does not silently change the calculations.

## 2. Experiment tracking

In professional research, a result is more useful when someone can reproduce it. Every run has a unique ID, UTC timestamps, profile, fixed parameter values, software version, Python version and status. SHA-256 fingerprints identify the code and bundled data and output artifacts. A changed hash indicates different bytes; it does not establish the source's economic validity or authorship. The pipeline refuses to report success if source fingerprints change while the run is executing. Incomplete runs retain error status and logs. Completed runs cannot be executed again: start a new run for a new experiment. SQLite provides local persistence without a separate database server. Run directories are local, not cloud storage.

## 3. Research API

The browser uses HTTP JSON to list runs, request a new run and retrieve completed results. POST creates a new resource and returns a 202 Accepted response before computation finishes. The API processes one server-launched run at a time and returns a conflict if another is active. GET returns state and artifact downloads. The workbench listens only on 127.0.0.1, checks the request Host and POST Origin, validates bounded JSON and restricts downloads to manifest-listed files. This reduces accidental exposure, but is not a distributed production deployment or authentication system. Do not expose the development server publicly. An interrupted process may leave a queued/running record; no automatic recovery or multi-process coordination is implemented.

## 4. Model monitoring versus backtest reporting

The forecast view plots RMSE by evaluation fold rather than hiding time variation inside a single average. Risk views report historical and EWMA VaR breaches by regime, bootstrap uncertainty, and cost sensitivity. This is historical model diagnostics, not monitoring on live data. A genuine production quantitative system would require fresh point-in-time market observations, monitoring of data quality and execution, alerts, secure access, durable job queues, and more rigorous out-of-sample evaluation.

## 5. Run the platform

```powershell
py -m quantlab.platform run --profile full
py -m quantlab.platform serve
```

Open http://127.0.0.1:8765. Use **New experiment** for a full pipeline or a portfolio/ML/robustness experiment. Only the portfolio profile supports changing cost and risk aversion; other profiles retain the fixed research settings. Use **Experiment history** to select a run and download its verified output files. Profiles can be compared manually by selecting different run IDs. Local data is stored under `reports/platform` and ignored by Git.

## Interview questions

1. Why is a hash valuable for reproducibility? What does it not prove?
2. Why return HTTP 202 rather than block the browser until training completes?
3. What is the difference between a database record and a run artifact? Why use both?
4. Why should a model performance dashboard show the error by time period and not only average error?
5. What security, operational and statistical changes are needed before using this research application in a real financial institution?

Answers: (1) It identifies exact bytes, not validity or causal evidence. (2) Background work can take time; polling reports progress without a long HTTP request. (3) Metadata supports querying status and configuration; artifacts preserve detailed output and logs. (4) Distribution shifts can be hidden by an average. (5) Authentication/authorization, durable queues, audit and recovery procedures, validated data provenance/timestamps, observability, realistic execution assumptions, appropriate compliance and genuinely prospective testing.
