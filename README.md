# Daily Brew Tech Suite

Full-Stack E-Commerce + Hybrid AI Assistant + Internal Order Support Platform built for the **Gutbasket Associate Software Engineer Internship Assignment**.

---

## 1. Project Introduction & Objectives

Daily Brew Tech Suite unifies three production-style modules in a single lightweight Flask + SQLite + 3D web application designed to run smoothly on Windows 11 laptops (including Intel Core i3 integrated graphics) with zero local AI model requirements:

1. **Part A — Daily Brew E-Commerce Storefront**: JSON-driven product catalog, interactive 3D product cards, date-aware promotional banners, and server-validated cart pricing.
2. **Part B — Brew Buddy Hybrid AI Assistant**: Configurable external LLM API integration (`openai`, `gemini`, `anthropic`, or OpenAI-compatible endpoints) with automatic offline rule-based fallback, intent detection, knowledge retrieval, and response caching.
3. **Part C — Internal Order Support Dashboard**: SQLite-backed order management (~1,000 seeded synthetic orders), safe CSV import, newest-first search by Phone / Order ID / AWB, automated support flags, and editable customer reply templates.

---

## 2. Features by Module

### Part A — E-Commerce Storefront
- Products loaded dynamically from `data/products.json` (6 signature coffee & brewing gear items).
- Category filtering, product detail pages (`/products/<id>`), and custom SVG product illustrations.
- Server-side cart calculation (`services/store_service.py`) validating quantities, product discounts, `BREW15` promo code (15% off orders ₹999+), and shipping fees.
- Date-aware promotional banner (`data/offers.json`) that automatically hides expired or future offers.

### Part B — Brew Buddy Hybrid AI Assistant
- **AI Mode**: Calls configured external LLM provider strictly from the Flask backend (`services/ai_service.py`). API keys are never exposed to browser JavaScript.
- **Automatic Rule-Based Fallback**: Automatically switches to `services/fallback_service.py` on missing API key, invalid API key (401/403), quota exceeded (402/429), rate limiting (429), provider unavailable (5xx), network failure, or timeout.
- **Knowledge Base**: 18 structured entries in `data/knowledge_base.json` across Products, Coffee preparation, Shipping, Delivery, Returns, Refunds, Payments, Discounts, Account support, Order support, Store policies, and General questions.
- **Response Caching**: Two-tier cache (in-memory LRU + SQLite `response_cache` table).
- **Privacy Guard**: Order ID / AWB queries (`DB-10001`, `AWB-800001`) are answered directly from local SQLite without sending customer order records to external LLM APIs.

### Part C — Internal Order Support Dashboard
- **1,000 Synthetic Orders + Support Tickets**: Seeded idempotently (`is_synthetic = 1`) on first run.
- **Order Search**: Search by Customer Phone, Order ID, or AWB tracking number, sorted newest first.
- **Automated Support Flags**:
  1. Orders in `Shipped` status for more than 7 days without a delivery date.
  2. Customers with more than one `Open` support ticket.
- **CSV Import**: Validates required headers, status enums, numeric amounts, and skips duplicate `order_id` rows without corrupting existing data.
- **Editable Suggested Replies**: Generates grounded customer replies from actual SQLite records.

---

## 3. Technology Stack

- **Backend**: Python 3.12, Flask 3.1.3, SQLite (`sqlite3` with WAL mode), `python-dotenv`, `requests`
- **Frontend**: HTML5, CSS3 (CSS 3D transforms, glassmorphism, GPU-friendly animations), Vanilla JavaScript, Fetch API
- **Testing**: `pytest`

---

## 4. Project Structure

```text
Daily-Brew-Tech-Suite/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── .gitignore
├── setup.bat
├── run.bat
├── README.md
├── CLAUDE.md
├── AI_NOTES.md
├── data/
│   ├── products.json
│   ├── offers.json
│   ├── knowledge_base.json
│   └── evaluation_questions.json
├── database/
│   ├── database.py
│   ├── models.py
│   └── seed.py
├── services/
│   ├── ai_service.py
│   ├── cache_service.py
│   ├── evaluation_service.py
│   ├── fallback_service.py
│   ├── order_service.py
│   └── retrieval_service.py
│   └── store_service.py
├── routes/
│   ├── store_routes.py
│   ├── chat_routes.py
│   └── order_routes.py
├── templates/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── tests/
└── ai-logs/
```

---

## 5. Windows Installation & Setup

### One-Click Client Setup
1. Clone or download the repository.
2. Double-click `setup.bat` (or run `.\setup.bat` in PowerShell).
   - Verifies Python 3.10+.
   - Creates `venv`, installs `requirements.txt`, creates `.env` from `.env.example`, and seeds `database/daily_brew.db` if empty.
