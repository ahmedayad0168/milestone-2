# FinCouncil - Milestone 2 agentic systems

A LangGraph **supervisor** council that reviews an investment or vendor proposal and returns a
typed decision memo. The chair delegates to three specialist workers, then converts their reports
into a memo. Every business threshold (delegation of authority tiers, ROI, payback, NPV, sign-off)
is computed in plain Python in `core/rules.py`, so the model never invents a number.

```
                        +-----------------------+
   ProposalInput ---->  |  council_chair        |  (supervisor, LangGraph)
                        |  chair / supervisor   |
                        +---+-------+-------+---+
                            |       |       |
        +-------------------+       |       +-------------------+
        v                           v                           v
 Compliance Auditor      Quantitative Analyst        Market Researcher
 (check_policy)          (calculate_financials)      (search_web)
        |                           |                           |
        +---------------------------+---------------------------+
                            v
                   synthesize_memo()  ->  DecisionMemo
                   (+ deterministic core/rules.py sign-off)
                            v
                       CouncilResult
```

## Repository layout

```
Milestone-2-agentic-systems/
├── agents/
│   ├── tools.py          # @tool functions: check_policy, calculate_financials, search_web
│   ├── workers.py        # the three specialist agents
│   └── supervisor.py     # supervisor graph, memo synthesis, run_council()
├── core/
│   ├── models.py         # pydantic contracts (ProposalInput, DecisionMemo, CouncilResult, ...)
│   └── rules.py          # deterministic business rules and thresholds
├── infra/
│   ├── config.py         # Settings loaded from .env / environment variables
│   └── llm.py            # Groq Cloud client factory + LangSmith env wiring
├── data/
│   ├── policies.json     # 13 corporate policies the compliance tool searches
│   └── sample_cases.json # 4 sample proposals (tier 1, tier 2, tier 3, escalation)
├── tests/                # 67 offline tests (unit + full graph with a fake model)
├── main.py               # CLI entry point
├── Dockerfile            # non-root image that runs main.py
├── docker-compose.yaml   # local run, key comes from .env at run time
├── .dockerignore
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Quickstart

```bash
python -m venv air          # any venv name; "air/" is gitignored
source air/bin/activate     # windows: air\Scripts\activate
pip install -r requirements.txt

cp .env.example .env        # then put your real GROQ_API_KEY in .env

python main.py --list       # show the sample cases and their DoA tiers
python main.py --case 2     # run case 2 and print the trace + memo
python main.py --case 4 --json
```

`python main.py` with no key prints `GROQ_API_KEY is missing ...` and exits with status 2. It never
sends a request without a key.

## Docker

```bash
cp .env.example .env        # put your real GROQ_API_KEY in .env
docker compose up --build   # builds the image, runs main.py --case 1
```

The image runs as the unprivileged user `appuser`. No key is baked into it: `docker-compose.yaml`
passes the values from `.env` (compose reads that file in this directory for the `${...}`
interpolation), and `.dockerignore` keeps `.env` out of the build context entirely. Run another case
with `docker compose run --rm fincouncil --case 3`.

Plain docker without compose also works, as long as you pass the key yourself:

```bash
docker build -t fincouncil:local .
docker run --rm -e GROQ_API_KEY="$GROQ_API_KEY" fincouncil:local --case 2
```

## Execution & Demo Walkthrough

Below is an end-to-end run of **Case 2 (`Warehouse robotics pilot` — $72,000, Tier 2)** using Docker Compose:

### 1. Building & Starting the Container (`docker compose up --build`)
Building the non-root `fincouncil:local` Docker image and initializing the environment.

![Docker Compose Build](docs/img1.png)

### 2. Running Case 2 & Supervisor Agent Trace (`docker compose run --rm fincouncil --case 2`)
Executing the council run and inspecting the multi-agent handoffs (`transfer_to_compliance_auditor`, quantitative analysis, and market research).

![Agent Trace Execution](docs/img2.png)

### 3. Compliance Audit & Deterministic Financial Verification
The Compliance Auditor validates Tier 2 DoA thresholds (`POL-DOA-002` / `POL-DOA-003`) while `core/rules.py` computes exact metrics (`70.8%` ROI, `21 months` payback, `~$30,000` NPV).

![Compliance Audit and Financial Calculations](docs/img3.png)

### 4. Synthesized Executive Decision Memo
Final structured `DecisionMemo` outputting `APPROVE WITH CONDITIONS`, `LOW` risk level, Tier 2 CFO sign-off requirements, and recommended operational next steps.

![Final Decision Memo Output](docs/img4.png)

## Configuration (`infra/config.py`)

| Setting | Default | Meaning |
| --- | --- | --- |
| `groq_api_key` | `""` | Groq Cloud key. Empty means live runs are refused. |
| `groq_model` | `openai/gpt-oss-120b` | Chat model used by the chair and the workers. |
| `groq_temperature` | `0.0` | Deterministic committee output. |
| `groq_max_retries` | `3` | Retries on transient Groq errors. |
| `langsmith_tracing` | `True` | Tracing switch; turned off automatically when no key is set. |
| `langsmith_endpoint` | `https://api.smith.langchain.com` | LangSmith endpoint. |
| `langsmith_project` | `fincouncil-milestone2` | LangSmith project name. |
| `max_agent_steps` | `12` | Guardrail value (see "Known gaps"). |
| `app_env` | `local` | Environment label. |
| `policies_path` | `data/policies.json` | Policies searched by the compliance tool. |
| `sample_cases_path` | `data/sample_cases.json` | Cases used by the CLI. |

Settings are read from the environment first, then from `.env` at the project root.

