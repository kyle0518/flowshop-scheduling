CFLAGS ?= -O3 -Wall -Wextra

evaluate_local.so: evaluate.c
	$(CC) $(CFLAGS) -shared -fPIC -o $@ $<
