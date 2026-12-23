// probe-rate.cpp: how many bytes one RUDP channel sends in 2 s, with a limit on the rate, on the burst, on both,
// or on none. Two Rudp objects pass their packets in memory. The clock is a number that the probe moves by 1 ms.
#include <minx/rudp/rudp.h>
#include <minx/stdext.h>

#include <boost/endian/conversion.hpp>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <memory>
#include <string>

using minx::Bytes;
using minx::Rudp;
using minx::SockAddr;

constexpr uint32_t kNone = minx::RudpConfig::PER_CHANNEL_UNLIMITED;

struct End : Rudp::Listener {
  std::deque<Bytes> out;
  void onSend(const SockAddr&, const Bytes& b) override { out.push_back(b); }
  std::shared_ptr<Rudp::ChannelHandler> onAccept(const SockAddr&, uint32_t) override {
    return std::make_shared<Rudp::ChannelHandler>();
  }
};

static bool pass(End& from, const SockAddr& fromAddr, Rudp& to, uint64_t now) {
  if (from.out.empty()) return false;
  const Bytes b = from.out.front();
  from.out.pop_front();
  uint64_t be;
  std::memcpy(&be, b.data(), sizeof be);
  to.onPacket(fromAddr, boost::endian::big_to_native(be), Bytes(b.begin() + sizeof be, b.end()), now);
  return true;
}

static void run(const char* name, uint32_t rate, uint32_t burst) {
  minx::RudpConfig cfg;
  cfg.baseTickInterval = std::chrono::milliseconds(1);
  End sendEnd, recvEnd;
  Rudp receiver(&recvEnd, cfg);  // the receiver keeps the default of both numbers
  cfg.perChannelBytesPerSecond = rate;
  cfg.perChannelBurstBytes = burst;
  Rudp sender(&sendEnd, cfg);
  const SockAddr a(boost::asio::ip::make_address("::1"), 40001), b(boost::asio::ip::make_address("::1"), 40002);

  uint64_t now = 10'000;
  const auto exchange = [&] {
    while (pass(sendEnd, a, receiver, now) || pass(recvEnd, b, sender, now)) {}
  };
  sender.tick(now);
  receiver.tick(now);
  if (!sender.registerChannel(b, 7, std::make_shared<Rudp::ChannelHandler>())) std::exit(2);
  sender.flush();
  exchange();
  if (!sender.isEstablished(b, 7)) std::exit(3);

  const Bytes piece(Rudp::MAX_MESSAGE_SIZE, 'x');
  const auto before = sender.metricsFor(b, 7)->bytesSent;
  for (int ms = 0; ms < 2000; ++ms) {
    while (sender.push(b, 7, piece, true)) {}  // until the send buffer is full
    now += 1'000;
    sender.tick(now);
    exchange();
    receiver.tick(now);
    exchange();
  }
  const auto text = [](uint32_t n) { return n == kNone ? std::string("no limit") : std::to_string(n); };
  std::printf("RATE|%s|%s|%s|%llu\n", name, text(rate).c_str(), text(burst).c_str(),
              static_cast<unsigned long long>(sender.metricsFor(b, 7)->bytesSent - before));
}

int main() {
  run("none", kNone, kNone);
  run("rate", 10'000, kNone);
  run("burst", kNone, 2'000);
  run("both", 10'000, 2'000);
}
