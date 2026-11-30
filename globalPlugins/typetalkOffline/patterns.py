# Adapted from TypeTalk AI by Md Hridoy Sheikh, GPL-3.0-or-later.
# Restricted language list and removed dictionary file writes/network features.
import unicodedata

ALL_LANGUAGES = [("Hindi", "hi"), ("English", "en")]

def normalize_text(text):
    """Normalizes text to NFC form to handle Unicode (Bengali/Nepali/Hindi) correctly."""
    if not text: return ""
    return unicodedata.normalize('NFC', text)
