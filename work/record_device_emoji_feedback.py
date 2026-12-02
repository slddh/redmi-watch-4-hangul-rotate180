from pathlib import Path
import json,hashlib

root=Path('outputs/韩文离线候选')
path=root/'目标完成条件审计.json'
audit=json.loads(path.read_text(encoding='utf8'))
audit['latest_user_feedback']={'date':'2026-10-21','installation':'用户自行升级成功','hangul':'用户报告韩文通知正常，照片中可见韩文','emoji':'标题雪花处有两个方框；用户确认原版也会显示方框','scope':'用户反馈及照片；未读取设备固件哈希，未验证NFC/米家/恢复；本轮无设备命令'}
for row in audit['requirements']:
    req=row['requirement']
    if req=='韩文预组音节覆盖与原中文字形保留':
        row['result']='OFFLINE_FULL_COVERAGE_PASS_USER_REPORTED_DEVICE_HANGUL_PASS'
        row['evidence']+='；2026-10-21 用户自行升级后报告韩文通知正常，照片可见韩文及中文。实机反馈与emoji显示核查.md。'
    elif req=='封包完整性与升级执行路径':
        row['result']='OFFLINE_SELECTED_PATHS_PASS_USER_REPORTED_INSTALL_SUCCESS_FULL_TRUST_NOT_INDEPENDENTLY_MEASURED'
        row['evidence']+='；2026-10-21 用户报告升级成功，未读取设备固件哈希或测量完整信任链。'
    elif req=='备份和原厂恢复可执行':
        row['evidence']=row['evidence'].replace('当前无法安全完成实机验证。','该条件仍不足以验证失败后的恢复。2026-10-21 用户已自行升级成功，但成功升级不等于验证了失败恢复。')
    elif req=='用户批准后实际刷写与功能验收':
        row['result']='USER_PERFORMED_FLASH_REPORTED_SUCCESS_PARTIAL_UI_ACCEPTANCE_FULL_FUNCTIONS_PENDING'
        row['evidence']='2026-10-21 用户报告自行刷写成功、韩文正常，照片可见韩文与中文。助手未发出刷写命令。NFC、米家及完整功能验收未取得证据；原版已存在的emoji方框问题另行记录。'
path.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
rows=[]
for item in sorted(root.iterdir(),key=lambda x:x.name):
    if item.is_file() and item.name!='SHA256SUMS.txt':
        rows.append(hashlib.sha256(item.read_bytes()).hexdigest()+'  '+item.name)
(root/'SHA256SUMS.txt').write_text('\n'.join(rows)+'\n',encoding='utf8')
print(json.dumps({'manifest_files':len(rows),'audit_status':audit['status'],'v4_sha256':hashlib.sha256((root/'n65_1.6.161_hangul_v4_compact.bin.LOCAL_KEY_NOT_DEVICE_VERIFIED').read_bytes()).hexdigest()}))
