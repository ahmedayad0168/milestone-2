# Task 7: Research Agent with Enhanced Search Quality & Metrics Tool

An autonomous **ReAct Research Agent** built with **LlamaIndex** and **OpenRouter**. This task focuses on two core objectives:
1. **Enhancing Search Quality** across pre-search, search, and post-search stages.
2. **Adding a Fourth Tool (`calculate_metrics`)** to enable exact quantitative analysis and comparisons during research.

---

## Core Objectives Implemented

### 1. Enhancing Search Quality
To retrieve higher-signal, verifiable information instead of relying on basic web snippets, search quality is improved at three stages:
- **Pre-Search (Query Expansion):** Cleans raw user prompts and generates focused keyword variations (`_expand_queries`) to improve recall on broad queries.
- **During Search (Source Routing & Advanced Depth):**
  - `web_search`: Uses **Tavily** with `search_depth="advanced"` for recent news, benchmarks, and real-world implementations.
  - `arxiv_academic_search`: Queries **arXiv** for peer-reviewed papers, preprints, and formal algorithms.
  - `wikipedia_search`: Retrieves foundational definitions and historical context from **Wikipedia**.
- **Post-Search (Deduplication & Grounding):** Removes duplicate URLs across expanded queries and instructs the agent to strictly cite only verified URLs and IDs returned by the tools.

### 2. Fourth Tool: `calculate_metrics`
Added a fourth custom `FunctionTool` (`calculate_metrics`) alongside the three search tools (`web_search`, `arxiv_academic_search`, `wikipedia_search`):
- **Purpose:** Allows the agent to perform exact arithmetic, percentage gains, ratios, differences, and averages when comparing quantitative benchmarks or research findings.
- **Safe Execution:** Uses Python's `ast` module with whitelisted mathematical operators (`+`, `-`, `*`, `/`, `**`, `%`) to safely evaluate expressions without executing arbitrary code.

---

## Prerequisites

1. **Install Dependencies:**
   ```bash
   pip install -U llama-index llama-index-llms-openrouter tavily-python wikipedia "arxiv<4"
   ```
2. **API Keys:** Obtain API keys from [OpenRouter](https://openrouter.ai/) and [Tavily](https://tavily.com/).

## Usage

1. Configure your API keys in the environment setup cell:
   ```python
   os.environ["OPENROUTER_API_KEY"] = "your-openrouter-api-key"
   os.environ["TAVILY_API_KEY"] = "your-tavily-api-key"
   ```
2. Run all cells to initialize the `ReActAgent` (powered by `nvidia/nemotron-3.5-lightning:free`) with all 4 tools.
3. Run a research query using `run_research(query)` to generate a structured Markdown report:
   ```python
   run_research("What are recent advances in Test-Time Compute and Reasoning Models?")
   ```