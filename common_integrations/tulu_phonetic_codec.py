"""
common_integrations.tulu_phonetic_codec
=======================================
Discrete 1-byte phonetic integer codec (TuluSymbol 0-255), Unicode 16.0 Tigalari
<-> Custom PUA (U+E880-U+E8DF) isomorphic converter, and Tigalari SVG card generator
extracted from Tulu_Model.
"""
import html
from typing import Dict, List, Optional, Sequence, Union
import unicodedata

from .language_nlp import inspect_unicode_points, transliterate

UNICODE_BASE = 0x11380
UNICODE_LIMIT = 0x113FF
CUSTOM_PUA_BASE = 0xE880
CUSTOM_PUA_LIMIT = 0xE8DF


class TuluSymbol:
    """Discrete symbol IDs (0-255) isolating linguistic models from OS shaping engines."""

    PAD, UNK, BOS, EOS, SPACE, NEWLINE = 0, 1, 2, 3, 4, 5
    VOWEL_A, VOWEL_AA, VOWEL_I, VOWEL_II, VOWEL_U, VOWEL_UU = 10, 11, 12, 13, 14, 15
    VOWEL_VOCALIC_R, VOWEL_VOCALIC_RR, VOWEL_E, VOWEL_EE, VOWEL_AI = 16, 17, 18, 19, 20
    VOWEL_O, VOWEL_OO, VOWEL_AU, VOWEL_TULU_AE, VOWEL_TULU_AAE = 21, 22, 23, 24, 25
    VOWEL_VOCALIC_L, VOWEL_VOCALIC_LL = 26, 27

    MATRA_AA, MATRA_I, MATRA_II, MATRA_U, MATRA_UU = 30, 31, 32, 33, 34
    MATRA_VOCALIC_R, MATRA_VOCALIC_RR, MATRA_E, MATRA_EE, MATRA_AI = 35, 36, 37, 38, 39
    MATRA_O, MATRA_OO, MATRA_AU, MATRA_TULU_AE, MATRA_TULU_AAE = 40, 41, 42, 43, 44
    MATRA_VOCALIC_L, MATRA_VOCALIC_LL = 45, 46

    CONS_K, CONS_KH, CONS_G, CONS_GH, CONS_NG = 50, 51, 52, 53, 54
    CONS_CH, CONS_CHH, CONS_J, CONS_JH, CONS_NY = 55, 56, 57, 58, 59
    CONS_T_RETRO, CONS_TH_RETRO, CONS_D_RETRO, CONS_DH_RETRO, CONS_N_RETRO = 60, 61, 62, 63, 64
    CONS_T, CONS_TH, CONS_D, CONS_DH, CONS_N = 65, 66, 67, 68, 69
    CONS_P, CONS_PH, CONS_B, CONS_BH, CONS_M = 70, 71, 72, 73, 74
    CONS_Y, CONS_R, CONS_RR_DRAVIDIAN, CONS_L, CONS_L_RETRO = 75, 76, 77, 78, 79
    CONS_ZH_DRAVIDIAN, CONS_V, CONS_SH_PALATAL, CONS_SH_RETRO, CONS_S, CONS_H = 80, 81, 82, 83, 84, 85

    ANUSVARA, VISARGA, VIRAMA, CONJOINER, TULU_HALF_U = 100, 101, 102, 103, 104
    CANDRABINDU, AVAGRAHA, ZWNJ, ZWJ = 105, 106, 107, 108

    PUNCT_PERIOD, PUNCT_COMMA, PUNCT_EXCLAMATION, PUNCT_QUESTION = 130, 131, 132, 133


