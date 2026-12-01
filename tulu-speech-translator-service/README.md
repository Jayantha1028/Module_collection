# Tulu Phonetic Codec & Translator Service

FastAPI microservice providing 1-byte discrete phonetic encoding (`TuluSymbol` 0–255), Unicode 16.0 Tigalari <-> Custom PUA conversion, SVG presentation cards, and Romanized Kannada -> English translation.

## Running
```bash
docker build -t tulu-speech-translator-service .
docker run -p 8171:8171 tulu-speech-translator-service
```
