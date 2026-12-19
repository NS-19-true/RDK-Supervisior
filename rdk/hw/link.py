"""═══ THE USB LINK TO THE ESP32 ═════════════════════════════════════════
What it is:  a background thread that finds the ESP32's serial port, reads
             its lines and hands each one to a callback. If the cable is
             pulled out it keeps looking and reconnects by itself.
Which port:  --serial PATH if given; otherwise the first USB serial port
             that looks like an ESP32 board (CP210x, CH340, FTDI, or any
             /dev/ttyUSB* /dev/ttyACM*).
"""
from __future__ import annotations

import threading
import time
from typing import Callable

BAUD = 115200
_USB_CHIPS = ("cp210", "ch340", "ch341", "ch910", "ftdi", "ft232", "usb serial", "usb-serial", "uart")


def find_port() -> str | None:
    """The most likely ESP32 port, or None."""
    try:
        from serial.tools import list_ports
    except ImportError:
        return None
    best = None
    for p in list_ports.comports():
        text = f"{p.device} {p.description} {p.manufacturer or ''} {p.product or ''}".lower()
        if any(c in text for c in _USB_CHIPS) or (p.vid is not None and p.vid in (0x10C4, 0x1A86, 0x0403, 0x303A)):
            return p.device
        if best is None and ("ttyusb" in text or "ttyacm" in text or "usbserial" in text or "usbmodem" in text):
            best = p.device
    return best


class SerialLink:
    def __init__(self, on_line: Callable[[str], None], on_status: Callable[[bool, str | None, str], None],
                 path: str | None = None) -> None:
        self.on_line, self.on_status, self.path = on_line, on_status, path
        self.port: str | None = None
        self.connected = False
        self.note = "looking for the ESP32…"
        self._stop = threading.Event()
        self._ser = None
        self.thread = threading.Thread(target=self._run, daemon=True, name="rdk-serial")

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()
        try:
            self._ser and self._ser.close()
        except Exception:
            pass

    def _status(self, connected: bool, port: str | None, note: str) -> None:
        if (connected, port, note) != (self.connected, self.port, self.note):
            self.connected, self.port, self.note = connected, port, note
            self.on_status(connected, port, note)

    def _run(self) -> None:
        try:
            import serial
        except ImportError:
            self._status(False, None, "pyserial is not installed: pip install pyserial")
            return
        while not self._stop.is_set():
            port = self.path or find_port()
            if not port:
                self._status(False, None, "no ESP32 found: plug in the USB cable")
                time.sleep(1.0)
                continue
            try:
                self._ser = serial.Serial(port, BAUD, timeout=0.5)
            except Exception as e:     # busy (Arduino IDE serial monitor open?), no permission, gone
                msg = str(e)
                if "Permission" in msg or "Errno 13" in msg:
                    note = f"no permission for {port}: sudo usermod -aG dialout $USER, then log out and in"
                elif "busy" in msg.lower() or "Errno 16" in msg:
                    note = f"{port} is busy: close the Arduino IDE serial monitor"
                else:
                    note = f"can't open {port}: {msg}"
                self._status(False, port, note)
                time.sleep(1.5)
                continue
            self._status(True, port, f"connected on {port}")
            buf = b""
            try:
                while not self._stop.is_set():
                    chunk = self._ser.read(self._ser.in_waiting or 1)   # whatever has arrived, at once
                    if not chunk:
                        continue
                    buf += chunk
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        self.on_line(raw.decode("utf-8", "replace").rstrip("\r"))
            except Exception:
                pass
            try:
                self._ser.close()
            except Exception:
                pass
            self._status(False, port, "the ESP32 was unplugged: looking for it again…")
            time.sleep(0.5)
