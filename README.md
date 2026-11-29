# 🥗 Calzy — AI Calorie Tracker

> Calzy is an AI-powered calorie tracker for lazy people. Just snap a photo or describe your meal, and Calzy estimates calories and macros instantly so you can log food with minimal effort.

🌐 **Try it now:** [calorie-counter-app-theta.vercel.app](https://calorie-counter-app-theta.vercel.app)

---

## 🤔 Why Calzy?

Counting calories is boring. Manually searching for food, weighing portions, entering numbers — nobody wants to do that.

Calzy fixes this. Take a photo of your plate, and AI figures out the rest in seconds.

---

## ✨ What Can It Do?

- 📸 **Snap & Analyze** — Take a photo or pick one from your gallery. Calzy identifies the food and estimates calories and macros instantly
- ✍️ **Describe It** — No photo? Just type what you ate and Calzy does the math
- 💡 **Smart Hints** — Not sure AI will recognize your home-cooked dish? Add a quick hint like "dal makhani" to help it
- 📋 **Daily Log** — All your meals are saved and shown on your home screen with a running calorie total
- 📊 **Weekly Progress** — See your calorie history for the past 7 days, streaks, and averages
- 🗑️ **Easy Corrections** — Swipe left or tap a meal to delete it, with Undo if you change your mind
- ⚖️ **Portion Sizes** — Ate half, or seconds? Adjust the portion before adding it
- 🌙 **Dark Mode** — Follows your phone's light or dark setting
- ☁️ **Your Data, Everywhere** — Create an account and access your log from any device
- 💡 **Nutrition Tips** — Every meal comes with a short tip on how to make it healthier

---

## 📱 How To Use

1. **Sign up** with your email and password
2. **Set your goal** — enter your name and daily calorie target
3. **Tap "Snap"** from the bottom nav
4. **Take or choose a photo** of your meal (or just describe it in text)
5. **Hit "Analyze with AI"** — get calories + macros in seconds
6. **Tap "Add to Today's Log"** to save it
7. **Check your progress** anytime from the Progress tab

---

## 🍽️ Works Great For

- Home-cooked meals
- Restaurant food
- Packaged food (just snap the nutrition label!)
- Any meal you can photograph or describe

---

## 🛠️ For Developers

### Architecture

```
Browser (React SPA, frontend/)
   │  Supabase Auth only: sign in / sign up / session
   │  fetch /api/v1/*  with  Authorization: Bearer <Supabase access token>
   ▼
FastAPI (Vercel Python function: api/index.py → backend/)
   ├── verifies the token against Supabase's signing keys (JWKS)
   ├── reads/writes Supabase (PostgREST) with the user's own token → row-level security applies
   └── calls Claude for meal analysis (API key stays on the server)
```

Both run in one Vercel project: `vercel.json` builds `frontend/` into `frontend/dist`, routes `/api/health` and `/api/v1/*` to FastAPI, and sends every other path to the single-page app.

| Path | What |
|---|---|
| `backend/` | FastAPI app: `auth.py` (token check), `db.py` (Supabase as the user), `routers/`, `services/` (Claude, stats), `tests/` |
| `api/index.py` | Vercel entry point (`from backend.main import app`) |
| `frontend/src/` | React app: `pages/`, `components/`, `hooks/data.ts` (TanStack Query), `lib/api.ts` (typed client), `styles/app.css` (design tokens, light + dark) |

### Environment variables

| Variable | Used by | Notes |
|---|---|---|
| `SUPABASE_URL` | backend + frontend build | Public |
| `SUPABASE_ANON_KEY` | backend + frontend build | Public (protected by RLS). The frontend build fails if either is missing |
| `ANTHROPIC_API_KEY` | backend | Secret |
| `ANTHROPIC_MODEL` | backend | Optional, default `claude-sonnet-5` |
| `SUPABASE_JWT_SECRET` | backend | Only if the Supabase project still signs tokens with the legacy HS256 secret |
| `DAILY_SCAN_LIMIT` | backend | Optional, default `3`: AI scans per user per UTC day. `0` turns the limit off |

### Database migrations

SQL for the Supabase project lives in `supabase/migrations/`. Run each file once in Supabase → SQL Editor (they are safe to re-run).

- `20261122_scan_usage.sql`: the daily AI scan counter. Until it has run, the API logs a warning and does not enforce the limit.
- `20261129_profile_diet.sql`: the Veg / Eggetarian / Non-veg food preference. Until it has run, profiles still save, but without the preference.

### Run locally

There are two ways to run Calzy on your machine:

| | Option A: Demo mode | Option B: Full app |
|---|---|---|
| Needs keys | No | Supabase + Anthropic |
| Login | Fake | Your real account |
| AI scans | Always return the same sample thali | Real Claude analysis (costs money) |
| Data | In the browser, lost on reload | Real Supabase database |
| Good for | Screens, layout, flows | Testing AI accuracy end to end |

#### Prerequisites

- **Python 3.12+**: `python3 --version`
- **Node.js 20+**: `node --version`
- **Git**, and a clone of this repo

#### Option A: Demo mode (no keys, about a minute)

```bash
cd frontend
npm install
SUPABASE_URL=https://placeholder.supabase.co SUPABASE_ANON_KEY=placeholder npm run dev
```

Then open:

- http://localhost:5173/?demo: a normal day with meals
- http://localhost:5173/?demo=new: onboarding and setup
- http://localhost:5173/?demo=empty: a day with nothing logged
- http://localhost:5173/?nodemo: turn demo mode off again

Demo mode only exists in development builds; it is never shipped to production.

#### Option B: Full app with real AI and database

**1. Install dependencies** (once)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cd frontend && npm install && cd ..
```

**2. Create `.env`** in the repo root

```bash
cp .env.example .env
```

Fill in three values:

| Variable | Where to find it |
|---|---|
| `SUPABASE_URL` | Supabase dashboard → your project → **Connect**, or Project Settings → API. Looks like `https://<project-ref>.supabase.co` |
| `SUPABASE_ANON_KEY` | Supabase → Project Settings (⚙️) → **API Keys** → **Publishable key** (`sb_publishable_…`). The legacy **anon** key (`eyJ…`, under the *Legacy API keys* tab) also works |
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) → API Keys |

