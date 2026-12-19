"""Core logic for the Movie Recommendation Assistant (AI-09).

Division of labour (per the assignment rules):
  * pandas  -> validation, filtering, shortlisting, counts, display numbers
  * Groq LLM -> mood-to-genre JSON, ranking, one-line reasons, "why you may like it"
Recommendations are only ever taken from the shortlisted CSV rows.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

import pandas as pd

MODEL_NAME = "llama-3.3-70b-versatile"
REQUIRED_COLUMNS = ["movie_id", "title", "language", "genres", "year", "rating", "plot"]
PROMPT_DIR = Path(__file__).parent / "prompts"
MAX_SHORTLIST = 15  # rows sent to the ranking prompt
TOP_N = 5
MIN_GOOD = 3

# Type of an LLM callable: (system_prompt, user_prompt) -> raw text (JSON string)
LLMFn = Callable[[str, str], str]


class LLMError(Exception):
    """Raised when the LLM call fails or returns unusable output."""


# --------------------------------------------------------------------------- #
# Data loading and validation (pandas only)
# --------------------------------------------------------------------------- #
def validate_catalogue(df: pd.DataFrame | None) -> tuple[pd.DataFrame | None, str | None]:
    """Return (clean_df, error_message). Exactly one of them is None."""
    if df is None or df.empty:
        return None, "The file is empty. Please upload a CSV with movie rows."
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return None, (
            "Wrong file: missing required column(s): " + ", ".join(missing)
            + ". Expected: " + ", ".join(REQUIRED_COLUMNS) + "."
        )
    df = df[REQUIRED_COLUMNS]
    for col in ("movie_id", "title", "language", "genres", "plot"):
        df[col] = df[col].fillna("").astype(str).str.strip()
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df = df[(df["title"] != "") & (df["movie_id"] != "")]
    df = df.drop_duplicates(subset="movie_id").reset_index(drop=True)
    if df.empty:
        return None, "No usable rows found (titles or IDs are blank)."
    df["genre_list"] = df["genres"].apply(lambda s: [g.strip() for g in s.split("|") if g.strip()])
    return df, None


def read_csv_safely(source) -> tuple[pd.DataFrame | None, str | None]:
    """Read a path or uploaded file and validate it."""
    try:
        raw = pd.read_csv(source)
    except pd.errors.EmptyDataError:
        return None, "The file is empty. Please upload a CSV with movie rows."
    except Exception as exc:  # unreadable / not a CSV
        return None, f"Could not read this file as a CSV ({type(exc).__name__}). Please upload a valid movies.csv."
    return validate_catalogue(raw)


def all_genres(df: pd.DataFrame) -> list[str]:
    return sorted({g for lst in df["genre_list"] for g in lst})


# --------------------------------------------------------------------------- #
# Prompts
# --------------------------------------------------------------------------- #
def load_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8").strip()


def parse_json(text: str) -> dict:
    """Parse model output as a JSON object; strip code fences if present."""
    if not text or not text.strip():
        raise LLMError("The AI returned an empty response.")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMError("The AI returned output that is not valid JSON.") from exc
    if not isinstance(data, dict):
        raise LLMError("The AI returned JSON in an unexpected shape.")
    return data


# --------------------------------------------------------------------------- #
# Step 1: mood -> genres (LLM, constrained to genres that exist in the CSV)
# --------------------------------------------------------------------------- #
def mood_to_genres(mood: str, genres_available: list[str], llm: LLMFn) -> list[str]:
    if not mood.strip():
        return []
    system = load_prompt("mood_to_genres.txt")
    user = json.dumps({"mood": mood.strip(), "allowed_genres": genres_available})
    data = parse_json(llm(system, user))
    raw = data.get("genres", [])
    if not isinstance(raw, list):
        raise LLMError("The AI returned the genres in an unexpected format.")
    allowed = {g.lower(): g for g in genres_available}
    # Keep only genres that really exist in the catalogue (guards against invented genres).
    return [allowed[str(g).strip().lower()] for g in raw if str(g).strip().lower() in allowed]


# --------------------------------------------------------------------------- #
# Step 2: favourites lookup + shortlist (pandas only)
# --------------------------------------------------------------------------- #
def match_favourites(df: pd.DataFrame, names: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Case-insensitive exact title match. Returns (matched_rows, unmatched_names)."""
    wanted = [n.strip() for n in names if n and n.strip()]
    lower_titles = df["title"].str.lower()
    matched_idx, unmatched = [], []
    for n in wanted:
        hit = df.index[lower_titles == n.lower()]
        if len(hit):
            matched_idx.append(hit[0])
        else:
            unmatched.append(n)
    return df.loc[matched_idx], unmatched


