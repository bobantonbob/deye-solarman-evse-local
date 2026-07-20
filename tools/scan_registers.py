#!/usr/bin/env python3
"""Read a bounded range of holding registers. Read-only by design."""

from __future__ import annotations

import argparse
import os
from pysolarmanv5 import PySolarmanV5


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=lambda value: int(value, 0), default=0)
    parser.add_argument("--count", type=int, default=80)
    parser.add_argument("--chunk", type=int, default=20)
    args = parser.parse_args()

    if args.count < 1 or args.count > 500:
        raise SystemExit("--count must be between 1 and 500")

    device = PySolarmanV5(
        os.getenv("EVSE_IP", "192.168.1.208"),
        int(os.environ["LOGGER_SERIAL"]),
        port=int(os.getenv("SOLARMAN_PORT", "8899")),
        mb_slave_id=int(os.getenv("MODBUS_SLAVE_ID", "3")),
        socket_timeout=10,
        auto_reconnect=True,
    )

    try:
        remaining = args.count
        address = args.start
        while remaining:
            quantity = min(args.chunk, remaining)
            values = device.read_holding_registers(address, quantity)
            for offset, value in enumerate(values):
                current = address + offset
                print(f"DEC {current:05d} | HEX 0x{current:04X} | RAW {value:05d} | 0x{value:04X}")
            address += quantity
            remaining -= quantity
    finally:
        device.disconnect()


if __name__ == "__main__":
    main()
