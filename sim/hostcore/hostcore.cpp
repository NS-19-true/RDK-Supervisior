// Host runtime for the RDK simulator: Arduino timing/IO, Serial on stdout,
// and a virtual MPU-6050 on a virtual I2C bus.
//
// The simulator backend writes state lines on stdin, e.g.
//   S bus=1 addr=104 loose=0 noise=0 frozen=0 p=10 r=0 pr=0 rr=0 yr=0
// pwr     1 when the sensor has power (VCC + GND); losing power resets it to sleep
// bus     1 when power + SDA + SCL are wired correctly, else 0
// addr    I2C address the sensor answers at (104 = 0x68, 105 = 0x69)
// loose   probability (0..1) that one transaction fails (loose wire)
// noise   0..1 power-supply noise level
// frozen  1 = sensor stuck returning the same data
// p r     pitch / roll in degrees; pr rr yr: pitch, roll, yaw rate in deg/s
// ir      five line-sensor readings 0..1023 on A0..A4, e.g. ir=900,80,80,80,80
#include "Arduino.h"
#include "Wire.h"

#include <atomic>
#include <chrono>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>

HostSerial Serial;
TwoWire Wire;

// ---------------------------------------------------------------- timing
static const auto kStart = std::chrono::steady_clock::now();
unsigned long millis() {
  return (unsigned long)std::chrono::duration_cast<std::chrono::milliseconds>(
             std::chrono::steady_clock::now() - kStart).count();
}
unsigned long micros() {
  return (unsigned long)std::chrono::duration_cast<std::chrono::microseconds>(
             std::chrono::steady_clock::now() - kStart).count();
}
void delay(unsigned long ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
void delayMicroseconds(unsigned int us) { std::this_thread::sleep_for(std::chrono::microseconds(us)); }
long map(long x, long a, long b, long c, long d) { return (x - a) * (d - c) / (b - a) + c; }

static std::mt19937 rng(12345);
long random(long mx) { return mx <= 0 ? 0 : (long)(rng() % (unsigned long)mx); }
long random(long mn, long mx) { return mx <= mn ? mn : mn + random(mx - mn); }
void randomSeed(unsigned long s) { rng.seed(s); }

// ---------------------------------------------------------------- serial
static std::mutex outMu;
static void out(const char *s, size_t n) {
  std::lock_guard<std::mutex> g(outMu);
  fwrite(s, 1, n, stdout);
  if (memchr(s, '\n', n)) fflush(stdout);
}
size_t HostSerial::print(const char *s) { size_t n = strlen(s); out(s, n); return n; }
size_t HostSerial::print(char c) { out(&c, 1); return 1; }
size_t HostSerial::print(long v, int base) {
  if (base == DEC) { char b[24]; int n = snprintf(b, sizeof b, "%ld", v); out(b, n); return n; }
  return print((unsigned long)v, base);
}
size_t HostSerial::print(unsigned long v, int base) {
  char b[70]; int n;
  if (base == HEX) n = snprintf(b, sizeof b, "%lX", v);
  else if (base == BIN) {
    n = 0; char t[65]; int k = 0;
    do { t[k++] = '0' + (v & 1); v >>= 1; } while (v);
    while (k) b[n++] = t[--k];
    b[n] = 0;
  } else n = snprintf(b, sizeof b, "%lu", v);
  out(b, n); return n;
}
size_t HostSerial::print(double v, int digits) {
  char b[64]; int n;
  if (std::isnan(v)) n = snprintf(b, sizeof b, "nan");
  else if (std::isinf(v)) n = snprintf(b, sizeof b, "inf");
  else n = snprintf(b, sizeof b, "%.*f", digits, v);
  out(b, n); return n;
}

// ---------------------------------------------------------------- pins
// Pin outputs are reported so the simulated bench (motor driver, LED) can
// react: "#SIM PIN p 0|1" for digitalWrite, "#SIM PWM p 0..255" for analogWrite.
static uint8_t pinState[32];
static int pwmState[32];  // 0 = digital output, 1..256 = PWM duty + 1
void pinMode(uint8_t, uint8_t) {}
void digitalWrite(uint8_t pin, uint8_t value) {
  if (pin >= 32) return;
  uint8_t v = value ? 1 : 0;
  if (pinState[pin] == v && pwmState[pin] == 0) return;
  pinState[pin] = v;
  pwmState[pin] = 0;
  char b[32]; int n = snprintf(b, sizeof b, "#SIM PIN %u %u\n", pin, v);
  out(b, n);
}
void analogWrite(uint8_t pin, int value) {
  if (pin >= 32) return;
  value = value < 0 ? 0 : (value > 255 ? 255 : value);
  if (pwmState[pin] == value + 1) return;
  pwmState[pin] = value + 1;
  pinState[pin] = value > 127;
  char b[32]; int n = snprintf(b, sizeof b, "#SIM PWM %u %d\n", pin, value);
  out(b, n);
}
int digitalRead(uint8_t pin) { return pin < 32 ? pinState[pin] : 0; }
int analogRead(uint8_t pin);  // reads the line sensors, see below

// ---------------------------------------------------------------- world state
struct World {
  int pwr = 1, bus = 1, addr = 0x68, frozen = 0;
  double loose = 0, noise = 0;
  double p = 0, r = 0, pr = 0, rr = 0, yr = 0;
  int ir[5] = {0, 0, 0, 0, 0};
};
static std::mutex worldMu;
static World world;
static std::atomic<bool> gotState{false};

static void stdinReader() {
  std::string line;
  while (std::getline(std::cin, line)) {
    if (line.empty() || line[0] != 'S') continue;
    std::istringstream in(line.substr(1));
    std::string kv;
    World w;
    { std::lock_guard<std::mutex> g(worldMu); w = world; }
    while (in >> kv) {
      size_t eq = kv.find('=');
      if (eq == std::string::npos) continue;
      std::string k = kv.substr(0, eq);
      double v = atof(kv.c_str() + eq + 1);
      if (k == "pwr") w.pwr = (int)v;
      else if (k == "bus") w.bus = (int)v;
      else if (k == "addr") w.addr = (int)v;
      else if (k == "loose") w.loose = v;
      else if (k == "noise") w.noise = v;
      else if (k == "frozen") w.frozen = (int)v;
      else if (k == "p") w.p = v;
      else if (k == "r") w.r = v;
      else if (k == "pr") w.pr = v;
      else if (k == "rr") w.rr = v;
      else if (k == "yr") w.yr = v;
      else if (k == "ir") {
        std::istringstream vals(kv.substr(eq + 1));
        std::string one;
        for (int i = 0; i < 5 && std::getline(vals, one, ','); i++) w.ir[i] = atoi(one.c_str());
      }
    }
    std::lock_guard<std::mutex> g(worldMu);
    world = w;
    gotState = true;
  }
  // The simulator backend went away: stop the virtual board.
  fflush(stdout);
  std::_Exit(0);
}

// ---------------------------------------------------------------- virtual MPU-6050
namespace mpu {
static uint8_t regs[128];
static uint8_t pointer = 0;
static bool initialised = false;
static const int16_t kBias[3] = {52, -38, 147};  // gyro zero-rate offsets (counts)

static int16_t clamp16(double v) {
  if (v > 32767) return 32767;
  if (v < -32768) return -32768;
  return (int16_t)lround(v);
}
static void put(int idx, int16_t v) { regs[idx] = (uint8_t)(v >> 8); regs[idx + 1] = (uint8_t)(v & 0xFF); }

static void init() {
  memset(regs, 0, sizeof regs);
  regs[0x6B] = 0x40;  // asleep after power-up
  regs[0x75] = 0x68;  // WHO_AM_I
  initialised = true;
}

// Refresh the data registers from the world (called on every burst read).
static void sample(const World &w) {
  if (w.frozen) return;
  if (regs[0x6B] & 0x40) {  // sleeping: data registers read as zero
    for (int i = 0x3B; i < 0x49; i++) regs[i] = 0;
    return;
  }
  std::normal_distribution<double> n01(0.0, 1.0);
  double aNoise = 40 + 1800 * w.noise, gNoise = 4 + 150 * w.noise;
  double p = w.p * DEG_TO_RAD, r = w.r * DEG_TO_RAD;
  double ax = -sin(p), ay = sin(r) * cos(p), az = cos(r) * cos(p);
  double spike = (w.noise > 0.2 && random(100) < 8) ? 9000 * (random(2) ? 1 : -1) : 0;
  put(0x3B, clamp16(ax * 16384 + n01(rng) * aNoise + spike));
  put(0x3D, clamp16(ay * 16384 + n01(rng) * aNoise));
  put(0x3F, clamp16(az * 16384 + n01(rng) * aNoise));
  put(0x41, clamp16(340 * 25 - 521));  // ~25 C
  put(0x43, clamp16(w.rr * 131 + kBias[0] + n01(rng) * gNoise));
  put(0x45, clamp16(w.pr * 131 + kBias[1] + n01(rng) * gNoise));
  put(0x47, clamp16(w.yr * 131 + kBias[2] + n01(rng) * gNoise + spike / 10));
}
}  // namespace mpu

static World snapshot() {
  std::lock_guard<std::mutex> g(worldMu);
  if (!world.pwr) mpu::initialised = false;  // power loss resets the sensor
  return world;
}

int analogRead(uint8_t pin) {
  if (pin >= A0 && pin < A0 + 5) {
    std::lock_guard<std::mutex> g(worldMu);
    return world.ir[pin - A0];
  }
  return 0;
}

static bool chance(double p) { return p > 0 && (rng() % 10000) < (unsigned)(p * 10000); }

void TwoWire::beginTransmission(uint8_t address) { txAddr_ = address; txLen_ = 0; }
size_t TwoWire::write(uint8_t b) { if (txLen_ < sizeof txBuf_) txBuf_[txLen_++] = b; return 1; }

uint8_t TwoWire::endTransmission(bool) {
  World w = snapshot();
  delayMicroseconds(150);
  if (!w.bus || txAddr_ != w.addr) return 2;  // nobody acknowledged the address
  if (chance(w.loose)) return 4;               // glitch on a loose wire
  if (!mpu::initialised) mpu::init();
  if (txLen_ >= 1) mpu::pointer = txBuf_[0];
  for (uint8_t i = 1; i < txLen_; i++) mpu::regs[(mpu::pointer + i - 1) & 0x7F] = txBuf_[i];
  return 0;
}

uint8_t TwoWire::requestFrom(uint8_t address, uint8_t quantity, bool) {
  World w = snapshot();
  rxLen_ = rxPos_ = 0;
  delayMicroseconds(300);
  if (!w.bus || address != w.addr || chance(w.loose)) return 0;
  if (!mpu::initialised) mpu::init();
  if (mpu::pointer == 0x3B) mpu::sample(w);
  for (uint8_t i = 0; i < quantity && i < sizeof rxBuf_; i++)
    rxBuf_[rxLen_++] = mpu::regs[(mpu::pointer + i) & 0x7F];
  return rxLen_;
}
int TwoWire::available() { return rxLen_ - rxPos_; }
int TwoWire::read() { return rxPos_ < rxLen_ ? rxBuf_[rxPos_++] : -1; }

// ---------------------------------------------------------------- entry point
int main() {
  std::thread(stdinReader).detach();
  // Power-up happens once the wiring is known (a real board can't boot
  // before its wires exist).
  for (int i = 0; i < 200 && !gotState; i++) delay(5);
  setup();
  for (;;) loop();
}
