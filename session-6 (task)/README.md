# Task 6: Simple AI Agent with ChatOllama

A lightweight, local AI agent built using **LangChain** and **Ollama** (`qwen3.5:2b`). This notebook demonstrates how to bind custom Python functions as tools to a local LLM and execute an automated tool-calling loop.

## Features
- **Local LLM Execution:** Powered by `ChatOllama` running `qwen3.5:2b` locally with `temperature=0` for deterministic tool routing.
- **Custom Tools:**
  - `say_hello(name)`: Greets a specified user by name.
  - `calculate_growth_over_time(initial_money, monthly_percentage, time_in_months)`: Calculates compound financial growth over a given period.
- **Agent Execution Loop:** Handles message history (`SystemMessage`, `HumanMessage`, `ToolMessage`), executes requested tool calls, and returns the final synthesized answer.

## Prerequisites
1. **Install Ollama:** Download and install [Ollama](https://ollama.com/).
2. **Pull the Model:**
   ```bash
   ollama pull qwen3.5:2b
   ```
3. **Install Python Dependencies:**
   ```bash
   pip install langchain-core langchain-ollama
   ```

## Usage
1. Ensure the Ollama service is running in the background.
2. Open and run the notebook cells sequentially.
3. Use the `run_agent(user_query)` function to test custom prompts:
   ```python
   run_agent("Say hello to Ahmed")
   run_agent("I have $1,000. If it increases by 5% every month, how much will I have after 12 months?")
   ```