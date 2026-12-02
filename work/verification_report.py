from pathlib import Path
import json,hashlib
out=Path('outputs/韩文离线候选');rsa=json.loads((out/'RSA签名对照验证.json').read_text(encoding='utf8'));render=json.loads((out/'韩文字形全量渲染验证.json').read_text(encoding='utf8'));v2=json.loads((out/'v2封包验证.json').read_text(encoding='utf8'))
report=f'''# 继续验证结果：韩文候选包签名不通过

日期：2026-10-20（Asia/Seoul）。本轮全部是离线文件分析和公开资料核对；未向手表发命令、未读配对信息、未刷写、未重置。

## 决定性结论

原固件存在可被数学验证的 RSA-2048 / SHA-256（RSASSA-PKCS1-v1_5）签名。以原包中找到的公钥验证原包成功；以同一公钥验证第一版和第二版韩文候选包均失败。候选包不能作为通过原厂认证的固件交付或尝试刷写。

这比上轮“包尾疑似签名、尚未验证”的结论更明确。字体和普通 CRC 通过，并不能使原有签名继续有效。当前没有厂商私钥或授权签名服务，不能通过重算 MD5/CRC/SHA-256 生成有效厂商签名。

## 签名实证

原固件中的 OTA 升级程序含 sign verify 诊断字符串及一个 512 位十六进制字符表示的 2048 位 RSA 公钥模数。该模数位于 OTA 组件偏移 124176（整包偏移 124268），指数 65537 经原包成功验签确认。这里只使用固件自带公开验证材料，未读取设备 AuthKey、MAC、序列号、私钥或运行状态。

原包最后 260 字节由 256 字节 RSA 签名与 4 字节结束魔数组成。签名覆盖整包从字节 0 到 52,606,027（不含结束偏移），包含外层头、前置升级程序、目录、所有字体及资源、内部 CRC。该范围内的 SHA-256 为 `41ccd3e9789c4eb4352206c4b3645b90e1dc5ce6634893c2d9d977ee6a2bc555`，与 RSA 签名解码后的 SHA-256 DigestInfo 相符，并通过 cryptography 库标准验签。

| 对象 | 整包 SHA-256 | 签名结果 |
|---|---|---|
| 原固件 | `{rsa['results']['original']['sha256']}` | PASS |
| 韩文候选 v1 | `{rsa['results']['candidate_v1']['sha256']}` | FAIL |
| 韩文候选 v2 | `{rsa['results']['candidate_v2']['sha256']}` | FAIL |

额外控制：只翻转原包被签名区域的一个比特，验签即失败。详见 `RSA签名对照验证.json`。该实验验证了当前原包的签名格式和覆盖范围；它不是对设备上所有启动/升级执行路径的穷尽分析。未尝试禁用、绕过或修改验签程序。

## 修正上一版的资源总大小字段

上轮未解释的内部头字段现已根据全部目录条目的解压长度核对：

- 内部起点 +68：两个 16 位字段，原值 option=0x1000、file_num=397；option 的各位具体意义仍未确认。
- 内部起点 +72：非零类型条目的解压长度总和，原包和 v2 均为 14,173,068 字节。
- 内部起点 +76：类型 0 资源条目的解压长度总和，原包为 91,701,456 字节；加入韩文字体后应为 96,392,932 字节。

上一版 v1 保留了旧资源总大小，存在封包字段不一致，本轮已明确发现并在 v2 修正。v2 已更新该字段及依赖它的目录/容器 CRC；无修改重封包仍逐字节等于原包。外层偏移 68–75 语义仍未确定，保留原值，不能声称整个厂商封包规范已完全解析。

v2 名称：`n65_1.6.161_hangul_v2.bin.SIGNATURE_INVALID_DO_NOT_FLASH`。它仅用于离线研究和复核，后缀明确标记签名无效，不是刷写授权。旧候选保留用于对照，不再作为最新候选。

## 字库全量验证

使用桌面 FreeType 2.13.2，对 11,172 个现代韩文音节分别以 18、24、32、40 像素加载和生成位图，共 44,688 次，缺字、空位图与加载失败均为 0。

另对原字体 29,414 个 Unicode 映射字符逐个比较原字体与增补字体在 24 像素下的 advance、位图位置、尺寸、像素数据，差异为 0。原字形编号、字形数据、字符映射及水平/垂直度量的保留检查也继续有效。

这里验证的是电脑 FreeType 路径，不是手表的 LVGL 字体缓存或通知回退路径。组合 Jamo、分解序列与实际系统通知仍未验证。详见 `韩文字形全量渲染验证.json`。

## 空间与恢复能力

Regular 解压大小增加 4,691,476 字节，整包压缩后增加 1,020,915 字节。固件字符串表明系统资源从 `/dev/nand_system` 以 YAFFS 只读挂载到 `/system`，升级环境则存在可写挂载字符串。这些只说明镜像中的路径/代码证据，无法给出用户设备的实际空闲空间、坏块余量、字体加载内存或可恢复备份。

[openvela 官方 OTA 项目](https://github.com/open-vela/frameworks_system_ota) 说明其公开实现可以包含 A/B 管理、分区验签和包验签；本固件使用自定义二进制容器，不能把通用项目的 A/B 恢复能力直接套用到这块国行手表。没有得到针对 M2314W1 / n65 / 1.6.161 的可验证完整恢复流程，仍不满足刷写条件。

原下载包与备份 SHA-256 再次核对一致。原固件包备份不能恢复设备的 NFC 卡片安全区、配对信息或用户数据。没有在设备上尝试恢复或读写这些内容。

## 当前可以和不可以确认的事

可以确认：本地增补字体在所测桌面路径下可显示全部现代韩文音节；原中文字形保留；v2 的已知普通封包校验一致；修改后的候选签名确实无效。

不可以确认：候选会被手表接受、手表有足够空间、通知确实调用增补字体、NFC/米家功能在修改后可正常工作、失败后可完整恢复。

当前不应进入试刷。进一步可研究厂商签名的兼容字体/资源更新或受支持的独立字体更新途径；目前没有证据确认 OronBox 的表盘字体传输能修改系统通知字体。没有将“有连接”“能传文件”“强制升级参数”当作可安全刷入的证据。
'''
(out/'继续验证报告_签名不通过.md').write_text(report,encoding='utf8')
p=out/'候选封包验证.json';d=json.loads(p.read_text(encoding='utf8'));d['further_validation']={'date':'2026-10-20','status':'SUPERSEDED_BY_V2_SIGNATURE_INVALID','rsa_signature_valid':False,'resource_raw_size_field_stale':True,'safe_to_flash':False,'report':'继续验证报告_签名不通过.md'};p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8')
p=out/'交付说明_不可刷写.md';s=p.read_text(encoding='utf8');note='> 后续验证已更新：原包 RSA 签名通过，v1/v2 韩文候选均签名失败；v1 还存在资源总大小字段未更新的问题，已在 v2 修正。以下为首次交付记录，请以 [继续验证报告](继续验证报告_签名不通过.md) 为最新结论。\n\n';p.write_text(note+s,encoding='utf8')
# Update deliverable hashes after saving all verification artifacts.
lines=[]
for p in sorted(out.iterdir()):
 if p.is_file() and p.name!='SHA256SUMS.txt':lines.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name)
(out/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
assert hashlib.sha256(Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()).hexdigest()==rsa['results']['original']['sha256']
print('REPORT_SAVED; FILE_HASHES_UPDATED; ORIGINAL_UNCHANGED; SIGNATURE_FAIL_CONFIRMED')
