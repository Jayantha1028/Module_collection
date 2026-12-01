"""
jos-bootloader-sandbox-service
==============================
FastAPI microservice packaging the JOS 16-bit x86 real-mode MBR bootloader
(boot.asm + 512-byte boot.bin) with BIOS 0xAA55 boot-sector verification and telemetry.
"""
import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="JOS x86 Bootloader Inspection Service",
    version="1.0.0",
    description="16-bit x86 MBR boot sector analyzer, 0xAA55 signature verifier, and QEMU boot planner",
)

BOOT_DIR = Path(__file__).resolve().parent / "boot"


class InspectSectorRequest(BaseModel):
    sector_hex: str = Field(..., example="fa31c08ed88ec08ed0bc007cfb" + "00" * 497 + "55aa")


@app.get("/")
def root():
    return {"service": "jos-bootloader-sandbox-service", "status": "healthy", "port": 8174, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.get("/boot/source")
def get_boot_source():
    asm_path = BOOT_DIR / "boot.asm"
    if not asm_path.exists():
        raise HTTPException(status_code=404, detail="boot.asm not found")
    return {
        "architecture": "x86-16 (real-mode)",
        "origin_address": "0x7C00",
        "source_asm": asm_path.read_text(encoding="utf-8"),
        "makefile": (BOOT_DIR / "Makefile").read_text(encoding="utf-8") if (BOOT_DIR / "Makefile").exists() else "",
    }


@app.get("/boot/verify-mbr")
def verify_bundled_mbr():
    bin_path = BOOT_DIR / "boot.bin"
    if not bin_path.exists():
        raise HTTPException(status_code=404, detail="boot.bin not found")
    raw = bin_path.read_bytes()
    magic = raw[510:512].hex() if len(raw) >= 512 else ""
    return {
        "byte_size": len(raw),
        "is_512_bytes": len(raw) == 512,
        "mbr_signature_hex": magic,
        "bootable_aa55": (len(raw) == 512 and raw[510] == 0x55 and raw[511] == 0xAA),
        "qemu_command": "qemu-system-x86_64 -drive format=raw,file=boot/boot.bin -nographic",
    }


@app.post("/boot/inspect-sector")
def inspect_custom_sector(req: InspectSectorRequest):
    try:
        raw = bytes.fromhex(req.sector_hex.strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid hex: {exc}")
    is_512 = len(raw) == 512
    bootable = is_512 and raw[510] == 0x55 and raw[511] == 0xAA
    non_zero = sum(1 for b in raw[:510] if b != 0)
    return {
        "byte_size": len(raw),
        "is_512_bytes": is_512,
        "bootable_aa55": bootable,
        "code_bytes_populated": non_zero,
        "magic_trailer": raw[510:512].hex() if len(raw) >= 512 else None,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8174)
