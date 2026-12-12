[app]
title = KeyChecker Pro
package.name = keycheckerpro
package.domain = org.keychecker
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,txt
version = 2.3
requirements = python3,kivy,jnius
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,VIBRATE,WAKE_LOCK,WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.build_tools_version = 33.0.2
android.accept_sdk_license = True
android.archs = arm64-v8a
[buildozer]
log_level = 2
warn_on_root = 1
