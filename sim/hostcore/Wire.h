// Host stand-in for the Arduino Wire (I2C) library. Transactions go to the
// virtual MPU-6050, whose wiring/power/motion are set by the simulator GUI.
#ifndef RDK_HOST_WIRE_H
#define RDK_HOST_WIRE_H

#include "Arduino.h"

class TwoWire {
 public:
  void begin() {}
  void setClock(unsigned long) {}
  void beginTransmission(uint8_t address);
  void beginTransmission(int address) { beginTransmission((uint8_t)address); }
  size_t write(uint8_t b);
  uint8_t endTransmission(bool sendStop = true);
  uint8_t requestFrom(uint8_t address, uint8_t quantity, bool sendStop = true);
  uint8_t requestFrom(int address, int quantity, int sendStop = 1) {
    return requestFrom((uint8_t)address, (uint8_t)quantity, sendStop != 0);
  }
  int available();
  int read();

 private:
  uint8_t txAddr_ = 0;
  uint8_t txBuf_[32];
  uint8_t txLen_ = 0;
  uint8_t rxBuf_[32];
  uint8_t rxLen_ = 0;
  uint8_t rxPos_ = 0;
};

extern TwoWire Wire;

#endif