KANNADA_TO_CODE: Dict[str, int] = {
    "ಆೆ್": TuluSymbol.VOWEL_TULU_AAE, "ಾೆ್": TuluSymbol.MATRA_TULU_AAE,
    "ಎ್": TuluSymbol.VOWEL_TULU_AE, "ೆ್": TuluSymbol.MATRA_TULU_AE, "ು್": TuluSymbol.TULU_HALF_U,
    "ಅ": TuluSymbol.VOWEL_A, "ಆ": TuluSymbol.VOWEL_AA, "ಇ": TuluSymbol.VOWEL_I, "ಈ": TuluSymbol.VOWEL_II,
    "ಉ": TuluSymbol.VOWEL_U, "ಊ": TuluSymbol.VOWEL_UU, "ಋ": TuluSymbol.VOWEL_VOCALIC_R,
    "ಎ": TuluSymbol.VOWEL_E, "ಏ": TuluSymbol.VOWEL_EE, "ಐ": TuluSymbol.VOWEL_AI,
    "ಒ": TuluSymbol.VOWEL_O, "ಓ": TuluSymbol.VOWEL_OO, "ಔ": TuluSymbol.VOWEL_AU,
    "ಾ": TuluSymbol.MATRA_AA, "ಿ": TuluSymbol.MATRA_I, "ೀ": TuluSymbol.MATRA_II,
    "ು": TuluSymbol.MATRA_U, "ೂ": TuluSymbol.MATRA_UU, "ೃ": TuluSymbol.MATRA_VOCALIC_R,
    "ೆ": TuluSymbol.MATRA_E, "ೇ": TuluSymbol.MATRA_EE, "ೈ": TuluSymbol.MATRA_AI,
    "ೊ": TuluSymbol.MATRA_O, "ೋ": TuluSymbol.MATRA_OO, "ೌ": TuluSymbol.MATRA_AU,
    "ಕ": TuluSymbol.CONS_K, "ಖ": TuluSymbol.CONS_KH, "ಗ": TuluSymbol.CONS_G, "ಘ": TuluSymbol.CONS_GH, "ಙ": TuluSymbol.CONS_NG,
    "ಚ": TuluSymbol.CONS_CH, "ಛ": TuluSymbol.CONS_CHH, "ಜ": TuluSymbol.CONS_J, "ಝ": TuluSymbol.CONS_JH, "ಞ": TuluSymbol.CONS_NY,
    "ಟ": TuluSymbol.CONS_T_RETRO, "ಠ": TuluSymbol.CONS_TH_RETRO, "ಡ": TuluSymbol.CONS_D_RETRO, "ಢ": TuluSymbol.CONS_DH_RETRO, "ಣ": TuluSymbol.CONS_N_RETRO,
    "ತ": TuluSymbol.CONS_T, "ಥ": TuluSymbol.CONS_TH, "ದ": TuluSymbol.CONS_D, "ಧ": TuluSymbol.CONS_DH, "ನ": TuluSymbol.CONS_N,
    "ಪ": TuluSymbol.CONS_P, "ಫ": TuluSymbol.CONS_PH, "ಬ": TuluSymbol.CONS_B, "ಭ": TuluSymbol.CONS_BH, "ಮ": TuluSymbol.CONS_M,
    "ಯ": TuluSymbol.CONS_Y, "ರ": TuluSymbol.CONS_R, "ಱ": TuluSymbol.CONS_RR_DRAVIDIAN, "ಲ": TuluSymbol.CONS_L,
    "ಳ": TuluSymbol.CONS_L_RETRO, "ೞ": TuluSymbol.CONS_ZH_DRAVIDIAN, "ವ": TuluSymbol.CONS_V,
    "ಶ": TuluSymbol.CONS_SH_PALATAL, "ಷ": TuluSymbol.CONS_SH_RETRO, "ಸ": TuluSymbol.CONS_S, "ಹ": TuluSymbol.CONS_H,
    "ಂ": TuluSymbol.ANUSVARA, "ಃ": TuluSymbol.VISARGA, "್": TuluSymbol.VIRAMA,
    "ಁ": TuluSymbol.CANDRABINDU, "ಽ": TuluSymbol.AVAGRAHA, "\u200C": TuluSymbol.ZWNJ, "\u200D": TuluSymbol.ZWJ,
    ".": TuluSymbol.PUNCT_PERIOD, ",": TuluSymbol.PUNCT_COMMA, "!": TuluSymbol.PUNCT_EXCLAMATION,
    "?": TuluSymbol.PUNCT_QUESTION, " ": TuluSymbol.SPACE, "\n": TuluSymbol.NEWLINE,
}

