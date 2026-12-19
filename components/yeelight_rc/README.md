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

## 多台遥控（`MULTI_CONF`）

同一颗 ESP 可配置 **多台** YLYK01YL，每台独立 **identity MAC + bindkey**，各生成 6 个 `event` 实体。按 MiBeacon 里的身份 MAC 区分，互不干扰。

`secrets.yaml` 示例（每台遥控各跑一次 `get_bindkey.py`）：

```yaml
yeelight_rc_mac_living: "f8:24:41:d9:f2:2d"
yeelight_rc_bindkey_living: "3e369268724e823bb4a10464"
yeelight_rc_mac_bedroom: "aa:bb:cc:dd:ee:ff"
yeelight_rc_bindkey_bedroom: "0123456789abcdef01234567"
```

YAML 使用 **列表** 写法，并为每条指定 `id`（便于日志与实体区分）：

```yaml
yeelight_rc:
  - id: rc_living
    mac_address: !secret yeelight_rc_mac_living
    bindkey: !secret yeelight_rc_bindkey_living
    button_on:
      name: "客厅遥控 ON"

  - id: rc_bedroom
    mac_address: !secret yeelight_rc_mac_bedroom
    bindkey: !secret yeelight_rc_bindkey_bedroom
    button_on:
      name: "卧室遥控 ON"
```

注意：

- 只有 **在本机 BLE 扫描范围内** 的遥控会被收到；距离远的可分到另一颗 `bluetooth_proxy` 节点上各配 `yeelight_rc`。
- **不要** 用同一 `mac_address` 重复添加两条。
- 实体默认名如「遥控 ON」；多台时建议用 `button_*: name:` 或不同 `id` 区分。

完整示例：[examples/yeelight_rc/two-remotes.yaml](../../examples/yeelight_rc/two-remotes.yaml)

## 日志

- 首次匹配 MiBeacon：`已识别遥控器（MiBeacon 身份 MAC 匹配）`
- 解密失败：检查 `bindkey` 是否与该 MAC 对应

## 平台

ESP32（C3 等）+ `esp-idf`。与 `bluetooth_proxy` 共存时保留 `esp32_ble_tracker` 与足够 `max_connections`。