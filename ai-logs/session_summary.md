# AI Development Session Summary — Daily Brew Tech Suite

This log records the genuine engineering milestones, test failures caught, and verification runs from the development session.

## Session Milestones
1. **Core Backend & Database**: Implemented `app.py`, `config.py`, `database/database.py`, `database/models.py`, and idempotent `database/seed.py` (1,000 orders including starter records `DB10231`–`DB10234` and 80 tickets including `T501`–`T502`).
2. **Part A Storefront**: Created `data/products.json` (including Cold Brew 6-pack products with benefits, ingredients, FAQs, and reviews), `data/offers.json` (date-filtered `BREW15`), and server-side cart/promo calculation in `services/store_service.py`.
3. **Part B Hybrid AI & Fallback**: Built `services/ai_service.py` (modular OpenAI/Gemini/Anthropic/custom REST adapter), `services/fallback_service.py`, `services/retrieval_service.py`, `services/cache_service.py`, `kb/kb-001.txt`–`kb-005.txt`, `baseline.py`, `eval/questions.txt`, and `eval/expected.md`.
4. **Part C Order Support Dashboard**: Implemented `services/order_service.py` (newest-first search by phone/order_id/awb, 7-day delayed shipment flag, multi-ticket customer flag, safe CSV import, and editable suggested replies).
5. **UI & 3D Hero Integration**: Integrated the full-screen Daily Brew Cold Brew hero slider (`templates/index.html`) with a unified editorial header (`templates/base.html`) and luxury coffee color palette (`#24130F`, `#3B211A`, `#A87550`, `#C69A70`, `#F5F0E8`, `#FFFFFF`, `#0B0908`, `#8F2028`) across all pages.

## Genuine Issues Caught & Fixed
- **Stopword Leakage in Retrieval**: `test_retrieval_and_unknown_question_and_caching` initially failed because `"Who won the 1998 chess championship?"` matched `about_daily_brew`. Fixed by adding `"who"` to `STOPWORDS` and stripping stopwords from keyword tokens in `services/retrieval_service.py`.
- **Token Reporting Clarity**: Updated `services/evaluation_service.py` to report `"unavailable (no LLM API key configured)"` instead of `0` when no external LLM API is called.
- **Unified Header & Page Transitions**: Replaced the mismatched standalone header in `templates/index.html` with a unified `base.html` header so navigation between Home and inner pages is seamless.

## Final Verification Observed
- `.\venv\Scripts\python.exe -m pytest -v`: **18 passed in 3.72s** (`test_store.py`, `test_chatbot.py`, `test_fallback.py`, `test_orders.py`).
- `.\venv\Scripts\python.exe baseline.py`: **15 questions** evaluated cleanly (`results_baseline.json`).
