// probe-garbagetail.cpp: 7 bytes of garbage at the end of an events file, then load().
// It prints the payload size that the garbage header declares, the size of the events file,
// the peak resident memory before and after load(), the result of load(), and if the good record stayed.
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <logkv/store.h>
#include <string>
#include <unordered_map>
#include <sys/resource.h>

template <typename K, typename V> using StdMap = std::unordered_map<K, V>;
using namespace logkv;
namespace fs = std::filesystem;

static long maxrssKiB() {
  struct rusage ru {};
  getrusage(RUSAGE_SELF, &ru);
#if defined(__APPLE__)
  return long(ru.ru_maxrss / 1024);  // macOS gives bytes
#else
  return long(ru.ru_maxrss);  // Linux gives KiB
#endif
}

int main() {
  const std::string dir = "./data";
  {
    Store<StdMap, std::string, std::string> store(dir, StoreFlags::createDir | StoreFlags::deleteData);
    store.update("good", "1");
    store.flush();
  }
  fs::path events;
  for (auto& e : fs::directory_iterator(dir))
    if (e.path().extension() == ".events") events = e.path();
  // Control byte 0xDF: 3 extra size bytes, CRC16, low 5 size bits all 1. The 3 size bytes are 0xFF.
  const unsigned char garbage[] = {0xDF, 0xFF, 0xFF, 0xFF, 0, 0, 0};
  {
    std::ofstream f(events, std::ios::binary | std::ios::app);
    f.write(reinterpret_cast<const char*>(garbage), sizeof garbage);
  }
  uint32_t declared = (garbage[0] & 0x1F) | (uint32_t(garbage[1] | garbage[2] << 8 | garbage[3] << 16) << 5);
  auto fileSize = fs::file_size(events);
  long rssBefore = maxrssKiB();
  Store<StdMap, std::string, std::string> store(dir, StoreFlags::deferLoad);
  bool ok = store.load();
  long rssAfter = maxrssKiB();
  std::cout << "GARBAGETAIL|" << declared << "|" << fileSize << "|" << rssBefore << "|" << rssAfter << "|"
            << (ok ? "true" : "false") << "|" << (store().count("good") ? "yes" : "no") << std::endl;
}
