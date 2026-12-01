"""
tulu-speech-translator-service
==============================
FastAPI microservice providing Tulu discrete 1-byte phonetic encoding (TuluSymbol 0-255),
Unicode 16.0 Tigalari <-> Custom PUA (U+E880-U+E8DF) conversion, Tigalari SVG vector cards,
and Romanized Kannada -> English translation.
"""
import datetime
import html
import re
from typing import Dict, List
from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel, Field

app = FastAPI(
    title="Tulu Phonetic Codec, Custom PUA & Translator Service",
    version="1.0.0",
    description="Discrete 1-byte phonetic codec, Unicode 16.0 <-> Custom PUA script conversion, SVG cards, and KN->EN translation",
)

UNICODE_BASE, UNICODE_LIMIT = 0x11380, 0x113FF
CUSTOM_PUA_BASE, CUSTOM_PUA_LIMIT = 0xE880, 0xE8DF

KANNADA_TO_CODE: Dict[str, int] = {
    "ಅ": 10, "ಆ": 11, "ಇ": 12, "ಈ": 13, "ಉ": 14, "ಊ": 15, "ಎ": 18, "ಏ": 19, "ಐ": 20, "ಒ": 21, "ಓ": 22, "ಔ": 23,
    "ಾ": 30, "ಿ": 31, "ೀ": 32, "ು": 33, "ೂ": 34, "ೆ": 37, "ೇ": 38, "ೈ": 39, "ೊ": 40, "ೋ": 41, "ೌ": 42,
    "ಕ": 50, "ಖ": 51, "ಗ": 52, "ಘ": 53, "ಙ": 54, "ಚ": 55, "ಛ": 56, "ಜ": 57, "ಝ": 58, "ಞ": 59,
    "ಟ": 60, "ಠ": 61, "ಡ": 62, "ಢ": 63, "ಣ": 64, "ತ": 65, "ಥ": 66, "ದ": 67, "ಧ": 68, "ನ": 69,
    "ಪ": 70, "ಫ": 71, "ಬ": 72, "ಭ": 73, "ಮ": 74, "ಯ": 75, "ರ": 76, "ಲ": 78, "ಳ": 79, "ವ": 81,
    "ಶ": 82, "ಷ": 83, "ಸ": 84, "ಹ": 85, "ಂ": 100, "ಃ": 101, "್": 102, " ": 4, "\n": 5,
}
CODE_TO_KANNADA = {v: k for k, v in KANNADA_TO_CODE.items()}
KN_TO_TIG = {
    "ಅ": "\U00011380", "ಆ": "\U00011381", "ಇ": "\U00011382", "ಈ": "\U00011383", "ಉ": "\U00011384",
    "ಎ": "\U0001138A", "ಒ": "\U0001138F", "ಾ": "\U000113B8", "ಿ": "\U000113B9", "ು": "\U000113BB",
    "ೆ": "\U000113C1", "ೊ": "\U000113C6", "ಕ": "\U00011392", "ಗ": "\U00011394", "ಚ": "\U00011397",
    "ಜ": "\U00011399", "ತ": "\U000113A1", "ದ": "\U000113A3", "ನ": "\U000113A5", "ಪ": "\U000113A6",
    "ಬ": "\U000113A8", "ಮ": "\U000113AA", "ಯ": "\U000113AB", "ರ": "\U000113AC", "ಲ": "\U000113AD",
    "ಳ": "\U000113B3", "ವ": "\U000113AE", "ಸ": "\U000113B1", "ಹ": "\U000113B2", "್": "\U000113CE", "ಂ": "\U000113CC",
}
TIG_TO_KN = {v: k for k, v in KN_TO_TIG.items()}
PHRASE_DICT = {
    "nimma hesareenu": "What is your name?",
    "neevu ellige hooguttiddeeri": "Where are you going?",
    "dhanyavaadagalu": "Thank you.",
    "naanu manege hooguttiddene": "I am going home.",
    "namaskaara": "Hello / Respectful greeting.",
    "solmelu": "Thank you / Greetings.",
    "namage neeru beku": "We need water.",
}


class CodecEncodeRequest(BaseModel):
    text: str = Field(..., example="ತುಳು")


class CodecDecodeRequest(BaseModel):
    codes: List[int] = Field(..., example=[65, 33, 79, 33])
    target_format: str = Field(default="kannada", example="tigalari")


class ScriptConvertRequest(BaseModel):
    text: str = Field(..., example="\U000113A1\U000113BB\U000113B3\U000113BB")
    target_mode: str = Field(default="custom", example="custom")


class SvgRequest(BaseModel):
    text: str = Field(..., example="ತುಳು")
    title: str = Field(default="Tulu-Tigalari Script Card")
    theme: str = Field(default="dark")


class TranslateRequest(BaseModel):
    text: str = Field(..., example="nimma hesareenu?")


@app.get("/")
def root():
    return {"service": "tulu-speech-translator-service", "status": "healthy", "port": 8171, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.post("/codec/encode")
def encode_phonetic(req: CodecEncodeRequest):
    kn = "".join(TIG_TO_KN.get(c, c) for c in req.text)
    codes = [KANNADA_TO_CODE.get(c, 1) for c in kn]
    utf8_len = len(req.text.encode("utf-8"))
    ratio = round(utf8_len / len(codes), 2) if codes else 1.0
    return {"codes": codes, "byte_hex": bytes(c & 0xFF for c in codes).hex(), "compression_ratio_vs_utf8": ratio}


@app.post("/codec/decode")
def decode_phonetic(req: CodecDecodeRequest):
    kn = "".join(CODE_TO_KANNADA.get(c, "") for c in req.codes)
    if req.target_format.lower() == "tigalari":
        out = "".join(KN_TO_TIG.get(c, c) for c in kn)
    else:
        out = kn
    return {"target_format": req.target_format, "decoded_text": out}


@app.post("/script/convert")
def convert_script_mode(req: ScriptConvertRequest):
    if req.target_mode == "custom":
        converted = "".join(chr(ord(c) - UNICODE_BASE + CUSTOM_PUA_BASE) if UNICODE_BASE <= ord(c) <= UNICODE_LIMIT else c for c in req.text)
    else:
        converted = "".join(chr(ord(c) - CUSTOM_PUA_BASE + UNICODE_BASE) if CUSTOM_PUA_BASE <= ord(c) <= CUSTOM_PUA_LIMIT else c for c in req.text)
    return {"target_mode": req.target_mode, "converted_text": converted}


@app.post("/export/svg")
def export_svg_card(req: SvgRequest):
    tig = "".join(KN_TO_TIG.get(c, c) for c in req.text)
    bg, fg = ("#f8fafc", "#0f172a") if req.theme == "light" else ("#0f172a", "#f8fafc")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 280" width="800" height="280">'
        f'<rect width="800" height="280" rx="16" fill="{bg}"/>'
        f'<text x="32" y="48" font-family="sans-serif" font-size="14" fill="#94a3b8">{html.escape(req.title)}</text>'
        f'<text x="32" y="130" font-family="serif" font-size="44" fill="{fg}">{html.escape(tig)}</text>'
        f'<text x="32" y="200" font-family="sans-serif" font-size="24" fill="#38bdf8">{html.escape(req.text)}</text></svg>'
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.post("/translate/kn-en")
def translate_kn_en(req: TranslateRequest):
    key = re.sub(r"[^\w\s]", "", req.text).lower().strip()
    translated = PHRASE_DICT.get(key, req.text)
    return {"source": req.text, "translated_en": translated, "matched_phrase": key in PHRASE_DICT}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8171)