def build_shortlist(
    df: pd.DataFrame,
    mood_genres: list[str],
    fav_rows: pd.DataFrame,
    languages: list[str] | None = None,
    exclude_titles: list[str] | None = None,
    limit: int = MAX_SHORTLIST,
) -> pd.DataFrame:
    """Score by genre overlap (mood x2, favourites x1) plus a language bonus."""
    fav_genres = {g for lst in fav_rows["genre_list"] for g in lst} if len(fav_rows) else set()
    fav_langs = set(fav_rows["language"]) if len(fav_rows) else set()
    mood_set = set(mood_genres)

    out = df.copy()
    out["mood_overlap"] = out["genre_list"].apply(lambda g: len(mood_set & set(g)))
    out["fav_overlap"] = out["genre_list"].apply(lambda g: len(fav_genres & set(g)))
    out = out[(out["mood_overlap"] > 0) | (out["fav_overlap"] > 0)]

    if languages:
        out = out[out["language"].isin(languages)]
    # Never recommend the user's own favourites back to them, nor excluded/watched titles.
    skip = {t.lower() for t in (exclude_titles or [])} | {t.lower() for t in fav_rows["title"]}
    out = out[~out["title"].str.lower().isin(skip)]

    out["score"] = out["mood_overlap"] * 2 + out["fav_overlap"] + out["language"].isin(fav_langs).astype(int) * 0.5
    out = out.sort_values(["score", "rating", "year"], ascending=[False, False, False])
    return out.head(limit).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Step 3: rank + explain (LLM sees only shortlist rows and needed columns)
