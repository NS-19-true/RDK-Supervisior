// Host (laptop) stand-in for the Arduino core, used by the RDK simulator.
// Only what student sketches for the Nano + MPU-6050 commonly use.
#ifndef RDK_HOST_ARDUINO_H
#define RDK_HOST_ARDUINO_H

#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <type_traits>

using std::abs;

typedef uint8_t byte;
typedef bool boolean;

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 13
#define A0 14
#define A1 15
#define A2 16
#define A3 17
#define A4 18
#define A5 19
#define A6 20
#define A7 21

#define DEC 10
#define HEX 16
#define BIN 2

#ifndef PI
#define PI 3.1415926535897932384626433832795
#endif
#define HALF_PI 1.5707963267948966192313216916398
#define TWO_PI 6.283185307179586476925286766559
#define DEG_TO_RAD 0.017453292519943295769236907684886
#define RAD_TO_DEG 57.295779513082320876798154814105
#define sq(x) ((x) * (x))
#define F(s) (s)

template <class T, class L, class H>
auto constrain(T x, L lo, H hi) -> typename std::common_type<T, L, H>::type {
  return x < lo ? lo : (x > hi ? hi : x);
}
template <class A, class B>
auto min(A a, B b) -> typename std::common_type<A, B>::type { return a < b ? a : b; }
template <class A, class B>
auto max(A a, B b) -> typename std::common_type<A, B>::type { return a > b ? a : b; }
long map(long x, long in_min, long in_max, long out_min, long out_max);

unsigned long millis();
unsigned long micros();
void delay(unsigned long ms);
void delayMicroseconds(unsigned int us);
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t value);
int digitalRead(uint8_t pin);
int analogRead(uint8_t pin);
void analogWrite(uint8_t pin, int value);
long random(long max);
long random(long min, long max);
void randomSeed(unsigned long seed);

class HostSerial {
 public:
  void begin(unsigned long) {}
  int available() { return 0; }
  int read() { return -1; }
  operator bool() const { return true; }

  size_t print(const char *s);
  size_t print(char c);
  size_t print(unsigned char v, int base = DEC) { return print((unsigned long)v, base); }
  size_t print(int v, int base = DEC) { return print((long)v, base); }
  size_t print(unsigned int v, int base = DEC) { return print((unsigned long)v, base); }
  size_t print(long v, int base = DEC);
  size_t print(unsigned long v, int base = DEC);
  size_t print(double v, int digits = 2);
  size_t print(bool v) { return print((int)v); }

  size_t println() { return print("\n"); }
  template <class T>
  size_t println(T v) { size_t n = print(v); return n + println(); }
  template <class T>
  size_t println(T v, int fmt) { size_t n = print(v, fmt); return n + println(); }
};

extern HostSerial Serial;

void setup();
void loop();

#endif
