# SketchSheet Cryptographic Provenance & Geometry Service

Microservice managing SHA-256 hash-chain Proof-of-Creation provenance certificates and Ramer-Douglas-Peucker vector stroke simplification.

## Running
```bash
docker build -t sketch-provenance-service .
docker run -p 8173:8173 sketch-provenance-service
```
