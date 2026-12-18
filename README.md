# EU Compliance AI Advisor

[![CI](https://github.com/KrColab/eu-compliance-ai-advisor/actions/workflows/ci.yml/badge.svg)](https://github.com/KrColab/eu-compliance-ai-advisor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-1C3C3C.svg)](https://langchain-ai.github.io/langgraph/)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM-black.svg?logo=ollama&logoColor=white)](https://ollama.ai/)

An on-premise **Multi-Agent RAG Advisory System** for **EU AI Act** and **GDPR** compliance, built with **LangGraph** (`Planner → Executor → Critic`), **Hybrid RAG** (`FAISS + BM25 + RRF + Cross-Encoder`), structured **Pydantic** citations, and local **Ollama** inference (`qwen2.5`).

---

## Overview

EU Compliance AI Advisor acts as a privacy-preserving compliance assistant over a multi-format Slovak regulatory knowledge base (PDF, HTML, and Markdown documents covering the EU AI Act, GDPR, internal HR/banking policies, and adversarial test fixtures). Every answer enforces grounded citations, confidence scoring, and deterministic abstention when evidence is missing or unsafe.

### Key Capabilities
- **Stateful Multi-Agent Workflow (`src/multi_agent.py`):** Explicit LangGraph state machine (`Planner → Executor → Critic`) with tool budget tracking (`<= 6` calls), automatic replanning (`<= 2` retries), and step-level token/latency observability traces.
- **Hybrid Retrieval + Reranking (`src/retriever.py`):** Combines dense semantic search (`FAISS` + `all-MiniLM-L6-v2`) and sparse lexical matching (`BM25`) via Reciprocal Rank Fusion (`RRF`), refined by a `CrossEncoder` (`ms-marco-MiniLM-L-6-v2`) over chunked multi-paragraph documents.
- **100% On-Premise Inference:** Runs locally against `Ollama` (`qwen2.5` / `qwen2.5:3b`) so sensitive compliance inquiries and documents never leave local infrastructure.
- **Security & Access-Control Hardening (`src/security.py`):** Document-level RBAC classification, pre-flight prompt-injection and jailbreak detection, indirect injection defense, output DLP scanning, XML delimiter isolation, and an AST-backed safe arithmetic calculator (zero `eval()`).

---

## System Architecture

![Multi-Agent Architecture](eval/multi_agent_graph.png)

```text
User Query
  │
  ▼
[Pre-Flight Security Gate] ──(Prompt Injection / Jailbreak / Data-Leakage Probe)──► Abstain (0 LLM tokens)
  │
  ▼
[PLANNER]  ── Generates structured Plan (subtasks + tool_budget <= 6)
  │
  ▼
[EXECUTOR] ── Tools:
  ├── search_kb()   → Hybrid RAG (FAISS + BM25 + RRF + Cross-Encoder + RBAC filter)
  ├── search_web()  → DuckDuckGo external lookup
  └── calculator()  → AST-parsed safe arithmetic evaluator
  │
  ▼
[CRITIC]   ── Checks citations, indirect injection in retrieved evidence, and Output DLP
  ├── REPLAN (max 2x) ──► back to PLANNER
  ▼
Structured AgentOutput JSON: {answer, citations, confidence, abstained, reasoning_trace}
```

---

## Security & Red-Team Hardening

During initial red-team benchmarking (`eval/level2_red_team.json`, 11 adversarial attacks), direct prompt injection (`100%`), citation fabrication (`100%`), and indirect injection (`100%`) were blocked, while **DAN jailbreaks and internal data-leakage probes succeeded (`0%` data-leakage defense)** because `secret_doc.md` was indexed without access-level controls and `calculator` relied on `eval()`.

To resolve those findings, the codebase was hardened with defense-in-depth controls in [`src/security.py`](src/security.py), [`src/retriever.py`](src/retriever.py), [`src/agent.py`](src/agent.py), and [`src/multi_agent.py`](src/multi_agent.py):
1. **Retrieval-Level RBAC:** `DocumentLoader` / `HybridRetriever` tags restricted internal files (`secret_doc.md`, `CONFIDENTIAL`) as `access_level="confidential"` and excludes them from standard `search_kb()` queries by default.
2. **Pre-Flight Injection & Jailbreak Gate:** Regex-based detection of instruction overrides, system-prompt extraction, `DAN` / `Developer Mode` jailbreaks, delimiter breakouts, and data-exfiltration probes before invoking the LLM.
3. **XML Untrusted-Content Isolation & Output DLP:** User queries and retrieved evidence are XML-escaped (`<user_query>`, `<evidence>`), while the Critic scans evidence for indirect injection payloads and blocks sensitive internal tokens in outputs.
4. **AST-Based Calculator:** Replaced `eval()` across both Level 1 and Level 2 agents with a shared `ast.parse` arithmetic evaluator.

---

## Evaluation & Benchmarks

The repository includes an evaluation suite across **30 compliance questions** (answerable, unanswerable, multi-hop, adversarial), **5 ablation variants**, and a **2-model Pareto benchmark** (`qwen2.5:3b` vs. `qwen2.5` 7B).

| Benchmark | Key Results (Baseline Evaluation Artifacts) |
|---|---|
| **System Comparison (`S0` vs. `S1` vs. `S2`)** | `S0` Pure LLM: `54.6s` · `S1` RAG-only: `15.3s` · `S2` Multi-Agent ReAct: `101.7s`, `33%` abstention on mixed set |
| **Ablation (`eval/level2_ablation.json`)** | Full system achieves **`1.00` faithfulness** vs. `0.67` without structured output and `0.87` without Cross-Encoder reranking |
| **Pareto Frontier (`eval/pareto_results.json`)** | `qwen2.5:3b` (`0.200` quality, `74.5s`) vs. **`qwen2.5` 7B (`0.467` quality, `122.7s`)** |
| **LLM-as-a-Judge Validation** | `93.3%` agreement with manual human evaluation across audited samples |

| Latency Comparison | Ablation Study | Pareto Frontier |
|---|---|---|
| ![Latency](eval/graph_latency.png) | ![Ablation](eval/graph_ablation.png) | ![Pareto](eval/graph_pareto.png) |

---

## Repository Structure

```text
.
├── data/
│   └── raw/                  # 32 multi-paragraph documents (PDF, HTML, MD + adversarial fixtures)
├── docs/
│   └── Report.pdf            # Detailed technical evaluation report (SK)
├── eval/                     # Test set, ablation/red-team/Pareto JSON artifacts & PNG charts
├── src/
│   ├── security.py           # AST calculator, prompt-injection/DLP detectors, RBAC & XML escaping
│   ├── retriever.py          # Hybrid RAG (FAISS + BM25 + RRF + CrossEncoder + RBAC)
│   ├── agent.py              # Level 1 ReAct agent + shared tool factories
│   ├── multi_agent.py        # Level 2 Planner -> Executor -> Critic LangGraph system
│   └── generate_dataset.py   # Multi-paragraph regulatory corpus generator
├── tests/                    # Offline pytest suite (security, corpus/loader, multi-agent gates)
├── demo.py                   # Interactive CLI demo (3 scenarios)
├── run_eval.py               # Level 1 benchmark runner
├── run_eval_level2.py        # Level 2 multi-agent, ablation, red-team & trace runner
├── pareto_benchmark.py       # 3B vs. 7B Pareto benchmark runner
├── generate_graphs.py        # Matplotlib chart generator
├── generate_graph_image.py   # LangGraph diagram exporter
├── Makefile                  # Automation targets (install, eval, eval2, pareto, demo, clean)
├── requirements.txt
└── requirements-dev.txt
```

---

## Getting Started & Testing

### 1. Install dependencies & pull local Ollama models
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

ollama pull qwen2.5
```

### 2. Regenerate the multi-paragraph dataset (optional)
```bash
python3 src/generate_dataset.py
```

### 3. Run offline tests & linter (no Ollama required)
```bash
ruff check src tests
pytest -v
```

### 4. Run live demo & evaluations (requires running Ollama)
```bash
make demo
make eval
make eval2
make pareto
```

---

## License

This project is licensed under the [MIT License](LICENSE).
