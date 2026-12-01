# JOS Bootloader Inspection Service

Microservice packaging the `JOS` 16-bit x86 MBR bootloader (`boot.asm` & `boot.bin`) with 512-byte boot-sector inspection, BIOS `0xAA55` signature verification, and QEMU runner guidance.

## Running
```bash
docker build -t jos-bootloader-sandbox-service .
docker run -p 8174:8174 jos-bootloader-sandbox-service
```
