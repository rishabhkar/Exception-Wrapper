# Exception Cases (Test Corpus)

This repository is a small, deterministic corpus of **pass/fail runs** designed to validate an **exception logging / monitoring system** for an image-processing pipeline (e.g., image forgery detection).

Each script is runnable from the command line and supports a `--case N` argument:

* `--case 0` is always a **pass-through** path (exit code `0`).
* `--case 1..N` deterministically triggers a specific exception type.

The goal is to provide repeatable “known failure modes” so your logging pipeline can be tested end-to-end (exception type, message, stack trace, exit status, optional metadata).

---

## Directory Structure

Current structure:

```text
exception_cases/
├── README.md
├── assets/
│   ├── images/
│   │   └── GL_IOS_01_C.jpg
│   └── text/
│       ├── a_directory/
│       ├── i_am_a_file.txt
│       ├── invalid.json
│       ├── invalid_utf8.bin
│       └── no_read_permission.txt
├── logs/
├── outputs/
│   └── GL_IOS_01_C_ELA_q80.png
└── src/
    ├── ELA.py
    ├── concurrency_errors.py
    ├── io_errors.py
    ├── library_errors.py
    ├── os_errors.py
    ├── python_errors.py
    └── subprocess_errors.py
```

### What each folder is for

* **`src/`** — runnable scripts that generate exceptions.
* **`assets/images/`** — image inputs for “pass-through” runs and future image cases.
* **`assets/text/`** — small fixtures used by I/O error cases (created/updated automatically by scripts).
* **`outputs/`** — output artifacts from successful processing (e.g., ELA maps).
* **`logs/`** — optional location for your logging system to write files (if applicable).

---

## Quick Start

From the repository root:

```bash
python src/python_errors.py --case 0
python src/python_errors.py --case 1
```

All scripts follow the same pattern:

```bash
python src/<script_name>.py --case <number>
```

To see the exception and stack trace directly in your terminal:

```bash
python src/<script_name>.py --case <number>
```

To test your colleague’s logger, run the same commands through the wrapper/agent that captures exceptions.

---

## Scripts and Cases

### 1) `src/ELA.py` (Pass-through “default pipeline”)

`ELA.py` contains `save_ela_map(...)`, a simple **Error Level Analysis** map generator using Pillow.

Typical use (example):

```bash
python -c "from src.ELA import save_ela_map; print(save_ela_map('assets/images/GL_IOS_01_C.jpg','outputs',quality=80))"
```

This is useful as a realistic **success path** for your system (similar to how your detection pipeline would take an image and produce an output).

---

### 2) `src/python_errors.py` (Core Python exceptions)

| Case | Exception           |
| ---- | ------------------- |
| 0    | Pass-through        |
| 1    | `ZeroDivisionError` |
| 2    | `TypeError`         |
| 3    | `ValueError`        |
| 4    | `KeyError`          |
| 5    | `IndexError`        |
| 6    | `AttributeError`    |
| 7    | `AssertionError`    |

Examples:

```bash
python src/python_errors.py --case 0
python src/python_errors.py --case 1
python src/python_errors.py --case 7
```

---

### 3) `src/io_errors.py` (Data / I/O exceptions)

This script targets common image workflow I/O failures (missing files, wrong path type, decoding/parsing failures).

| Case | Exception                                                                                         |
| ---- | ------------------------------------------------------------------------------------------------- |
| 0    | Pass-through                                                                                      |
| 1    | `FileNotFoundError`                                                                               |
| 2    | `PermissionError` *(platform dependent; script falls back to deterministic simulation if needed)* |
| 3    | `IsADirectoryError`                                                                               |
| 4    | `NotADirectoryError`                                                                              |
| 5    | `UnicodeDecodeError`                                                                              |
| 6    | `json.JSONDecodeError`                                                                            |

Examples:

```bash
python src/io_errors.py --case 1
python src/io_errors.py --case 5
python src/io_errors.py --case 6
```

Notes:

* The fixtures under `assets/text/` are created/updated automatically.

---

### 4) `src/os_errors.py` (OS / resource-pressure style exceptions)

This script generates “resource-ish” and OS-related exceptions in a **safe, deterministic** way (especially for `MemoryError`).

