
# BUILDLOG — AI Usage & Iteration Log

> This document details the engineering challenges, debugging steps, and architectural decisions made during the development of the FlyRank Image Relevance Engine. It captures how LLM assistance was utilized as a thought partner to trace tracebacks, validate edge cases, and refine systems against the Definition of Done.

---

## 1. Mismatch Guard Architecture & Edge Case Tracing

**The Issue:** During initial evaluation, trap scenarios such as `wolf_trap` and `mismatch_test_trap` were bypassing the Guard and getting incorrectly approved.

**Debugging & Root Cause:** 
Tracing the Guard logic revealed that title/content separation relied on `post_topic.split(".", 1)`. The baseline implementation evaluated only the primary entity in the title. Consequently, for posts where the title referenced one animal (`wolf`) while the core context described another (`fox`), the system failed to detect the internal contradiction.

**Resolution & Ownership:** 
- Transitioned from simple first-entity parsing to frequency-based content detection.
- Introduced a dedicated **post-level contradiction check**: If the post title directly conflicts with its main content body, the system flags and rejects the candidate prior to image processing.
- *Role of AI:* AI was used to print string execution behavior and trace the `.split()` logic failure. The post-level safety rule was designed and specified by me, with AI assisting in writing unit test verification.

---

## 2. Inconsistent String Formatting Across Scripts (`eval.py` Bug)

**The Issue:** The Guard correctly blocked `mismatch_test_trap` in `test_matching.py`, yet failed in `tests/eval.py` using the exact same Guard code.

**Root Cause:** 
In `eval.py`, title and content were concatenated as `f"{title} {content}"` (missing a period), whereas `test_matching.py` formatted it as `f"{title}. {content}"`. Because the Guard relied on string delimiter parsing, the missing period caused the first sentence of the content to be misclassified as title text.

**Key Takeaway:** 
Discrepancies in data formatting across independent scripts can break core assertions. Unifying string-handling logic into shared helpers prevents drift across evaluation environments.

---

## 3. Review API Routing Error (`NameError`)

**The Issue:** Calling `GET /posts/{id}/images` consistently threw a `500 Internal Server Error`.

**Root Cause:** 
A refactoring error in `main.py` broke the variable scoping between `top = response.matched_images[0]` and downstream response assembly.

**Resolution:** 
Identified the exact line mismatch via FastAPI tracebacks, cleaned up variable scope in `main.py`, and confirmed endpoint behavior with unit tests.

---

## 4. Git Hygiene & `.gitignore` Formatting Typo

**The Issue:** Sensitive and redundant files were not being excluded properly by Git.

**Root Cause:** 
Syntax review highlighted trailing commas in `.gitignore` rules (e.g., `.env,` and `node_modules/,`). Git treats trailing commas literally, meaning `.env` remained tracked.

**Resolution:** 
Corrected the syntax, purged tracked environment files, and verified clean repository hygiene.

---

## 5. Resilience & Retry Mechanism in Batch Processing

**The Issue:** The batch worker initially logged errors and skipped failed images without attempt retries, violating resilient background processing requirements.

**Resolution:** 
Refactored `process_one_image` in `app/workers/main.py` to enforce `MAX_RETRIES=3` with exponential backoff delays (2s, 4s, 8s). Confirmed that unrecoverable failures log cleanly to `failed_count` while the pipeline continues seamlessly across remaining items.

---

## 6. Dynamic Empirical Thresholding for `is_uncertain` (Probe 1)

**The Issue:** Evaluated on the 60-image dataset, a hardcoded `0.6` threshold flagged zero images as low-confidence.

**Investigation & Methodology:** 
1. Synthetic Hard Example: Introduced a heavily degraded/blurred test image (`wolf_11.jpg`) to measure vision model scoring boundaries. The model returned `0.83` confidence.
2. Distribution Analysis: Analyzing actual model output distributions across the corpus revealed 5 valid images naturally scoring around `0.80`.
3. Calibration: Set `0.81` as the calibrated `is_uncertain` threshold. This reflects real model output behavior rather than an arbitrary default.

---

## 7. Post-Review Cleanup Pass

