# FlyRank Capstone — AI Image Understanding & Content Matching Engine

A matching engine that understands what a blog post is about, finds the
right photo among **61 animal images**, and — just as importantly — says so
clearly when it isn't confident. A post about red foxes gets the fox
photo, never the wolf, and the system treats that decision as a reasoned
judgment, not a guess.

## Why it exists — the mismatch guard

The core of this project isn't "finding a good match" — it's **refusing a
wrong one**. Even when the image-similarity score is high, if the animal
the post is actually about doesn't match the animal in the candidate
image, the system rejects it and explains why in plain language:

```
Post: "The behavior of red foxes"
Candidate: a gray wolf image
Result: REJECTED
Reason: "Animal category mismatch: Expected 'fox', but image contains 'wolf'"
```

The guard operates in three layers:
1. **Vision confidence threshold** — reject if the model's own confidence
   is too low.
2. **Similarity threshold** — reject if the embedding similarity is too low.
3. **Category / title-content consistency** — reject if the post's subject
   doesn't match the image's category; and even reject when the **post's
   own title contradicts its own content** (e.g. the title says "Wolves"
   but the body is entirely about foxes). This last check goes beyond the
   original capstone spec — I added it as an extra safety layer.

## Architecture

```
data/images/{category}/*.jpg
        │
        ▼
┌─────────────────────┐     ┌──────────────────────┐
│  Vision Model         │────▶│ image_metadata (DB)   │
│  (Ollama / moondream) │     │ subject, category,    │
│  schema-validated JSON │     │ attributes, caption,  │
│  output                │     │ confidence, embedding │
└─────────────────────┘     └──────────────────────┘
                                       ▲
data/posts/sample_posts.json          │
        │                              │ embed(caption)
        ▼                              │
┌─────────────────────┐               │
│  posts (DB)           │               │
└─────────────────────┘               │
        │ embed(title+content)         │
        ▼                              │
┌───────────────────────────────────────────────┐
│  GET /posts/{id}/images                        │
│    1) cosine similarity (post_vector × image)  │
│    2) Mismatch Guard (confidence + threshold +  │
│       category / title-content consistency)     │
│    3) persist as a "suggestion" in the DB        │
│       ├─ if matched → ranked, explained          │
│       └─ if not → "no confident match" + reason  │
└───────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────┐
│  Review API                              │
│  POST /review/approve · /review/reject   │
│  GET  /review · /review/{id}             │
│  (idempotent — repeating the same action  │
│   does not create a duplicate side effect) │
└─────────────────────────────────────────┘
```

## Setup and running

```bash
# 1) Install dependencies
pip install -r requirements.txt

# 2) Copy the env template (defaults work as-is for the local Ollama path)
cp .env.example .env

# 3) Make sure Ollama is running and pull the required models
ollama pull moondream
ollama pull nomic-embed-text

# 4) Process the images (vision + embedding, batch job, with retries)
python -m app.workers.main

# 5) Load the posts into the database
python -m app.workers.seed_posts

# 6) Start the API
uvicorn app.main:app --reload
```

Then open `http://localhost:8000/docs` to try every endpoint from the
browser.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/posts/{post_id}/images` | Finds the best-matching image(s) for a post, persists the result as a suggestion |
| POST | `/review/approve` | Approves a suggestion (idempotent) |
| POST | `/review/reject` | Rejects a suggestion (idempotent) |
| GET | `/review` | Lists the review queue (filterable with `?status=`) |
| GET | `/review/{suggestion_id}` | Shows a single suggestion's detail, including the rejection reason if any |

## Testing and evaluation

```bash
pytest -v              # guard, review API, and matching-accuracy tests
python tests/eval.py    # top-1 precision measurement
```

`pytest -v` works directly (no `python -m pytest` needed) thanks to the
`pytest.ini` (`pythonpath = .`) at the project root — see `BUILDLOG.md`
for why that was needed. It collects 3 real, assertion-based tests
(`tests/test_guard.py` x2, `tests/test_eval.py` x1). The root-level
`manual_check_matching.py` / `manual_check_vision.py` are separate,
manual inspection scripts (no assertions) — run them directly with
`python manual_check_matching.py`, they're intentionally not picked up
by pytest.

**Top-1 Precision: 100% (15/15)** — measured on a 15-post labeled eval
set, with the real Ollama models (moondream + nomic-embed-text) against
the real 61-image corpus (see `tests/eval.py` output and `EVIDENCE.md`).

The eval set covers:
- 12 "normal" posts (an easy + a trap variant for each animal category)
- `mismatch_test_trap` — a title/content contradiction; the guard is
  expected to reject it
- `wolf_trap` — same idea, a different title/content contradiction
- `leopard_no_match` — a category with zero corpus coverage, exercising
  the "no confident match" path

## Limitations (an honest summary)

- **Closed category list**: the guard's category detection relies on a
  fixed dictionary, `ANIMAL_MAPPING` (coyote/fox/wolf/dog/bear/deer/
  leopard). Adding a new species requires a code change — this is a
  rule-based safety layer, not a fully open-vocabulary semantic solution.
- **Cost tracking is a fixed $0**: since Ollama runs locally, `cost_usd`
  in `ai_cost_logs` is always `0.0`. Real pricing would need to be added
  if this were switched to Gemini Flash.
- **A single vision model + a single embedding model**: as the brief
  allows, no model comparison was done (that's a stretch goal, not core).
- **`is_uncertain` threshold was set empirically**: `0.6` was too lenient
  for this vision model (moondream) on this corpus — nothing ever
  triggered it. The threshold was raised to `0.81`, which correctly flags
  the lower quartile of the corpus's real confidence distribution (5 out
  of 61 images). Details in `EVIDENCE.md`.
- **The `caption` field comes back empty** (`""`) in the API response —
  the real caption is stored in the DB but isn't being carried through to
  the `/posts/{id}/images` response. Doesn't affect guard or matching
  logic; a cosmetic gap worth fixing later.
- **15 posts is a small eval set**; the precision number is a rough
  signal at this scale, not statistically strong.

## AI usage

AI-assisted debugging and code review (Claude) was used throughout this
project's development. Details in `BUILDLOG.md`.

---

## Author

**Tuğba Çağla Eren**  
- **LinkedIn:** [linkedin.com/in/cagla-eren](https://www.linkedin.com/in/cagla-eren/)  
- **GitHub:** [github.com/caglaeren](https://github.com/caglaeren)