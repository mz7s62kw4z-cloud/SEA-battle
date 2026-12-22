[app]
# Название под иконкой
title = Морская баталия
package.name = navalbattle
package.domain = org.navalbattle
version = 1.0

source.dir = .
source.include_exts = py,png,ttf,json,txt,wav
source.exclude_dirs = tests, bin, .github, .buildozer, __pycache__
source.exclude_patterns = *.pdf, *.md

# Проверенный набор версий python-for-android v2024.01.21:
# Python 3.11.5, pygame 2.1.0, numpy 1.22.3, pyjnius 1.6.1, NDK 25b
requirements = python3,pygame,numpy,pyjnius

icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #F4EEDE

orientation = landscape
fullscreen = 1

android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE, CHANGE_WIFI_MULTICAST_STATE
android.api = 33
android.minapi = 24
android.ndk = 25b
android.accept_sdk_license = True
# 64-битные телефоны (почти все современные). Для старых 32-битных добавьте armeabi-v7a
android.archs = arm64-v8a
android.allow_backup = True

p4a.branch = v2024.01.21
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 0
