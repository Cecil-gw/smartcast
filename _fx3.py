from pathlib import Path

def sub(path, old, new, must=True):
    p = Path(path)
    t = p.read_text(encoding='utf-8')
    if old not in t:
        if must:
            print('MISS:', path, '|', old[:60])
        return
    t = t.replace(old, new)
    p.write_text(t, encoding='utf-8')
    print('fixed:', path, '|', old[:40], '->', new[:40])

# file_transfer_dialog 47/60
sub('ui/file_transfer_dialog.py',
    'QLabel(tr("当前设备：{}").format() if device_name else "未选择设备")',
    'QLabel(tr("当前设备：{}").format(device_name) if device_name else tr("未选择设备"))')
sub('ui/file_transfer_dialog.py',
    'QLabel(tr("文件会保存到手机的 {}").format())',
    'QLabel(tr("文件会保存到手机的 {}").format(DEFAULT_REMOTE_DIR))')

# main_window 各处
sub('ui/main_window.py',
    'self.status_bar.set_scan(tr("扫描完成 · {}").format())',
    'self.status_bar.set_scan(tr("扫描完成 · {}").format(scan_done_label))')
sub('ui/main_window.py',
    'self.overview_page.set_scan(tr("扫描完成 · {}").format())',
    'self.overview_page.set_scan(tr("扫描完成 · {}").format(scan_done_label))')
sub('ui/main_window.py',
    'self.status_bar.set_scan(tr("扫描失败 · {}").format())',
    'self.status_bar.set_scan(tr("扫描失败 · {}").format(scan_fail_label))')
sub('ui/main_window.py',
    'self.overview_page.set_scan(tr("扫描失败 · {}").format())',
    'self.overview_page.set_scan(tr("扫描失败 · {}").format(scan_fail_label))')
sub('ui/main_window.py',
    'self.status_bar.set_scan(tr("投屏期间扫描 · {}s").format())',
    'self.status_bar.set_scan(tr("投屏期间扫描 · {}s").format(self.casting_scan_interval))')
sub('ui/main_window.py',
    'tr("自动扫描 · {}s").format() if self.auto_scan_enabled else "自动扫描已暂停"',
    'tr("自动扫描 · {}s").format(self.base_scan_interval) if self.auto_scan_enabled else tr("自动扫描已暂停")')
sub('ui/main_window.py',
    'tr("确定要删除文件 {} 吗？\\n该操作不可恢复！").format(),',
    'tr("确定要删除文件 {} 吗？\\n该操作不可恢复！").format(path),')
sub('ui/main_window.py',
    'tr("ADB 重启失败：{}").format()',
    'tr("ADB 重启失败：{}").format(message)')
sub('ui/main_window.py',
    'tr("已发送 {} 个文件到手机（Download/SmartCast）").format()',
    'tr("已发送 {} 个文件到手机（Download/SmartCast）").format(len(valid))')
sub('ui/main_window.py',
    'tr("发送完成：成功 {}，失败 {}").format()',
    'tr("发送完成：成功 {}，失败 {}").format(result.succeeded, result.failed)')
sub('ui/main_window.py',
    'tr("取回完成：成功 {}，失败 {}").format()',
    'tr("取回完成：成功 {}，失败 {}").format(result.succeeded, result.failed)')
sub('ui/main_window.py',
    'tr("冲突文件：{}\\n").format()',
    'tr("冲突文件：{}\\n").format(name)')
sub('ui/main_window.py',
    'tr("检查更新失败：{}").format()',
    'tr("检查更新失败：{}").format(error)')
sub('ui/main_window.py',
    'tr("当前已是最新版本 v{}").format()',
    'tr("当前已是最新版本 v{}").format(APP_VERSION)')
sub('ui/main_window.py',
    'tr("新版本 v{} 已发布，可在设置页打开下载。").format()',
    'tr("新版本 v{} 已发布，可在设置页打开下载。").format(latest_version)')
sub('ui/main_window.py',
    'tr("{} 检测失败：{}").format()',
    'tr("{} 检测失败：{}").format(tool, message)')

# network_connect_dialog
sub('ui/network_connect_dialog.py',
    'tr("发现 {} 台设备开放端口，但 ADB 连接失败").format()',
    'tr("发现 {} 台设备开放端口，但 ADB 连接失败").format(len(open_devices))')

# phone_file_browser
sub('ui/phone_file_browser.py',
    'tr("当前设备：{}。勾选文件后可继续进入其他目录，待选列表会保留。").format()',
    'tr("当前设备：{}。勾选文件后可继续进入其他目录，待选列表会保留。").format(device_name or serial)')

# control_panel
sub('ui/components/control_panel.py',
    'tr("当前设备：{}").format() if enabled else "连接设备后可在此直接控制手机"',
    'tr("当前设备：{}").format(device_name) if enabled else tr("连接设备后可在此直接控制手机")')

# device_card 175: 原始表达式来自 git
sub('ui/components/device_card.py',
    'tr("{} · Android {} (SDK {}) · {} 连接").format()',
    'tr("{} · Android {} (SDK {}) · {} 连接").format(device.manufacturer, device.android_version, device.sdk, mode)')

# device_card 189: 同 device_detail
sub('ui/components/device_card.py',
    'tr("Android {}\\n序列号：{}\\n分辨率：{}\\n密度：{}").format()',
    'tr("Android {}\\n序列号：{}\\n分辨率：{}\\n密度：{}").format(device.android_version, device.serial, device.resolution, device.density)')

# transfer_file_list 199
sub('ui/components/transfer_file_list.py',
    'tr("已选择 {} 个文件，共 {}").format()',
    'tr("已选择 {} 个文件，共 {}").format(self.total_count(), format_size(self.total_size()))')

# detail_page 338
sub('ui/pages/detail_page.py',
    'tr("约 {} 英寸").format()',
    'tr("约 {} 英寸").format(round(math.hypot(width, height) / dpi, 1))')

# settings_page 579
sub('ui/pages/settings_page.py',
    'tr("发现新版本 v{}。当前版本 v{}，可打开下载页安装更新。").format()',
    'tr("发现新版本 v{}。当前版本 v{}，可打开下载页安装更新。").format(latest_version, APP_VERSION)')

# transfer_page
sub('ui/pages/transfer_page.py',
    'tr("已选择 {} 个手机文件，等待取回").format()',
    'tr("已选择 {} 个手机文件，等待取回").format(len(self.pull_items))')
sub('ui/pages/transfer_page.py',
    'tr("已选择 {} 个电脑文件，等待发送").format()',
    'tr("已选择 {} 个电脑文件，等待发送").format(len(self.send_items))')
sub('ui/pages/transfer_page.py',
    'tr("，跳过 {} 个").format() if result.skipped else ""',
    'tr("，跳过 {} 个").format(result.skipped) if result.skipped else ""')
sub('ui/pages/transfer_page.py',
    'tr("{}部分完成：成功 {} 个，失败 {} 个{}").format()',
    'tr("{}部分完成：成功 {} 个，失败 {} 个{}").format(prefix, result.succeeded, result.failed, suffix)')
sub('ui/pages/transfer_page.py',
    'tr("✓ {}完成：成功 {} 个{}").format()',
    'tr("✓ {}完成：成功 {} 个{}").format(prefix, result.succeeded, suffix)')
sub('ui/pages/transfer_page.py',
    'tr("成功 {} 个，失败 {} 个").format()',
    'tr("成功 {} 个，失败 {} 个").format(result.succeeded, result.failed)')
