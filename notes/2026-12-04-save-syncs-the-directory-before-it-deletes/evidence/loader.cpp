// loader.cpp: load a directory with the real load(), and print its entries.
#include <logkv/store.h>
#include <iostream>
#include <map>
#include <string>
int main(int, char** argv) {
  logkv::Store<std::map, std::string, std::string> s(argv[1], logkv::StoreFlags::deferLoad);
  bool clean = s.load();
  std::cout << (clean ? "clean" : "not-clean");
  for (auto& [k, v] : s) std::cout << " " << k << "=" << v;
  std::cout << "\n";
}
