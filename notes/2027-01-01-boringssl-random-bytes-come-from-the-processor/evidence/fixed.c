/* The random calls of the C library always give the same bytes. BoringSSL calls `syscall` with
   the number of `getrandom`. Load this file with LD_PRELOAD. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdarg.h>
#include <string.h>
#include <sys/syscall.h>
#include <sys/types.h>

ssize_t getrandom(void *data, size_t count, unsigned flags) {
  memset(data, 7, count);
  return count;
}

int getentropy(void *data, size_t count) {
  memset(data, 7, count);
  return 0;
}

long syscall(long number, ...) {
  long a[6];
  va_list rest;
  va_start(rest, number);
  for (int i = 0; i < 6; i++) a[i] = va_arg(rest, long);
  va_end(rest);
  if (number == SYS_getrandom) return getrandom((void *)a[0], a[1], a[2]);
  long (*real)(long, ...) = dlsym(RTLD_NEXT, "syscall");
  return real(number, a[0], a[1], a[2], a[3], a[4], a[5]);
}
