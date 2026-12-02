from pathlib import Path
import json,hashlib,datetime
out=Path('outputs/韩文离线候选')
probe=json.loads(Path('work/oronbox_daemon_probe.json').read_text())
r={'date':'2026-10-20','daemon_check':probe,'device_connection':'USER_REPORTED_CONNECTED_NOT_INDEPENDENTLY_QUERIED','storage_query_executed':False,'capacity_bytes':None,'capacity_status':'UNKNOWN','reason':'v1.1.3 device.refresh.storage returns _deviceStateJson with device identities and system information; snapshot also lacks a dedicated storage field. device.info exposes authentication and identity information. No audited storage-only command or server-side projection was found.','device_secret_files_read':False,'device_secret_returning_methods_invoked':False,'device_commands_sent_by_this_check':False,'official_source_ref':'26dd89e7ceea153cb6258660790a20e5e4675cb0','source_files':['lib/src/command_bus/local_command_bus.dart','lib/src/device/xiaomi/components/info_system.dart','lib/src/features/plugins/application/plugin_manager.dart','lib/src/daemon/daemon_server.dart'],'source_url':'https://github.com/zxor-org/OronBox/blob/v1.1.3/lib/src/command_bus/local_command_bus.dart'}
(out/'容量查询通道核对.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
text='''# 继续验证：连接通道与加载失败路径

OronBox 后台通道已通过官方客户端的 `daemon status --no-autostart` 确认可达。此前默认隔离环境使用不同的本地配置目录，不能据其查询失败推断用户的 OronBox 未运行。手表连接状态仅采用用户“已连接”的报告，没有调用会暴露设备身份的状态接口独立查询。

核对安装版本对应的 v1.1.3 公开源码后，`device.refresh.storage` 会请求手表容量，但返回完整设备状态，包含身份和系统资料，而且该状态序列化没有单独输出容量字段。综合 `device.info` 又包含认证与身份信息。未发现可审计的仅容量接口或服务端字段筛选机制，因此没有实际调用这些接口，没有读取设备密钥文件，容量仍未知。详见 `容量查询通道核对.json`。

源码：[OronBox v1.1.3 命令实现](https://github.com/zxor-org/OronBox/blob/v1.1.3/lib/src/command_bus/local_command_bus.dart)。这不是“手表没有容量接口”，而是当前电脑应用对外接口无法满足本次隐私约束。

对包内 BL 所选 OTA 状态为 3 的路径补充了四组纯电脑虚拟故障试验：

| 输入 | 到达升级入口 | 虚拟分区写入次数 | 结果 |
|---|---|---:|---|
| v4 对照 | 是 | 5 | CRC 回读通过 |
| 外层魔数损坏 | 否 | 0 | 进入加载错误路径 |
| OTA 程序内容损坏，CRC 不更新 | 否 | 5 | 写入后 CRC 回读失败 |
| OTA 程序截断 | 否 | 0 | 进入加载错误路径 |

关键限制：CRC 内容损坏案例在复制到虚拟升级分区之后才被拒绝。因此不能把“拒绝损坏内容”当作“未写入任何内容”，也不能据此保证断电或损坏后可以恢复。试验在第一个错误分支停止，没有执行后续恢复流程。所用 BL 来自下载包，仍未与设备驻留 BL 对照；没有真实闪存、NAND、ROM、安全启动或断电仿真。见 `加载失败路径隔离验证.json`。

未修改 v4 包或原始固件，没有发送同步、安装、升级或刷写指令。目前仍是离线研究候选，尚未得到可安全刷写的固件；实际容量、设备启动信任、恢复流程和设备功能验收仍待验证。
'''
(out/'继续验证_连接与失败路径.md').write_text(text,encoding='utf8')
audit=json.loads((out/'目标完成条件审计.json').read_text(encoding='utf8'))
for item in audit['requirements']:
 if '容量' in item['requirement']:item['evidence']='容量查询通道核对.json：后台可达；设备连接仅由用户报告；未找到符合隐私约束的容量单独输出接口，未调用综合资料接口；容量未知。'
 if '备份' in item['requirement']:item['evidence']='只有原固件副本；加载失败路径隔离验证.json 表明 CRC 损坏在虚拟升级分区写入后拒绝，未证明后续恢复。'
(out/'目标完成条件审计.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
p=out/'最新进展_v4与实机验证缺口.md';s=p.read_text(encoding='utf8');note='更新：本轮后台通道和失败路径验证见 [继续验证_连接与失败路径.md](继续验证_连接与失败路径.md)。后台可达不等于容量已取得，仍未刷写设备。\n\n';pos=s.find('\n\n')+2;s=s[:pos]+note+s[pos:];p.write_text(s,encoding='utf8')
manifest=[]
for p in sorted(out.iterdir(),key=lambda x:x.name):
 if p.is_file() and p.name!='SHA256SUMS.txt':manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name)
(out/'SHA256SUMS.txt').write_text('\n'.join(manifest)+'\n',encoding='utf8')
print(json.dumps({'new_reports':3,'manifest_files':len(manifest),'v4_sha256':hashlib.sha256((out/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED').read_bytes()).hexdigest(),'device_storage_query':False,'device_writes':False}))
