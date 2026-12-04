// probe-forkbuffer.cpp: a forkSave whose child fails, with one update in the buffer of the store.
// It prints which updates a reload of the store has.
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
  int childExit = -1;
  {
    Store<StdMap, std::string, std::string> store(dir, StoreFlags::createDir | StoreFlags::deleteData);
    store.update("before", "1");
    store.flush();            // "before" is in the events file
    store.update("buffered", "2");  // "buffered" is only in the buffer of the store
    fs::create_directory(blocker);
    fs::create_directory(blocker / "busy");
    int pid = store.save(StoreSaveMode::forkSave);
    int status = 0;
    waitpid(pid, &status, 0);
    childExit = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    store.update("after", "3");
    store.flush();            // "after" is in the next events file
  }
  fs::remove_all(blocker);
  std::string files;
  for (auto& e : fs::directory_iterator(dir))
    files += (files.empty() ? "" : " ") + e.path().filename().string() + "=" + std::to_string(fs::file_size(e.path()));
  Store<StdMap, std::string, std::string> store(dir);
  auto has = [&](const char* k) { return store().count(k) ? "yes" : "no"; };
  std::cout << "FORKBUFFER|" << childExit << "|" << has("before") << "|" << has("buffered") << "|" << has("after")
            << "|" << files << std::endl;
}
