// probe-forkreap.cpp: the application forks a child of its own, and the child exits with 7.
// Then the store makes a forkSave. The probe prints what waitpid() gives for the child of the application.
#include <cerrno>
#include <cstring>
#include <iostream>
#include <logkv/store.h>
#include <string>
#include <unordered_map>
#include <sys/wait.h>

template <typename K, typename V> using StdMap = std::unordered_map<K, V>;
using namespace logkv;

int main() {
  Store<StdMap, std::string, std::string> store("./data", StoreFlags::createDir | StoreFlags::deleteData);
  store.update("key", "value");
  store.flush();
  pid_t other = fork();
  if (other == 0) _exit(7);
  siginfo_t info{};
  waitid(P_PID, other, &info, WEXITED | WNOWAIT);  // the child has exited, and it is not reaped
  int pid = store.save(StoreSaveMode::forkSave);
  int status = 0;
  errno = 0;
  pid_t r = waitpid(other, &status, 0);
  int err = errno;
  std::string exitCode = (r == other && WIFEXITED(status)) ? std::to_string(WEXITSTATUS(status)) : "none";
  std::cout << "FORKREAP|" << (r == other ? "the pid of the child" : std::to_string(r)) << "|"
            << (err ? strerrorname_np(err) : "0") << "|" << exitCode << std::endl;
  waitpid(pid, &status, 0);
}