TIGALARI_TO_CODE: Dict[str, int] = {
    "\U00011381\U000113C1\U000113CE": TuluSymbol.VOWEL_TULU_AAE,
    "\U000113B8\U000113C1\U000113CE": TuluSymbol.MATRA_TULU_AAE,
    "\U0001138A\U000113CE": TuluSymbol.VOWEL_TULU_AE,
    "\U000113C1\U000113CE": TuluSymbol.MATRA_TULU_AE,
    "\U00011380": TuluSymbol.VOWEL_A, "\U00011381": TuluSymbol.VOWEL_AA, "\U00011382": TuluSymbol.VOWEL_I, "\U00011383": TuluSymbol.VOWEL_II,
    "\U00011384": TuluSymbol.VOWEL_U, "\U00011385": TuluSymbol.VOWEL_UU, "\U00011386": TuluSymbol.VOWEL_VOCALIC_R,
    "\U0001138A": TuluSymbol.VOWEL_E, "\U0001138B": TuluSymbol.VOWEL_EE, "\U0001138E": TuluSymbol.VOWEL_AI,
    "\U0001138F": TuluSymbol.VOWEL_O, "\U00011390": TuluSymbol.VOWEL_OO, "\U00011391": TuluSymbol.VOWEL_AU,
    "\U000113B8": TuluSymbol.MATRA_AA, "\U000113B9": TuluSymbol.MATRA_I, "\U000113BA": TuluSymbol.MATRA_II,
    "\U000113BB": TuluSymbol.MATRA_U, "\U000113BC": TuluSymbol.MATRA_UU, "\U000113BD": TuluSymbol.MATRA_VOCALIC_R,
    "\U000113C1": TuluSymbol.MATRA_E, "\U000113C2": TuluSymbol.MATRA_EE, "\U000113C5": TuluSymbol.MATRA_AI,
    "\U000113C6": TuluSymbol.MATRA_O, "\U000113C7": TuluSymbol.MATRA_OO, "\U000113C8": TuluSymbol.MATRA_AU,
    "\U00011392": TuluSymbol.CONS_K, "\U00011393": TuluSymbol.CONS_KH, "\U00011394": TuluSymbol.CONS_G, "\U00011395": TuluSymbol.CONS_GH, "\U00011396": TuluSymbol.CONS_NG,
    "\U00011397": TuluSymbol.CONS_CH, "\U00011398": TuluSymbol.CONS_CHH, "\U00011399": TuluSymbol.CONS_J, "\U0001139A": TuluSymbol.CONS_JH, "\U0001139B": TuluSymbol.CONS_NY,
    "\U0001139C": TuluSymbol.CONS_T_RETRO, "\U0001139D": TuluSymbol.CONS_TH_RETRO, "\U0001139E": TuluSymbol.CONS_D_RETRO, "\U0001139F": TuluSymbol.CONS_DH_RETRO, "\U000113A0": TuluSymbol.CONS_N_RETRO,
    "\U000113A1": TuluSymbol.CONS_T, "\U000113A2": TuluSymbol.CONS_TH, "\U000113A3": TuluSymbol.CONS_D, "\U000113A4": TuluSymbol.CONS_DH, "\U000113A5": TuluSymbol.CONS_N,
    "\U000113A6": TuluSymbol.CONS_P, "\U000113A7": TuluSymbol.CONS_PH, "\U000113A8": TuluSymbol.CONS_B, "\U000113A9": TuluSymbol.CONS_BH, "\U000113AA": TuluSymbol.CONS_M,
    "\U000113AB": TuluSymbol.CONS_Y, "\U000113AC": TuluSymbol.CONS_R, "\U000113B4": TuluSymbol.CONS_RR_DRAVIDIAN,
    "\U000113AD": TuluSymbol.CONS_L, "\U000113B3": TuluSymbol.CONS_L_RETRO, "\U000113B5": TuluSymbol.CONS_ZH_DRAVIDIAN,
    "\U000113AE": TuluSymbol.CONS_V, "\U000113AF": TuluSymbol.CONS_SH_PALATAL, "\U000113B0": TuluSymbol.CONS_SH_RETRO,
    "\U000113B1": TuluSymbol.CONS_S, "\U000113B2": TuluSymbol.CONS_H,
    "\U000113CC": TuluSymbol.ANUSVARA, "\U000113CD": TuluSymbol.VISARGA, "\U000113CA": TuluSymbol.CANDRABINDU,
    "\U000113B7": TuluSymbol.AVAGRAHA, "\U000113CE": TuluSymbol.VIRAMA, "\U000113D0": TuluSymbol.VIRAMA,
    "\U000113CB": TuluSymbol.TULU_HALF_U, " ": TuluSymbol.SPACE, "\n": TuluSymbol.NEWLINE,
}

