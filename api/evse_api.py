#!/usr/bin/env python3
"""Local REST API for a single-phase Deye EVSE via Solarman V5.

Confirmed test mapping:
- Holding register 18 stores requested charging power in watts.
- 0 W stops charging.
- current in amperes is converted to power using nominal voltage.

Do not expose this API directly to the public internet.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from flask import Flask, jsonify, request
from pysolarmanv5 import PySolarmanV5

app = Flask(__name__)
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
LOGGER = logging.getLogger("deye_evse_api")

IP = os.getenv("EVSE_IP", "192.168.1.208")
LOGGER_SERIAL = int(os.environ["LOGGER_SERIAL"])
PORT = int(os.getenv("SOLARMAN_PORT", "8899"))
SLAVE_ID = int(os.getenv("MODBUS_SLAVE_ID", "3"))
REGISTER = int(os.getenv("POWER_REGISTER", "18"))
MIN_CURRENT = int(os.getenv("MIN_CURRENT", "5"))
MAX_CURRENT = int(os.getenv("MAX_CURRENT", "30"))
VOLTAGE = int(os.getenv("NOMINAL_VOLTAGE", "230"))
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8765"))


def connect() -> PySolarmanV5:
    return PySolarmanV5(
        IP,
        LOGGER_SERIAL,
        port=PORT,
        mb_slave_id=SLAVE_ID,
        socket_timeout=10,
        auto_reconnect=True,
    )


def read_power(device: PySolarmanV5) -> int:
    return int(device.read_holding_registers(REGISTER, 1)[0])


def write_power(device: PySolarmanV5, power_w: int) -> None:
    if not 0 <= power_w <= MAX_CURRENT * VOLTAGE:
        raise ValueError("Requested power is outside configured limits")
    device.write_multiple_holding_registers(
        register_addr=REGISTER,
        values=[power_w],
    )


def response_after_write(device: PySolarmanV5, before_w: int, power_w: int) -> tuple[dict[str, Any], int]:
    after_w = read_power(device)
    ok = after_w == power_w
    return {
        "ok": ok,
        "register": REGISTER,
        "before_w": before_w,
        "after_w": after_w,
        "requested_power_w": power_w,
        "requested_current_a": round(power_w / VOLTAGE, 1) if power_w else 0,
        "charging_enabled": power_w > 0,
    }, 200 if ok else 502


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "deye-evse-api"})


@app.get("/status")
def status():
    device = connect()
    try:
        power_w = read_power(device)
        return jsonify(
            {
                "ok": True,
                "register": REGISTER,
                "power_w": power_w,
                "current_a": round(power_w / VOLTAGE, 1),
                "charging_enabled": power_w > 0,
            }
        )
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Unable to read EVSE status")
        return jsonify({"ok": False, "error": str(exc)}), 502
    finally:
        device.disconnect()


@app.post("/set")
def set_current():
    data = request.get_json(silent=True) or {}
    try:
        amps = int(data["amps"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"ok": False, "error": "Передай amps як ціле число"}), 400

    if amps != 0 and not MIN_CURRENT <= amps <= MAX_CURRENT:
        return jsonify(
            {
                "ok": False,
                "error": f"Допустимі значення: 0 або {MIN_CURRENT}–{MAX_CURRENT} A",
            }
        ), 400

    power_w = amps * VOLTAGE
    device = connect()
    try:
        before_w = read_power(device)
        write_power(device, power_w)
        payload, status_code = response_after_write(device, before_w, power_w)
        return jsonify(payload), status_code
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Unable to set EVSE current")
        return jsonify({"ok": False, "error": str(exc)}), 502
    finally:
        device.disconnect()


@app.post("/stop")
def stop_charging():
    device = connect()
    try:
        before_w = read_power(device)
        write_power(device, 0)
        payload, status_code = response_after_write(device, before_w, 0)
        return jsonify(payload), status_code
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Unable to stop charging")
        return jsonify({"ok": False, "error": str(exc)}), 502
    finally:
        device.disconnect()


@app.post("/start")
def start_charging():
    data = request.get_json(silent=True) or {}
    try:
        amps = int(data.get("amps", 6))
    except (TypeError, ValueError):
        amps = 6

    amps = max(MIN_CURRENT, min(MAX_CURRENT, amps))
    power_w = amps * VOLTAGE
    device = connect()
    try:
        before_w = read_power(device)
        write_power(device, power_w)
        payload, status_code = response_after_write(device, before_w, power_w)
        return jsonify(payload), status_code
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Unable to start charging")
        return jsonify({"ok": False, "error": str(exc)}), 502
    finally:
        device.disconnect()


if __name__ == "__main__":
    app.run(host=API_HOST, port=API_PORT, debug=False)
