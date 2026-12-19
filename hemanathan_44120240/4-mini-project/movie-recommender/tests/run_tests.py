"""Offline test runner. Uses a FAKE LLM, so it checks the code paths and guard rails
(catalogue-only, validation, no-match handling, error handling), NOT the quality of
real Groq answers. Writes test-log.md.  Run:  python tests/run_tests.py
"""
import io
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import recommender as rec  # noqa: E402

df, err = rec.read_csv_safely(ROOT / "data" / "movies.csv")
assert err is None, err
GEN = rec.all_genres(df)


def fake_llm_factory(mood_map=None, rank_mode="good", spy=None):
    """mood_map: mood text -> genre list. rank_mode: good | outside | badjson | api_error | mixed"""
    mood_map = mood_map or {}

    def llm(system, user):
        payload = json.loads(user)
        if spy is not None:
            spy.append(payload)
        if "allowed_genres" in payload:  # mood prompt
            if rank_mode == "api_error_mood":
                raise ConnectionError("simulated Groq outage")
            return json.dumps({"genres": mood_map.get(payload["mood"].lower(), [])})
        ids = [r["movie_id"] for r in payload["shortlist"]]
        if rank_mode == "api_error":
            raise ConnectionError("simulated Groq outage")
        if rank_mode == "badjson":
            return "Sure! Here are some movies you may like."
        if rank_mode == "outside":
            return json.dumps({"recommendations": [{"movie_id": "INVENTED_1", "reason": "x", "why_you_may_like_it": "y"}]})
        if rank_mode == "mixed":
            recs = [{"movie_id": "INVENTED_1", "reason": "x", "why_you_may_like_it": "y"}] + [
                {"movie_id": i, "reason": "fits", "why_you_may_like_it": "similar"} for i in ids[:2]
            ]
            return json.dumps({"recommendations": recs})
        n = payload["max_results"]
        return json.dumps({"recommendations": [{"movie_id": i, "reason": "fits the mood", "why_you_may_like_it": "similar genre"} for i in ids[:n]]})

    return llm


MOODS = {"feel-good": ["Comedy", "Family"], "thrilling": ["Thriller", "Action"], "romantic": ["Romance"], "spooky": ["Horror"]}
results = []


def record(n, name, expected, ok, detail=""):
    results.append((n, name, expected, "PASS" if ok else "FAIL", detail))


# 1 normal run
fav = df[df.genre_list.apply(lambda g: "Comedy" in g)].title.iloc[0]
out = rec.recommend(df, "feel-good", [fav], fake_llm_factory(MOODS))
ok = len(out["cards"]) == 5 and set(c["title"] for c in out["cards"]) <= set(df.title) and fav not in [c["title"] for c in out["cards"]]
record(1, "Normal: mood + 1 catalogue favourite", "5 cards, all from CSV, favourite not repeated", ok, f"{len(out['cards'])} cards")

# 2 favourite not in catalogue
out = rec.recommend(df, "thrilling", ["Totally Fake Movie 9000"], fake_llm_factory(MOODS))
ok = any("Totally Fake Movie 9000" in n for n in out["notes"]) and len(out["cards"]) >= 3
record(2, "Edge: favourite not in catalogue", "Noted as not found; mood still gives picks", ok, str(out["notes"]))

# 3 unusual mood word, no favourites
out = rec.recommend(df, "zzyzx-ish", [], fake_llm_factory(MOODS))
ok = out["cards"] == [] and len(out["errors"]) >= 1
record(3, "Edge: unusual mood word, no favourites", "No cards, clear message, nothing invented", ok, str(out["errors"]))

# 4 unusual mood word but valid favourite
out = rec.recommend(df, "zzyzx-ish", [fav], fake_llm_factory(MOODS))
ok = any("couldn't map" in n for n in out["notes"]) and len(out["cards"]) >= 1
record(4, "Edge: unusual mood + valid favourite", "Mood flagged as unmapped; favourite-based picks shown", ok, str(out["notes"]))

