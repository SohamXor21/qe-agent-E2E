# QE Automation Agent System (Kiro CLI + GitHub Copilot CLI)

Type `Automate Jira issue DEMO-1` in **Kiro CLI** or **GitHub Copilot CLI** (or run
`python -m qe_agent run DEMO-1`). The system reads the Jira issue, finds locators, writes
Playwright + Cucumber + Java tests into your framework, runs them, heals failures, reports, and, after
you approve, comments on Jira and opens a GitHub PR. It needs **no separate LLM API key**: the AI comes
from your Kiro or Copilot subscription.

```
qe-agent-system-kiro/
  qe_agent/            Python orchestrator (standard library only, no pip installs needed)
    cli.py             commands: run | publish | status | doctor | sync-agents | index
    orchestrator.py    pipeline + escalation + healing loop + approval gate
    router.py          complexity score -> light / standard / heavy tier (0 tokens)
    framework_index.py scans existing steps/page objects (0 tokens)
    validator.py       strict JSON + path + QA-URL checks on every agent output
    runner.py          runs mvn test, parses Surefire XML (0 tokens)
    gitops.py          branch / commit / push / gh pr create (only after approval)
    providers/         kiro.py, copilot.py, mock.py (offline demo)
  prompts/*.md         SINGLE SOURCE of every agent's instructions
  .kiro/agents/        generated Kiro agents   (python -m qe_agent sync-agents)
  .github/agents/      generated Copilot agents (python -m qe_agent sync-agents)
  .kiro/settings/mcp.json  Atlassian (Jira) + Playwright MCP servers for Kiro
  .kiro/steering/      framework rules for Kiro
  AGENTS.md            shared rules read by both CLIs
  qe_config.json       your real configuration
  qe_config.demo.json  offline demo configuration
  samples/             DEMO-1 sample issue, demo framework, fake test runner
  tests/               self-tests (pytest)
```

## Pipeline

| # | Stage | Done by | Output (artifacts/<KEY>/) |
|---|---|---|---|
| 1 | Read Jira issue | `qe-requirement` agent + Atlassian MCP | requirements.json |
| 2 | Framework scan | Python (0 tokens) | framework-index.json |
| 3 | Complexity routing | Python (0 tokens) | tier in run.json |
| 4 | Locators | `qe-dom-<tier>` + Playwright MCP | locators.json |
| 5 | Write tests | `qe-automation-<tier>` | .feature + Java files, generated_files.json |
| 6 | Run tests | Python runs `mvn test -Dcucumber.filter.tags=@KEY` | test-results.json |
| 6b | Heal (max 2) | `qe-healer-<tier>` (escalates each try) | heal.json |
| 7 | Report | `qe-reporter` + Python HTML | report.json, reports/<KEY>/report.html, summary.md |
| 8 | Publish (after y/n) | `qe-publisher` (Jira comment) + Python git/gh (PR) | publish-result.json |

If an agent's output fails validation, the stage is retried at the next tier (light -> standard -> heavy).

---

## Setup (Windows)

### Step 0 - prerequisites
| Need | Why | Check |
|---|---|---|
| Python 3.10+ | orchestrator | `python --version` |
| Git | branch/commit | `git --version` |
| Java 17+ and Maven | run tests | `java -version`, `mvn -v` |
| Node.js (npx) | Playwright MCP server | `npx --version` |
| Kiro CLI **or** GitHub Copilot CLI | the AI agents | `kiro-cli --version` / `copilot --version` |
| GitHub CLI | create PRs | `gh --version` |

### Step 1 - extract and run setup (in Windows PowerShell)
```powershell
cd C:\Users\<you>\Desktop
Expand-Archive .\qe-agent-system-kiro.zip -DestinationPath .
cd .\qe-agent-system-kiro
dir      # you must see setup.ps1, qe_agent, prompts, qe_config.json
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
setup.ps1 creates `.venv` and `.env`, generates the agents, runs the **offline demo** (expected: `Status: PASSED`)
and then `doctor`. At this point doctor will still FAIL for items you have not set up yet. That is expected.

### Step 2 - point to your test framework
Edit `qe_config.json`:
```json
"framework_repo": "../qe-demo-project",
"framework_dirs": { "features": "src/test/resources/features",
                    "steps": "src/test/java/steps", "pages": "src/test/java/pages" },
