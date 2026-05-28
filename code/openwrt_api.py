# -*- coding: utf-8 -*-
import requests
import urllib3
import os
from urllib.parse import urlparse

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
OFFICIAL_ASU = "https://sysupgrade.openwrt.org"
DOWNLOADS_BASE = "https://downloads.openwrt.org"

def _get_downloads_base(version):
    """Возвращает базовый URL для скачивания файлов.
    SNAPSHOT и *-SNAPSHOT используют /snapshots/, остальные — /releases/{version}/."""
    if version == "SNAPSHOT" or version.endswith("-SNAPSHOT"):
        return f"{DOWNLOADS_BASE}/snapshots"
    return f"{DOWNLOADS_BASE}/releases/{version}"

def check_server_availability(url):
    try:
        # FIX #8: Проверка URL через urlparse вместо хрупкого len(url) < 10
        parsed = urlparse(url) if url else None
        if not parsed or not parsed.scheme or not parsed.netloc:
            return False, "Некорректный URL"
        res = requests.get(f"{url.rstrip('/')}/api/v1/build", timeout=5, verify=False)
        return (True, "OK") if res.status_code in [200, 405] else (False, f"Код {res.status_code}")
    except Exception as e: return False, str(e)


def fetch_versions_from_asu(base_url):
    """Загружает список версий с ASU-сервера через /json/v1/branches.json.
    Возвращает список строк-версий или пустой список при ошибке."""
    try:
        res = requests.get(f"{base_url.rstrip('/')}/json/v1/branches.json", timeout=8, verify=False)
        res.raise_for_status()
        branches = res.json()
        versions = []
        for b in branches:
            if isinstance(b, dict) and b.get('enabled', True):
                versions.extend(b.get('versions', []))
        return sorted(list(set(versions)), reverse=True) if versions else []
    except Exception:
        return []

def fetch_overview_from_asu(base_url, version):
    """Загружает обзор устройств с ASU-сервера через /json/v1/overview.json
    (общий) или через downloads.openwrt.org для конкретной версии как фолбэк."""
    try:
        res = requests.get(f"{base_url.rstrip('/')}/json/v1/overview.json", timeout=10, verify=False)
        res.raise_for_status()
        data = res.json()
        # Формат: {"profiles": [...]} или список
        if isinstance(data, dict) and 'profiles' in data:
            p = data['profiles']
            return {i['id']: i for i in p if 'id' in i} if isinstance(p, list) else p
        if isinstance(data, list):
            return {i['id']: i for i in data if 'id' in i}
    except Exception:
        pass
    # Фолбэк — стандартный downloads.openwrt.org
    return fetch_overview(version)

def fetch_versions():
    res = requests.get("https://downloads.openwrt.org/.versions.json", timeout=10, verify=False)
    res.raise_for_status()
    data = res.json()
    v = []
    if isinstance(data, dict):
        for k, val in data.items():
            if isinstance(val, list):
                v.extend([str(i) for i in val])
            elif isinstance(val, str) and val:  # FIX: тж. строковые поля (stable_version, upcoming_version)
                v.append(val)
    return sorted(list(set(v)), reverse=True) if v else ["23.05.3"]

def fetch_overview(version):
    base = _get_downloads_base(version)
    url = f"{base}/.overview.json"
    res = requests.get(url, timeout=10); res.raise_for_status()
    d = res.json()
    if isinstance(d, dict) and 'profiles' in d:
        p = d['profiles']
        # FIX #7: Добавлена проверка 'id' в обоих ветках, чтобы избежать KeyError
        return {i['id']: i for i in p if 'id' in i} if isinstance(p, list) else p
    return {i['id']: i for i in d if 'id' in i}


def fetch_profiles(version, target):
    base = _get_downloads_base(version)
    res = requests.get(f"{base}/targets/{target}/profiles.json", timeout=10)
    res.raise_for_status(); return res.json()

def request_build(payload, base_url=OFFICIAL_ASU):
    return requests.post(f"{base_url.rstrip('/')}/api/v1/build", json=payload, verify=False, timeout=15)

def check_build_status(req_hash, base_url=OFFICIAL_ASU):
    return requests.get(f"{base_url.rstrip('/')}/api/v1/build/{req_hash}", verify=False, timeout=10)

def download_file(url, save_path):
    res = requests.get(url, stream=True, verify=False, timeout=30)
    res.raise_for_status() # Если тут 404, вылетит исключение
    with open(save_path, 'wb') as f:
        for chunk in res.iter_content(chunk_size=8192):
            if chunk: f.write(chunk)