# Changes README

> **Purpose of this file**
>
> This document explains the **changes added on top of the original exception test corpus**.
> It focuses on:
>
> - **OpenTelemetry (OTel)** logging setup
> - **Grafana Loki cloud export path**
> - The **exception wrapper** and what it records
> - How the wrapper was **layered on top of the existing scripts**
> - The **PowerShell scripts** used to configure and run everything on Windows
> - The full path from **running an error locally** to **seeing that error in Grafana Cloud**
>
> This document focuses on the plug-and-run mechanism of the exception wrapper script which is configured to send the logs to Grafana Loki Cloud via OpenTelemetry. It also includes a step-by-step usage guide and troubleshooting tips for common issues.

---

## Table of Contents

1. [What changed in this project](#what-changed-in-this-project)
2. [High-level architecture](#high-level-architecture)
3. [Important files introduced or updated](#important-files-introduced-or-updated)
4. [OpenTelemetry setup explained](#opentelemetry-setup-explained)
5. [Exception wrapper explained](#exception-wrapper-explained)
6. [How the wrapper was added on top of the existing code](#how-the-wrapper-was-added-on-top-of-the-existing-code)
7. [PowerShell scripts and what each one does](#powershell-scripts-and-what-each-one-does)
8. [End-to-end flow: local run to Grafana Loki cloud](#end-to-end-flow-local-run-to-grafana-loki-cloud)
9. [Step-by-step usage guide](#step-by-step-usage-guide)
10. [How the logs look locally vs in Grafana](#how-the-logs-look-locally-vs-in-grafana)
11. [Exception fields sent by the wrapper](#exception-fields-sent-by-the-wrapper)
12. [Current integration status by script](#current-integration-status-by-script)
13. [Troubleshooting guide](#troubleshooting-guide)
14. [Quick command reference](#quick-command-reference)

---

## What changed in this project

The original repository was a **deterministic exception test project**.
It already had Python scripts that intentionally raise known exception types which were used to test various exceptions pushed to the cloud.

The changes added in this repo make it easier to use for **observability testing**.

### Main changes

| Change | What it means | Why it was added |
|---|---|---|
| OpenTelemetry logging support | Python log records can be exported to an OTLP endpoint | So logs can leave the local machine and go into a collector pipeline |
| Collector configuration | A local OTel collector receives logs and forwards them to Grafana Cloud | So the Python app does not have to talk to Grafana directly |
| Exception wrapper | Uncaught exceptions can be converted into one consistent, readable format | So exceptions look good locally and carry structured fields for Grafana |
| PowerShell automation | Setup and run steps are packaged into PowerShell scripts | So Windows users can run the full flow with minimal manual setup |
| Repo-root import bootstrap | Scripts can resolve top-level folders like `otel/` when run directly | So direct execution from PowerShell works reliably |

### In simple words

After these changes, the repo can now also:

- configure an **OTel environment**,
- start a **local collector**,
- run scripts through a **PowerShell launcher**,
- capture exceptions in a **custom structured wrapper**,
- and send those logs to **Grafana Loki Cloud**.

---

## High-level architecture

The current logging path is easiest to understand like this:

```text
Python exception script
        │
        │ raises exception
        ▼
Exception wrapper
        │
        │ creates structured log record
        ▼
OpenTelemetry Python logging handler
        │
        │ sends OTLP over HTTP
        ▼
Local OpenTelemetry Collector
        │
        │ forwards to Grafana Cloud OTLP gateway
        ▼
Grafana Cloud / Loki
        │
        ▼
Grafana dashboard / Explore logs
```

### More practical view

```text
[src/python_errors.py or src/io_errors.py]
            │
            ▼
[src/exception_wrapper.py]
            │
            ▼
[otel/otel_logging.py]
            │
            ▼
OTLP HTTP endpoint = http://localhost:4318
            │
            ▼
[otel/otel-collector-config.yaml]
            │
            ▼
https://<otlp-gateway-url-from-OTel-Configuration-in-Grafana-Cloud>/otlp
```

---

## Important files introduced or updated

This section explains the files that matter for the changed flow.

### Top-level files

| File | Role | Plain-English explanation |
|---|---|---|
| `run_all.ps1` | Main Windows setup script | Creates the virtual environment, installs dependencies, loads OTel environment variables, downloads/resolves a Windows collector, and starts the collector |
| `otel_env.ps1` | Environment setup script | Sets the environment variables used by the Python app and collector |
| `requirements.txt` | Python package list | Installs the OpenTelemetry Python packages used by the repo |
| `CHANGES_README.md` | This document | Explains the observability and wrapper changes |

### OTel-related files

| File | Role | Plain-English explanation |
|---|---|---|
| `otel/otel_logging.py` | Python OTel logger setup | Creates the OTel logging provider and attaches handlers |
| `otel/otel-collector-config.yaml` | Collector pipeline config | Defines how the local collector receives and exports logs |
| `otel/run_collector.ps1` | Collector launcher | Starts the collector using the repo config |
| `otel/run_app.ps1` | App launcher | Runs one of the Python scripts with the OTel environment loaded |

### Exception handling files

| File | Role | Plain-English explanation |
|---|---|---|
| `src/exception_wrapper.py` | Core wrapper implementation | Builds structured exception data, formats readable output, and logs exceptions |
| `src/io_errors.py` | Existing script with wrapper integration | Demonstrates the wrapper flow on a real exception-case script |
| `src/python_errors.py` | Script with wrapper integration | Another script where the wrapper is wired in |

### Existing exception corpus files

| File | Role |
|---|---|
| `src/python_errors.py` | Core Python exceptions |
| `src/io_errors.py` | File and data parsing exceptions |
| `src/os_errors.py` | OS/resource-style exceptions |
| `src/concurrency_errors.py` | Threading/futures/asyncio scenarios |
| `src/subprocess_errors.py` | Subprocess and external binary failures |
| `src/library_errors.py` | NumPy and Pillow exceptions |
| `src/ELA.py` | Pass-through helper used by some happy-path cases |

---

## OpenTelemetry setup explained

OpenTelemetry is the mechanism used here to move logs from Python into the collector.

### Python package dependencies

The current `requirements.txt` includes:

| Package | Why it is used |
|---|---|
| `opentelemetry-api` | Base OTel API |
| `opentelemetry-sdk` | OTel SDK implementation |
| `opentelemetry-exporter-otlp-proto-http` | Sends logs in OTLP HTTP format |
| `opentelemetry-instrumentation-logging` | Logging-related OTel support |

At runtime, `run_all.ps1` also installs:

| Package | Why it is used |
|---|---|
| `pillow` | Required by `ELA.py` and Pillow-related test cases |
| `numpy` | Required by `library_errors.py` |

### What `otel_env.ps1` does

`otel_env.ps1` sets the environment variables that the Python logger and collector flow depend on.

Current key variables:

| Variable | Current meaning |
|---|---|
| `OTEL_SERVICE_NAME` | Name of the service shown in telemetry (`my-python-service` by default) |
| `OTEL_RESOURCE_ATTRIBUTES` | Adds metadata such as deployment environment |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Local OTLP receiver endpoint, default `http://localhost:4318` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | OTLP protocol, currently `http/protobuf` |
| `OTEL_LOGS_EXPORTER` | Enables log export via OTel |
| `OTEL_TRACES_EXPORTER` | Set to `otlp` |
| `OTEL_METRICS_EXPORTER` | Set to `otlp` |
| `GRAFANA_CLOUD_STACK_ID` | Username part of Grafana Cloud basic auth |
| `GRAFANA_CLOUD_API_KEY` | Password/API key part of Grafana Cloud basic auth |

### Important practical note

The current collector config in `otel/otel-collector-config.yaml` only defines a **logs pipeline**.
That means the working, documented flow in this repo is:

- **logs** ✅
- traces ❌ not configured in the collector pipeline
- metrics ❌ not configured in the collector pipeline

So even though some environment variables mention traces and metrics, the current pipeline is centered on **logs to Loki/Grafana Cloud**.

---

## Exception wrapper explained

The file `src/exception_wrapper.py` is the main custom change for exception formatting.

### What problem it solves

Normal Python exceptions are readable to developers, but they are not ideal when you want:

- consistent formatting,
- structured metadata,
- easy searching in Grafana,
- a clean console display,
- and a log record that can be exported through OpenTelemetry.

The wrapper solves this by building a structured exception object and logging it in a standard way.

### Main public functions

| Function | What it does |
|---|---|
| `install_global_exception_handlers(...)` | Replaces `sys.excepthook` and `threading.excepthook` with wrapper-aware handlers |
| `run_with_exception_logging(...)` | Executes a function, logs any exception, and optionally re-raises it |
| `exception_safe(...)` | Decorator form of `run_with_exception_logging(...)` |

### Internal flow inside the wrapper

| Function | Responsibility |
|---|---|
| `_build_exception_details(...)` | Collects exception type, message, traceback, frames, host, PID, timestamp, etc. |
| `_extract_frames(...)` | Converts traceback frames into structured dictionaries |
| `_format_details(...)` | Builds the readable banner-style exception text seen in the terminal |
| `_log_exception(...)` | Sends the structured exception to Python logging with extra attributes |

### What the wrapper records

The wrapper builds a dictionary like this conceptually:

| Field | Meaning |
|---|---|
| `exception_type` | Exception class name, for example `KeyError` |
| `message` | Exception message |
| `script` | File where the final error frame happened |
| `line` | Line number of the crash point |
| `context` | A human-readable label such as `Uncaught exception (main thread)` |
| `stack_trace` | Full traceback as a single string |
| `frames` | Structured list of traceback frames |
| `exit_status` | Expected exit status context |
| `timestamp` | UTC timestamp |
| `host` | Machine name |
| `pid` | Process ID |
| `python_version` | Python version |
| `request_id` | Optional correlation field |
| `job_id` | Optional correlation field |

### Why there are both readable and structured outputs

The wrapper intentionally supports **two audiences**:

| Output type | Audience | Purpose |
|---|---|---|
| Pretty multiline text | Human reading the local terminal | Easy debugging |
| Structured attributes | Grafana / Loki / search / filtering | Easy querying and indexing |

### Local terminal format

Locally, the exception looks like a formatted block similar to this:

```text
========================================================================
  EXCEPTION  : KeyError: 'missing_key'
  ORIGIN     : python_errors.py:68
  CONTEXT    : Uncaught exception (main thread)
  EXIT STATUS: 1
  TIMESTAMP  : ...
  HOST       : ...
  PID        : ...
  PYTHON     : 3.13.1
------------------------------------------------------------------------
  CALL CHAIN (most recent call last):

      [1] python_errors.py:123 in <module>()
      [2] python_errors.py:115 in main()
  >>> [3] python_errors.py:68 in case_4_key_error()

  FULL PATH  : ...
========================================================================
```

### Structured attributes sent to logging

In addition to the pretty message, `_log_exception(...)` sends fields through `extra=`.
That means Grafana can show attributes such as:

- `exception.message`
- `exception.stack_trace`
- `exception.frames`
- `script`
- `line`
- `host`
- `pid`
- `timestamp`

### `exception.json`

The current wrapper also adds:

- `exception.json`

This is a **single JSON blob** containing the full `details` object.
It was added to make Grafana/Loki easier to read when a panel shows too many flat attributes.

In practice, this gives you two useful ways to consume data:

| Option | Best for |
|---|---|
| individual attributes | filtering and querying |
| `exception.json` | compact readable payload in dashboards |

---

## How the wrapper was added on top of the existing code

This is important: the exception corpus existed first.
The wrapper is an **added layer**, not a replacement of the exception-case logic.

### The design idea

The goal was:

- keep the original test cases,
- keep the same `--case` interface,
- keep the same deterministic exceptions,
- and add an observability layer around them.

### The integration pattern

Where the wrapper is used, the pattern is:

1. Make sure the repo root is on `sys.path`
2. Import OTel logger setup
3. Import the exception wrapper
4. Call `setup_otel_logging()`
5. Call `install_global_exception_handlers(...)`
6. Leave the existing exception cases as they are

### Example integration block

The current pattern looks like this:

```python
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from otel.otel_logging import setup_otel_logging
from exception_wrapper import install_global_exception_handlers
import logging

setup_otel_logging()
install_global_exception_handlers(logger=logging.getLogger())
```

### Why the `REPO_ROOT` bootstrap matters

When a script is run directly, Python usually starts import resolution from that script's folder.
Since `otel/` is at the repo root and not inside `src/`, direct execution can fail without adding the repo root to `sys.path`.

That is why the `REPO_ROOT` bootstrap was added.

### What this changed in practice

Without the bootstrap, a script like `src/python_errors.py` could fail with:

```text
ModuleNotFoundError: No module named 'otel'
```

With the bootstrap in place, the script can locate:

- `otel/otel_logging.py`
- `src/exception_wrapper.py` when imported as `exception_wrapper`

---

## PowerShell scripts and what each one does

This repo now has a PowerShell-first workflow.
That matters because the current setup is designed for **Windows PowerShell**, not WSL shell scripts since there was multiple errors
encountered during WSL runs.

### 1) `run_all.ps1`

This is the main setup-and-start script.

#### What it does

| Step | Action |
|---|---|
| 1 | Moves into the repo root |
| 2 | Checks whether `.venv` exists |
| 3 | Creates the virtual environment if missing |
| 4 | Installs Python dependencies from `requirements.txt` |
| 5 | Installs `pillow` and `numpy` |
| 6 | Dot-sources `otel_env.ps1` |
| 7 | Resolves or downloads a Windows `otelcol-contrib.exe` |
| 8 | Starts the collector in the foreground |
| 9 | Writes collector logs to `logs/collector.log` |

#### Command

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

#### Optional flags

| Flag | Meaning |
|---|---|
| `-SkipCollector` | Do setup only and do not start the collector |
| `-CollectorPath <path>` | Use a specific collector executable |

Example:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -SkipCollector
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -CollectorPath 'C:\path\to\otelcol-contrib.exe'
```

---

### 2) `otel_env.ps1`

This file sets all OTel-related environment variables in the **current PowerShell session**.

#### Important detail

It must be **dot-sourced** if you want the variables to stay in your current terminal.

Correct:

```powershell
. .\otel_env.ps1
```

Incorrect:

```powershell
.\otel_env.ps1
```

The correct version uses a leading dot and space.

---

### 3) `otel/run_collector.ps1`

This script starts the collector using:

- `otel/otel-collector-config.yaml`
- a Windows `otelcol-contrib.exe`
- Grafana Cloud credentials from environment variables

#### Command

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_collector.ps1 -CollectorPath 'C:\path\to\otelcol-contrib.exe'
```

#### What it expects before running

| Requirement | Why |
|---|---|
| `GRAFANA_CLOUD_STACK_ID` set | Needed for collector basic auth |
| `GRAFANA_CLOUD_API_KEY` set | Needed for collector basic auth |
| `otel-collector-config.yaml` exists | Needed to define the pipeline |
| Windows collector binary exists | Needed to actually run the collector |

---

### 4) `otel/run_app.ps1`

This script runs a Python case script with the OTel environment already loaded.

#### What it does

| Step | Action |
|---|---|
| 1 | Finds the repo root |
| 2 | Uses `.venv\Scripts\python.exe` |
| 3 | Dot-sources `otel_env.ps1` |
| 4 | Resolves the target Python script |
| 5 | Changes into the target script directory |
| 6 | Runs the script with the provided `--case` arguments |

#### Why this script is useful

It reduces manual mistakes.
You do not have to remember to load environment variables every time.

#### Example command

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 4
```

---

## End-to-end flow: local run to Grafana Loki cloud

This is the most important operational section.

### Flow summary

```text
1. PowerShell session starts in repo root
2. Environment variables are loaded
3. Collector is started locally
4. Python script raises an exception
5. Exception wrapper formats and logs the exception
6. OTel logging handler exports to localhost:4318
7. Collector receives the log
8. Collector authenticates to Grafana Cloud
9. Collector forwards the log to Grafana OTLP gateway
10. Grafana/Loki stores the log
11. You view it in Grafana Explore or dashboard panels
```

### Actual endpoint chain

| Stage | Endpoint               |
|---|------------------------|
| Python app exports to | `http://localhost:4318` |
| Collector exports to | `https://<otlp-gateway-url-from-OTel-Configuration-in-Grafana-Cloud>/otlp`      |

### Collector auth method

The collector uses the `basicauth/client` extension.

| Credential | Source |
|---|---|
| Username | `GRAFANA_CLOUD_STACK_ID` |
| Password | `GRAFANA_CLOUD_API_KEY` |

---

## Step-by-step usage guide

This section shows the full practical workflow on Windows PowerShell.

### Option A — easiest full setup

This is the simplest path if you want the full pipeline.

#### Terminal 1: setup + start collector

```powershell
cd "C:\Users\rkoff\OneDrive - King's College London\Workspace\Projects\Photocert\Repositories\Demo_Project\exception_cases"
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

What this does:

- prepares the venv,
- installs dependencies,
- loads environment variables,
- resolves a Windows collector,
- starts the collector.

Keep this terminal open.

---

#### Terminal 2: run an exception case

```powershell
cd "C:\Users\rkoff\OneDrive - King's College London\Workspace\Projects\Photocert\Repositories\Demo_Project\exception_cases"
.\.venv\Scripts\python.exe .\src\python_errors.py --case 6
```

That example triggers:

- `KeyError` from `src/python_errors.py`

You can replace the script and case number as needed.

Examples:

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 4
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\io_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\io_errors.py' --case 6
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\subprocess_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\library_errors.py' --case 3
```

---

### Option B — manual but explicit setup

If you want to do each step manually:

#### Step 1: activate the virtual environment (optional if using full paths)

```powershell
cd "C:\Users\rkoff\OneDrive - King's College London\Workspace\Projects\Photocert\Repositories\Demo_Project\exception_cases"
.\.venv\Scripts\Activate.ps1
```

#### Step 2: load OTel environment variables

```powershell
. .\otel_env.ps1
```

#### Step 3: start the collector

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_collector.ps1 -CollectorPath 'C:\path\to\otelcol-contrib.exe'
```

#### Step 4: run the application script

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 4
```

---

### Viewing the result in Grafana

After the collector forwards the log, open Grafana Cloud and:

1. Go to **Explore**
2. Open the **Logs** view
3. Select the Loki datasource that receives your cloud logs
4. Search for the service name from `OTEL_SERVICE_NAME`
5. Narrow results using fields such as:
   - `exception_type`
   - `script`
   - `context`
   - `host`
   - `service.name`

---

## How the logs look locally vs in Grafana

### Local terminal

Local terminal output is optimized for **human readability**.
It looks like a clean structured exception block.

### Grafana/Loki

Grafana stores the same event as a **log line plus attributes**.
That is good for filtering, but it can sometimes look noisy because many attributes are shown together.

### Real Grafana view examples

The screenshots below show what the Grafana/Loki view looks like in practice for this project.

**Example 1 — Grafana Explore log view**

![Grafana Explore log view](./resources/Loki-0.png)

**Example 2 — Expanded log details**

![Grafana expanded log details](./resources/Loki-1.png)

**Example 3 — Additional attribute and payload view**

![Grafana attribute and payload view](./resources/Loki-2.png)

### Current readability improvement

To make Grafana easier to read, the wrapper now also emits:

- `exception.json`

This gives you a single compact JSON field that contains the full structured exception payload.

### Recommended Grafana display strategy

| Display style | Recommended use |
|---|---|
| Log body only | Best for quick scanning |
| `exception.json` | Best for one-field structured inspection |
| individual attributes | Best for dashboards, queries, and filters |

---

## Exception fields sent by the wrapper

Below is a practical field map based on the current wrapper implementation.

| Field name | Type | Meaning |
|---|---|---|
| `exception_type` | string | Exception class name |
| `message` | string | Exception message |
| `script` | string or null | Final frame file path |
| `line` | integer or null | Final frame line number |
| `context` | string or null | Human-readable context label |
| `stack_trace` | string | Full traceback text |
| `frames` | list | Structured traceback frames |
| `exit_status` | integer | 0 or 1 depending on handling path |
| `timestamp` | string | UTC ISO timestamp |
| `host` | string | Host name |
| `pid` | integer | Process ID |
| `python_version` | string | Python version |
| `request_id` | string or null | Optional correlation field |
| `job_id` | string or null | Optional correlation field |

### Frame structure

Each frame in `frames` contains:

| Subfield | Meaning |
|---|---|
| `file` | Full file path |
| `short_file` | File name only |
| `line_no` | Line number |
| `function` | Function name |
| `code` | Source code line |

---

## Current integration status by script

This section is important because not every script currently has the same wrapper wiring.

### Scripts with wrapper + OTel logging wired in

| Script | Current status |
|---|---|
| `src/io_errors.py` | Wrapper installed and OTel logging setup called |
| `src/python_errors.py` | Wrapper installed and OTel logging setup called |
| `src/os_errors.py` | Repo-root path bootstrap present |
| `src/subprocess_errors.py` | Repo-root path bootstrap present |
| `src/library_errors.py` | Repo-root path bootstrap present |
| `src/concurrency_errors.py` | Repo-root path bootstrap present |

If a script has:

- `setup_otel_logging()`
- `install_global_exception_handlers(...)`

then uncaught exceptions will go through the custom wrapper formatting path.

---

## Troubleshooting guide

This section lists the most common issues seen during setup or runtime.

### 1) `ModuleNotFoundError: No module named 'otel'`

#### Why it happens

Python cannot find the repo root on `sys.path` when the script is run directly.

#### Fix

Use the repo-root bootstrap pattern in the script:

```python
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
```

---

### 2) Collector does not start

#### Possible reasons

| Cause | Meaning |
|---|---|
| No Windows `otelcol-contrib.exe` | The collector executable is missing |
| Missing Grafana env vars | Credentials are not available |
| Wrong `-CollectorPath` | Provided path is invalid |

#### Practical fix

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

or provide the collector explicitly:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -CollectorPath 'C:\path\to\otelcol-contrib.exe'
```

---

### 3) Logs appear locally but not in Grafana

#### Check these in order

1. Is the collector still running?
2. Did `otel_env.ps1` run in the same session?
3. Are Grafana credentials present?
4. Is `OTEL_EXPORTER_OTLP_ENDPOINT` pointing to `http://localhost:4318`?
5. Is the collector config still exporting to Grafana Cloud OTLP?
6. Is the Grafana datasource and query scoped correctly?

---

### 4) Local output shows only raw traceback and not wrapper format

#### Meaning

The script probably raised a normal exception without the wrapper being installed.

#### Check for this code

```python
setup_otel_logging()
install_global_exception_handlers(logger=logging.getLogger())
```

---

### 5) Grafana shows too many attributes in one block

#### Meaning

That is expected when both standard OTel exception fields and custom wrapper fields are present.

#### Better viewing options

- show only the log body,
- inspect `exception.json`,
- or build a dashboard panel that maps selected fields only.



## Quick command reference

### Full setup and collector start

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1
```

### Setup only, no collector

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -SkipCollector
```

### Load OTel environment into current terminal

```powershell
. .\otel_env.ps1
```

### Start collector manually

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_collector.ps1 -CollectorPath 'C:\path\to\otelcol-contrib.exe'
```

### Run a script through the monitored app launcher

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 4
```

### Direct local run without the PowerShell launcher

```powershell
.\.venv\Scripts\python.exe .\src\python_errors.py --case 4
```

### Example monitored runs

```powershell
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\python_errors.py' --case 4
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\io_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\io_errors.py' --case 6
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\subprocess_errors.py' --case 1
powershell -ExecutionPolicy Bypass -File .\otel\run_app.ps1 -ScriptPath 'src\library_errors.py' --case 3
```

---

## Final summary

This repo now contains supporting pieces needed to test a real observability path:

- **Python exceptions** from controlled test cases
- a **custom exception wrapper** for readable and structured logs
- **OpenTelemetry logging setup** in Python
- a **local OpenTelemetry collector**
- **Grafana Cloud OTLP export**
- and **PowerShell automation** to make the workflow easier on Windows
