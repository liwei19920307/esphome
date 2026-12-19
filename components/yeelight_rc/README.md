# yeelight_rc

在 ESP32 上被动监听 **Yeelight YLYK01YL**（广播名 `yee-rc`）。配置 **身份 MAC** + **12 字节 beacon key** 后解密按键，自动注册 6 个 Home Assistant `event` 实体（经 ESP `api` 同步）。

**首次使用请先读 [PAIRING.md](PAIRING.md)**：用 `tools/get_bindkey.py` 在本机蓝牙上读出密钥。

## 安装

```yaml
external_components:
  - source: github://liwei19920307/esphome@main
    components: [yeelight_rc]

esp32_ble_tracker:
  scan_parameters:
    active: true

yeelight_rc:
  mac_address: !secret yeelight_rc_mac
  bindkey: !secret yeelight_rc_bindkey
```

`bindkey` 为 **24 位十六进制**（12 字节）。获取方式：

```bash
pip install -r components/yeelight_rc/tools/requirements.txt
python components/yeelight_rc/tools/get_bindkey.py
```

可选：为某键自定义名称

```yaml
  button_on:
    name: "客厅灯 开"
```

## 日志

- 首次匹配 MiBeacon：`已识别遥控器（MiBeacon 身份 MAC 匹配）`
- 解密失败：检查 `bindkey` 是否与该 MAC 对应

## 平台

ESP32（C3 等）+ `esp-idf`。与 `bluetooth_proxy` 共存时保留 `esp32_ble_tracker` 与足够 `max_connections`。