## Deterministic rules (`core/rules.py`)

| Constant | Value | Used by |
| --- | --- | --- |
| `DOA_CONTROLLER_THRESHOLD` | 25,000 | tier 1 ceiling |
| `DOA_CFO_THRESHOLD` | 100,000 | tier 2 ceiling |
| `DEFAULT_DISCOUNT_RATE` | 10% | NPV |
| `MAX_PAYBACK_MONTHS` | 24 | quoted in `POL-FIN-001` (see "Known gaps") |
| `MIN_ROI_PERCENT` | 20 | quoted in `POL-FIN-001` (see "Known gaps") |

- `get_doa_tier(amount)` -> `tier 1 - department manager` / `tier 2 - chief financial officer` /
  `tier 3 - chief executive officer, investment committee`.
- `compute_financial_metrics(amount, expected_annual_benefit, discount_rate=0.10, project_years=1)`
  returns `total_cost`, `total_benefit` (annual benefit x horizon), `net_benefit`, `roi` (%),
  `payback_months` (`None` when the annual benefit is 0) and `npv`
  (`-amount + sum(benefit / (1+r)**year)` for years 1..horizon).
- `evaluate_signoff_requirement(amount, decision, risk_level)` requires human review when the amount
  is above the CFO threshold, the risk is high, or the decision is reject or escalate. The
  comparison is case-insensitive, so the uppercase committee vocabulary still triggers it.

## Data files

`data/policies.json` has 13 entries, each with `id`, `topic`, `rule` and `clauses[]`: delegation of
authority tiers 1 to 3, anti-splitting, procurement sourcing, contract terms, vendor due diligence,
vendor concentration, data protection, cross-border transfer, security review, financial thresholds
and sign-off. The numbers in it match `core/rules.py` (25,000 / 100,000 / 24 months / 20% / 10%).

`data/sample_cases.json` has four cases, each `{case_id, expected_doa_tier, exercises, proposal}`.
The metrics below are what `core/rules.py` returns for them:

| # | Case | Amount | Years | Tier | ROI | Payback | NPV |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | CRM seat consolidation | 18,400 | 3 | 1 | 59.8% | 22.5 mo | +5,971 |
| 2 | Warehouse robotics pilot | 72,000 | 3 | 2 | 70.8% | 21.1 mo | +29,961 |
| 3 | ERP migration phase 2 | 240,000 | 5 | 3 | 83.3% | 32.7 mo | +93,589 |
| 4 | Support call transcription | 96,500 | 2 | 2 | 7.8% | 22.3 mo | -6,252 |

Case 3 is over the 24 month payback guardrail. Case 4 misses the ROI and NPV thresholds and
describes a high vendor risk, which is the case that ends in human review.

## Tests

```bash
python -m pytest tests -q      # 67 passed, offline, no API key needed
```

- `tests/test_rules.py` - tier boundaries, ROI, payback (including the zero-benefit `None` case),
  year-by-year NPV, every sign-off branch.
- `tests/test_models.py` - the pydantic contracts: the `project_years` default, the memo vocabulary,
  the step types `extract_trace` writes, a null payback.
- `tests/test_tools.py` - policies schema, ranked search, three-result cap, fallback to the first
  three policies, the discount rate argument, both tool schemas, `search_web` success, empty result
  and error paths (the DDG client is stubbed, so nothing goes to the network).
- `tests/test_supervisor.py` - `format_proposal_prompt`, the supervisor prompt against the real
  handoff tool names, `synthesize_memo` (structured path, case normalisation, unknown decision,
  exception fallback, tier-3 sign-off, empty history), `extract_trace`.
- `tests/test_graph.py` - builds the real supervisor graph and runs `run_council()` end to end with
  `tests/fake_llm.py`, a deterministic fake chat model that hands off to each specialist once and
  then summarises. No network, no key.
- `tests/test_main.py` - the CLI (`--list`, `--case`, `--json`, `--no-trace`, out-of-range index,
  missing key) and the consistency of the sample cases with `get_doa_tier`.

## Design notes

1. **Numbers are never generated by the model.** `calculate_financials` wraps `core/rules.py`; the
   memo's `doa_tier`, `needs_human_review` and `signoff_reason` are computed after the model speaks
   and cannot be overridden by it.
2. **Dependency injection.** `build_council_graph(llm)` and `run_council(proposal, llm=...)` accept
   a model, which is what lets the tests swap in a fake.
3. **Graceful degradation.** If the model cannot produce structured output, `synthesize_memo` falls
   back to `APPROVE WITH CONDITIONS` / `MEDIUM` plus the raw committee text and a "review the trace"
   action, instead of raising.
4. **Tracing is optional.** `configure_langsmith` exports the LangSmith variables only when a key is
   present, and otherwise sets `LANGSMITH_TRACING=false`.

## Known gaps

- `max_agent_steps` is loaded into `Settings` and set in `.env.example`, but no recursion limit is
  passed to the graph yet. It is a declared guardrail, not an enforced one.
- `MAX_WEB_SEARCH_CHARS` in `agents/tools.py` is declared but not applied to the `search_web`
  output.
- `MAX_PAYBACK_MONTHS` and `MIN_ROI_PERCENT` are policy thresholds quoted in `POL-FIN-001`; the code
  does not enforce them, the committee reports the gap in the memo.
- `langgraph_supervisor` still calls the deprecated `create_react_agent` internally, so a
  `LangGraphDeprecatedSinceV10` warning appears under pytest. It is harmless until LangGraph v2.
- Live runs need a Groq key. The offline suite does not touch the network, and the live Groq path
  (`ChatGroq`, the supervisor loop with a real model) has not been exercised in this build.