# v1.0 release validation

Local Windows development run, 2026-12-30, Python 3.14.3.

| Check | Observed result |
|---|---:|
| Python unit and integration tests | 72 passed |
| Full research stages | 8 |
| Asynchronous API submission | HTTP 202, completed |
| HTTP artifact downloads verified against SHA-256 and size | 40 of 40 |
| CSV/JSON artifacts identical across two independent runs | 32 of 32 |
| Dashboard payload hash identical | Yes |
| Source fingerprints identical | Yes |
| Full integration check wall clock (two runs plus HTTP checks) | 57.024 s |
| Docker Compose configuration | Valid |
| Headless Edge overview render | Passed; real v1.0 run and equity chart |

Commands:

```powershell
py -m unittest discover -s tests -v
py -m quantlab.release --root reports/release_validation
docker compose config
```

The release check launches the first full pipeline through the HTTP API, waits for completion, verifies the manifest and each download, then repeats through a fresh run ID and compares deterministic research outputs. The two run IDs are recorded locally in `release_validation.json`. The log files are verified individually but not compared between repeats. Same runtime, bundled data and parameter settings; no assurance of byte-identical results across compilers or Python versions. The integrity manifest is not cryptographically signed or protected against an adversary with local write access.

Earlier native benchmark: C++17 vs Python exact fill and snapshot parity across 30,000 synthetic events; 1,000,000-event single-thread replay at approximately 2.16 million events/s in one local run. See [native validation](MICROSTRUCTURE_REPORT.md) for scope and caveats.

Docker daemon was unavailable locally, so the image build and container runtime have not been validated on this machine. GitHub Actions includes container smoke and full release validation jobs. No live market data, exchange connection or production trading claims.

A desktop-sized headless Edge session loaded the live local API, rendered the suite and portfolio chart, and produced [a screenshot](workbench.png). Individual interactive views were not exhaustively browser-tested.

Initial GitHub Actions run: native replay, Ubuntu tests and release integration succeeded. The image build and containerized derivatives run succeeded, but the immediate host HTTP probe experienced a connection reset. The optional XGBoost run failed because scikit-learn was missing. The follow-up workflow waits for container health and retries transient connection errors; optional dependencies now pin scikit-learn. Remote revalidation is required.
