#include "yeelight_rc.h"

#include "esphome/components/event/event.h"
#include "esphome/components/xiaomi_ble/xiaomi_ble.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

#include <cstring>
#include <strings.h>
#include <vector>

namespace esphome::yeelight_rc {

static const char *const TAG = "yeelight_rc";

static const char *const BUTTON_NAMES[6] = {"on", "off", "brightness", "plus", "M", "min"};

static bool yeelight_rc_decrypt_payload(std::vector<uint8_t> &payload, const uint8_t *bindkey, uint64_t address) {
#ifdef YEELIGHT_RC_XIAOMI_DECRYPT_V2
  return xiaomi_ble::decrypt_xiaomi_payload(payload.data(), payload.size(), bindkey, address);
#else
  return xiaomi_ble::decrypt_xiaomi_payload(payload, bindkey, address);
#endif
}

static const char *press_type_name(uint8_t press_type) {
  switch (press_type) {
    case 0:
      return "press";
    case 1:
      return "double_press";
    case 2:
      return "long_press";
    default:
      return nullptr;
  }
}

static optional<uint64_t> identity_from_fe95(const std::vector<uint8_t> &raw) {
  if (raw.size() < 11)
    return {};
  uint8_t mac[6];
  for (int i = 0; i < 6; i++)
    mac[i] = raw[10 - i];
  return uint64_t(mac[0]) << 40 | uint64_t(mac[1]) << 32 | uint64_t(mac[2]) << 24 | uint64_t(mac[3]) << 16 |
         uint64_t(mac[4]) << 8 | uint64_t(mac[5]);
}

void YeelightRcRemote::set_bindkey(const char *bindkey_hex) {
  memset(this->bindkey_, 0, sizeof(this->bindkey_));
  parse_hex(bindkey_hex, this->bindkey_, 12);
}

void YeelightRcRemote::set_button_event(uint8_t index, event::Event *ev) {
  if (index < 6)
    this->buttons_[index] = ev;
}

void YeelightRcRemote::dump_config() {
  uint8_t mac[MAC_ADDRESS_SIZE];
  mac[5] = (uint8_t) (this->identity_address_ >> 40);
  mac[4] = (uint8_t) (this->identity_address_ >> 32);
  mac[3] = (uint8_t) (this->identity_address_ >> 24);
  mac[2] = (uint8_t) (this->identity_address_ >> 16);
  mac[1] = (uint8_t) (this->identity_address_ >> 8);
  mac[0] = (uint8_t) (this->identity_address_ >> 0);
  char mac_buf[MAC_ADDRESS_PRETTY_BUFFER_SIZE];
  format_mac_addr_upper(mac, mac_buf);
  ESP_LOGCONFIG(TAG, "Yeelight YLYK01YL — 监听广播名 yee-rc，身份 MAC %s", mac_buf);
  for (uint8_t i = 0; i < 6; i++) {
    if (this->buttons_[i] != nullptr) {
      LOG_EVENT("  ", BUTTON_NAMES[i], this->buttons_[i]);
    }
  }
}

bool YeelightRcRemote::parse_device(const ble_device_base::ESPBTDevice &device) {
  const auto name = device.get_name();
  if (name.empty() || strcasecmp(name.c_str(), "yee-rc") != 0)
    return false;

  char addr_buf[MAC_ADDRESS_PRETTY_BUFFER_SIZE];
  const char *addr_str = device.address_str_to(addr_buf);

  for (auto &service_data : device.get_service_datas()) {
    if (this->parse_fe95_(service_data, addr_str))
      return true;
  }
  return false;
}

bool YeelightRcRemote::parse_fe95_(const ble_device_base::ServiceData &service_data, const char *addr_str) {
  if (!service_data.uuid.contains(0x95, 0xFE))
    return false;

  auto raw = service_data.data;
  if (raw.size() < 11)
    return false;

  if (!(raw[0] & 0x40))
    return false;

  auto identity = identity_from_fe95(raw);
  if (!identity.has_value() || *identity != this->identity_address_)
    return false;

  const uint16_t product_id = encode_uint16(raw[3], raw[2]);
  if (product_id != YLYK01YL_PRODUCT_ID)
    return false;

  if (!this->seen_) {
    this->seen_ = true;
    ESP_LOGI(TAG, "已识别遥控器（MiBeacon 身份 MAC 匹配）");
  }

  if (this->have_frame_ && this->last_frame_ == raw[4])
    return false;

  std::vector<uint8_t> payload = raw;
  const bool encrypted = payload[0] & 0x08;
  if (encrypted) {
    if (!yeelight_rc_decrypt_payload(payload, this->bindkey_, this->identity_address_)) {
      ESP_LOGW(TAG, "MiBeacon 解密失败，请检查 bindkey 是否为该 MAC 的 12 字节 beacon key");
      return false;
    }
  }

  this->last_frame_ = raw[4];
  this->have_frame_ = true;

  const bool has_capability = payload[0] & 0x20;
  int offset = has_capability ? 12 : 11;
  if (offset >= static_cast<int>(payload.size()))
    return false;

  bool fired = false;
  int remaining = static_cast<int>(payload.size()) - offset;
  int pos = offset;

  while (remaining > 3) {
    const uint8_t len = payload[pos + 2];
    if (len < 1 || len > 4 || remaining < 3 + len)
      break;

    const uint16_t value_type = encode_uint16(payload[pos + 1], payload[pos]);
    const uint8_t *data = &payload[pos + 3];

    if (value_type == 0x1001 && len == 3) {
      const uint8_t button_type = data[0];
      const uint8_t press_type = data[2];
      const char *ptype = press_type_name(press_type);
      if (ptype != nullptr && button_type < 6 && this->buttons_[button_type] != nullptr) {
        ESP_LOGD(TAG, "按键 %s → %s", BUTTON_NAMES[button_type], ptype);
        this->buttons_[button_type]->trigger(ptype);
        fired = true;
      }
    }

    remaining -= 3 + len;
    pos += 3 + len;
  }

  return fired;
}

}  // namespace esphome::yeelight_rc