from pathlib import Path
import json,hashlib,collections
out=Path('outputs/韩文离线候选');full=json.loads(Path('work/ap_freetype_full_hangul.json').read_text());orig,cand=full;fit=json.loads(Path('work/ap_hangul_line_fit.json').read_text());lvgl=json.loads((out/'LVGL字形缓存原指令验证.json').read_text(encoding='utf8'));mapping=json.loads((out/'原字符映射固件引擎全量复核.json').read_text(encoding='utf8'))
hangul=[x for x in cand['glyph_raster_results'] if 0xac00<=int(x['codepoint'][2:],16)<=0xd7a3];compat=[x for x in cand['glyph_raster_results'] if 0x3130<=int(x['codepoint'][2:],16)<0x3190]
assert len(hangul)==44688 and len(compat)==372 and not fit['overflow'];assert len({x['codepoint'] for x in hangul})==11172
by={(x['pixel_size'],x['codepoint']):x for x in cand['glyph_raster_results']};assert all(x==by[(x['pixel_size'],x['codepoint'])] for x in orig['glyph_raster_results'])
blank=sum(x['rows']==0 or x['width']==0 or x['bitmap_sha256']==hashlib.sha256(bytes(x['rows']*abs(x['pitch']))).hexdigest() for x in hangul+compat);assert blank==0
package=out/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED';pkgsha=hashlib.sha256(package.read_bytes()).hexdigest();assert pkgsha=='e3ba9a487c44d8fe49b9919c73693a6c3750f51f8e5647dce01a380edbd6d11c'
report={'status':'FIRMWARE_ENGINE_OFFLINE_PASS_DEVICE_NOT_VERIFIED','stock_ap_sha256':hashlib.sha256(Path('work/vela_ap.bin').read_bytes()).hexdigest(),'v4_package_sha256':pkgsha,'font_sha256':cand['sha256'],'scope':'Actual stock AP FreeType initialization, font-file open, character mapping, glyph loading and grayscale rasterization instructions execute in Unicorn. No desktop FreeType substitution. Allocation/environment/file system calls are explicit virtual hooks.','pixel_sizes':[18,24,32,40],'hangul_syllables':11172,'hangul_raster_pass_count':len(hangul),'compat_letters':93,'compat_raster_pass_count':len(compat),'blank_hangul_or_compat_glyphs':blank,'line_box_overflow_count':len(fit['overflow']),'line_metrics_from_actual_lvgl_font_creation':fit['line_metrics'],'original_cmap_checks_per_font':29414,'original_cmap_mismatches':0,'selected_original_bitmap_and_metric_equal_cases':12,'direct_freetype_allocation_peak_bytes':cand['hooked_heap_peak_bytes'],'lvgl_selected_four_size_allocation_peak_bytes':{'original':lvgl['results'][0]['hooked_allocation_peak_bytes'],'candidate':lvgl['results'][1]['hooked_allocation_peak_bytes'],'increase':lvgl['results'][1]['hooked_allocation_peak_bytes']-lvgl['results'][0]['hooked_allocation_peak_bytes']},'font_engine_functions_flash_addresses':{'FT_Init_FreeType':'0x0c3c1c7c','FT_New_Face':'0x0c3c7b24','FT_Get_Char_Index':'0x0c3c4bb0','FT_Set_Char_Size':'0x0c3c48c8','FT_Load_Glyph':'0x0c3c599c'},'raw_full_results_workspace_file':'work/ap_freetype_full_hangul.json','raw_full_results_sha256':hashlib.sha256(Path('work/ap_freetype_full_hangul.json').read_bytes()).hexdigest(),'limitations':['Execution is on a computer, not on the physical watch','Actual notification application, font-family fallback selection, GPU composition, Bluetooth transfer and boot trust are not tested','Isolated allocation counts exclude device allocator metadata, OS, GPU and concurrent tasks; real free RAM remains unknown','Hangul precomposed syllables and compatibility letters covered; decomposed Jamo shaping is not established','No verified flash backup, physical factory transport or complete recovery procedure'],'physical_device_commands_sent':False,'device_secret_files_read':False,'safe_to_flash_proven':False}
(out/'固件字体引擎韩文全量验证.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
md='''# 继续验证：原固件字体引擎与工厂恢复入口

本轮将字体验证从桌面 FreeType 推进到固件自带的实际 FreeType 与 LVGL 字体代码。全部操作在电脑的隔离仿真和虚拟文件系统内完成，没有向手表发送命令，没有读取设备密钥文件。v4 包内容与 SHA-256 均未改变，当前仍未证明可安全刷写。

## 字形验证的新证据

从原厂下载包的 `vela_ap.bin` 映射出字体引擎及其字体模块表，执行实际初始化、打开字体、字符映射、字形加载和灰度位图生成指令。没有用桌面 FreeType 代替这些函数；仅内存分配、环境变量和文件系统调用由虚拟实现提供。

| 核对项 | 结果 |
|---|---|
| 现代韩文音节 | 11,172 个，18/24/32/40 像素，共 44,688 次渲染通过 |
| 兼容韩文字母 | 93 个，同样四字号，共 372 次通过 |
| 新增韩文字形 | 无空白位图，无缺字映射 |
| 原有字符映射 | 原版及增补版各核对 29,414 项，均与原字体表一致 |
| 原有字形抽样 | A、中、文各四字号，共 12 组位图及度量逐项相同 |
| 行框适配 | 韩文及兼容字母全部四字号均未超出实际 LVGL 行框 |

全量现有字形的桌面比较结果与此前一致；本轮没有将上述 12 组固件位图抽样夸大成全部原字符的固件位图比较。

真实 LVGL 字体创建所得行高/基线分别为：18 像素字号 24/6，24 像素字号 32/7，32 像素字号 42/10，40 像素字号 53/12。逐字形检查顶部与底部都位于这一垂直范围内。该结果仍不涵盖通知文本排版、滚动裁剪和 GPU 合成。

证据：`固件字体引擎韩文全量验证.json`、`原字符映射固件引擎全量复核.json`。逐字形结果保留在工作目录，并在汇总中记录哈希。

## 字体缓存与内存

执行了实际 LVGL FreeType 初始化、字体创建、字符描述回调和 FreeType 缓存流程。使用从原 AP 调用点读出的配置：最多 8 个 face、8 个 size，字形图像缓存预算 786,432 字节。原字体的韩文样本被标记为缺字；增补字体样本均被识别，包含字形编号超过 32,767 的韩文音节。

对同一组四字号抽样，记录到的分配请求峰值：原版 557,179 字节，增补版 1,007,655 字节，增加 450,476 字节，约 440 KiB。字体 face、映射等分配并不全计入图像缓存预算，因此不能简单要求分配总量小于 786,432 字节。另一个单 face 全量直接渲染场景的分配请求峰值为 252,662 字节，两种场景范围不同，不可混用。

这些是虚拟分配器看到的请求，未计算设备分配器开销、其他字体、其他任务和 GPU，不能据此保证整机内存足够。实际通知字体族回退链没有完整执行。证据：`LVGL字形缓存原指令验证.json`。

## 恢复入口核查

已从同一原包提取并定位 `vela_factory.bin` 的工厂升级命令处理函数。原指令在隔离仿真中发出一条虚拟 `reboot 1` 请求，并输出开始与 OK 信息；这条请求被替代函数拦截，没有执行电脑命令，也没有重启手表。

该短处理函数本身不实现固件文件上传或完整原厂恢复，不能因为它返回成功就认为设备恢复完成。工厂模式的实际入口、通信承载、原包上传方式和失败后的完整恢复仍未验证。没有尝试工厂命令、重启、解除配对、清除数据或 NFC 操作。

证据：`工厂升级入口隔离验证.json`。这收窄了恢复研究方向，但没有解除刷写前的恢复要求。

## 当前结论

韩文字库在固件自身字体引擎中的解析、映射与灰度渲染已有充分的离线证据。v4 仍是本地签名研究候选；尚缺实际设备的启动信任、/data 与 /system 空间、整机内存、可执行备份恢复流程及用户刷写批准。国行中文、韩语通知、NFC、米家和后续升级也尚未实机验收。

当前未完成“可安全刷写并通过实机验收的国行韩文固件”目标，继续保留 `LOCAL_KEY_NOT_DEVICE_VERIFIED` 后缀。
'''
(out/'继续验证_固件字体引擎与恢复入口.md').write_text(md,encoding='utf8')
p=out/'最新进展_v4与实机验证缺口.md';s=p.read_text(encoding='utf8');pos=s.find('\n\n')+2;s=s[:pos]+'更新：原固件字体引擎全量韩文、LVGL 缓存与工厂恢复入口证据见 [继续验证_固件字体引擎与恢复入口.md](继续验证_固件字体引擎与恢复入口.md)。韩文四字号共 44,688 次原引擎渲染通过，仍未实机刷写。\n\n'+s[pos:];p.write_text(s,encoding='utf8')
p=out/'目标完成条件审计.json';audit=json.loads(p.read_text(encoding='utf8'))
for item in audit['requirements']:
 if '韩文预组' in item['requirement']:
  item['evidence']+=';固件字体引擎韩文全量验证.json：11172音节四字号44688次原引擎渲染通过；原字符映射固件引擎全量复核.json；LVGL字形缓存原指令验证.json'
  item['result']='FIRMWARE_ENGINE_OFFLINE_PASS_FULL_NOTIFICATION_AND_DEVICE_PENDING'
 if '容量' in item['requirement']:item['evidence']+=' LVGL四字号抽样分配请求峰值增至1007655字节，实际整机余量仍未验证。'
 if '备份' in item['requirement']:item['evidence']+=' 工厂升级入口隔离验证.json：入口只请求重启，不实现文件上传或完整恢复。'
p.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
manifest=[]
for p in sorted(out.iterdir(),key=lambda x:x.name):
 if p.is_file() and p.name!='SHA256SUMS.txt':manifest.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name)
(out/'SHA256SUMS.txt').write_text('\n'.join(manifest)+'\n',encoding='utf8');print(json.dumps({'hangul_pass':44688,'compat_pass':372,'original_mapping_checks_per_font':29414,'line_box_overflow':0,'candidate_unchanged':True,'manifest_files':len(manifest),'goal_complete':False}))