CODE_TO_KANNADA: Dict[int, str] = {v: k for k, v in reversed(list(KANNADA_TO_CODE.items()))}
CODE_TO_TIGALARI: Dict[int, str] = {v: k for k, v in reversed(list(TIGALARI_TO_CODE.items()))}
CODE_TO_TIGALARI[TuluSymbol.CONJOINER] = "\U000113D0"

CODE_TO_ROMAN: Dict[int, str] = {
    TuluSymbol.VOWEL_A: "a", TuluSymbol.VOWEL_AA: "aa", TuluSymbol.VOWEL_I: "i", TuluSymbol.VOWEL_II: "ee",
    TuluSymbol.VOWEL_U: "u", TuluSymbol.VOWEL_UU: "oo", TuluSymbol.VOWEL_E: "e", TuluSymbol.VOWEL_EE: "E",
    TuluSymbol.VOWEL_AI: "ai", TuluSymbol.VOWEL_O: "o", TuluSymbol.VOWEL_OO: "O", TuluSymbol.VOWEL_AU: "au",
    TuluSymbol.VOWEL_TULU_AE: "ae", TuluSymbol.VOWEL_TULU_AAE: "aae",
    TuluSymbol.MATRA_AA: "aa", TuluSymbol.MATRA_I: "i", TuluSymbol.MATRA_II: "ee",
    TuluSymbol.MATRA_U: "u", TuluSymbol.MATRA_UU: "oo", TuluSymbol.MATRA_E: "e", TuluSymbol.MATRA_EE: "E",
    TuluSymbol.MATRA_AI: "ai", TuluSymbol.MATRA_O: "o", TuluSymbol.MATRA_OO: "O", TuluSymbol.MATRA_AU: "au",
    TuluSymbol.MATRA_TULU_AE: "ae", TuluSymbol.MATRA_TULU_AAE: "aae",
    TuluSymbol.CONS_K: "k", TuluSymbol.CONS_KH: "kh", TuluSymbol.CONS_G: "g", TuluSymbol.CONS_GH: "gh", TuluSymbol.CONS_NG: "ng",
    TuluSymbol.CONS_CH: "ch", TuluSymbol.CONS_CHH: "chh", TuluSymbol.CONS_J: "j", TuluSymbol.CONS_JH: "jh", TuluSymbol.CONS_NY: "nj",
    TuluSymbol.CONS_T_RETRO: "T", TuluSymbol.CONS_TH_RETRO: "Th", TuluSymbol.CONS_D_RETRO: "D", TuluSymbol.CONS_DH_RETRO: "Dh", TuluSymbol.CONS_N_RETRO: "N",
    TuluSymbol.CONS_T: "t", TuluSymbol.CONS_TH: "th", TuluSymbol.CONS_D: "d", TuluSymbol.CONS_DH: "dh", TuluSymbol.CONS_N: "n",
    TuluSymbol.CONS_P: "p", TuluSymbol.CONS_PH: "ph", TuluSymbol.CONS_B: "b", TuluSymbol.CONS_BH: "bh", TuluSymbol.CONS_M: "m",
    TuluSymbol.CONS_Y: "y", TuluSymbol.CONS_R: "r", TuluSymbol.CONS_RR_DRAVIDIAN: "rr", TuluSymbol.CONS_L: "l",
    TuluSymbol.CONS_L_RETRO: "L", TuluSymbol.CONS_ZH_DRAVIDIAN: "zh", TuluSymbol.CONS_V: "v",
    TuluSymbol.CONS_SH_PALATAL: "sh", TuluSymbol.CONS_SH_RETRO: "Sh", TuluSymbol.CONS_S: "s", TuluSymbol.CONS_H: "h",
    TuluSymbol.ANUSVARA: "M", TuluSymbol.VISARGA: "H", TuluSymbol.VIRAMA: "", TuluSymbol.CONJOINER: "",
    TuluSymbol.TULU_HALF_U: "u*", TuluSymbol.SPACE: " ", TuluSymbol.NEWLINE: "\n",
    TuluSymbol.PUNCT_PERIOD: ".", TuluSymbol.PUNCT_COMMA: ",", TuluSymbol.PUNCT_EXCLAMATION: "!", TuluSymbol.PUNCT_QUESTION: "?",
}
_VOWEL_SUPPRESSORS = frozenset({*range(30, 47), TuluSymbol.VIRAMA, TuluSymbol.CONJOINER, TuluSymbol.TULU_HALF_U})


