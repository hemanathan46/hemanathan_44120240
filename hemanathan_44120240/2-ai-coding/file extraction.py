import json
import os
import streamlit as st
from groq import Groq

api_key = os.getenv("GROQ_API_KEY") or st.secrets.get("GROQ_API_KEY", "")
c = Groq(api_key=api_key)

t = st.text_area("Paste a messy invoice/email")
p = (
    "Return ONLY valid JSON, no markdown, no code fences, no explanation. "
    "Extract key fields such as vendor, date, total_amount, currency, and line_items."
)

if st.button("Extract") and t:
    j = None
    content = ""
    last_try = 0

    for n in range(1, 4):
        last_try = n
        r = c.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "user", "content": f"{p}\n\n{t}"}],
        )
        content = (r.choices[0].message.content or "").strip()
        try:
            j = json.loads(content)
            break
        except ValueError:
            j = None

    if j is not None:
        st.json(j)
    else:
        st.error(f"Failed after {last_try} tries: {content}")

    with open("day3.md", "a", encoding="utf-8") as f:
        f.write(
            f"| {t[:40]!r} | valid={bool(j is not None)} | tries={last_try} | FIELDS CORRECT: |\n"
        )
