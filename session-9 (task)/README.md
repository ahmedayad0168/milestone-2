# Business Swarm Multi-Agent Assistant (`langgraph-swarm` + Open WebUI + `qwen3.5:2b`)

A peer-to-peer **LangGraph Swarm** multi-agent business assistant powered by **ChatOllama (`qwen3.5:2b`)** with an **OpenAI-compatible FastAPI backend (`server.py`)** for **Open WebUI**, plus a terminal CLI (`app.py`).

## Swarm Architecture

Instead of a single bottleneck supervisor, all four specialist agents are peers that dynamically hand off control to one another via `langgraph-swarm` (`create_handoff_tool`):

- **`business_agent` (default active agent):** Business strategy, SOP/policy compliance (`knowledge/*.md`), inventory reorder decisions, weighted decision matrices, and Do/Don't guardrails.
- **`search_agent`:** Web search (Tavily if `TAVILY_API_KEY` is set, automatic DuckDuckGo `ddgs` fallback), news search, ArXiv, Wikipedia, and webpage reader.
- **`math_agent`:** Business equations (`sympy`), annual income, growth % & CAGR, break-even & margins, ROI & payback, NPV & IRR, loan amortization, linear forecasting, and unit economics (CAC/LTV).
- **`analyst_agent`:** Reads and analyzes `.txt`, `.md`, `.pdf`, `.pptx`, `.docx`, `.csv`, `.xlsx`, and `.json` files, tabular aggregations (`pandas`), and numeric series statistics.

## Demo / Screenshots

Here is a look at the Terminal CLI (`app.py`) in action, demonstrating the dynamic peer-to-peer agent handoffs:

### 1. Startup & Project Files
![CLI Startup and File Listing](docs/img1.png)
*The CLI starts up, showing available commands and the project file structure.*

### 2. Dynamic Handoff to Math Agent (Compound Interest)
![Math Agent Handoff](docs/img2.png)
*The `business_agent` dynamically transfers control to the `math_agent` to calculate compound interest and return shipping costs.*

### 3. Analyst Agent Policy Compliance
![Analyst Agent Handoff](docs/img3.png)
*The `analyst_agent` takes over to calculate annual return costs and analyze policy compliance based on the `knowledge/` documents.*

### 4. Financial Analysis (NPV & IRR)
![NPV and IRR Calculation](docs/img4.png)
*Handoff to the `math_agent` to calculate the NPV and IRR for a potential investment.*

### 5. Investment Recommendation & Document Search
![Investment Recommendation and Search](docs/img5.png)
*The agent provides a recommendation ("Do not pursue this investment") and attempts to locate a missing Q3 earnings report while listing available documents.*

## Quick Start (Local with Open WebUI)

### Option A: Pure Python (No Docker)
1. Ensure Ollama is running with `qwen3.5:2b`:
   ```bash
   ollama pull qwen3.5:2b
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install open-webui
   ```
3. Start the Swarm API server (Terminal 1):
   ```bash
   python server.py
   ```
   *(Runs on `http://localhost:8000`)*
4. Start Open WebUI (Terminal 2):
   ```bash
   open-webui serve
   ```
5. Open `http://localhost:8080` → **Admin Panel → Settings → Connections → OpenAI API**:
   - **URL:** `http://localhost:8000/v1`
   - **API Key:** `local-swarm-key` (any non-empty string)
   - Select model **`business-swarm-qwen3.5:2b`** in chat!

### Option B: Docker Compose (Open WebUI + Swarm API)
```bash
docker compose up --build
```
Then open `http://localhost:3000` and select **`business-swarm-qwen3.5:2b`**.

### Option C: Terminal CLI
```bash
python app.py
```