// fs_probe.cpp: what the file system of a CI runner offers for durable renames.
// It prints facts, and fails only when it cannot run.
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <string>
#if defined(_WIN32)
#include <windows.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif

static double ms(std::chrono::steady_clock::time_point a) {
  return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count();
}

int main() {
  namespace fs = std::filesystem;
  fs::path dir = fs::absolute("probe-dir");
  fs::remove_all(dir);
  fs::create_directories(dir);
#if defined(_WIN32)
  wchar_t fsname[64] = {0};
  GetVolumeInformationW((dir.root_path()).wstring().c_str(), nullptr, 0, nullptr, nullptr, nullptr, fsname, 64);
  printf("windows: file system of %ls is %ls\n", dir.root_path().wstring().c_str(), fsname);
  fs::path a = dir / "a.tmp", b = dir / "b.snapshot";
  FILE* f = _wfopen(a.wstring().c_str(), L"wb"); fputs("x", f); fclose(f);
  BOOL ok = MoveFileExW(a.wstring().c_str(), b.wstring().c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
  printf("windows: MoveFileExW with MOVEFILE_WRITE_THROUGH: %s (error %lu)\n", ok ? "ok" : "failed", ok ? 0 : GetLastError());
  for (DWORD access : {GENERIC_READ, GENERIC_READ | GENERIC_WRITE}) {
    HANDLE h = CreateFileW(dir.wstring().c_str(), access, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                           nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, nullptr);
    if (h == INVALID_HANDLE_VALUE) {
      printf("windows: open the directory (%s): failed (error %lu)\n", access & GENERIC_WRITE ? "read+write" : "read", GetLastError());
      continue;
    }
    BOOL fl = FlushFileBuffers(h);
    printf("windows: FlushFileBuffers on the directory (%s): %s (error %lu)\n", access & GENERIC_WRITE ? "read+write" : "read",
           fl ? "ok" : "failed", fl ? 0 : GetLastError());
    CloseHandle(h);
  }
#else
  int dfd = open(dir.c_str(), O_RDONLY);
  printf("posix: open the directory: %s\n", dfd >= 0 ? "ok" : strerror(errno));
  printf("posix: fsync on the directory: %s\n", fsync(dfd) == 0 ? "ok" : strerror(errno));
#if defined(__APPLE__)
  printf("macos: F_FULLFSYNC on the directory: %s\n", fcntl(dfd, F_FULLFSYNC) == 0 ? "ok" : strerror(errno));
#ifdef F_BARRIERFSYNC
  printf("macos: F_BARRIERFSYNC on the directory: %s\n", fcntl(dfd, F_BARRIERFSYNC) == 0 ? "ok" : strerror(errno));
#endif
#endif
  int fd = open((dir / "f").c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
  const int n = 50;
  auto t = std::chrono::steady_clock::now();
  for (int i = 0; i < n; ++i) { write(fd, "0123456789abcdef", 16); fsync(fd); }
  printf("posix: %d writes, each with fsync: %.2f ms each\n", n, ms(t) / n);
#if defined(__APPLE__)
  t = std::chrono::steady_clock::now();
  int full = 0;
  for (int i = 0; i < n; ++i) { write(fd, "0123456789abcdef", 16); full += fcntl(fd, F_FULLFSYNC) == 0; }
  printf("macos: %d writes, each with F_FULLFSYNC: %.2f ms each (%d of %d calls ok)\n", n, ms(t) / n, full, n);
#endif
  close(fd);
  close(dfd);
#endif
  fs::remove_all(dir);
  return 0;
}
