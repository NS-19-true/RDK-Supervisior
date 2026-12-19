"""The real-hardware supervisor (`rdk hardware`, port 8001).

A separate app from the simulator dashboard: it talks to a real ESP32 over
USB and checks one project at a time. Today: IR sensor bar → servo.
"""
