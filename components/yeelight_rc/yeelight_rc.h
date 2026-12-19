#pragma once

#include "esphome/components/ble_device_base/ble_device.h"
#include "esphome/components/event/event.h"
#include "esphome/core/component.h"

#include <cstdint>

namespace esphome::yeelight_rc {

static constexpr uint16_t YLYK01YL_PRODUCT_ID = 0x0153;

class YeelightRcRemote final : public Component, public ble_device_base::ESPBTDeviceListener {
 public:
  void set_address(uint64_t address) { this->identity_address_ = address; }
  void set_bindkey(const char *bindkey_hex);
  void set_button_event(uint8_t index, event::Event *ev);

  bool parse_device(const ble_device_base::ESPBTDevice &device) override;
  void dump_config() override;

 protected:
  bool parse_fe95_(const ble_device_base::ServiceData &service_data, const char *addr_str);

  uint64_t identity_address_{0};
  uint8_t bindkey_[16]{};
  uint8_t last_frame_{0xFF};
  bool have_frame_{false};
  bool seen_{false};
  event::Event *buttons_[6]{nullptr, nullptr, nullptr, nullptr, nullptr, nullptr};
};

}  // namespace esphome::yeelight_rc