import sqlite3
import streamlit as st


DB_PATH = "ref_word_list_lod_expanded.db"

def get_connection():
    return sqlite3.Connection(DB_PATH)

def is_known(word:str, level:str) -> bool:
    """ True if the word exist at or below the specified level"""
    if level == "a1":
        levels = ["a1"] 
    else:
        levels = ["a1", "a2"]

    placeholders = ",".join("?" for _ in levels)
    with get_connection() as conn:
        row = conn.execute(
            f"SELECT 1 FROM ref_word_list_lod_expanded WHERE form = ? AND level IN ({placeholders}) LIMIT 1",
            [word.lower()] + levels,
        ).fetchone()
    return row is not None



 
def extract_words(text: str) -> list[str]:
    """
    Split text into words, handling Luxembourgish elision apostrophes.
 
    "D'Mamm"   -> ["D'", "Mamm"]   -- d' is a clitic, Mamm is the word to check
    "d'Kanner" -> ["d'", "Kanner"]
    "Papp,"    -> ["Papp"]
    """
    words = []
    for token in text.split():
        # Normalise curly apostrophe to straight
        token = token.replace("\u2019", "'")
        # Strip surrounding punctuation
        token = token.strip(".,;:!?\"()[]{}«»-–—")
        if not token:
            continue
 
        if "'" in token:
            parts = token.split("'")
            for i, part in enumerate(parts):
                part = part.strip(".,;:!?\"()[]{}«»-–—")
                if not part:
                    continue
                # The fragment before the apostrophe (e.g. "d", "vun")
                # is a clitic — keep it for display but skip database lookup
                # by marking short prefixes. We append with a trailing apostrophe
                # so the checker knows it is a clitic fragment.
                if i < len(parts) - 1:
                    words.append(part + "'")   # e.g. "d'"
                else:
                    words.append(part)         # e.g. "Mamm"
        else:
            words.append(token)
 
    return words
 
 
def is_clitic(word: str) -> bool:
    """Return True for apostrophe-prefixed clitics like "d'" that should not be checked."""
    return word.endswith("'")
 
 
st.title("Lëtzebuerger Text Checker")
 
level = st.radio("Niveau:", ["a1", "a2"], horizontal=True)
text = st.text_area("Schreif hei:", height=150)
 
if st.button("Check"):
    words = extract_words(text)
    unknown = [w for w in words if not is_clitic(w) and not is_known(w, level)]
    if unknown:
        st.write("Wierder net am Wierderbuch:")
        for w in unknown:
            st.markdown(f"- {w}")
    else:
        st.write("All Wierder sinn am Wierderbuch!")

