import esphome.codegen as cg
from esphome.components import ble_device_base, event
import esphome.config_validation as cv
from esphome.const import (
    CONF_BINDKEY,
    CONF_DISABLED_BY_DEFAULT,
    CONF_ID,
    CONF_MAC_ADDRESS,
    CONF_NAME,
)
from esphome.core import ID
from esphome.types import ConfigType

CODEOWNERS = ["@liwei19920307"]
AUTO_LOAD = ["ble_device_base", "event", "xiaomi_ble"]

DOMAIN = "yeelight_rc"
MULTI_CONF = True

ns = cg.esphome_ns.namespace("yeelight_rc")
YeelightRcRemote = ns.class_(
    "YeelightRcRemote", ble_device_base.ESPBTDeviceListener, cg.Component
)

CONF_BUTTON_ON = "button_on"
CONF_BUTTON_OFF = "button_off"
CONF_BUTTON_BRIGHTNESS = "button_brightness"
CONF_BUTTON_M = "button_m"
CONF_BUTTON_PLUS = "button_plus"
CONF_BUTTON_MIN = "button_min"

BUTTONS: tuple[tuple[str, str], ...] = (
    (CONF_BUTTON_ON, "遥控 ON"),
    (CONF_BUTTON_OFF, "遥控 OFF"),
    (CONF_BUTTON_BRIGHTNESS, "遥控 色温"),
    (CONF_BUTTON_M, "遥控 M"),
    (CONF_BUTTON_PLUS, "遥控 +"),
    (CONF_BUTTON_MIN, "遥控 -"),
)


def _beacon_key(value):
    value = cv.string_strict(value).replace(" ", "").replace(":", "").lower()
    if len(value) != 24:
        raise cv.Invalid("beacon key 须为 12 字节（24 位十六进制，不含空格）")
    try:
        bytes.fromhex(value)
    except ValueError as err:
        raise cv.Invalid("beacon key 须为十六进制") from err
    return value


def _button_event_schema(default_name: str) -> cv.Schema:
    return event.event_schema(class_=event.Event).extend(
        {cv.Optional(CONF_NAME, default=default_name): cv.string}
    )


CONFIG_SCHEMA = cv.All(
    ble_device_base.rename_legacy_hub_id("yeelight_rc"),
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(YeelightRcRemote),
            cv.Required(CONF_MAC_ADDRESS): cv.mac_address,
            cv.Required(CONF_BINDKEY): _beacon_key,
            **{
                cv.Optional(key): _button_event_schema(label)
                for key, label in BUTTONS
            },
        }
    )
    .extend(cv.COMPONENT_SCHEMA)
    .extend(ble_device_base.BLE_DEVICE_SCHEMA),
)


def _xiaomi_decrypt_v2() -> bool:
    """Match xiaomi_ble header: buffer API added in newer ESPHome builds."""
    import esphome
    from pathlib import Path

    header = (
        Path(esphome.__file__).resolve().parent
        / "components"
        / "xiaomi_ble"
        / "xiaomi_ble.h"
    )
    try:
        text = header.read_text(encoding="utf-8")
    except OSError:
        return False
    return "size_t size" in text and "uint8_t *raw" in text


async def to_code(config: ConfigType) -> None:
    if _xiaomi_decrypt_v2():
        cg.add_define("YEELIGHT_RC_XIAOMI_DECRYPT_V2")

    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await ble_device_base.register_ble_device(var, config)

    cg.add(var.set_address(config[CONF_MAC_ADDRESS].as_hex))
    cg.add(var.set_bindkey(config[CONF_BINDKEY]))

    for idx, (key, default_label) in enumerate(BUTTONS):
        sub = dict(config.get(key) or {})
        name = sub.get(CONF_NAME, default_label)
        if CONF_ID not in sub:
            sub[CONF_ID] = ID(
                f"{config[CONF_ID].id}_{key}", type=event.Event, is_manual=True
            )
        sub.setdefault(CONF_NAME, name)
        sub.setdefault(CONF_DISABLED_BY_DEFAULT, False)
        btn = await event.new_event(
            sub, event_types=["press", "double_press", "long_press"]
        )
        cg.add(var.set_button_event(idx, btn))