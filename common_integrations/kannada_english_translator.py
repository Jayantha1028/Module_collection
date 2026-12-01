"""
common_integrations.kannada_english_translator
============================================
Lightweight Romanized Kannada -> English translator with phrasal memory lookup,
Dravidian case suffix decomposition, and canonical Roman tokenization extracted from Tulu_Model.
"""
import re
from typing import Dict, List

from .language_nlp import transliterate


class KannadaEnglishTranslator:
    """Fast CPU-only Romanized Kannada / Kannada -> English translator."""

    PHRASE_CACHE: Dict[str, str] = {
        "nimma hesareenu": "What is your name?",
        "neevu ellige hooguttiddeeri": "Where are you going?",
        "tumbaa dhanyavaadagaLu": "Thank you very much.",
        "dhanyavaadagaLu": "Thank you.",
        "ninne jooraagi maLe baMditu": "It rained heavily yesterday.",
        "naanu manege hooguttiddEne": "I am going home.",
        "naanu manege hooguttEne": "I will go home.",
        "ivattu habbada dina": "Today is a festival day.",
        "namage neeru bEku": "We need water.",
        "avanu oLLeya huDuga": "He is a good boy.",
        "avaLu shaalege hoodaLu": "She went to school.",
        "illi banni": "Come here.",
        "alli kuLitukoLLi": "Sit there.",
        "idara bele eShTu": "How much does this cost?",
        "ooTa aayitaa": "Did you have food?",
        "shubhOdaya": "Good morning.",
        "shubha raatri": "Good night.",
        "matte sigoona": "See you again.",
        "kannaDa bhaaShe suMdaravaagide": "Kannada language is beautiful.",
        "solmelu": "Thank you / Greetings.",
        "namaskaara": "Hello / Respectful greeting.",
        "mane": "home",
        "shaale": "school",
        "neeru": "water",
    }

    CASE_SUFFIXES = [
        ("ge", "to "),
        ("alli", "in "),
        ("inda", "from "),
        ("oMdiGe", "with "),
        ("annu", ""),
        ("da", "of "),
        ("na", "of "),
    ]

    PRONOUN_MAP = {
        "naanu": "I", "naavu": "we", "neenu": "you", "neevu": "you",
        "avanu": "he", "avalu": "she", "avaru": "they",
        "idu": "this", "adu": "that", "namage": "to us", "nanage": "to me", "nimage": "to you",
    }

    VERB_MAP = {
        "hoog": "go", "bar": "come", "tin": "eat", "kudi": "drink",
        "nodu": "see", "maadu": "do", "helu": "say", "kelu": "ask", "ir": "be",
    }

    def __init__(self) -> None:
        self.phrase_dict: Dict[str, str] = {k.lower(): v for k, v in self.PHRASE_CACHE.items()}

    def translate(self, text: str) -> str:
        """Translate Kannada or Romanized Kannada text into English."""
        if not text or not text.strip():
            return ""
        clean_text = text.strip()
        if any(0x0C80 <= ord(c) <= 0x0CFF for c in clean_text):
            clean_text = transliterate(clean_text, source="kannada", target="latin")

        lookup_key = re.sub(r"[^\w\s]", "", clean_text).lower().strip()
        if lookup_key in self.phrase_dict:
            return self.phrase_dict[lookup_key]

        translated_tokens: List[str] = []
        for word in clean_text.split():
            w_clean = re.sub(r"[^\w]", "", word)
            w_lower = w_clean.lower()

            if w_lower in self.phrase_dict:
                translated_tokens.append(self.phrase_dict[w_lower])
                continue
            if w_lower in self.PRONOUN_MAP:
                translated_tokens.append(self.PRONOUN_MAP[w_lower])
                continue

            matched = False
            for suf, prep in self.CASE_SUFFIXES:
                suf_l = suf.lower()
                if w_lower.endswith(suf_l) and len(w_lower) > len(suf_l):
                    stem = w_lower[:-len(suf_l)]
                    if stem in self.phrase_dict:
                        translated_tokens.append(f"{prep}{self.phrase_dict[stem]}".strip())
                        matched = True
                        break
            if matched:
                continue

            for root, eng_root in self.VERB_MAP.items():
                if w_lower.startswith(root):
                    if "utt" in w_lower:
                        translated_tokens.append(f"is {eng_root}ing")
                    elif "d" in w_lower or "t" in w_lower:
                        translated_tokens.append(f"{eng_root}ed")
                    else:
                        translated_tokens.append(eng_root)
                    matched = True
                    break
            if not matched:
                translated_tokens.append(w_clean)

        output = " ".join(translated_tokens)
        if output:
            output = output[0].upper() + output[1:]
            if clean_text.endswith("?"):
                output += "?"
            elif not output.endswith((".", "!", "?")):
                output += "."
        return output
