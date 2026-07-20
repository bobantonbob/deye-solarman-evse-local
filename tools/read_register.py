#!/usr/bin/env python3
"""Read one or more holding registers without writing anything."""

from __future__ import annotations

import argparse
import os
from pysolarmanv5 import PySolarmanV5


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("--count", type=int, default=1)
    args = parser.parse_args()

    device = PySolarmanV5(
        os.getenv("EVSE_IP", "192.168.1.208"),
        int(os.environ["LOGGER_SERIAL"]),
        port=int(os.getenv("SOLARMAN_PORT", "8899")),
        mb_slave_id=int(os.getenv("MODBUS_SLAVE_ID", "3")),
        socket_timeout=10,
        auto_reconnect=True,
    )
    try:
        values = device.read_holding_registers(args.address, args.count)
        for offset, value in enumerate(values):
            address = args.address + offset
            print(f"DEC {address:05d} | HEX 0x{address:04X} | RAW {value:05d} | 0x{value:04X}")
    finally:
        device.disconnect()


if __name__ == "__main__":
    main()
