# Getting started

This guide assumes macOS with zsh. The Python application and CI tests also run on GitHub's Linux environment.

## Prerequisites

- **Python 3.14** and pip. Verify with: \`python3.14 --version\`
- **Git**. Verify with: \`git --version\`
- **GitHub CLI** for private repository cloning: \`gh auth status\`
- **Ollama** with **gemma3:4b**, but only for live local AI. The ordinary unit tests and rule-based workflow do not require the model.
- Sufficient local disk space for Python packages and, optionally, the Ollama model.

No OpenAI API key is required for local Ollama inference.

## 1. Clone and create a virtual environment

~~~bash
cd ~/Projects
gh repo clone rishijay-k/TracePilot
cd TracePilot

python3.14 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements-ci.txt
~~~

The **requirements-ci.txt** file is a pinned dependency snapshot used by the successful CI workflow. It is not a formally audited cross-platform lockfile.

## 2. Generate safe synthetic inputs

~~~bash
python -m src.tracepilot.demo_setup
~~~

The generator creates **orders_healthy.csv** and **orders_broken.csv** under **data/raw/** only if those files do not already exist. It never intentionally overwrites an existing regular file. The included broken CSV has **customer_key** where the pipeline expects **customer_id**.

If you already have files with those names, the generator reports **PRESERVED**. Use a fresh working copy if you need the exact reference dataset.

## 3. Verify the test suite

~~~bash
python -m unittest discover -s tests -v
~~~

The documented GitHub CI checkpoint ran **66 tests, OK**. Changes to tests or the application may alter that count.

## 4. Run the orchestrator

~~~bash
python -m src.tracepilot.orchestrator --source orders_broken.csv
~~~

Expected for the synthetic broken file:

- Monitor: **FAILED** because a required column is missing.
- Workflow: **INCIDENT_VALIDATED**.
- Investigation: **COMPLETED**.
- Incident storage: **COMPLETED**.
- Repair preview: **DRY_RUN_PASSED**.
- Production repair: **DISABLED**.

A healthy-path check can use:

~~~bash
python -m src.tracepilot.orchestrator --source orders_healthy.csv
~~~

This should end with **HEALTHY**, but remember the bridge subsequently requires a recent broken-source workflow. Re-run the broken-source orchestration immediately before running the AI bridge.

## 5. Configure local Ollama

Install Ollama using the official macOS installer or Homebrew, then start its service. One Homebrew setup is:

~~~bash
brew install ollama
brew services start ollama
ollama pull gemma3:4b
ollama list
~~~

If it is already installed, do not reinstall it. The command **ollama list** should show **gemma3:4b**; the service must be reachable at **127.0.0.1:11434**.

The bridge currently selects that specific local model. It does not need a cloud API key.

## 6. Run a linked AI investigation

~~~bash
python -m src.tracepilot.orchestrator --source orders_broken.csv
python -m src.tracepilot.langgraph_bridge
~~~

Expected successful bridge fields:

- **Status: AI_REVIEWED**
- **AI provider: ollama**
- **AI model: gemma3:4b**
- **Source unchanged: True**
- **Production repair: DISABLED**

If you see **ERROR**, inspect the saved integration report and follow the diagnostic guide. Do not repeatedly retry an old workflow after other pipeline runs.

## 7. Run the recovery checker

~~~bash
python -m src.tracepilot.recovery_check
~~~

For a successful latest AI review, the recovery code is **NO_ACTION**. If the last integration failed, it prints a **manual** recommendation; it does not run any repair or retry.

## 8. Open the dashboard

Run Streamlit in another terminal (or after completing the commands above):

~~~bash
cd ~/Projects/TracePilot
source .venv/bin/activate
streamlit run dashboard.py
~~~

Open the local address Streamlit prints, usually **http://localhost:8501**. Stop the Streamlit process with **Ctrl+C**.

Explore the six views in [Demonstration](DEMO.md). The Review Queue writes demo statuses to SQLite, but cannot execute any repair.

## Troubleshooting

- **zsh: command not found: python3.14** — check the Python installation and shell PATH.
- **zsh: command not found: brew** — verify the Homebrew PATH. On many Apple Silicon Macs the executable is **/opt/homebrew/bin/brew**.
- **zsh: command not found: ollama** — install the Ollama CLI or restore its shell PATH; check the service separately.
- **AI_UNAVAILABLE** — start Ollama, verify the model, then create a fresh broken-source workflow before invoking the bridge.
- **STALE_WORKFLOW** — run the broken-source orchestrator again immediately before the bridge.
- **No incident available** — confirm that the broken input has actually generated a failed monitor run.
- **No module named ...** — ensure the project venv is active and dependencies were installed.
- **Streamlit address already in use** — specify another port with \`streamlit run dashboard.py --server.port 8502\`.
- **GitHub CI failure** — inspect the failed job in **Actions → TracePilot CI**; CI does not start a real Ollama service.

See [Operations](OPERATIONS.md) for more detailed diagnostics and [Security](SECURITY.md) before considering real data.
