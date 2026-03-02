# DeepCode Telemetry

**Zero-Disk, API-Driven, Rate-Aware, Real-Time Software Telemetry Feature Engineering Engine**

A cloud-native, memory-bounded, deterministic-first telemetry-grade system for extracting structural features from GitHub repositories — designed as a Feature Engineering Pipeline for **Predictive Software Architecture Modeling**.

> **This is NOT** a linter, an LLM wrapper, a git clone analyzer, or a disk-based parser.
> **This IS** a cloud-native, ML-ready feature extraction engine operating entirely through the GitHub REST API with zero disk I/O.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FastAPI Service                          │
├─────────┬──────────┬──────────┬──────────┬──────────┬───────────┤
│  API    │  GitHub  │ Parsing  │ Graph IR │ Metrics  │ Streaming │
│  Layer  │ Ingestion│  Layer   │ Feature  │ Engine   │   (SSE)   │
│         │  Layer   │          │   Core   │          │           │
├─────────┼──────────┼──────────┼──────────┼──────────┼───────────┤
│ POST    │ REST API │ tree-    │ Nodes    │ Halstead │ analysis_ │
│ /analyze│ only     │ sitter   │ Edges    │ Cyclo.   │ started   │
│ POST    │ Auth +   │ Python   │ Feature  │ MI       │ file_     │
│ /analyze│ Rate-    │ Type-    │ Matrix   │ Coupling │ parsed    │
│  -json  │ aware    │ Script   │ Health   │ Cycles   │ feature_  │
│ GET     │ Bounded  │ Extract  │ Index    │ Distrib. │ extracted │
│ /health │ concurr. │ discard  │ (0-100)  │ Z-score  │ complete  │
└─────────┴──────────┴──────────┴──────────┴──────────┴───────────┘
                         │
                         ▼
              Zero Disk I/O — 100% In-Memory
              Render Free Tier (~512MB RAM)
```

---

## Zero-Disk Architecture Decision

Every byte of repository content is fetched via the **GitHub REST API** (Blobs endpoint), decoded from base64 in-memory, parsed by tree-sitter, and immediately discarded. No files are ever written to disk. This design:

- **Eliminates** `git clone`, filesystem writes, and decompression entirely
- **Enables** deployment on ephemeral-filesystem platforms (Render Free Tier)
- **Enforces** memory discipline through bounded concurrency and aggressive garbage collection
- Caps file size (1MB), file count (500), total LOC (200K), and graph nodes (10K)

---

## Rate-Limit Handling Strategy

The engine inspects **every GitHub API response** for rate-limit headers:

| Header | Purpose |
|--------|---------|
| `X-RateLimit-Remaining` | Requests left in the window |
| `X-RateLimit-Reset` | UTC epoch when the window resets |
| `X-RateLimit-Limit` | Total requests per window |

**Safety threshold**: If `remaining < 10`, the engine **aborts** and streams an SSE error event:

```json
{"type": "error", "reason": "github_rate_limit_exceeded"}
```

**Authentication levels**:
- **Authenticated (GITHUB_TOKEN)**: 5,000 req/hr
- **Per-request token**: User provides `github_token` in the request body
- **Unauthenticated fallback**: 60 req/hr (auto-detected, aborts gracefully if exhausted)

Tokens are **never** logged, persisted, or stored beyond the request lifecycle.

---

## Feature Engineering Framing

This system is explicitly designed as a **Feature Engineering Pipeline** for predictive ML modeling of software architecture. The output is a structured `RepositoryGraph` containing:

### Per-Node Features (Functions / Classes / Methods)
| Feature | Computation |
|---------|-------------|
| Cyclomatic Complexity | McCabe: decision_points + 1 |
| Halstead Volume | N × log₂(n) |
| Halstead Difficulty | (n₁/2) × (N₂/n₂) |
| Halstead Effort | Difficulty × Volume |
| Maintainability Index | SEI formula, normalised to 0–100 |
| Fan-in / Fan-out | Call graph edge counts |
| Instability | Fan-out / (Fan-in + Fan-out) |

### Graph-Level Features
| Feature | Description |
|---------|-------------|
| Circular Dependencies | DFS cycle detection on import graph |
| Complexity Distribution | Variance, entropy, Z-score outliers |
| Architectural Health Index | Weighted 0–100 aggregation of all metrics |

### Health Index Weights
| Component | Weight |
|-----------|--------|
| Maintainability Index (avg) | 25% |
| Cyclomatic Distribution Stability | 20% |
| Coupling Instability | 20% |
| Halstead Effort Outliers | 15% |
| Structural Anomalies | 20% |

---

## Memory-Bound Design

- **File content** is destroyed immediately after parsing
- **tree-sitter Tree** objects are discarded after AST walk
- **Generators** are used for file streaming (no full-repo buffering)
- **Bounded semaphore** (max 5) gates all concurrent GitHub API calls
- **Running statistics accumulators** compute health index incrementally
- **Graph growth** is capped at 10K nodes and 50MB cumulative feature size

---

## API Contract

### `POST /analyze` — SSE Streaming Session

```bash
curl -N -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/owner/repo", "branch": "main"}'
```

SSE Event Types: `analysis_started`, `tree_fetched`, `file_streamed`, `file_parsed`, `feature_extracted`, `anomaly_detected`, `score_updated`, `analysis_complete`, `error`

### `POST /analyze-json` — Non-Streaming JSON

```bash
curl -X POST http://localhost:8000/analyze-json \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/owner/repo"}'
```

### `GET /health` — Status Check

```bash
curl http://localhost:8000/health
# {"status": "ok", "version": "1.0.0", "engine": "deepcode-telemetry"}
```

---

## Quickstart

```bash
# Install dependencies (precompiled wheels only, no C compilation)
pip install -r requirements.txt

