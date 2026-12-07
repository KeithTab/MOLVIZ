#define _GNU_SOURCE
#include <errno.h>
#include <libgen.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

/* Locate the private interpreter in both mounted and extracted AppDirs. */
int main(int argc, char **argv) {
    char *exe = realpath("/proc/self/exe", NULL);
    if (!exe) {
        perror("MOLVIZ Studio: locate executable");
        return 1;
    }
    char *root = dirname(exe);
    char **args = calloc((size_t)argc + 5, sizeof(*args));
    if (!args || asprintf(&args[0], "%s/usr/bin/python3.12", root) < 0 ||
        asprintf(&args[3], "%s/launch.py", root) < 0) {
        perror("MOLVIZ Studio: prepare launch");
        return 1;
    }
    args[1] = "-I";
    args[2] = "-B";
    for (int i = 1; i < argc; i++) args[i + 3] = argv[i];
    execv(args[0], args);
    perror("MOLVIZ Studio: start embedded Python");
    return 1;
}
