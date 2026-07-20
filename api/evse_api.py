#!/usr/bin/env python3
"""Local REST API for a single-phase Deye EVSE via Solarman V5.

Confirmed holding-register mapping:
- 0x0012 (18): requested charging power, W
- 0x0026 (38): actual charging power, raw * 10 W
- 0x0029 (41): supply voltage, raw * 0.1 V
- 0x002C (44): charging voltage, raw * 0.1 V
- 0x002F (47): charging current, raw * 0.1 A
- 0x0039 (57): raw operating status
- 0x004D (77): charging flag (0=charging, 1=not charging)
- 0x004E (78): session flag (0=active, 1=stopped/idle)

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

POWER_REGISTER = int(os.getenv("POWER_REGISTER", "18"))
MIN_CURRENT = int(os.getenv("MIN_CURRENT", "5"))
MAX_CURRENT = int(os.getenv("MAX_CURRENT", "30"))
NOMINAL_VOLTAGE = int(os.getenv("NOMINAL_VOLTAGE", "230"))

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8765"))

REG_ACTUAL_POWER = 38
REG_SUPPLY_VOLTAGE = 41
REG_CHARGING_VOLTAGE = 44
REG_CHARGING_CURRENT = 47
REG_STATUS_RAW = 57
REG_CHARGING_FLAG = 77
REG_SESSION_FLAG = 78


def connect() -> PySolarmanV5:
    return PySolarmanV5(
        IP,
        LOGGER_SERIAL,
        port=PORT,
        mb_slave_id=SLAVE_ID,
        socket_timeout=10,
        auto_reconnect=True,
    )


def read_holding(device: PySolarmanV5, register: int, quantity: int = 1) -> list[int]:
    return [int(value) for value in device.read_holding_registers(register, quantity)]


def read_power_limit(device: PySolarmanV5) -> int:
    return read_holding(device, POWER_REGISTER, 1)[0]


def read_live_status(device: PySolarmanV5) -> dict[str, Any]:
    # Read one verified contiguous block in a single Modbus request.
    values = read_holding(device, POWER_REGISTER, REG_SESSION_FLAG - POWER_REGISTER + 1)

    def reg(address: int) -> int:
        return values[address - POWER_REGISTER]

    requested_power_w = reg(POWER_REGISTER)
    actual_power_w = reg(REG_ACTUAL_POWER) * 10
    supply_voltage_v = round(reg(REG_SUPPLY_VOLTAGE) * 0.1, 1)
    charging_voltage_v = round(reg(REG_CHARGING_VOLTAGE) * 0.1, 1)
    charging_current_a = round(reg(REG_CHARGING_CURRENT) * 0.1, 1)
    charging_flag = reg(REG_CHARGING_FLAG)
    session_flag = reg(REG_SESSION_FLAG)

    return {
        "requested_power_w": requested_power_w,
        "requested_current_a": (
            round(requested_power_w / NOMINAL_VOLTAGE, 1) if requested_power_w else 0.0
        ),
        "actual_power_w": actual_power_w,
        "supply_voltage_v": supply_voltage_v,
        "charging_voltage_v": charging_voltage_v,
        "charging_current_a": charging_current_a,
        "status_raw": reg(REG_STATUS_RAW),
        "charging_flag": charging_flag,
        "session_flag": session_flag,
        "charging_active": charging_flag == 0 and actual_power_w > 0,
    }


def write_power(device: PySolarmanV5, power_w: int) -> None:
    if not 0 <= power_w <= MAX_CURRENT * NOMINAL_VOLTAGE:
        raise ValueError("Requested power is outside configured limits")

    device.write_multiple_holding_registers(
        register_addr=POWER_REGISTER,
        values=[power_w],
    )


def response_after_write(
    device: PySolarmanV5,
    before_w: int,
    power_w: int,
) -> tuple[dict[str, Any], int]:
    after_w = read_power_limit(device)
    ok = after_w == power_w

    return {
        "ok": ok,
        "register": POWER_REGISTER,
        "before_w": before_w,
        "after_w": after_w,
        "requested_power_w": power_w,
        "requested_current_a": round(power_w / NOMINAL_VOLTAGE, 1) if power_w else 0.0,
        "charging_enabled": power_w > 0,
    }, (200 if ok else 502)


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "deye-evse-api"})


@app.get("/status")
def status():
    device = connect()
    try:
        return jsonify({"ok": True, **read_live_status(device)})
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
        return (
            jsonify(
                {
                    "ok": False,
                    "error": f"Допустимі значення: 0 або {MIN_CURRENT}–{MAX_CURRENT} A",
                }
            ),
            400,
        )

    power_w = amps * NOMINAL_VOLTAGE
    device = connect()

    try:
        before_w = read_power_limit(device)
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
        before_w = read_power_limit(device)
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
    power_w = amps * NOMINAL_VOLTAGE
    device = connect()

    try:
        before_w = read_power_limit(device)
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
