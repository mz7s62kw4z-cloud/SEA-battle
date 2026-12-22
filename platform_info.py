"""Определение платформы (Android / ПК) и пути к данным пользователя."""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

IS_ANDROID = "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ or hasattr(sys, "getandroidapilevel")
# NAVAL_MOBILE=1 — включить «телефонный» интерфейс на ПК (для проверки)
MOBILE = IS_ANDROID or os.environ.get("NAVAL_MOBILE") == "1"

# Логическая высота экрана на телефоне: интерфейс рисуется в этом размере и масштабируется на весь экран
MOBILE_LOGICAL_H = 540


def data_dir():
    if IS_ANDROID:
        d = os.environ.get("ANDROID_PRIVATE") or os.path.expanduser("~")
    else:
        d = os.path.expanduser("~")
    return d


def settings_path():
    return os.path.join(data_dir(), ".naval_battle.json")


def maps_dir():
    """Папка с картами. На Android — в памяти приложения (туда копируются встроенные карты)."""
    bundled = os.path.join(ROOT, "maps")
    if not IS_ANDROID:
        return bundled
    d = os.path.join(data_dir(), "maps")
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
        if os.path.isdir(bundled):
            for f in os.listdir(bundled):
                if f.endswith(".json"):
                    try:
                        shutil.copy(os.path.join(bundled, f), d)
                    except OSError:
                        pass
    return d


_lock = None


def acquire_multicast_lock():
    """Android по умолчанию отбрасывает широковещательные UDP-пакеты Wi-Fi — нужен MulticastLock
    (для поиска игр в локальной сети)."""
    global _lock
    if not IS_ANDROID or _lock is not None:
        return
    try:
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Context = autoclass("android.content.Context")
        wifi = activity.getApplicationContext().getSystemService(Context.WIFI_SERVICE)
        _lock = wifi.createMulticastLock("naval_battle")
        _lock.setReferenceCounted(False)
        _lock.acquire()
    except Exception:
        _lock = False
