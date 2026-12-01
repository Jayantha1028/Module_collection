# ==============================================================================
# Variables: Tools and Flags
# ==============================================================================
ASM        = nasm
ASMFLAGS   = -f bin
QEMU       = qemu-system-i386
QEMUFLAGS  = -drive format=raw,file=$(BOOT_BIN)

BUILD_DIR  = build
BOOT_SRC   = boot/boot.asm
BOOT_BIN   = $(BUILD_DIR)/boot.bin

# ==============================================================================
# Phony Targets (Rules that do not create files with their own name)
# ==============================================================================
.PHONY: all run clean

# ==============================================================================
# Default Target: Triggered when you just type 'make'
# ==============================================================================
all: $(BOOT_BIN)

# ==============================================================================
# Build Rule: How to compile boot.asm into boot.bin
# ==============================================================================
$(BOOT_BIN): $(BOOT_SRC)
	@mkdir -p $(BUILD_DIR)
	$(ASM) $(ASMFLAGS) $(BOOT_SRC) -o $(BOOT_BIN)

# ==============================================================================
# Run Target: Launches QEMU with the boot image
# ==============================================================================
run: $(BOOT_BIN)
	$(QEMU) $(QEMUFLAGS)

# ==============================================================================
# Clean Target: Deletes compiled artifacts
# ==============================================================================
clean:
	rm -rf $(BUILD_DIR)