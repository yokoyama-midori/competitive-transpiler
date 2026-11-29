CLANG_FORMAT ?= clang-format
RUNTIME_HEADERS := $(wildcard competitive_transpiler/runtime/*.h)

.PHONY: format format-check

format:
	$(CLANG_FORMAT) -i -- $(RUNTIME_HEADERS)

format-check:
	$(CLANG_FORMAT) --dry-run --Werror -- $(RUNTIME_HEADERS)
