"""Verterra Automated Gardening Platform — backend package.

Version 1.1.0. All control logic here is hardware-agnostic: it consumes
sensor readings (real or simulated) and emits actuator commands. Nothing in
this package talks to hardware directly; the firmware layer does that over
MQTT. Simulated values are always labelled as such by the caller.
"""

__version__ = "1.1.0"
