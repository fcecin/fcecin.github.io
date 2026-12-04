// probe-asyncclear.cpp: the cleanup thread of an asyncClear save.
// "delete": 200 times, make a store, save with asyncClear, and delete the store at once.
// "rmdir": 300 times, the same, and then remove the directory at once.
// The last line says if the process came to its end.
#include <chrono>
#include <filesystem>
#include <iostream>
#include <logkv/store.h>
#include <string>
#include <thread>
#include <unordered_map>

template <typename K, typename V> using StdMap = std::unordered_map<K, V>;
using S = logkv::Store<StdMap, std::string, std::string>;

int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "delete";
  const int runs = mode == "delete" ? 200 : 300;
  for (int i = 0; i < runs; i++) {
    auto* s = new S("data", logkv::StoreFlags::createDir | logkv::StoreFlags::deleteData);
    s->update("k", "v");
    s->save(logkv::StoreSaveMode::asyncClear);
    delete s;
    if (mode == "rmdir") {
      std::error_code ec;
      std::filesystem::remove_all("data", ec);
    }
  }
  std::this_thread::sleep_for(std::chrono::milliseconds(300));
  std::cout << "ASYNCCLEAR|" << mode << "|" << runs << " runs|the process came to its end" << std::endl;
}
