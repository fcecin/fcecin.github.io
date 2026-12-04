// probe-bigvalue.cpp: update() with a value of 2^29 + 1000 bytes, then flush() and a reload.
// The write runs in a child process, so that an abort() of the store ends only the child.
// Needs about 2 GiB of free memory.
#include <iostream>
#include <logkv/store.h>
#include <string>
#include <unordered_map>
#include <sys/wait.h>
#include <unistd.h>

template <typename K, typename V> using StdMap = std::unordered_map<K, V>;
using S = logkv::Store<StdMap, std::string, std::string>;

int main() {
  const size_t n = (size_t(1) << 29) + 1000;
  pid_t pid = fork();
  if (pid == 0) {
    S s("data", logkv::StoreFlags::createDir | logkv::StoreFlags::deleteData);
    s.update("big", std::string(n, 'x'));
    s.flush();
    std::cout << "BIGVALUE|write|returned|events file " << s.getEventsFileSize() << " bytes" << std::endl;
    _exit(0);
  }
  int status = 0;
  waitpid(pid, &status, 0);
  if (WIFSIGNALED(status)) {
    std::cout << "BIGVALUE|write|signal " << WTERMSIG(status) << (WTERMSIG(status) == SIGABRT ? " (SIGABRT)" : "")
              << "|no file written" << std::endl;
    return 0;
  }
  S s("data", logkv::StoreFlags::deferLoad);
  bool ok = s.load();
  std::cout << "BIGVALUE|reload|load() " << (ok ? "true" : "false") << "|key: " << s().count("big") << std::endl;
}
