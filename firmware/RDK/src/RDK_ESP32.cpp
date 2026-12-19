// ═══ RDK library, ESP32 kit (implementation) ═══════════════════════════
// A small background task watches the kit and prints "#RDK1" lines:
//   IR    when what the five sensors read changes (and every second)
//   WIRE  the wire test on 25, 32 and 33 (every second)
//   PINS  which pins the sketch has set up and read, and the servo (every second)
// The sketch's own calls add SERVO (an angle was commanded) and FN lines.
#if defined(ARDUINO_ARCH_ESP32)

#define RDK_INTERNAL
#include "RDK_ESP32.h"
#include "driver/gpio.h"

RDK rdk;

static const uint8_t IR_PINS[5] = {RDK_IR1, RDK_IR2, RDK_IR3, RDK_IR4, RDK_IR5};
// Pins the ESP32 can test for a wire: they have pull resistors inside.
// (34 and 35 are input-only and have none.)
static const uint8_t TESTABLE[3] = {RDK_IR1, RDK_IR3, RDK_IR2};   // 25, 32, 33

static uint64_t g_modeSet = 0, g_read = 0;     // bit n = GPIO n
static uint8_t g_mode[40];                      // the sketch's pinMode per pin
static int g_servoPin = -1, g_servoAngle = -1;
static SemaphoreHandle_t g_lock = nullptr;      // one line at a time on Serial

static void say(const char *line) {
  if (g_lock) xSemaphoreTake(g_lock, portMAX_DELAY);
  Serial.println(line);
  if (g_lock) xSemaphoreGive(g_lock);
}

static void pinList(char *out, size_t n, uint64_t bits) {
  out[0] = 0;
  size_t len = 0;
  for (int p = 0; p < 40 && len + 4 < n; p++) {
    if (bits & (1ULL << p)) len += snprintf(out + len, n - len, len ? ",%d" : "%d", p);
  }
  if (!len) snprintf(out, n, "-");
}

// ═══ WIRE TEST ═════════════════════════════════════════════════════════
// A sensor output that is wired up drives its pin, so the pin reads the same
// with the internal pull-up and pull-down. A loose wire leaves the pin
// floating, so it follows whichever pull is on.
static int wireTest(uint8_t pin) {
  gpio_num_t g = (gpio_num_t)pin;
  gpio_set_pull_mode(g, GPIO_PULLUP_ONLY);
  delayMicroseconds(80);
  int up = gpio_get_level(g);
  gpio_set_pull_mode(g, GPIO_PULLDOWN_ONLY);
  delayMicroseconds(80);
  int down = gpio_get_level(g);
  // put back what the sketch asked for
  uint8_t m = (g_modeSet & (1ULL << pin)) ? g_mode[pin] : INPUT;
  gpio_set_pull_mode(g, m == INPUT_PULLUP ? GPIO_PULLUP_ONLY : m == INPUT_PULLDOWN ? GPIO_PULLDOWN_ONLY : GPIO_FLOATING);
  return up == down ? 1 : 0;
}

// ═══ THE WATCHER TASK ══════════════════════════════════════════════════
static void watcher(void *) {
  char last[6] = "", line[160], a[64], b[64];
  unsigned long beat = 0;
  for (;;) {
    char now[6];
    for (int i = 0; i < 5; i++) now[i] = gpio_get_level((gpio_num_t)IR_PINS[i]) ? '1' : '0';
    now[5] = 0;
    unsigned long t = millis();
    if (strcmp(now, last) != 0 || t - beat >= 1000) {
      snprintf(line, sizeof line, "#RDK1 IR t=%lu v=%s", t, now);
      say(line);
      strcpy(last, now);
    }
    if (t - beat >= 1000) {
      beat = t;
      snprintf(line, sizeof line, "#RDK1 WIRE t=%lu p25=%d p32=%d p33=%d", t,
               wireTest(RDK_IR1), wireTest(RDK_IR3), wireTest(RDK_IR2));
      say(line);
      pinList(a, sizeof a, g_modeSet);
      pinList(b, sizeof b, g_read);
      snprintf(line, sizeof line, "#RDK1 PINS t=%lu set=%s read=%s servo=%d a=%d", t, a, b, g_servoPin, g_servoAngle);
      say(line);
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
}

// ═══ SETUP ═════════════════════════════════════════════════════════════
void RDK::begin() {
  Serial.begin(115200);
  g_lock = xSemaphoreCreateMutex();
  for (int i = 0; i < 5; i++) gpio_set_direction((gpio_num_t)IR_PINS[i], GPIO_MODE_INPUT);   // the library's own view
  say("#RDK1 HELLO fw=" RDK_FW_VERSION " board=esp32 kit=irservo");
  xTaskCreatePinnedToCore(watcher, "rdk", 4096, nullptr, 1, nullptr, 0);
}

void RDK::enter(const char *fn) {
  unsigned long now = millis();
  if (fn == fn_ && now - fnAt_ < 100) { fnAt_ = now; return; }   // a fast loop: once is enough
  fn_ = fn; fnAt_ = now;
  char line[96];
  snprintf(line, sizeof line, "#RDK1 FN t=%lu fn=%s", now, fn);
  say(line);
}

void RDK::report(const char *fn, const char *channel, float value) {
  char line[128];
  snprintf(line, sizeof line, "#RDK1 OUT t=%lu fn=%s ch=%s v=%.4f", millis(), fn, channel, value);
  say(line);
}

void RDK::notePinMode(uint8_t pin, uint8_t mode) {
  if (pin < 40) { g_modeSet |= 1ULL << pin; g_mode[pin] = mode; }
}
void RDK::noteRead(uint8_t pin) {
  if (pin < 40) g_read |= 1ULL << pin;
}
void RDK::noteServo(uint8_t pin, int angle, bool attach) {
  if (attach) { g_servoPin = pin; return; }
  if (angle == g_servoAngle) return;
  g_servoAngle = angle;
  char line[96];
  snprintf(line, sizeof line, "#RDK1 SERVO t=%lu pin=%d a=%d fn=%s", millis(), pin, angle, fn_[0] ? fn_ : "-");
  say(line);
}

// ═══ PIN WRAPPERS ══════════════════════════════════════════════════════
void rdk_pinMode(uint8_t pin, uint8_t mode) { rdk.notePinMode(pin, mode); pinMode(pin, mode); }
int rdk_digitalRead(uint8_t pin) { rdk.noteRead(pin); return digitalRead(pin); }
uint16_t rdk_analogRead(uint8_t pin) { rdk.noteRead(pin); return analogRead(pin); }

// ═══ SERVO: 50 Hz pulses, 0.5 ms (0°) .. 2.5 ms (180°) ═════════════════
static const int SERVO_HZ = 50, SERVO_BITS = 14;
static uint32_t dutyFor(int angle) {
  uint32_t us = 500 + (uint32_t)angle * 2000 / 180;
  return us * ((1UL << SERVO_BITS) - 1) / 20000;
}

bool RdkServo::attach(int pin) {
  pin_ = pin;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  bool ok = ledcAttach(pin, SERVO_HZ, SERVO_BITS);
#else
  ledcSetup(7, SERVO_HZ, SERVO_BITS);
  ledcAttachPin(pin, 7);
  bool ok = true;
#endif
  rdk.noteServo(pin, 0, true);
  return ok;
}

void RdkServo::write(int angle) {
  if (pin_ < 0) return;
  angle = constrain(angle, 0, 180);
  angle_ = angle;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin_, dutyFor(angle));
#else
  ledcWrite(7, dutyFor(angle));
#endif
  rdk.noteServo(pin_, angle, false);
}

#endif
