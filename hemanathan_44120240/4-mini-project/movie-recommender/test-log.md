# Test log (offline, fake LLM)

These tests use a **fake LLM**, so they verify the code paths and guard rails (catalogue-only rule, validation, no-match handling, error handling). They do **not** measure the quality of real Groq answers. See the live-test section below.

**Result: 18/18 passed.**

| # | Test | Expected | Result | Detail |
|---|------|----------|--------|--------|
| 1 | Normal: mood + 1 catalogue favourite | 5 cards, all from CSV, favourite not repeated | PASS | 5 cards |
| 2 | Edge: favourite not in catalogue | Noted as not found; mood still gives picks | PASS | ['Not in the catalogue (ignored for matching): Totally Fake Movie 9000.'] |
| 3 | Edge: unusual mood word, no favourites | No cards, clear message, nothing invented | PASS | ['Nothing to match on: give a mood I can map, or at least one favourite that exists in the catalogue.'] |
| 4 | Edge: unusual mood + valid favourite | Mood flagged as unmapped; favourite-based picks shown | PASS | ["I couldn't map the mood 'zzyzx-ish' to any genre in this catalogue."] |
| 5 | AI rule: LLM returns an id outside the shortlist | Invented id dropped; fallback to pandas picks with warning | PASS | 5 cards, errors=1 |
| 6 | AI rule: mix of valid and invented ids | Only the 2 valid picks kept | PASS | 2 cards |
| 7 | Invalid AI output (not JSON) | Warning shown; pandas fallback cards | PASS | ['AI ranking failed (The AI returned output that is not valid JSON.) Showing the best pandas matches without AI explanat |
| 8 | Groq API error while ranking | Warning shown; app does not crash | PASS | ['AI service problem: simulated Groq outage Showing the best pandas matches without AI explanations.'] |
| 9 | Groq API error while reading the mood | Clear error, no crash | PASS | ['AI service problem while reading the mood: simulated Groq outage'] |
| 10 | Wrong CSV (missing columns) | Clear error naming missing columns | PASS | Wrong file: missing required column(s): movie_id, title, language, genres, year, rating, plot. Expected: movie_id, title |
| 11 | Empty CSV | Clear 'file is empty' error | PASS | The file is empty. Please upload a CSV with movie rows. |
| 12 | CSV with header only | Clear 'file is empty' error | PASS | The file is empty. Please upload a CSV with movie rows. |
| 13 | Exclude already-watched titles | Watched titles never appear | PASS | excluded ['Thunder Outlaw', 'Furious Siege'] |
| 14 | Fewer than 3 matches | Shows 2 cards and says so honestly | PASS | ["Only 2 movie(s) in the catalogue match your filters, so that is all I'm showing rather than padding the list."] |
| 15 | Language filter with few/zero matches | Count equals pandas truth; no padding | PASS | cards=0, pandas says 0 |
| 16 | Prompt size: only shortlist rows/columns sent | <= 15 rows of 166, no extra columns | PASS | 15 rows sent |
| 17 | Genre consistency of 5 picks (mood=thrilling) | All 5 share a Thriller/Action genre | PASS | 5/5 consistent |
| 18 | Year/rating on cards come from the CSV | Card year & rating equal CSV values | PASS | Bright Kite |

## Live Groq tests (to be run by the student with a real key)

Not run yet. Run each input in the deployed app, then fill in PASS/FAIL honestly.

| # | Mood | Favourites | Expected | Result |
|---|------|-----------|----------|--------|
| L1 | feel-good | one comedy title from the CSV | Comedy/Family picks, all in CSV | TODO |
| L2 | thrilling | one thriller title | Thriller/Action/Crime picks | TODO |
| L3 | romantic | two romance titles | Romance-led picks, favourites not repeated | TODO |
| L4 | spooky | none | Horror picks, or honest 'fewer than 3' note | TODO |
| L5 | nostalgic | one drama title | Sensible genres only from the CSV | TODO |
| L6 | feel-good | a real-world film that is NOT in the CSV | 'Not in the catalogue' note; mood picks still shown | TODO |
| L7 | 'zzyzx' (unusual word) | none | Clear 'could not map mood' message | TODO |
| L8 | 'hangry' (unusual but meaningful word) | none | Either sensible mapping or honest no-match | TODO |
| L9 | adventurous, language = Malayalam | one adventure title | Only Malayalam titles | TODO |
| L10 | thrilling, with 2 titles marked already watched | one thriller title | Watched titles absent | TODO |

## One prompt change and re-test

- Planned change (edit `prompts/mood_to_genres.txt`): add 2-3 example mood-to-genre mappings so unusual words map more consistently.
- Re-run L5, L7, L8 before and after the change and record what happened below. Report honestly even if it did not help.
- Before: TODO
- After: TODO
- Verdict: TODO
