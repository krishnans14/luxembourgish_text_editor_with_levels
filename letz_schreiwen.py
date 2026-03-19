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

def extract_words(text):
    """ Split text into words stripping the punctuations off"""
    tokens = text.split()
    words = []
    for token in tokens:
        word = token.strip(".,;:!?\"'()[]{}«»-–—")
        if word:
            words.append(word)
    return words


st.title("Lëtzebuergesch Text Checker")

level = st.radio("Niveau:", ["a1", "a2"], horizontal=True)
text = st.text_area("Schreif hei:", height=250)

if st.button("Check"):
    words = extract_words(text)
    # unknown = [w for w in words if w.lower() not in is_known(w, level)]
    unknown = [w for w in words if not is_known(w.lower(), level)]
    if unknown:
        st.write("Wierder net am Wierderbuch:")
        st.write("\n".join([f"- {wu}" for wu in unknown]))
    else:
        st.write("All Wierder sinn am Wierderbuch!")
