# Yeelight 遥控：获取 beacon key（bindkey）

`yeelight_rc` 组件需要两个手工配置项：

| 配置 | 说明 |
|------|------|
| `mac_address` | MiBeacon **身份 MAC**（广播 `0xFE95` 里带的 6 字节，不是每次变化的 BLE 连接地址） |
| `bindkey` | **12 字节** AES 密钥，**24 位十六进制**，无空格 |

密钥只需读取 **一次**（除非恢复出厂）。读取后写入 ESPHome `secrets.yaml`，固件里不负责 GATT 配对。

## 1. 遥控进入配对模式

1. 按住 **OFF + M**（电源键 + M 键），直到指示灯 **慢闪**。
2. 将遥控放在 **带原生蓝牙的电脑** 旁（Mac 笔记本或 USB 蓝牙棒），不要只靠远处的 `bluetooth_proxy` 做本次读取。

## 2. 本机运行脚本

仓库路径：

`components/yeelight_rc/tools/get_bindkey.py`

```bash
cd /path/to/esphome/components/yeelight_rc/tools
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python get_bindkey.py
```

脚本会扫描约 30 秒，连接信号最强的 `yee-rc`，走 GATT 读出 **MAC**、**bindkey**、固件版本，并打印可直接粘贴的 `secrets` 片段。

## 3. 写入 secrets 并刷机

`secrets.yaml` 示例：

```yaml
yeelight_rc_mac: "f8:24:41:d9:f2:2d"
yeelight_rc_bindkey: "3e369268724e823bb4a10464"
```

设备 YAML 见 [README.md](README.md)。OTA/刷机后按任意键，串口日志应出现 `已识别遥控器`。

### 多台遥控

每台分别进入配对模式，**逐台**运行 `get_bindkey.py`（一次只放一台在慢闪，避免扫到多台混在一起）。在 `secrets.yaml` 里用不同名字保存，例如：

```yaml
yeelight_rc_mac_living: "..."
yeelight_rc_bindkey_living: "..."
yeelight_rc_mac_bedroom: "..."
yeelight_rc_bindkey_bedroom: "..."
```

YAML 里用列表配置多条 `yeelight_rc`，见 [README.md § 多台遥控](README.md#多台遥控multiconf)。

## 常见问题

| 现象 | 处理 |
|------|------|
| 扫描不到 `yee-rc` | 确认慢闪；关掉米家 App；贴近本机蓝牙 |
| GATT 超时 | 换 Mac/本机蓝牙，不要用 HA 代理做配对 |
| 有广播但解密失败 | `mac_address` 必须用脚本输出的 **identity MAC**；`bindkey` 24 位 hex、与该机配对读出的一致 |
| 按键无实体 | 确认已配置 `esp32_ble_tracker`；遥控在 ESP 扫描范围内 |

## 依赖

- Python 3.10+
- [Bleak](https://github.com/hbldh/bleak)（见 `tools/requirements.txt`）