"""
expand_lod_word_list.py

This file is used to expand the downloading LOD list of A1 and A2 words to cover the 
extensions of those words, whether the conjugations for verbs or the plurals for nouns.

The file assumes that the A1_LOD.xlsx and A2_LOD.xlsx are the files downloaded from LOD's
Category page. 

The file also requires internet access as it builds the database by querying the LOD API
and extracting relevant information from the corresponding page
https://lod.lu/api/lb/entry/<LOD-Artikel>


"""

import argparse
import re
import sqlite3
import time
import openpyxl
import requests

DB_PATH = "ref_word_list_lod_expanded.db"
LOD_API = "https://lod.lu/api/lb/entry/"  # The base API url
DELAY = 0.3  # Delay between API calls

# Perhaps the following is not required as the LOD's entry would tell what type of word is it.
def classify_pos(wuertaart: str) -> str:
    """
        Part of Speech (PoS) Classification.
        Input: The Wuertaart column of the XX_LOD.xlsx
        Output: Classify the word as noun, verb, or adjective
    """
    w = wuertaart.strip().lower()
    if w.startswith("substantiv"): 
        return "noun"
    if "verb" in w and "adverb" not in w: 
        return "verb"
    if w.startswith("adjektiv"):
        return "adjective"
    return "other"

def classify_pos_from_lod(entry:dict) -> str:
    """
    This variation takes in the LOD returned entry and classifies the word. I still think this
    also might not be required
    """
    pos = entry.get("partOfSpeech", "").upper()
    if pos == "SUBST": return "noun"
    if pos == "VRB":   return "verb"
    if pos == "ADJ":   return "adjective"
    return "other"


def fetch_lod_entry(lod_id: str) -> dict:
    """ load LOD API and fetch the requested content # """
    url = LOD_API + lod_id.upper()
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.json().get("entry",{})
    except Exception as exc:
        print(f" [Fetch Error] {lod_id}: {exc}")
        return {}


def strip_reflexive_part(conjugated: str) -> str:
    """
    Remove the reflexive pronoun in brackets from a conjugated form
    "maachen (mech) --> maachen"
    """
    return re.sub(r"\s*\(.*?\)","", conjugated).strip()
        
def extract_noun_forms(entry: dict, lemma: str) -> list[str]:
    """ 
    To extract all noun forms, from the basic ones to all plural forms
    For the moment, it looks like the forms are under two parts (haus1 and grouss1):
    microStructures->inflection and microStructures->grammaticalUnits->meanings->inflection
    but we might have to evaluate where else this might be present if there are issues.
    """
    forms = {lemma.lower()}
    for ms in entry.get("microStructures", []):
        #
        for f in ms.get("inflection",{}).get("forms",[]):
            forms.add(f["content"].lower())
        for g in ms.get("grammaticalUnits", []):
            for meaning in g.get("meanings", []):
                for f in meaning.get("inflection",{}).get("forms",[]):
                    forms.add(f["content"].lower())
    return sorted(forms)


def extract_verb_forms(entry: dict, lemma: str, level:str) -> list[str]:
    """
    extract: Infinitive + nRuleForm + present tense p1-p6
    A2: also add pastParticiple (all variants, e.g., gaang and gaangen)
    """
    forms = {lemma.lower()}

    # extract nRule form
    nRule_form = entry.get("nRuleForm")
    if nRule_form:
        forms.add(nRule_form.lower())
    
    verb = entry.get("tables", {}).get("verbConjugation", {})
    if not verb:
        return sorted(forms)
    
    present = verb.get("indicative", {}).get("present", {})
    for key in ["p1", "p2", "p3", "p4", "p5", "p6"]:
        val = present.get(key)
        if val:
            forms.add(strip_reflexive_part(val).lower())
    
    # A2 - also get past participle
    if level == "a2":
        pp = verb.get("pastParticiple","")
        if pp:
            for variant in pp.split("/"):
                forms.add(variant.strip().lower())
    
    return sorted(forms)

