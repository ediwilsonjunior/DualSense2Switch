# Testes do núcleo C do firmware no host. Uso: make -C tests/firmware_host test
CORE := ../../firmware/lib/ds2s_core/src
VEC := ../../shared/test_vectors.txt
CC ?= gcc
CFLAGS := -std=c11 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -I$(CORE)
SRCS := test_core.c $(wildcard $(CORE)/*.c)

build/test_core: $(SRCS) $(wildcard $(CORE)/*.h)
	@mkdir -p build
	$(CC) $(CFLAGS) $(SRCS) -o $@

test: build/test_core
	./build/test_core $(VEC)

clean:
	rm -rf build

.PHONY: test clean
