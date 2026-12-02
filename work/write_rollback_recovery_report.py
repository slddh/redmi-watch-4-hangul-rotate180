from pathlib import Path
import json,hashlib
out=Path('outputs/韩文离线候选');r=json.loads((out/'资源失败与组件回滚控制流程验证.json').read_text(encoding='utf8'));ok,bad=r['results'];source=json.loads(Path('work/oronbox_firmware_source_provenance.json').read_text());p=out/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED';sha=hashlib.sha256(p.read_bytes()).hexdigest();assert sha=='e3ba9a487c44d8fe49b9919c73693a6c3750f51f8e5647dce01a380edbd6d11c'
md='''# 继续验证：资源失败后，组件回滚不等于字体恢复

本轮没有修改原固件或 v4，也没有向手表发送命令。v4 SHA-256 仍为 `e3ba9a487c44d8fe49b9919c73693a6c3750f51f8e5647dce01a380edbd6d11c`。本轮取得了影响恢复判断的新增证据，候选仍不能认定为可安全刷写包。

## 本轮验证范围

在原 OTA 程序的外层控制函数中，从“固件组件已完成、开始安装系统资源”的虚拟持久化状态进入，执行真实步骤切换、资源解包、CRC 判断、失败分支与组件回滚请求。

初始虚拟文件系统既包含 v4 包，也包含原版 Regular 字体。组件烧写/回滚回调被明确替代为“返回成功”，文件和目录操作只发生在电脑内存。没有执行真实闪存操作。此前验签、容量、固件组件烧写阶段以及实际断电/恢复都不在本试验范围内。

| 条件 | 普通 v4 对照 | 在 Regular 字体处注入解压失败 |
|---|---|---|
| 安装分支 | 成功，386 项系统资源 CRC 判断通过 | 383 项完成后在字体处失败 |
| 组件回滚请求 | 无 | 触摸、NFC、GPS、传感器、BL、AP 等六组回滚请求 |
| 最终 Regular 字体 | 存在，哈希等于增补字体 | 缺失，原字体未被本段流程恢复 |
| 虚拟 /data 中的升级包 | 被清理 | 同样被清理 |
| 控制函数返回值 | 1 | 1 |

失败时，步骤从资源安装 5 进入组件回滚 4，最后进入失败步骤 8；成功则进入步骤 7。外层函数在两条路径都返回 1，因此不能只凭该返回值宣称升级成功。

试验表明，在所有组件回滚被模拟为成功的条件下，所执行的外层流程仍没有恢复已删除的 Regular 字体；同时临时升级包会在收尾时清理。这不证明实际设备全部回调或隐藏恢复机制的行为，但足以否定“看到组件回滚成功，就可保证字体和系统资源都恢复”的推断。

证据：`资源失败与组件回滚控制流程验证.json`。

## 电脑应用的完成语义

核对安装版本 v1.1.3 对应的 OronBox 固定提交源码，固件上传允许等待不到最终结果时直接返回。因此电脑端传输流程正常结束不能独自作为手表已完成安装、正常启动或功能验收的证据。

公开源码：[OronBox install_system.dart，固定提交 26dd89e](https://github.com/zxor-org/OronBox/blob/26dd89e7ceea153cb6258660790a20e5e4675cb0/lib/src/device/xiaomi/components/install_system.dart)。该源码文件 SHA-256 为 `29843f534edf3123c8e8cf90f96484aa6bea74475ba4522151ea67b576125293`。本轮只读取公开源码，没有调用上传功能。

主程序中也定位到接收结束后的文件改名、界面收尾和转交 `ota_main` 的路径。这是接收流程的局部静态证据，没有覆盖完整传输和启动信任链，不能据此断言设备必然接受本地签名。

## 对后续工作的影响

字体本身已有原固件引擎的全量韩文验证证据；当前主要缺口仍是实际启动信任、真实空间/整机内存，以及本机能够执行的失败恢复。原 BIN 副本不等于设备闪存、用户数据或 NFC 业务备份。

在这些条件明确之前，不通过真实设备试刷来检验未知恢复能力。已请用户确认是否有备用同型号国行手表或经过确认的固件恢复工具/服务，以选择可验证的后续路径；没有要求提供任何设备秘密，也没有联系第三方。

目标仍未完成。v4 继续保留 `LOCAL_KEY_NOT_DEVICE_VERIFIED` 后缀，没有新增标记为可刷写的包。
'''
(out/'继续验证_资源回滚与恢复限制.md').write_text(md,encoding='utf8')
p=out/'目标完成条件审计.json';audit=json.loads(p.read_text(encoding='utf8'));audit['status']='NOT_COMPLETE'
for item in audit['requirements']:
 if '封包' in item['requirement']:item['evidence']+=';资源失败与组件回滚控制流程验证.json：资源阶段成功/失败两条外层控制流程已执行，硬件组件回调仍为替代函数。'
 if '备份' in item['requirement']:
  item['evidence']+=' 新的资源阶段故障注入显示：组件回滚被模拟为成功时，虚拟旧字体未恢复且升级包被清理。正在等待备用同型号设备或已确认恢复途径的信息。'
  item['result']='RECOVERY_NOT_VERIFIED_RESOURCE_ROLLBACK_GAP_DEMONSTRATED_OFFLINE'
p.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
p=out/'最新进展_v4与实机验证缺口.md';s=p.read_text(encoding='utf8');pos=s.find('\n\n')+2;s=s[:pos]+'更新：资源阶段故障注入及恢复限制见 [继续验证_资源回滚与恢复限制.md](继续验证_资源回滚与恢复限制.md)。组件回滚不能据当前证据保证恢复字体；v4 未改动，也未刷写。\n\n'+s[pos:];p.write_text(s,encoding='utf8')
manifest=[]
for p in sorted(out.iterdir(),key=lambda x:x.name):
 if p.is_file() and p.name!='SHA256SUMS.txt':manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name)
(out/'SHA256SUMS.txt').write_text('\n'.join(manifest)+'\n',encoding='utf8');print(json.dumps({'new_verified_failure_condition':True,'candidate_unchanged':True,'manifest_files':len(manifest),'device_commands_sent':False,'goal_complete':False}))