def extract_adjective_forms(entry: dict, lemma: str) -> list[str]:
    """
    Collect all positive-degree declension forms from:
        tables.adjDeclension.declension.positive
    Covers all gender/case combinations (singular + plural).
    Comparative and superlative are excluded — they are B1+ level.
    """
    forms = {lemma.lower()}

    positive = (entry.get("tables",{})
                     .get("adjDeclension",{})
                     .get("declension",{})
                     .get("positive",{}))

    def collect(obj):
        if isinstance(obj, dict):
            for v in obj.values():
                collect(v)
        elif isinstance(obj, str) and obj.strip():
            forms.add(obj.strip().lower())
    
    collect(positive)
    return sorted(forms)

def read_excel_lod(path:str) -> list[dict]:
    """
    Read the excel file download from LOD. This would extract all the words LOD considers 
    as A1 or A2. This list would form the basis for collecting all the possible combinations
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))

    # we assume that the excel sheet's first row is populated with the headers for the columns
    # with lod-artikel in column 0, grondformer in column 1 and wuertaart in column 2
    i_id = 0 # rows[0][0].lower() # lod-artikel
    i_lemma = 1 # rows[0][1].lower() # grondformen
    i_pos = 2 # rows[0][2].lower() # wuertaart

    entries = []
    for row in rows[1:]:
        if not any(row): continue
        lemma = str(row[i_lemma]).strip() if row[i_lemma] else ""
        pos = str(row[i_pos]).strip() if i_pos is not None and row[i_pos] else ""
        lod_id = str(row[i_id]).strip() if i_id is not None and row[i_id] else ""
        if lemma and lemma.lower() != "none":
            entries.append({"lod_id": lod_id, "lemma": lemma, "wuertaart":pos})
    
    return entries


def get_db() -> sqlite3.Connection:
    """
    Create a SQLite Database into which we write the LOD data
    """
    conn = sqlite3.Connection(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ref_word_list_lod_expanded (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            form    TEXT NOT NULL,
            lemma   TEXT,
            pos     TEXT,
            level   TEXT NOT NULL,
            source  TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS ux_form_level ON ref_word_list_lod_expanded (form,level);
        CREATE INDEX IF NOT EXISTS ix_form ON ref_word_list_lod_expanded (form);
    """)
    conn.commit()
    return conn

def db_insert(conn, forms:list[str], lemma:str, pos:str, level:str):
    """
    INSERT a Database entry
    Currently, there is only one way the DB entry is inserted, through LOD file.
    In future, a user might ask a specific word to be included.
    """
    conn.executemany(
        "INSERT OR IGNORE INTO ref_word_list_lod_expanded (form, lemma, pos, level, source) VALUES (?,?,?,?,'lod_api')",
        [(f, lemma.lower(), pos, level) for f in forms],
    )
    conn.commit()


def run(excel_path: str, level:str, dry_run: bool):
    """
    This function runs everything. The dry_run would not actually write into the database, 
    but just print the entries extracted on the screen
    """

    entries = read_excel_lod(excel_path)
    print("Reading {len(entries)} entries from LOD's excel.\n")

    conn = None if dry_run else get_db()
    total = 0

    for e in entries:
        lemma = e["lemma"]
        wuertaart = e["wuertaart"]
        lod_id = e["lod_id"]
        pos = classify_pos(wuertaart)
        # pos = classify_pos_from_lod(e)

        if lod_id:
            entry = fetch_lod_entry(lod_id)
            time.sleep(DELAY)
            pos = classify_pos_from_lod(entry)
        else:
            entry = {}
            pos = "other"

        print(f"  {lemma:25s} [{wuertaart:30s}] → {pos}", end="")

        if pos == "noun":
            forms = extract_noun_forms(entry, lemma)
        elif pos == "verb":
            forms = extract_verb_forms(entry, lemma, level)
        elif pos == "adjective":
            forms = extract_adjective_forms(entry,lemma)
        else:
            forms = [lemma.lower()]
        
        print(f" -> {len(forms)} forms: {forms}")
        if not dry_run:
            db_insert(conn, forms, lemma, pos, level)

        total += len(forms)

    if conn:
        conn.close()
    print(f"\n{'Would insert' if dry_run else 'Inserted'} {total} total forms.")
 
 
if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--excel",   required=True)
    p.add_argument("--level",   required=True, choices=["a1", "a2"])
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    run(args.excel, args.level, dry_run=args.dry_run)