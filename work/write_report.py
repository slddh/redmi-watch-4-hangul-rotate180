from pathlib import Path
import json,hashlib,shutil
out=Path('outputs');p=Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin');backup=out/'原始固件备份'/p.name;backup.parent.mkdir(exist_ok=True);shutil.copy2(p,backup)
b=Path('work/vela_ap.bin').read_bytes();s=b.index(b'{\n    '+bytes([34])+b'emoji-list');end=b.index(b'\x00',s);cfg=json.loads(b[s:end]);(out/'embedded_font_config.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf8')
sha=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(backup.read_bytes()).hexdigest()==sha
report='''# Redmi Watch 4 国行 1.6.161：只读固件分析

日期：2026-10-20（Asia/Seoul）。本次未连接设备接口、未上传文件、未发送 OTA 准备/刷写/重置命令，未读取设备 AuthKey、MAC 或序列号。设备型号 M2314W1、SPP 已连接等状态来自用户说明，本次没有重新查询。

## 结论

固件内三份独立 TTF 的 Unicode cmap 均没有韩文预组音节及基本 Jamo/兼容 Jamo；“缺字库”得到直接文件证据支持。已有字体可解压，存在离线补字研究入口，但尚未验证修改包会被设备接受、通知走哪条渲染路径、空间是否足够，以及失效后的完整恢复能力。因此当前不具备刷写条件；未制作可刷修改包。

## 原始文件与来源

- 原路径：`C:\\Users\\HU\\Downloads\\lchz.watch.n65_v1.6.161_full_9fd4c846.bin`
- 大小：52,606,287 字节。
- SHA-256：`9fd4c84674c968640bb5f95c563f5232a4649ebacbab90597adfd74c9351a9c2`
- Windows 下载来源标记指向 GitHub Release Assets；仓库编号经 GitHub 公共 API 解析为 `hrk666666/firmware-archives-public`。仅保留来源结论，报告不收录临时签名下载地址。
- [对应发布页](https://github.com/hrk666666/firmware-archives-public/releases/tag/firmware-lchz.watch.n65-v1.6.161-009912ec) 的资产名称、大小、完整 SHA-256 均与本地文件一致；元数据见 `source_provenance.json`。
- 此为社区镜像分发的一致性验证，尚无小米签名公钥验证或官方服务器原文件独立对照，不能据此宣称已完成厂商真实性认证。
- 原文件保持不变；`原始固件备份/` 为下载包的逐字节副本，已核对 SHA-256。它不是手表闪存、NFC 安全区、配对资料或用户数据的备份。

## 容器布局与验证

包头版本为 `1.6.161`，外层起始魔数为 `60 5A 5A 7E`。偏移 447,640 可见内部 `5A 5A 5A 7E` 容器头。根据连续路径与实际内容推导出 397 个、每个 128 字节的目录记录：从偏移 447,720 起，记录中的 32 位小端相对偏移以 447,640 为基准；路径字段从记录内 +12 开始。

397 个记录均指向范围内 ZIP 数据，均成功解压且通过各自 ZIP CRC-32 与解压长度校验。首个数据位于 498,540，最后一个条目结束于 52,606,019。条目包括触控、音频、传感器、GPS、bootloader、主程序、工厂程序、NFC 更新组件、表盘、图像、时区及字体。详见 `container_entries.csv` 和 `container_validation.json`。

容器数据块之间有额外字段，末条目结束至文件结尾还有 268 字节；其算法、作用域与可能签名尚未解析。不能简单重打 ZIP、追加字体或重算普通 CRC 后就视为有效。魔数扫描的 TTF/ROMFS 等候选本身也不是资源确认依据，本次字体判断来自目录定位、完整解压和实际 cmap 解析。

## 字体实测

| 字体 | 解压字节数 | Unicode 映射码点数 | 韩文音节 U+AC00–D7A3 | 基本中日韩统一表意文字 U+4E00–9FFF |
|---|---:|---:|---:|---:|
| MiSansW_Regular.ttf | 8,073,704 | 29,414 | 0 / 11,172 | 20,976 / 20,992 |
| MiSansW_Medium.ttf | 8,053,548 | 29,414 | 0 / 11,172 | 20,976 / 20,992 |
| MiSansW_Demibold.ttf | 22,616 | 220 | 0 / 11,172 | 0 / 20,992 |

三份字体的基本 Jamo U+1100–11FF、兼容 Jamo U+3130–318F 也均为零。测试字符串“한국어 알림 안녕하세요”的所有非空格字符均不在这些字体映射中，Regular/Medium 则含“中文通知”。这是指定字体和指定 Unicode 区间的覆盖结果，不是对所有压缩代码、动态下载字库或实际设备表现的穷尽证明。统计脚本解析 Unicode cmap 格式 4/12，并排除映射到 glyph 0 的码点。

主程序中提取到 `font_config.json`：Demibold、Semibold、Medium 均回退至 Regular，然后 Emoji_Local；Regular 回退至 Emoji_Local。详见 `embedded_font_config.json`。这使得优先研究 Regular 的增补有合理依据，但尚未追踪通知组件的字体调用、缓存、语言筛选与资源挂载路径；不能保证改 Regular 就一定修复通知。

## 安全补字的候选方法及限制

1. 首选离线对照：若取得同型号、明确地区和版本来源的全球版包，仅提取字体比较 cmap、字形度量、字体表、固件字体配置；不跨刷全球版系统/NFC/bootloader。全球版字体是否能直接用于本包仍需实测，当前未获取和验证。
2. 在原 Regular/必要时 Medium 的副本中合入有明确使用许可的韩文字形，保留所有原中文字形、原 cmap 和度量；增加完整预组音节及所需 Jamo，核对字高、基线、缺字回退、TTF 表校验、布局和渲染内存。字体内部 DSIG 若因修改失效，须单独辨识其使用方式，不等同固件签名。
3. 全量韩文可能使字体和压缩包增长。必须核对目标分区空间、加载/缓存限制、目录偏移、长度、块间校验及外层完整性字段。只补少数字符不是通用韩语通知解决方案。
4. 另加独立字体需修改回退配置，且配置当前嵌在主程序内，涉及比独立 TTF 更大的变更范围。普通应用/表盘携带字体也不能据此推断可改变系统通知字体。
5. 在封包算法和设备校验链解释清楚前，不生成或尝试安装“测试包”。保留国行其余组件是设计约束，但 NFC、米家、通知和后续官方 OTA 的兼容性仍需最终验证，无法先验保证。

## 校验与签名边界

[OronBox 公开 install_system.dart](https://github.com/zxor-org/OronBox/blob/main/lib/src/device/xiaomi/components/install_system.dart) 中，固件安装计算整包 MD5、发送 PREPARE_OTA，再传输固件；代码使用 force 和通用版本字符串，这不证明设备允许降级、允许修改包或绕过密码学签名。传输层另有 CRC；传输完整性与厂商授权是两回事。

本包主程序包含 RSA/mbedTLS 与应用包验证字符串，但部分明确属于 `app_verify.c`，不能据此断言外层 OTA 就使用同样签名。包尾 268 字节的长度也不足以确定签名算法。当前没有证明签名可绕过，也没有厂商私钥或签名服务。若固件/资源被厂商签名覆盖，修改后即便所有 CRC 正确仍可能被拒绝；不得以关掉验证或“强制升级”当作安全方案。

## 备份与原厂恢复边界

目前只完成下载包备份和哈希核对。尚无设备闪存读取备份、可验证的离线 recovery/硬件救砖流程、同版本重刷成功证据、降级规则或设备回滚机制确认。固件中出现 rollback 字符串不证明用户可用的恢复能力。NFC 卡片/安全区不能从普通 OTA 包恢复。

[小米 Redmi Watch 4 官方 FAQ](https://www.mi.com/uk/support/faq/details/KA-91528/) 对升级失败给出的路线为：重启后重试，充电并满足电量要求，必要时恢复出厂并重新配对或换手机重试；无法开机时联系售后。黑屏的官方建议包括充电超过 10 分钟、长按电源键超过 16 秒尝试强制重启。该页面为英国支持页，只能作为同系列官方故障处理参考，尚未单独确认国行 1.6.161 恢复能力。

恢复出厂会清除用户数据，不会自动把修改过的系统/字体还原为原厂包；官方 App 升级可用性也不等于能重装任意指定版本。当前没有运行以上任一操作。

若后续要推进刷写，必须先验证：原包与目标硬件/地区匹配、完整封包及验签约束、空间与字体渲染、可实际执行的原厂恢复途径，以及健康数据/设置/NFC 业务各自的备份或恢复限制；再向用户展示具体修改包、差异、哈希、恢复步骤并取得刷写批准。现阶段适合继续离线分析，不适合刷机。
'''
(out/'固件只读分析报告.md').write_text(report,encoding='utf8')
(out/'原始文件校验.sha256').write_text(sha+'  '+p.name+'\n',encoding='ascii')
print('REPORT_SAVED; ORIGINAL_AND_BACKUP_SHA256_MATCH; NO_DEVICE_ACTION')

