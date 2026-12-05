// probe.cpp: one store, one update, flush(true), then save(): the syscalls of a durable change.
#include <logkv/store.h>
#include <iostream>
#include <map>
#include <string>
int main(int argc, char** argv) {
  std::string dir = argc > 1 ? argv[1] : "d";
  logkv::Store<std::map, std::string, std::string> s(dir, logkv::StoreFlags::createDir);
  s.update("k", "v");
  s.flush(true);
  if (argc > 2) return 0;  // --no-save: stop after the durable flush
  std::cerr << "--- save\n";
  s.save();
  std::cerr << "--- end\n";
}
