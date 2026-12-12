# AI_NOTES.md — Development Observations & Decisions

## Genuine Issues Encountered & Corrected

### 1. Stopword Leakage in Rule-Based Retrieval (`services/retrieval_service.py`)
- **Discovery**: Running `pytest` on `tests/test_fallback.py::test_retrieval_and_unknown_question_and_caching` failed because the unrelated question `"Who won the 1998 chess championship?"` returned intent `about_daily_brew` instead of `unknown`.
- **Root Cause**: `"who"` was missing from `STOPWORDS`, and partial keyword matching (`kw_tokens & query_tokens`) did not strip stopwords from multi-word keywords like `"who are you"`, giving a false score of `1.2`.
- **Correction**: Added `"who"` to `STOPWORDS` and filtered `STOPWORDS` out of `kw_tokens` before computing overlap. Re-running `pytest` confirmed all 18 tests pass.

### 2. Ambiguous `0` vs `unavailable` Token Reporting (`services/evaluation_service.py`)
- **Discovery**: When running the 15-question evaluation without an `LLM_API_KEY`, `total_input_tokens` and `total_output_tokens` initially printed `0`, which could be misread as an LLM consuming 0 tokens rather than no LLM being called.
- **Correction**: Updated `run_evaluation()` so that when `ai_calls == 0`, token totals explicitly report `"unavailable (no LLM API key configured)"`.

### 3. Protecting Customer Order PII from External LLM APIs (`services/ai_service.py`)
- **Discovery**: While designing the hybrid chat router, customer queries containing Order IDs (`DB-10001`) or AWB numbers (`AWB-800001`) could have been forwarded to an external LLM API if routed through the standard AI path.
- **Correction**: Added an early regex guard in `generate_chat_reply()` that intercepts Order ID / AWB queries and resolves them strictly through local SQLite (`_lookup_order_summary`), stripping email/phone PII from the reply.

---

## Independent Technical Decision

### Pure CSS 3D Transforms + `requestAnimationFrame` Instead of Three.js
- **Decision**: Implemented the 3D hero coffee cup, floating beans, steam wisps, and interactive 3D product tilt cards using CSS `perspective` / `transform-style: preserve-3d` and `requestAnimationFrame`-throttled pointer events rather than loading Three.js.
- **Rationale**: The target hardware includes Intel Core i3 Windows 11 laptops with integrated graphics. Pure CSS 3D delivers smooth depth, zero WebGL context overhead, faster initial page load, and effortless `prefers-reduced-motion` / off-screen `IntersectionObserver` pausing.
