"""Movie Recommendation Assistant - Streamlit UI (AI-09)."""
import html
from pathlib import Path

import pandas as pd
import streamlit as st

import recommender as rec

SAMPLE_CSV = Path(__file__).parent / "data" / "movies.csv"

# Poster-style gradient per primary genre (purely cosmetic)
GRADIENTS = {
    "Comedy": ("#f6d365", "#fda085"), "Drama": ("#667eea", "#764ba2"), "Romance": ("#ff9a9e", "#fecfef"),
    "Thriller": ("#434343", "#000000"), "Action": ("#f12711", "#f5af19"), "Sci-Fi": ("#0f2027", "#2c5364"),
    "Horror": ("#232526", "#414345"), "Family": ("#84fab0", "#8fd3f4"), "Adventure": ("#11998e", "#38ef7d"),
    "Mystery": ("#41295a", "#2f0743"), "Fantasy": ("#8e2de2", "#4a00e0"), "Crime": ("#373b44", "#4286f4"),
    "Animation": ("#fbc2eb", "#a6c1ee"), "Musical": ("#ff6a88", "#ff99ac"), "Biography": ("#a18cd1", "#fbc2fe"),
}

st.set_page_config(page_title="Movie Recommendation Assistant", page_icon="🎬", layout="wide")
st.title("🎬 Movie Recommendation Assistant")
st.caption("Tell me your mood and a few favourites. Picks come only from the catalogue you load.")


@st.cache_data(show_spinner=False)
def load_sample():
    return rec.read_csv_safely(SAMPLE_CSV)


def render_card(c: dict) -> str:
    primary = c["genres"].split("|")[0] if c["genres"] else ""
    g1, g2 = GRADIENTS.get(primary, ("#667eea", "#764ba2"))
    e = html.escape
    rating = f"{c['rating']:.1f}/10" if c["rating"] is not None else "n/a"
    year = c["year"] if c["year"] is not None else "n/a"
    reason = f"<p style='margin:6px 0'><b>Why:</b> {e(c['reason'])}</p>" if c["reason"] else ""
    why = f"<p style='margin:6px 0'><b>Why you may like it:</b> {e(c['why_you_may_like_it'])}</p>" if c["why_you_may_like_it"] else ""
    return f"""
    <div style="display:flex;gap:16px;margin-bottom:14px;border:1px solid #8884;border-radius:12px;overflow:hidden">
      <div style="min-width:150px;padding:16px;color:#fff;background:linear-gradient({g1},{g2});
                  display:flex;flex-direction:column;justify-content:flex-end">
        <div style="font-size:1.15rem;font-weight:700;line-height:1.2;text-shadow:0 1px 3px #0008">{e(c['title'])}</div>
        <div style="margin-top:6px;font-size:.9rem;text-shadow:0 1px 3px #0008">{year} &middot; &#9733; {rating}</div>
      </div>
      <div style="padding:12px 16px">
        <div style="opacity:.7;font-size:.85rem">{e(c['language'])} &middot; {e(c['genres'].replace('|', ' / '))}</div>
        {reason}{why}
      </div>
    </div>"""


# ----------------------------- Sidebar: data ------------------------------- #
with st.sidebar:
    st.header("1. Catalogue")
    uploaded = st.file_uploader("Upload movies.csv", type=["csv"])
    use_sample = st.checkbox("Use the bundled sample CSV when nothing is uploaded", value=True)

df, err = None, None
if uploaded is not None:
    df, err = rec.read_csv_safely(uploaded)
elif use_sample and SAMPLE_CSV.exists():
    df, err = load_sample()
else:
    err = "Upload a movies.csv file to begin."

if err:
    st.error(err)
    st.stop()

st.subheader("Catalogue preview")
st.caption(f"{len(df)} movies loaded | {df['language'].nunique()} languages | "
           f"average rating {df['rating'].mean():.2f}")  # all numbers computed by pandas
st.dataframe(df[rec.REQUIRED_COLUMNS], use_container_width=True, height=220)

# ----------------------------- Inputs -------------------------------------- #
st.header("2. Your taste")
col1, col2 = st.columns(2)
with col1:
    mood = st.text_input("Your mood", placeholder="e.g. feel-good, thrilling, nostalgic")
    fav_pick = st.multiselect("Favourites from the catalogue", sorted(df["title"]))
    fav_extra = st.text_input("Other favourites (comma-separated)", placeholder="Title A, Title B")
with col2:
    langs = st.multiselect("Languages (optional)", sorted(df["language"].unique()))
    exclude_on = st.checkbox("Exclude already-watched titles", value=False)
    watched = []
    if exclude_on:
        watched = st.multiselect("Already watched", sorted(df["title"]))

go = st.button("Recommend", type="primary")

# ----------------------------- Run ----------------------------------------- #
if go:
    favourites = fav_pick + [t.strip() for t in fav_extra.split(",") if t.strip()]
    api_key = rec.get_api_key()
    if not api_key:
        st.error("GROQ_API_KEY is not set. Add it to Streamlit Secrets or a local .env file (see .env.example).")
        st.stop()
    try:
        llm = rec.make_groq_llm(api_key)
    except Exception as exc:
        st.error(f"Could not start the Groq client: {exc}")
        st.stop()

    with st.spinner("Finding picks..."):
        out = rec.recommend(df, mood, favourites, llm, languages=langs, exclude_titles=watched)

    for msg in out["errors"]:
        st.warning(msg)
    for msg in out["notes"]:
        st.info(msg)

    if out["cards"]:
        st.header(f"Top {len(out['cards'])} for you")
        if out["mood_genres"]:
            st.caption("Mood mapped to genres: " + ", ".join(out["mood_genres"]))
        for c in out["cards"]:
            st.markdown(render_card(c), unsafe_allow_html=True)
        st.caption(f"{out['shortlist_size']} candidates were shortlisted with pandas before ranking.")