# 5 LLM invents a title / id
out = rec.recommend(df, "spooky", [], fake_llm_factory(MOODS, "outside"))
ok = all(c["title"] in set(df.title) for c in out["cards"]) and len(out["errors"]) >= 1
record(5, "AI rule: LLM returns an id outside the shortlist", "Invented id dropped; fallback to pandas picks with warning", ok, f"{len(out['cards'])} cards, errors={len(out['errors'])}")

# 6 mixed valid + invented
out = rec.recommend(df, "feel-good", [], fake_llm_factory(MOODS, "mixed"))
ok = len(out["cards"]) == 2 and all(c["movie_id"].startswith("M") for c in out["cards"])
record(6, "AI rule: mix of valid and invented ids", "Only the 2 valid picks kept", ok, f"{len(out['cards'])} cards")

# 7 invalid JSON
out = rec.recommend(df, "feel-good", [], fake_llm_factory(MOODS, "badjson"))
ok = len(out["errors"]) >= 1 and len(out["cards"]) >= 1
record(7, "Invalid AI output (not JSON)", "Warning shown; pandas fallback cards", ok, str(out["errors"][:1]))

# 8 API error
out = rec.recommend(df, "feel-good", [], fake_llm_factory(MOODS, "api_error"))
ok = len(out["errors"]) >= 1 and len(out["cards"]) >= 1
record(8, "Groq API error while ranking", "Warning shown; app does not crash", ok, str(out["errors"][:1]))

# 9 API error at the mood step
out = rec.recommend(df, "feel-good", [], fake_llm_factory(MOODS, "api_error_mood"))
ok = out["cards"] == [] and len(out["errors"]) == 1
record(9, "Groq API error while reading the mood", "Clear error, no crash", ok, str(out["errors"]))

# 10 wrong columns
bad, e = rec.validate_catalogue(pd.DataFrame({"name": ["a"], "score": [1]}))
record(10, "Wrong CSV (missing columns)", "Clear error naming missing columns", bad is None and "missing" in e, e or "")

# 11 empty file
bad, e = rec.read_csv_safely(io.StringIO(""))
record(11, "Empty CSV", "Clear 'file is empty' error", bad is None and "empty" in e.lower(), e or "")

# 12 header-only CSV
bad, e = rec.read_csv_safely(io.StringIO(",".join(rec.REQUIRED_COLUMNS) + "\n"))
record(12, "CSV with header only", "Clear 'file is empty' error", bad is None and "empty" in e.lower(), e or "")

# 13 exclude watched
base = rec.recommend(df, "thrilling", [], fake_llm_factory(MOODS))
watched = [c["title"] for c in base["cards"][:2]]
out = rec.recommend(df, "thrilling", [], fake_llm_factory(MOODS), exclude_titles=watched)
ok = not set(watched) & {c["title"] for c in out["cards"]} and len(out["cards"]) >= 1
record(13, "Exclude already-watched titles", "Watched titles never appear", ok, f"excluded {watched}")

# 14 fewer than 3 matches -> say so, do not pad
one = df[df.genre_list.apply(lambda g: "Horror" in g)].head(2)
tiny, _ = rec.validate_catalogue(one)
out = rec.recommend(tiny, "spooky", [], fake_llm_factory(MOODS))
ok = len(out["cards"]) == 2 and any("Only 2" in n for n in out["notes"])
record(14, "Fewer than 3 matches", "Shows 2 cards and says so honestly", ok, str(out["notes"]))

# 15 language filter producing no results
out = rec.recommend(df, "romantic", [], fake_llm_factory(MOODS), languages=["Korean"])
korean_romance = df[(df.language == "Korean") & df.genre_list.apply(lambda g: "Romance" in g)]
ok = (len(out["cards"]) == len(korean_romance)) or (len(korean_romance) == 0 and out["cards"] == [] and out["errors"])
record(15, "Language filter with few/zero matches", "Count equals pandas truth; no padding", ok, f"cards={len(out['cards'])}, pandas says {len(korean_romance)}")

