/* Replace the random calls of the C library with calls that give constant bytes. */
#include <string.h>
#include <sys/types.h>

int getentropy(void *data, size_t count) {
  memset(data, 7, count);
  return 0;
}

ssize_t getrandom(void *data, size_t count, unsigned flags) {
  (void)flags;
  memset(data, 7, count);
  return (ssize_t)count;
}