- Paste the bare value with no quotes, e.g. `SUPABASE_ANON_KEY=sb_publishable_abc123`.
- **Never** use the `service_role` or `sb_secret_…` key here: it bypasses all database security.
- `.env` is gitignored, so it will not be committed.
- Supabase and Vercel are separate dashboards. The key is in **Supabase**, not in Vercel's project settings (Vercel only holds a copy, under Environments → Production → Environment Variables).
- If Supabase shows the project as **Paused** (free tier), click **Restore** first.

**3. Start the backend** (terminal 1)

```bash
.venv/bin/uvicorn backend.main:app --reload --port 8000
```

Check it: http://localhost:8000/api/health should show `{"status":"ok"}`. Interactive API docs are at http://localhost:8000/api/v1/docs.

**4. Start the frontend** (terminal 2)

```bash
cd frontend
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` requests to the backend on port 8000.

**5. Sign in** with your Calzy account.
If you create a new account locally, add `http://localhost:5173` under Supabase → Authentication → URL Configuration → **Redirect URLs**, otherwise the confirmation email sends you to the production site.

**6. Run any new migrations** in `supabase/migrations/` (see [Database migrations](#database-migrations)).

> ⚠️ **Local runs use the same Supabase project as production.** Meals you log locally appear in your real account, and every AI scan counts toward the daily limit (3 by default). Add `DAILY_SCAN_LIMIT=0` to `.env` and restart the backend to turn the limit off while testing. Each real scan costs roughly ₹1 in Claude usage.

#### Test on your phone

With your phone on the same Wi-Fi as your computer:

```bash
cd frontend
npm run dev -- --host
```

Open the `Network:` address it prints (e.g. `http://192.168.1.20:5173`) on your phone. This is the best way to test real meal photos from the camera.

#### Troubleshooting

| Problem | Fix |
|---|---|
| Build fails with *SUPABASE_URL and SUPABASE_ANON_KEY must be set* | `.env` is missing or not in the repo root |
| Every API call returns 500 *Illegal header value* | The key in `.env` has quotes or extra text around it; keep only the key |
| Sign-in fails or the page can't reach Supabase | The Supabase project is paused; restore it in the dashboard |
| *Analysis failed* on every scan | Check `ANTHROPIC_API_KEY`, and `ANTHROPIC_MODEL` if you set it |
| *You've used all 3 AI scans* | Set `DAILY_SCAN_LIMIT=0` in `.env` and restart the backend |
| Food preference doesn't save | Run `supabase/migrations/20261129_profile_diet.sql` |
| Changes to `.env` have no effect | Restart both the backend and `npm run dev` |

#### After changing backend schemas

```bash
cd frontend && npm run gen:api   # regenerates the typed API client
```

### Tests

```bash
.venv/bin/pytest backend/tests       # backend; Supabase and Anthropic are mocked, no keys needed
cd frontend && npm run build         # typecheck + production build (needs .env)
```

#### Indian food accuracy check

Runs common Indian dishes through the real AI and reports how close each estimate is to a reference value. Needs `ANTHROPIC_API_KEY`; costs about $0.30 per full run.

```bash
.venv/bin/python -m scripts.eval_indian_food              # all dishes
.venv/bin/python -m scripts.eval_indian_food poha         # only matching dishes
.venv/bin/python -m scripts.eval_indian_food --verified   # only dishes with a checked source
```

The dishes and reference calories are in [`scripts/eval_dishes.csv`](scripts/eval_dishes.csv), one row per dish:

| Column | Meaning |
|---|---|
| `key` | Short id, also the photo name: `scripts/eval_photos/<key>.jpg` |
| `description` | What a user would type (Hindi or Hinglish is fine) |
| `ref_kcal` | Reference calories for the whole portion |
| `grams` | Portion weight, if weighed or calculated (optional) |
| `source` | `estimate`, `ifct`, `label`, `weighed` or `dietitian` |
| `notes` | Recipe, IFCT codes, brand, etc. (optional) |

All rows start as `estimate`: rough typical figures that have not been checked. Replace them one at a time from IFCT 2017 (a recipe calculation), a printed label, a weighed meal or a dietitian, and change `source`. The report shows accuracy for verified rows separately; quote only that figure. `pytest backend/tests` checks that the CSV is valid.

### Deploy

Every push to a branch gets a Vercel preview; merging into `master` deploys production. To roll back, use **Promote to Production** on an earlier deployment in Vercel, or revert the merge commit.

---

## 📄 License

MIT
