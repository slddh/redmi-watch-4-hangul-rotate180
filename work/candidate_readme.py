from pathlib import Path
import json,hashlib,shutil
out=Path('outputs/韩文离线候选');r=json.loads((out/'候选封包验证.json').read_text(encoding='utf8'));f=json.loads((out/'字体增补验证.json').read_text(encoding='utf8'))
shutil.copy2('outputs/korean_font_source.json',out/'韩文字体来源.json')
readme=f'''# Redmi Watch 4 国行 1.6.161 韩文字体离线候选包

制作日期：2026-10-20（Asia/Seoul）。状态：字库已加入候选容器，未验证设备接受能力，不可作为已验证可刷固件使用。没有执行任何手表上传、OTA 准备、刷写或重置操作，也未读取设备秘密。

## 文件

- `n65_1.6.161_hangul_CANDIDATE.bin.UNVERIFIED_DO_NOT_FLASH`：已实际装入增补字体的完整离线候选容器。后缀用于避免误选到刷机工具；不要改后缀后直接尝试刷写。
- `MiSansW_Regular.hangul.experimental.ttf`：候选包中所含增补字体的独立副本。
- `韩文字体桌面预览.png`：原字体与新字体在电脑 FreeType 渲染中的比较，仅是桌面预览。
- `字体增补验证.json`、`候选封包验证.json`：字形与容器核对结果。
- `韩文字体来源.json`、`NanumGothic-OFL.txt`：韩文字形来源和许可说明。
- `SHA256SUMS.txt`：本目录交付文件哈希。

## 已完成的修改

仅替换一个解压资源：`/system/font/MiSansW_Regular.ttf`。韩文字形取自 [Google Fonts 官方仓库 NanumGothic](https://github.com/google/fonts/tree/47d54ca1ebb14fd864695f1d39dc734f39017c33/ofl/nanumgothic)，固定提交、下载地址和源文件哈希见来源 JSON。

新增 {f['added_modern_syllables']:,} 个现代韩文预组音节（U+AC00–D7A3，全覆盖）和 {f['added_compatibility_jamo']} 个兼容字母。保留原有全部 {f['original_codepoints']:,} 个字符映射、{f['old_glyph_count']:,} 个字形的原始数据与顺序、水平及垂直度量、原字体行高。新字形轮廓范围未超出原有行高。其他字体、主程序、NFC 更新文件、米家相关代码及其余资源的原始字节保持一致；这不构成对实际设备功能的验证。

包内原字体配置允许其他字重回退至 Regular，因而本轮只改 Regular。实际通知是否走此路径仍未追踪验证。候选字体保留原内部名称，以匹配固件的原始引用。

## 封包验证

- 不作修改的重封包逐字节等于原包，已通过。
- 397 个 ZIP 条目可读取且通过 ZIP CRC。
- 397 个条目后附的解压内容 CRC-32 正确。
- 目录 CRC-32、内部容器 CRC-32 正确，外层内部容器长度已更新。
- 除 Regular 字体外的 396 个条目压缩数据、解压数据均与原包一致；前置启动区域完整保留。
- 字体全部表可读取，整体 sfnt 校验值正确。

本轮还确定了上一轮未解释字段中的部分作用：各条目后 4 字节是解压数据 CRC；偏移 498536 的 4 字节是从内部容器起点到目录末尾的 CRC；最后条目 CRC 后是内部容器 CRC，接着是 256 字节不透明数据及末尾魔数。这更新了首轮分析，不代表已解释全部校验机制。

## 尚未满足的刷写条件

原包的 256 字节疑似签名/认证数据被原样保留，未重新签名。若它覆盖修改内容，原值将失效；没有验证算法、公钥、覆盖范围或设备接受能力，绝不能因 CRC 全通过就认定可刷。

外层偏移 68–75、内部容器偏移 72–79 的字段语义尚未解释，当前保留原值；其中若含依赖修改内容的校验或长度信息，候选包仍可能不完整。这也是本产物明确标为离线候选的原因。

没有验证目标分区剩余空间、字体加载内存/缓存限制、设备通知渲染和恢复流程。只读原始包备份不是设备闪存、NFC 卡片或用户数据备份；恢复出厂不能保证还原修改的字体/固件。仍须完成这些验证后，提交具体刷写及恢复步骤并获得用户批准。

字库目前支持预组音节与上述兼容字母；未添加 U+1100–11FF 组合 Jamo，未移植韩文组合排版表，也未验证分解序列、古韩文、所有符号或 emoji。多数普通 NFC 规范化韩语文本使用预组音节；这里的 NFC 指 Unicode 规范化形式，与手表的近场通信功能无关。桌面显示通过不代表手表通知通过。

韩文来源附带 SIL OFL 许可及版权信息，MiSans 原字库另有其许可；本交付是用户本地离线研究候选，不将组合字库声明为整体开源，也未向外部发布。

## 大小与哈希

原固件：{r['original_size']:,} 字节。
候选容器：{r['candidate_size']:,} 字节，增加 {r['size_increase']:,} 字节。
Regular 字体解压大小由 8,073,704 增至 {f['output_size']:,} 字节。

原固件 SHA-256：`{r['original_sha256']}`

候选容器 SHA-256：`{r['candidate_sha256']}`

原始下载文件仍未更改。独立原始包备份保存在上级目录的“原始固件备份”。
'''
(out/'交付说明_不可刷写.md').write_text(readme,encoding='utf8')
lines=[]
for p in sorted(out.iterdir()):
 if p.is_file() and p.name!='SHA256SUMS.txt':lines.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name)
(out/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
assert hashlib.sha256(Path(r'C:\Users\HU\Downloads\lchz.watch.n65_v1.6.161_full_9fd4c846.bin').read_bytes()).hexdigest()==r['original_sha256']
print('DELIVERABLES_READY',len(lines),'ORIGINAL_UNCHANGED')