3. *(Optional)* Open `.env` and set `LLM_API_KEY`, `LLM_PROVIDER` (`openai`, `gemini`, or `anthropic`), and `LLM_MODEL`.
   - Leave `LLM_API_KEY=` blank to run Brew Buddy in 100% offline Rule-Based Mode.
4. Double-click `run.bat` (or run `.\run.bat`) and open `http://127.0.0.1:5000`.

### PowerShell Manual Commands
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -c "from database.seed import seed_database; print(seed_database())"
.\venv\Scripts\python.exe app.py
```

---

## 6. Running Tests

```powershell
.\venv\Scripts\python.exe -m pytest -v
```

All 18 automated tests (`test_store.py`, `test_chatbot.py`, `test_fallback.py`, `test_orders.py`) pass.

---

## 7. Evaluation Methodology & Actual Results

`services/evaluation_service.py` evaluates 15 standardized customer support questions (`data/evaluation_questions.json`) under two strategies:

- **Baseline**: Sends the entire knowledge base (`18` entries) as context to the LLM.
- **Optimized**: Performs intent detection + top-3 knowledge retrieval, skips LLM calls for high-confidence deterministic KB entries, caches repeated normalized queries, and falls back to rule-based retrieval when offline.

### Observed Results (Local Environment — No External API Key Configured)

| Strategy | Correct / 15 | Accuracy | Avg Latency | Input Tokens | Output Tokens | Est. Cost / 1,000 | Mode Used |
|---|---:|---:|---:|---:|---:|---|---|
| **Baseline** | 14 / 15 | 93.3% | 3.09 ms | unavailable (no LLM API key configured) | unavailable (no LLM API key configured) | unavailable (no active LLM API billing) | Rule-Based Fallback (15/15) |
| **Optimized** | 14 / 15 | 93.3% | 11.83 ms | unavailable (no LLM API key configured) | unavailable (no LLM API key configured) | unavailable (no active LLM API billing) | Rule-Based Fallback (15/15) |

> **Note**: Rule-based fallback is deterministic retrieval + keyword scoring, **not** an LLM. Live LLM token usage and billing cost require a valid `LLM_API_KEY` in `.env` and will be recorded automatically by `/api/chat/evaluate` when configured.

---

## 8. Scalability (1,000 to 100,000 Orders)

- **Database Indexes**: `orders` is indexed on `order_id`, `customer_phone`, `awb_number`, `order_date DESC`, and `order_status`; `support_tickets` is indexed on `(customer_phone, status)`.
- **Pagination**: `/api/orders` uses `LIMIT` / `OFFSET` pagination (`per_page=15`, max `100`) instead of loading all rows into memory or DOM.
- **SQLite Limits & PostgreSQL Migration**: SQLite with WAL mode handles 100,000+ read-heavy rows comfortably on a single node, but concurrent multi-worker writes will eventually hit SQLite file-locking limits. Migrating to PostgreSQL becomes appropriate when deploying multiple Gunicorn/uWSGI workers or exceeding ~50 concurrent write requests/second.

---

## 9. Security, Limitations & Future Improvements

- **Security**: Secrets loaded via `.env`, parameterized SQLite queries (`?` placeholders), server-side cart pricing, safe CSV validation with 5 MB upload cap, `HttpOnly` session cookies, and no stack traces exposed to clients.
- **Limitations**: Live LLM token/cost comparison requires a user-provided API key; cart checkout is a demonstration flow without a live payment gateway.
- **Future Improvements**: Add user authentication for the internal dashboard, PostgreSQL adapter option, and automated order status webhook updates.

---

## 10. Starter Artifacts & Bonus Design Notes

- **Starter Compatibility**: Includes `kb/kb-001.txt`–`kb-005.txt`, `baseline.py`, `eval/questions.txt`, `eval/expected.md`, exact Cold Brew 6-pack product specs (₹540 / MRP ₹600, 3 benefits, ingredients, serving instructions, 4 FAQs, reviews), and starter orders/tickets (`DB10231`–`DB10234`, `T501`–`T502`) seeded in SQLite.
- **Bonus — Multi-Country Expansion (Dubai / UAE)**: Parameterize `region` (`IN` vs `AE`) via a config map (`currency: AED`, `delivery_sla`, `locale_kb_path`, `rtl_dir`) so `store_service.py` and `retrieval_service.py` load region-specific `products.<region>.json` and `kb.<region>.json` (English + Arabic) without duplicating routes or templates.
- **Bonus — Safe Live Store Release**: Deploy JSON catalog/offer updates behind a preview query flag (`?preview_offer=1`) or staging branch, validate schema + `pytest` in CI, roll out via canary traffic, and keep instant rollback by reverting `data/offers.json` / `data/products.json` in Git.
