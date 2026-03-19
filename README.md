# Luxembourgish Editor with Language level limits

This app you to check if your Luxembourgish text conforms to A1 or A2 level. The decision is based on the A1 and A2 word bank that LOD.lu provides. 

Current limitations:
- Pronoms such as "ech", "mir" are missing in the word bank and so not tracked. These would be manually added or through a feature to add through an extra excel sheet.

The expand_lod_word_list.py file was used to create an expanded wordlist data (ref_word_list_lod_expanded.db) that uses the A1_LOD and A2_LOD excel files downloaded from LOD.lu.  