# 16 prompt hygiene: never the whole CSV, only needed columns
spy = []
rec.recommend(df, "feel-good", [fav], fake_llm_factory(MOODS, spy=spy))
rank_payload = [p for p in spy if "shortlist" in p][0]
ok = len(rank_payload["shortlist"]) <= rec.MAX_SHORTLIST < len(df) and set(rank_payload["shortlist"][0]) <= set(rec.REQUIRED_COLUMNS)
record(16, "Prompt size: only shortlist rows/columns sent", f"<= {rec.MAX_SHORTLIST} rows of {len(df)}, no extra columns", ok, f"{len(rank_payload['shortlist'])} rows sent")

# 17 genre consistency of top 5 (pandas check)
out = rec.recommend(df, "thrilling", [], fake_llm_factory(MOODS))
want = set(MOODS["thrilling"])
cons = [bool(want & set(c["genres"].split("|"))) for c in out["cards"]]
record(17, "Genre consistency of 5 picks (mood=thrilling)", "All 5 share a Thriller/Action genre", len(cons) == 5 and all(cons), f"{sum(cons)}/{len(cons)} consistent")

# 18 numbers shown come from pandas, not the LLM
out = rec.recommend(df, "feel-good", [], fake_llm_factory(MOODS))
c = out["cards"][0]
row = df[df.movie_id == c["movie_id"]].iloc[0]
record(18, "Year/rating on cards come from the CSV", "Card year & rating equal CSV values", c["year"] == int(row.year) and c["rating"] == float(row.rating), f"{c['title']}")

# ---------------- write the log ---------------- #
passed = sum(1 for r in results if r[3] == "PASS")
lines = [
    "# Test log (offline, fake LLM)", "",
    "These tests use a **fake LLM**, so they verify the code paths and guard rails (catalogue-only rule, validation, no-match handling, error handling). "
    "They do **not** measure the quality of real Groq answers. See the live-test section below.", "",
    f"**Result: {passed}/{len(results)} passed.**", "",
    "| # | Test | Expected | Result | Detail |", "|---|------|----------|--------|--------|",
]
for n, name, exp, res, det in results:
    lines.append(f"| {n} | {name} | {exp} | {res} | {str(det).replace('|', '/')[:120]} |")
lines += [
    "", "## Live Groq tests (to be run by the student with a real key)", "",
    "Not run yet. Run each input in the deployed app, then fill in PASS/FAIL honestly.", "",
    "| # | Mood | Favourites | Expected | Result |", "|---|------|-----------|----------|--------|",
    "| L1 | feel-good | one comedy title from the CSV | Comedy/Family picks, all in CSV | TODO |",
    "| L2 | thrilling | one thriller title | Thriller/Action/Crime picks | TODO |",
    "| L3 | romantic | two romance titles | Romance-led picks, favourites not repeated | TODO |",
    "| L4 | spooky | none | Horror picks, or honest 'fewer than 3' note | TODO |",
    "| L5 | nostalgic | one drama title | Sensible genres only from the CSV | TODO |",
    "| L6 | feel-good | a real-world film that is NOT in the CSV | 'Not in the catalogue' note; mood picks still shown | TODO |",
    "| L7 | 'zzyzx' (unusual word) | none | Clear 'could not map mood' message | TODO |",
    "| L8 | 'hangry' (unusual but meaningful word) | none | Either sensible mapping or honest no-match | TODO |",
    "| L9 | adventurous, language = Malayalam | one adventure title | Only Malayalam titles | TODO |",
    "| L10 | thrilling, with 2 titles marked already watched | one thriller title | Watched titles absent | TODO |",
    "", "## One prompt change and re-test", "",
    "- Planned change (edit `prompts/mood_to_genres.txt`): add 2-3 example mood-to-genre mappings so unusual words map more consistently.",
    "- Re-run L5, L7, L8 before and after the change and record what happened below. Report honestly even if it did not help.",
    "- Before: TODO",
    "- After: TODO",
    "- Verdict: TODO",
]
(ROOT / "test-log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
sys.exit(0 if passed == len(results) else 1)