**Context:** Before final submission, I asked Claude to review the repo
against the (updated, simplified) capstone brief and flag anything worth
fixing. It found four issues, which I then implemented and verified
myself:

1. **Retry backoff bug in `process_one_image`** (`app/workers/main.py`):
   the `wait` variable was only assigned inside the
   `if attempt < MAX_RETRIES` branch from item 5 above, but the
   `print()`/`time.sleep(wait)` calls ran unconditionally — so on the
   *final* failed attempt it slept using a stale value from the previous
   iteration before giving up, wasting a few seconds per failed image for
   no reason. Fixed by moving the sleep inside the same branch and
   logging a "no attempts left" message on the last try instead.
2. **Stale comment in `app/schemas/vision.py`**: `is_uncertain` still had
   a comment referencing the original `0.6` threshold even though the
   code was calibrated to `0.81` in item 6 above. Comment rewritten to
   match the real value; no behavior change.
3. **`.env.example` was decorative**: `MODEL_PROVIDER`, `GEMINI_API_KEY`,
   `OLLAMA_VISION_MODEL`, `OLLAMA_EMBEDDING_MODEL`, `DATABASE_PATH`,
   `API_HOST`, `API_PORT` were documented but never actually read by any
   code — model names were hardcoded in `app/workers/config.py` instead.
   Fixed by adding `python-dotenv`, loading `.env` in `config.py`, and
   having `vision.py`, `embedding.py`, `database.py`, and `matching.py`
   all import their settings from `config.py` instead of duplicating
   hardcoded values. Verified by overriding `OLLAMA_VISION_MODEL` in
   `.env` and confirming the new value was actually picked up at runtime.
4. **Root-level `test_matching.py` / `test_vision.py` had no
   assertions**: pytest collected them (filename matched `test_*.py`)
   and always reported them as "passed" regardless of actual behavior,
   which is misleading next to the real assertion-based tests in
   `tests/`. Renamed to `manual_check_matching.py` /
   `manual_check_vision.py` (and the inner `test_pipeline` function to
   `run_manual_pipeline_check`) so they're clearly manual inspection
   scripts, not part of the automated suite.

## 8. `pytest` Console-Script Import Failure (Fresh-Machine Reproducibility)

**The Issue:** After the item-7 cleanup, running `python -m pytest -v`
still worked, but running the plain `pytest -v` console command (i.e.
without `python -m`) failed to collect any tests:
```
tests/test_guard.py:2: in <module>
    from app.services.guard import GuardServices
E   ModuleNotFoundError: No module named 'app'
```

**Root Cause:** `python -m pytest` implicitly adds the current working
directory to `sys.path`; the bare `pytest` command does not. Since there
was no `conftest.py` or pytest configuration establishing the project
root as an import root, and `tests/` has no `__init__.py`, pytest's
default "prepend" import mode only added the `tests/` directory itself
to `sys.path` — not the project root where `app/` lives. This is a
common gotcha, not specific to this project, but it meant the capstone's
`test:` command (`pytest`, per `capstone.yaml`) would fail on a fresh
clone even though the code itself was correct.

**Resolution:** Added a `pytest.ini` at the project root:
```ini
[pytest]
pythonpath = .
```
This explicitly puts the project root on `sys.path` regardless of how
pytest is invoked. Verified `pytest --collect-only -q` now finds exactly
the 3 real tests (`tests/test_guard.py` x2, `tests/test_eval.py` x1) when
run as a plain `pytest` command, matching what `capstone.yaml`'s
`test: pytest` actually runs on an evaluator's machine.

*Role of AI:* Claude diagnosed both issues (the retry bug set and the
pytest import-path gotcha) and proposed the fixes; I implemented them,
ran the verification commands myself, and confirmed the `.env` override
and the `pytest --collect-only` output before accepting the changes.

## Summary of AI Integration

- **Debugging & Tracebacks:** Fast resolution of line-level exceptions, scope errors, and API tracebacks.
- **Specification Audit:** Cross-referencing implementation against Definition of Done requirements (batch retries, `.gitignore`, review endpoints).
- **Core Architecture Ownership:** Strategic decisions—including post-level contradiction Guard checks, empirical threshold selection, and test pipeline validation—were driven directly through iterative testing and domain logic.