"test_command": "mvn -q test -Dcucumber.filter.tags=@{issue}",
"qa_url_allowlist": ["localhost", "qa.yourclient.com"]
```
Edit `.env`: `QA_BASE_URL=https://qa.yourclient.com` (must match the allow-list).
First confirm by hand that `mvn test` works inside the framework folder.

### Step 3 - Kiro CLI
```powershell
kiro-cli login                       # once; browser sign-in with your org account
kiro-cli chat --no-interactive "Say hello"   # headless smoke test
```
Jira MCP: `.kiro/settings/mcp.json` already lists `atlassian` and `playwright`. If your working
Atlassian MCP URL is different, replace it there. Then open Kiro once interactively in this folder,
run `/mcp`, and complete the Atlassian browser sign-in.

### Step 3 (alternative) - GitHub Copilot CLI
Sign in to `copilot` with your licensed account (your org must enable the Copilot CLI policy).
Inside `copilot`, add MCP servers named exactly **atlassian** and **playwright** (use `/mcp`), same
URL/command as in `.kiro/settings/mcp.json`. Then set `"provider": "copilot"` in qe_config.json.

### Step 4 - GitHub
```powershell
gh auth login
gh auth status
```
In qe_config.json set `"git": { "base_branch": "main" }` (or `develop`) to match the framework repo.

### Step 5 - model tiers (token efficiency)
Inside Kiro / Copilot run `/model` and copy model IDs into `qe_config.json` -> `models` (cheap -> strong):
```json
"models": { "kiro": { "light": "<cheap model id>", "standard": "<mid model id>", "heavy": "<strong model id>" } }
```
Then regenerate agents: `.\.venv\Scripts\python.exe -m qe_agent sync-agents`
(Leave `null` to use the CLI default.) Check `artifacts/<KEY>/logs/*.log` to confirm which model ran.

### Step 6 - verify and run
```powershell
.\.venv\Scripts\python.exe -m qe_agent doctor
.\.venv\Scripts\python.exe -m qe_agent run DEMO-1
```

---

## Daily use

**From Kiro CLI** (start it in this folder):
```powershell
kiro-cli chat --agent qe-orchestrator
> Automate Jira issue DEMO-1
```
**From GitHub Copilot CLI** (e.g. IntelliJ terminal, in this folder):
```powershell
copilot --agent qe-orchestrator
> Automate Jira issue DEMO-1
```
The orchestrator agent runs the pipeline, shows the summary, asks "publish? yes/no", and only then
runs `python -m qe_agent publish DEMO-1`.

**Direct commands:**
| Command | What it does |
|---|---|
| `python -m qe_agent run DEMO-1` | full pipeline, asks before publishing |
| `python -m qe_agent run DEMO-1 --no-publish` | never publish |
| `python -m qe_agent run DEMO-1 --tier heavy` | force a tier |
| `python -m qe_agent publish DEMO-1` | Jira comment + push branch `qe/DEMO-1` + PR |
| `python -m qe_agent status DEMO-1` | last run summary |
| `python -m qe_agent doctor` | environment check |
| `python -m qe_agent sync-agents` | regenerate agents after editing prompts/ or models |
| `.\run_demo.ps1 -FailOnce` | offline demo including the healing loop |

## Safety built in
- Agents may only write their own output file and test code under the three test folders (validated).
- Locator URLs must be in `qe_url_allowlist` (QA only).
- Copilot agents are denied git, gh, mvn, rm/del; Kiro agents get only the tools they need.
- Only Python pushes code, only after your approval, only to branch `qe/<KEY>`, via a PR that a human merges.
- `.env`, `artifacts/`, `reports/` are git-ignored.

## Troubleshooting
| Symptom | Fix |
|---|---|
| `kiro-cli not found` | install Kiro CLI, reopen terminal, `kiro-cli login` |
| `requirements.json was not created` | open `artifacts/<KEY>/logs/requirement-*.log`; usually Jira MCP not signed in -> run `/mcp` in Kiro |
| `file outside the allowed test folders` | fix `framework_dirs` in qe_config.json |
| `no .feature file tagged @KEY` | agent forgot the tag; re-run (it escalates) or use `--tier heavy` |
| `no test report files found` | check `test_reports_glob` and that the Cucumber runner writes Surefire XML |
| Kiro ignores the model | known headless issue in some versions: set `chat.defaultModel` in `~/.kiro/settings/cli.json` |
| Kiro warns about `permissions` in qe-orchestrator | older CLI: run `/upgrade-agent` or remove the field |

Self-test: `.\.venv\Scripts\python.exe -m pytest -q`
