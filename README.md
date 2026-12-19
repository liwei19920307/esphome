# esphome

自用 **ESPHome 外部组件**集合，每个子目录在 `components/` 下，可直接被 `external_components` 引用。

## 引用方式（GitHub）

```yaml
external_components:
  - source: github://liwei19920307/esphome@main
    components: [yeelight_rc]
```

本地开发（clone 本仓库后）：

```yaml
external_components:
  - source:
      type: local
      path: /path/to/esphome/components
    components: [yeelight_rc]
```

> 仓库内布局为 `components/<插件名>/`。

## 组件列表

| 组件 | 说明 |
|------|------|
| [yeelight_rc](components/yeelight_rc/README.md) | Yeelight YLYK01YL（`yee-rc`）六键遥控，**支持多台**；配对 [PAIRING.md](components/yeelight_rc/PAIRING.md)，脚本 [get_bindkey.py](components/yeelight_rc/tools/get_bindkey.py)，示例 [two-remotes.yaml](examples/yeelight_rc/two-remotes.yaml) |

## 示例配置

见 [examples/yeelight_rc/](examples/yeelight_rc/)。

## 要求

- ESPHome **2024.x / 2026.x**（需 `ble_device_base`、`event`、`xiaomi_ble`）
- ESP32 + **esp-idf** 蓝牙栈（与 `bluetooth_proxy` 可同时使用）