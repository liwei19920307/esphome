#!/usr/bin/env python3
"""Scan + GATT read beacon key for Yeelight YLYK01YL (yee-rc) on native Bluetooth.

Use on Mac / PC with local adapter. ESPHome bluetooth_proxy often cannot complete
GATT pairing; run this once, then put MAC + bindkey in secrets.yaml for yeelight_rc.
"""

from __future__ import annotations

import asyncio
import random
import sys

from bleak import BleakClient, BleakScanner
from bleak.uuids import normalize_uuid_16

PRODUCT_ID = 0x0153
SCAN_SECONDS = 30.0

HANDLE_AUTH = normalize_uuid_16(0x0001)
HANDLE_FIRMWARE_VERSION = normalize_uuid_16(0x0004)
HANDLE_AUTH_INIT = normalize_uuid_16(0x0010)
HANDLE_BEACON_KEY = normalize_uuid_16(0x0014)
MI_KEY1 = bytes([0x90, 0xCA, 0x85, 0xDE])
MI_KEY2 = bytes([0x92, 0xAB, 0x54, 0xFA])
FE95_UUID = "0000fe95-0000-1000-8000-00805f9b34fb"
FE95_SHORT = "fe95"


def format_mac(mac: str) -> str:
    parts = mac.replace("-", ":").split(":")
    return ":".join(f"{int(p, 16):02x}" for p in parts)


def fe95_payload(service_data: dict) -> bytes | None:
    for key in (FE95_UUID, FE95_SHORT):
        if key in service_data:
            return bytes(service_data[key])
    for key, val in service_data.items():
        if "fe95" in str(key).lower():
            return bytes(val)
    return None


def mac_from_fe95(service_data: bytes) -> str | None:
    if len(service_data) < 11:
        return None
    mac_bytes = service_data[5:11][::-1]
    return format_mac(":".join(f"{b:02x}" for b in mac_bytes))


def mac_from_ad(service_data: dict, address: str) -> str:
    raw = fe95_payload(service_data)
    if raw:
        mac = mac_from_fe95(raw)
        if mac:
            return mac
    return format_mac(address)


def _reverse_mac(mac: str) -> bytes:
    parts = mac.split(":")
    return bytes(int(parts[len(parts) - i], 16) for i in range(1, len(parts) + 1))


def _mix_a(mac: bytes, product_id: int) -> bytes:
    return bytes(
        [
            mac[0],
            mac[2],
            mac[5],
            product_id & 0xFF,
            product_id & 0xFF,
            mac[4],
            mac[5],
            mac[1],
        ]
    )


def _cipher_init(key: bytes) -> bytearray:
    perm = bytearray(range(256))
    j = 0
    key_len = len(key)
    for i in range(256):
        j = (j + perm[i] + key[i % key_len]) & 0xFF
        perm[i], perm[j] = perm[j], perm[i]
    return perm


def _cipher_crypt(data: bytes, perm: bytearray) -> bytes:
    index1 = 0
    index2 = 0
    out = bytearray()
    for b in data:
        index1 = (index1 + 1) & 0xFF
        index2 = (index2 + perm[index1]) & 0xFF
        perm[index1], perm[index2] = perm[index2], perm[index1]
        idx = (perm[index1] + perm[index2]) & 0xFF
        out.append(b ^ perm[idx])
    return bytes(out)


def _cipher(key: bytes, data: bytes) -> bytes:
    return _cipher_crypt(data, _cipher_init(key))


async def auth_read_beacon_key(
    client: BleakClient,
    mac: str,
    *,
    on_progress,
) -> tuple[str, str]:
    def log(msg: str) -> None:
        if on_progress:
            on_progress(msg)

    rev = _reverse_mac(format_mac(mac))
    token = bytes(random.randint(0, 255) for _ in range(12))
    loop = asyncio.get_running_loop()
    future: asyncio.Future[bytes] = loop.create_future()

    def _on_notify(_handle: int, data: bytearray) -> None:
        if not future.done():
            future.set_result(bytes(data))

    log("GATT：认证初始化…")
    await client.write_gatt_char(HANDLE_AUTH_INIT, MI_KEY1, response=True)
    await client.start_notify(HANDLE_AUTH, _on_notify)
    await client.write_gatt_char(
        HANDLE_AUTH, _cipher(_mix_a(rev, PRODUCT_ID), token), response=True
    )
    log("GATT：等待遥控应答…")
    await asyncio.wait_for(future, 20.0)
    log("GATT：读取 beacon key…")
    await client.write_gatt_char(HANDLE_AUTH, _cipher(token, MI_KEY2), response=True)
    beacon_key = _cipher(token, await client.read_gatt_char(HANDLE_BEACON_KEY)).hex()
    firmware_raw = _cipher(token, await client.read_gatt_char(HANDLE_FIRMWARE_VERSION))
    firmware = firmware_raw.decode(errors="replace").split("\x00", 1)[0]
    return beacon_key, firmware


async def main() -> int:
    print(f"扫描 {SCAN_SECONDS}s：OFF+M 慢闪，遥控靠近本机…", flush=True)
    found: list[tuple[object, str, int]] = []

    def on_detect(device, advertisement_data) -> None:
        name = (advertisement_data.local_name or device.name or "").lower()
        if name != "yee-rc":
            return
        sd = dict(advertisement_data.service_data or {})
        identity = mac_from_ad(sd, device.address)
        rssi = advertisement_data.rssi
        print(
            f"  yee-rc BLE={device.address} identity={identity} RSSI={rssi}",
            flush=True,
        )
        found.append((device, identity, rssi))

    async with BleakScanner(detection_callback=on_detect):
        await asyncio.sleep(SCAN_SECONDS)

    if not found:
        print("未发现 yee-rc。", file=sys.stderr)
        return 1

    device, mac, _ = max(found, key=lambda x: x[2])
    print(f"\n连接 {device.address}，配置 MAC {mac} …", flush=True)

    async with BleakClient(device, timeout=35.0) as client:
        bindkey, fw = await auth_read_beacon_key(
            client, mac, on_progress=lambda m: print(f"  {m}", flush=True)
        )

    print("\n--- 写入 ESPHome secrets.yaml ---")
    print(f"yeelight_rc_mac: \"{mac}\"")
    print(f"yeelight_rc_bindkey: \"{bindkey}\"")
    print(f"\n固件: {fw}")
    print("\nYAML 使用 identity MAC（上式 yeelight_rc_mac），不是 BLE 轮换地址。")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))