# Optional: set GitHub token for 5,000 req/hr
export GITHUB_TOKEN=ghp_...

# Run the server
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Deploy to Render

1. Push to GitHub
2. Connect repository in Render Dashboard
3. Select **Blueprint** → it reads `render.yaml`
4. Set `GITHUB_TOKEN` as an environment variable
5. Deploy

---

## Extensibility Path → ML Inference Layer

The current system is **Phase 1: Feature Engineering**. The `feature_matrix` output is designed as direct input to a future ML layer:

```
Phase 1 (Current)           Phase 2 (Future)
┌─────────────────┐         ┌─────────────────┐
│ Feature Matrix   │  ───▶   │ ML Inference     │
│ (per-node)       │         │ - Defect pred.   │
│ - Halstead       │         │ - Refactor reco. │
│ - Cyclomatic     │         │ - Arch. decay    │
│ - MI             │         │ - Tech debt est. │
│ - Coupling       │         │ - Risk scoring   │
└─────────────────┘         └─────────────────┘
```

The feature matrix can be consumed by scikit-learn, XGBoost, or any tabular ML framework — no embeddings or GPU required.

---

## Project Structure

```
app/
├── main.py                  # FastAPI entry point
├── config.py                # Pydantic settings
├── api/
│   └── routes.py            # API endpoints
├── github/
│   ├── client.py            # Authenticated REST client
│   ├── exceptions.py        # Custom exceptions
│   └── utils.py             # URL parsing
├── parsing/
│   ├── engine.py            # tree-sitter parser
│   └── models.py            # Parse result models
├── metrics/
│   ├── halstead.py          # Halstead complexity
│   ├── cyclomatic.py        # McCabe complexity
│   ├── maintainability.py   # MI calculation
│   ├── coupling.py          # Fan-in/out, instability
│   ├── cycles.py            # DFS cycle detection
│   ├── distribution.py      # Variance, entropy, Z-score
│   └── health_index.py      # Architectural Health Index
├── graph/
│   └── repository_graph.py  # Graph IR feature core
├── pipeline/
│   └── orchestrator.py      # Analysis pipeline
└── streaming/
    └── emitter.py           # SSE event emitter
```

---

## License

MIT