# --------------------------------------------------------------------------- #
def rank_and_explain(
    shortlist: pd.DataFrame, fav_rows: pd.DataFrame, mood: str, llm: LLMFn, top_n: int = TOP_N
) -> list[dict]:
    """Ask the LLM to rank; keep only IDs that are in the shortlist. Raises LLMError on bad output."""
    cols = ["movie_id", "title", "language", "genres", "year", "rating", "plot"]
    payload = {
        "mood": mood,
        "user_favourites": fav_rows[["title", "genres"]].to_dict("records"),
        "shortlist": shortlist[cols].to_dict("records"),
        "max_results": top_n,
    }
    data = parse_json(llm(load_prompt("rank_and_explain.txt"), json.dumps(payload, default=str)))
    items = data.get("recommendations")
    if not isinstance(items, list):
        raise LLMError("The AI response did not contain a 'recommendations' list.")

    valid_ids = set(shortlist["movie_id"])
    seen, clean = set(), []
    for it in items:
        if not isinstance(it, dict):
            continue
        mid = str(it.get("movie_id", "")).strip()
        if mid not in valid_ids or mid in seen:
            continue  # catalogue-only rule: drop anything not in the shortlist
        seen.add(mid)
        clean.append(
            {
                "movie_id": mid,
                "reason": str(it.get("reason", "")).strip(),
                "why_you_may_like_it": str(it.get("why_you_may_like_it", "")).strip(),
            }
        )
        if len(clean) == top_n:
            break
    if not clean:
        raise LLMError("None of the AI's picks matched the shortlisted catalogue rows.")
    return clean


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def recommend(
    df: pd.DataFrame,
    mood: str,
    favourites: list[str],
    llm: LLMFn,
    languages: list[str] | None = None,
    exclude_titles: list[str] | None = None,
) -> dict:
    """Run the full pipeline. Always returns a dict the UI can render:
    {cards: [...], notes: [...], errors: [...], shortlist_size: int, mood_genres: [...]}"""
    result = {"cards": [], "notes": [], "errors": [], "shortlist_size": 0, "mood_genres": []}

    fav_rows, unmatched = match_favourites(df, favourites)
    if unmatched:
        result["notes"].append(
            "Not in the catalogue (ignored for matching): " + ", ".join(unmatched) + "."
        )

    # 1) mood -> genres
    mood_genres: list[str] = []
    if mood.strip():
        try:
            mood_genres = mood_to_genres(mood, all_genres(df), llm)
        except LLMError as exc:
            result["errors"].append(f"Could not interpret the mood: {exc}")
        except Exception as exc:  # network / API / auth failures
            result["errors"].append(f"AI service problem while reading the mood: {exc}")
            return result
        if not mood_genres and not result["errors"]:
            result["notes"].append(
                f"I couldn't map the mood '{mood.strip()}' to any genre in this catalogue."
            )
    result["mood_genres"] = mood_genres

    if not mood_genres and fav_rows.empty:
        result["errors"].append(
            "Nothing to match on: give a mood I can map, or at least one favourite that exists in the catalogue."
        )
        return result

    # 2) shortlist (pandas)
    shortlist = build_shortlist(df, mood_genres, fav_rows, languages, exclude_titles)
    result["shortlist_size"] = len(shortlist)
    if shortlist.empty:
        result["errors"].append("No movies in the catalogue match these filters. Try fewer filters or a different mood.")
        return result

    # 3) rank + explain (LLM), with a plain-pandas fallback if the AI fails
    picks: list[dict]
    try:
        picks = rank_and_explain(shortlist, fav_rows, mood, llm)
    except LLMError as exc:
        result["errors"].append(f"AI ranking failed ({exc}) Showing the best pandas matches without AI explanations.")
        picks = [
            {"movie_id": r.movie_id, "reason": "", "why_you_may_like_it": ""}
            for r in shortlist.head(TOP_N).itertuples()
        ]
    except Exception as exc:
        result["errors"].append(f"AI service problem: {exc} Showing the best pandas matches without AI explanations.")
        picks = [
            {"movie_id": r.movie_id, "reason": "", "why_you_may_like_it": ""}
            for r in shortlist.head(TOP_N).itertuples()
        ]

    by_id = shortlist.set_index("movie_id")
    for p in picks:
        row = by_id.loc[p["movie_id"]]
        result["cards"].append(
            {
                "movie_id": p["movie_id"],
                "title": row["title"],
                "year": None if pd.isna(row["year"]) else int(row["year"]),
                "rating": None if pd.isna(row["rating"]) else float(row["rating"]),
                "language": row["language"],
                "genres": row["genres"],
                "reason": p["reason"],
                "why_you_may_like_it": p["why_you_may_like_it"],
            }
        )

    if len(result["cards"]) < MIN_GOOD:
        result["notes"].append(
            f"Only {len(result['cards'])} movie(s) in the catalogue match your filters, "
            "so that is all I'm showing rather than padding the list."
        )
    return result


# --------------------------------------------------------------------------- #
# Groq client (only place the LLM is called)
# --------------------------------------------------------------------------- #
def get_api_key() -> str | None:
    """Read GROQ_API_KEY from st.secrets first, then environment / .env. Never hardcoded."""
    try:
        import streamlit as st

        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY")


def make_groq_llm(api_key: str, model: str = MODEL_NAME) -> LLMFn:
    from groq import Groq  # imported lazily so tests run without the package

    client = Groq(api_key=api_key)

    def call(system: str, user: str) -> str:
        resp = client.chat.completions.create(
            model=model,
            temperature=0.3,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    return call