| Case | Exception                                                           |
| ---- | ------------------------------------------------------------------- |
| 0    | Pass-through                                                        |
| 1    | `TimeoutError`                                                      |
| 2    | `MemoryError` *(simulated safely; does not attempt to exhaust RAM)* |
| 3    | `OSError` *(e.g., ENOSPC style)*                                    |
| 4    | `BlockingIOError`                                                   |
| 5    | `RecursionError`                                                    |

Examples:

```bash
python src/os_errors.py --case 1
python src/os_errors.py --case 2
python src/os_errors.py --case 5
```

---

### 5) `src/concurrency_errors.py` (Threading / futures / asyncio)

This script covers concurrency-related scenarios:

* **Uncaught thread exception** routed to `threading.excepthook`
* **Caught thread exception** (handled inside the thread)
* `concurrent.futures.TimeoutError`
* `asyncio.TimeoutError`

| Case | Behavior / Exception                                           |
| ---- | -------------------------------------------------------------- |
| 0    | Pass-through                                                   |
| 1    | Uncaught thread exception (captured by `threading.excepthook`) |
| 2    | Caught thread exception (handled in thread)                    |
| 3    | `concurrent.futures.TimeoutError`                              |
| 4    | `asyncio.TimeoutError`                                         |

Examples:

```bash
python src/concurrency_errors.py --case 1
python src/concurrency_errors.py --case 3
python src/concurrency_errors.py --case 4
```

Tip:

* Case `1` typically does **not** crash the main thread; the error is surfaced via the thread exception hook. This is intentional for validating how your logger handles “thread died” events.

---

### 6) `src/subprocess_errors.py` (External binary invocation)

This script simulates calling external binaries (e.g., OCR engines like Tesseract) and triggers common subprocess failure modes.

| Case | Exception                                          |
| ---- | -------------------------------------------------- |
| 0    | Pass-through (successful subprocess)               |
| 1    | `subprocess.TimeoutExpired`                        |
| 2    | `subprocess.CalledProcessError`                    |
| 3    | `FileNotFoundError` (binary missing / not in PATH) |
| 4    | `OSError` (invalid executable / exec format error) |

Examples:

```bash
python src/subprocess_errors.py --case 1
python src/subprocess_errors.py --case 2
python src/subprocess_errors.py --case 3
```

Note:

* A small temp artifact may be created under `src/_tmp_subprocess/` for the invalid-binary case.

---

### 7) `src/library_errors.py` (Library-style runtime errors: NumPy + Pillow)

This script uses real exceptions thrown by common libraries:

* NumPy floating point and linear algebra errors
* Pillow image decode / platform import errors
* `ModuleNotFoundError` using `torch` (assumed not installed)
* A “not implemented / unsupported encoder” path in Pillow (with deterministic fallback)

| Case | Exception                                                                          |
| ---- | ---------------------------------------------------------------------------------- |
| 0    | Pass-through (NumPy + Pillow succeed)                                              |
| 1    | `numpy.FloatingPointError`                                                         |
| 2    | `numpy.linalg.LinAlgError`                                                         |
| 3    | `PIL.UnidentifiedImageError`                                                       |
| 4    | `ImportError` (e.g., `PIL.ImageWin` on non-Windows)                                |
| 5    | `ModuleNotFoundError` (import `torch`)                                             |
| 6    | `NotImplementedError` (Pillow unsupported encoder; may fallback deterministically) |

Examples:

```bash
python src/library_errors.py --case 1
python src/library_errors.py --case 3
python src/library_errors.py --case 5
```

---

## Adding More Scripts

To keep the corpus consistent:

* Use the CLI signature: `python src/<name>.py --case N`
* Reserve `--case 0` for **pass-through**
* Keep each case deterministic and fast
* Prefer exceptions thrown by real libraries / system calls when possible

---

## What to Verify in Your Logging System

When running these scripts, your logger should ideally capture:

* Exception type (`ValueError`, `TimeoutExpired`, etc.)
* Message
* Full stack trace
* Script name and `case` number
* Process exit status
* Optional runtime metadata (host, PID, timestamps, request/job ID)

---

## Dependency Notes

* `ELA.py` and some cases in `library_errors.py` require **Pillow**.
* `library_errors.py` requires **NumPy** and **Pillow**.
* `torch` is intentionally *not* required; it is used only to trigger `ModuleNotFoundError`.

Install the basics:

```bash
pip install pillow numpy
```