def _canonicalize_kannada(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return (
        text.replace("\u0CC6\u0CD5", "ೇ").replace("\u0CC6\u0CD6", "ೈ")
        .replace("\u0CCA\u0CD5", "ೋ").replace("\u0CC6\u0CC2", "ೊ").replace("\u0CC6\u0CCC", "ೌ")
    )


def _encode_with_table(text: str, primary: Dict[str, int], secondary: Optional[Dict[str, int]] = None) -> List[int]:
    codes: List[int] = []
    i, n = 0, len(text)
    while i < n:
        matched = False
        for width in (3, 2):
            if i + width <= n and text[i:i + width] in primary:
                codes.append(primary[text[i:i + width]])
                i += width
                matched = True
                break
        if matched:
            continue
        ch = text[i]
        if ch in primary:
            codes.append(primary[ch])
        elif secondary and ch in secondary:
            codes.append(secondary[ch])
        else:
            codes.append(TuluSymbol.UNK)
        i += 1
    return codes


class TuluPhoneticCodec:
    """Unified discrete 1-byte phonetic codec for Kannada, Unicode 16.0 Tigalari, and Roman ASCII."""

    @classmethod
    def encode(cls, text: str) -> List[int]:
        if not text:
            return []
        if any(UNICODE_BASE <= ord(c) <= UNICODE_LIMIT for c in text):
            return _encode_with_table(text, TIGALARI_TO_CODE, KANNADA_TO_CODE)
        if any(0x0C80 <= ord(c) <= 0x0CFF for c in text):
            return _encode_with_table(_canonicalize_kannada(text), KANNADA_TO_CODE)
        kn = transliterate(text, source="latin", target="kannada")
        return _encode_with_table(_canonicalize_kannada(kn), KANNADA_TO_CODE)

    @classmethod
    def decode(cls, codes: Union[Sequence[int], bytes], target_format: str = "kannada") -> str:
        code_list = list(codes)
        fmt = target_format.lower().strip()
        if fmt in ("tigalari", "tulu", "tulu_tigalari"):
            out: List[str] = []
            for i, c in enumerate(code_list):
                if c == TuluSymbol.VIRAMA and i + 1 < len(code_list) and 50 <= code_list[i + 1] <= 85:
                    out.append(CODE_TO_TIGALARI[TuluSymbol.CONJOINER])
                elif c in CODE_TO_TIGALARI:
                    out.append(CODE_TO_TIGALARI[c])
                elif c in CODE_TO_KANNADA:
                    out.append(CODE_TO_KANNADA[c])
            return "".join(out)
        if fmt in ("roman", "latin", "ascii"):
            out = []
            for i, c in enumerate(code_list):
                out.append(CODE_TO_ROMAN.get(c, ""))
                if 50 <= c <= 85:
                    nxt = code_list[i + 1] if i + 1 < len(code_list) else None
                    if nxt not in _VOWEL_SUPPRESSORS:
                        out.append("a")
            return "".join(out)
        return "".join(CODE_TO_KANNADA[c] for c in code_list if c in CODE_TO_KANNADA)

    @classmethod
    def to_bytes(cls, codes: Sequence[int]) -> bytes:
        return bytes(c & 0xFF for c in codes)

    @classmethod
    def from_bytes(cls, data: bytes) -> List[int]:
        return list(data)

    @classmethod
    def compression_ratio(cls, text: str) -> float:
        utf8_bytes = len(text.encode("utf-8"))
        custom_ids = len(cls.encode(text))
        return round(utf8_bytes / custom_ids, 2) if custom_ids else 1.0


def detect_tigalari_mode(text: str) -> str:
    """Detect whether Tigalari text uses Unicode 16.0 or Custom PUA (U+E880-U+E8DF)."""
    if any(UNICODE_BASE <= ord(c) <= UNICODE_LIMIT for c in text):
        return "unicode"
    if any(CUSTOM_PUA_BASE <= ord(c) <= CUSTOM_PUA_LIMIT for c in text):
        return "custom"
    return "none"


def unicode_to_custom(text: str) -> str:
    """Losslessly map Unicode 16.0 Tigalari codepoints to Custom PUA (U+E880-U+E8DF)."""
    return "".join(chr(ord(c) - UNICODE_BASE + CUSTOM_PUA_BASE) if UNICODE_BASE <= ord(c) <= UNICODE_LIMIT else c for c in text)


def custom_to_unicode(text: str) -> str:
    """Losslessly map Custom PUA Tigalari codepoints back to Unicode 16.0."""
    return "".join(chr(ord(c) - CUSTOM_PUA_BASE + UNICODE_BASE) if CUSTOM_PUA_BASE <= ord(c) <= CUSTOM_PUA_LIMIT else c for c in text)


def generate_tigalari_svg_card(text: str, title: str = "Tulu-Tigalari Script Card", theme: str = "dark") -> str:
    """Render a standalone SVG typography presentation card with Tigalari, Kannada, and Latin."""
    tigalari = transliterate(text, source="auto", target="tigalari")
    kannada = transliterate(text, source="auto", target="kannada")
    latin = transliterate(text, source="auto", target="latin")
    cps = inspect_unicode_points(tigalari)
    cp_str = " ".join(
        (item.get("codepoint", "") if isinstance(item, dict) else str(item[1]))
        for item in cps[:8]
    ) + (" …" if len(cps) > 8 else "")
    bg, fg, sub = ("#f8fafc", "#0f172a", "#334155") if theme == "light" else ("#0f172a", "#f8fafc", "#38bdf8")

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 320" width="800" height="320">'
        f'<rect width="800" height="320" rx="16" fill="{bg}" stroke="#334155" stroke-width="2"/>'
        f'<text x="36" y="46" font-family="sans-serif" font-size="14" fill="#94a3b8">{html.escape(title.upper())}</text>'
        f'<text x="36" y="128" font-family="serif" font-size="42" fill="{fg}">{html.escape(tigalari)}</text>'
        f'<text x="36" y="192" font-family="sans-serif" font-size="24" fill="{sub}">{html.escape(kannada)}</text>'
        f'<text x="36" y="240" font-family="monospace" font-size="16" fill="#94a3b8">{html.escape(latin)}</text>'
        f'<text x="36" y="284" font-family="monospace" font-size="12" fill="#64748b">{html.escape(cp_str)}</text>'
        "</svg>"
    )
