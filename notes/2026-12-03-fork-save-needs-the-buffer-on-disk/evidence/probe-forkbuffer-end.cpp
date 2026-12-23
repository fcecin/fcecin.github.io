// probe-forkbuffer-end.cpp: a forkSave whose child fails, with one update in the buffer of the store. The process
// then ends at once, with no other flush. The probe prints which updates a load of the store then has.
#include <filesystem>
#include <iostream>
#include <logkv/store.h>
#include <string>
#include <unordered_map>
#include <sys/wait.h>

template <typename K, typename V> using StdMap = std::unordered_map<K, V>;
using namespace logkv;
namespace fs = std::filesystem;

int main() {
  const std::string dir = "./data";
  // A directory at the path of the next snapshot makes the rename of the child fail.
  const fs::path blocker = fs::path(dir) / "00000000000000000001.snapshot";
  const pid_t program = fork();
  if (program == 0) {
    Store<StdMap, std::string, std::string> store(dir, StoreFlags::createDir | StoreFlags::deleteData);
    store.update("before", "1");
    store.flush();                  // "before" is in the events file
    store.update("buffered", "2");  // "buffered" is only in the buffer of the store
    fs::create_directory(blocker);
    fs::create_directory(blocker / "busy");
    int status = 0;
    waitpid(store.save(StoreSaveMode::forkSave), &status, 0);
    _exit(WIFEXITED(status) ? WEXITSTATUS(status) : 99);  // no destructor and no flush, as in a crash
  }
  int childExit = 0;
  waitpid(program, &childExit, 0);
  fs::remove_all(blocker);
  std::string files;
  for (auto& e : fs::directory_iterator(dir))
    files += (files.empty() ? "" : " ") + e.path().filename().string() + "=" + std::to_string(fs::file_size(e.path()));
  Store<StdMap, std::string, std::string> store(dir);
  auto has = [&](const char* k) { return store().count(k) ? "yes" : "no"; };
  std::cout << "FORKEND|" << WEXITSTATUS(childExit) << "|" << has("before") << "|" << has("buffered") << "|" << files
            << std::endl;
}
