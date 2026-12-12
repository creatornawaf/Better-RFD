import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import shutil
import socket
import subprocess
import concurrent.futures
import sys
from pathlib import Path
import webview
if getattr(sys, "frozen", False):
    _EXE_DIR = Path(sys.executable).resolve().parent
    _FILE_DIR = Path(getattr(sys, "_MEIPASS", _EXE_DIR))
else:
    _EXE_DIR = Path(__file__).resolve().parent
    _FILE_DIR = _EXE_DIR
def _pick_base(candidates):
    for c in candidates:
        c = Path(c)
        if any((c / name).exists() for name in ("Clients", "shared", "Webserver", "Settings")):
            return c
    return Path(candidates[0])
BASE = _pick_base([_EXE_DIR, _FILE_DIR, Path.cwd()])
CLIENTS = BASE / "Clients"
SHARED = BASE / "shared"
WEBSERVER = BASE / "Webserver"
SETTINGS = BASE / "Settings"
DEFAULT_SCAN_PORTS = [53640, 53641, 53642, 64989, 80, 8080]
HTML = r
BRICKCOLORS = [
    (1030, "Pastel brown", "
    (18, "Nougat", "
    (36, "Lig. Yellowich orange", "
    (225, "Warm yellowish orange", "
    (12, "Light orange brown", "
    (192, "Reddish brown", "
    (216, "Rust", "
    (25, "Earth orange", "
    (364, "Dark taupe", "
    (1, "White", "
    (348, "Lily white", "
    (208, "Light stone grey", "
    (320, "Ghost grey", "
    (194, "Medium stone grey", "
    (199, "Dark stone grey", "
    (302, "Smoky grey", "
    (1003, "Really black", "
    (1004, "Really red", "
    (154, "Dark red", "
    (350, "Burgundy", "
    (337, "Salmon", "
    (100, "Light red", "
    (223, "Light pink", "
    (330, "Carnation pink", "
    (221, "Bright purple", "
    (342, "Mauve", "
    (106, "Bright orange", "
    (1005, "Deep orange", "
    (137, "Medium orange", "
    (1009, "New Yeller", "
    (44, "Light yellow", "
    (341, "Buttermilk", "
    (340, "Wheat", "
    (115, "Med. yellowish green", "
    (134, "Neon green", "
    (37, "Bright green", "
    (28, "Dark green", "
    (310, "Shamrock", "
    (304, "Parsley green", "
    (141, "Earth green", "
    (318, "Artichoke", "
    (29, "Medium green", "
    (328, "Mint", "
    (1022, "Grime", "
    (1018, "Teal", "
    (107, "Bright bluish green", "
    (118, "Light bluish green", "
    (1027, "Pastel blue-green", "
    (232, "Dove blue", "
    (1024, "Pastel light blue", "
    (11, "Pastel Blue", "
    (212, "Light Royal blue", "
    (1012, "Deep blue", "
    (196, "Dark Royal blue", "
    (306, "Storm blue", "
    (140, "Earth blue", "
    (1010, "Really blue", "
    (307, "Lapis", "
    (112, "Medium bluish violet", "
    (219, "Lilac", "
    (1026, "Pastel violet", "
    (1031, "Royal purple", "
    (308, "Dark indigo", "
    (1023, "Lavender", "
    (198, "Bright reddish lilac", "
    (22, "Med. reddish violet", "
    (322, "Plum", "
    (1015, "Magenta", "
    (351, "Cork", "
    (346, "Cashmere", "
    (356, "Fawn brown", "
    (1014, "CGA brown", "
    (358, "Cloudy grey", "
    (355, "Pine Cone", "
    (344, "Tawny", "
    (136, "Sand violet", "
    (151, "Sand green", "
]
HTML = HTML.replace("__PALETTE__", json.dumps([[n, h] for _, n, h in BRICKCOLORS]))
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"
def port_open(ip, port, timeout=0.25):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except (OSError, socket.timeout):
        return False
def probe_web_server(ip, port):
    if not port_open(ip, port):
        return None
    info = {
        "ip": ip, "port": port, "status": "open",
        "label": f"{ip}:{port}", "kind": "tcp",
        "local": ip in ("127.0.0.1", "0.0.0.0")
    }
    try:
        req = urllib.request.Request(
            f"http://{ip}:{port}/", method="HEAD",
            headers={"User-Agent": "BetterRFD/1.0"}
        )
        with urllib.request.urlopen(req, timeout=0.4) as resp:
            info["status"] = "http"
            info["kind"] = "web"
            server = resp.headers.get("Server", "")
            if server:
                info["server"] = server
    except Exception:
        pass
    return info
def scan_lan(primary_port=None):
    local = get_local_ip()
    subnet = ".".join(local.split(".")[:3])
    candidates = [f"{subnet}.{i}" for i in range(1, 255)]
    if "127.0.0.1" not in candidates:
        candidates.insert(0, "127.0.0.1")
    ports = []
    if primary_port:
        try:
            p = int(str(primary_port).strip())
            if 1 <= p <= 65535:
                ports.append(p)
        except Exception:
            pass
    for p in DEFAULT_SCAN_PORTS:
        if p not in ports:
            ports.append(p)
    found = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=96) as pool:
        futures = {
            pool.submit(probe_web_server, ip, port): (ip, port)
            for ip in candidates for port in ports
        }
        for fut in concurrent.futures.as_completed(futures):
            result = fut.result()
            if result:
                found.append(result)
    found.sort(key=lambda x: (x.get("local", False), x["ip"] != local, x["port"]))
    return found
def run_cmd(command, cwd=None):
    try:
        cwd = str(cwd or BASE)
        if os.name == "nt":
            subprocess.Popen(f'cmd.exe /c start "" {command}', shell=True, cwd=cwd)
        else:
            subprocess.Popen(command, shell=True, cwd=cwd)
        return True, f"Started: {command[:80]}"
    except Exception as e:
        return False, str(e)
def run_bat(path, cwd=None, args=""):
    path = Path(path)
    if not path.exists():
        return False, f"Not found: {path}"
    extra = f" {args}" if args else ""
    return run_cmd(f'"{path}"{extra}', cwd=cwd or path.parent)
def _hide_uwamp_window():
    import threading
    def _worker():
        import ctypes
        user32 = ctypes.windll.user32
        SW_HIDE = 0
        for _ in range(100):
            time.sleep(0.1)
            hwnd = user32.FindWindowW(None, "UwAmp 3.1.0")
            if not hwnd:
                for title in ("UwAmp", "UwAmp - ", "UwAmp Server"):
                    hwnd = user32.FindWindowW(None, title)
                    if hwnd:
                        break
            if hwnd:
                user32.ShowWindow(hwnd, SW_HIDE)
    threading.Thread(target=_worker, daemon=True).start()
def start_uwamp():
    import json as _json
    import time as _time
    exe = None
    for base in (WEBSERVER, BASE / "WebServer", BASE / "UwAmp", BASE / "uwamp"):
        candidate = base / "UwAmp.exe"
        if candidate.exists():
            exe = candidate
            break
    if exe is None:
        for base in (WEBSERVER, BASE / "WebServer", BASE / "UwAmp", BASE / "uwamp"):
            if not base.exists():
                continue
            for p in base.rglob("UwAmp.exe"):
                exe = p
                break
            if exe:
                break
    if exe is None:
        return _json.dumps({"ok": False, "message": "UwAmp.exe not found"})
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", "UwAmp.exe", "/T"],
                creationflags=0x08000000,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
            _time.sleep(0.6)
        except Exception:
            pass
    try:
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 6  
            subprocess.Popen(
                [str(exe)],
                cwd=str(exe.parent),
                creationflags=0x08000000 | 0x00000008,  
                close_fds=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                startupinfo=startupinfo
            )
            _hide_uwamp_window()
        else:
            subprocess.Popen(
                [str(exe)],
                cwd=str(exe.parent),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return _json.dumps({"ok": True, "message": "UwAmp started hidden"})
    except Exception as e:
        return _json.dumps({"ok": False, "message": f"UwAmp launch failed: {e}"})
def run_exe(path, args="", cwd=None):
    path = Path(path)
    if not path.exists():
        return False, f"Not found: {path}"
    extra = f" {args}" if args else ""
    return run_cmd(f'"{path}"{extra}', cwd=cwd or path.parent)
def ensure_settings():
    SETTINGS.mkdir(parents=True, exist_ok=True)
    (SETTINGS / "BodyColors").mkdir(exist_ok=True)
    (SETTINGS / "assetsaving").mkdir(exist_ok=True)
def write_setting(name, value):
    ensure_settings()
    p = SETTINGS / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(str(value), encoding="utf-8")
COLOR_BY_ID = {i: n for i, n, _ in BRICKCOLORS}
COLOR_PARTS = [
    ("head", "HeadColor.txt"), ("torso", "TorsoColor.txt"),
    ("leftarm", "LeftArmColor.txt"), ("rightarm", "RightArmColor.txt"),
    ("leftleg", "LeftLegColor.txt"), ("rightleg", "RightLegColor.txt"),
]
DEFAULT_COLOR = "Pastel brown"
EQUIP_ASSET_TYPES = {2, 8, 11, 12, 18, 41, 42, 43, 44, 45, 46, 47}
BODY_ASSET_TYPES = {17, 27, 28, 29, 30, 31, 32}
def nearest_color_name(hex_str):
    try:
        h = str(hex_str).lstrip("
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except Exception:
        return None
    best, best_d = None, None
    for _, name, hx in BRICKCOLORS:
        rr, gg, bb = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
        d = (r - rr) ** 2 + (g - gg) ** 2 + (b - bb) ** 2
        if best_d is None or d < best_d:
            best, best_d = name, d
    return best
def _clean_color(name):
    name = re.sub(r"[;|&\r\n]", "", str(name or "")).strip()
    return name or DEFAULT_COLOR
def read_colors():
    ensure_settings()
    out = {}
    for key, fname in COLOR_PARTS:
        f = SETTINGS / "BodyColors" / fname
        try:
            out[key] = _clean_color(f.read_text(encoding="utf-8")) if f.exists() else DEFAULT_COLOR
        except Exception:
            out[key] = DEFAULT_COLOR
    return out
def write_colors(colors):
    ensure_settings()
    for key, fname in COLOR_PARTS:
        (SETTINGS / "BodyColors" / fname).write_text(_clean_color(colors.get(key)), encoding="utf-8")
def read_body_type():
    f = SETTINGS / "BodyType.txt"
    try:
        t = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    except Exception:
        t = ""
    return t if t in ("R6", "R15") else "R6"
def colors_string():
    c = read_colors()
    return ";".join(c[k] for k, _ in COLOR_PARTS)
def _http_json(url, payload=None, timeout=10):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))
FFLAG_NAMES = (
    "ClientAppSettings.json", "ClientSettings.json",
    "AppSettings.json", "ClientAppSettings.json.txt",
)
def preferred_settings_path(client, target="client"):
    client = (client or "").strip()
    if target == "host":
        candidates = [
            WEBSERVER / "ClientSettings" / "ClientAppSettings.json",
            WEBSERVER / "www" / "ClientSettings" / "ClientAppSettings.json",
            WEBSERVER / "htdocs" / "ClientSettings" / "ClientAppSettings.json",
            WEBSERVER / "ClientAppSettings.json",
            WEBSERVER / "www" / "ClientAppSettings.json",
            BASE / "WebServer" / "ClientSettings" / "ClientAppSettings.json",
            BASE / "WebServer" / "www" / "ClientSettings" / "ClientAppSettings.json",
        ]
        for c in candidates:
            if c.parent.exists() or c.exists():
                return c
        return WEBSERVER / "ClientSettings" / "ClientAppSettings.json"
    return CLIENTS / client / "ClientSettings" / "ClientAppSettings.json"
def _is_reparse_point(p: Path) -> bool:
    if os.name != "nt":
        try: return p.is_symlink()
        except Exception: return False
    try:
        attrs = os.lstat(str(p)).st_file_attributes
        return bool(attrs & 0x400)
    except Exception:
        return False
_TEMP_MARKERS = ("\\appdata\\local\\temp\\", "\\appdata\\local\\tmp\\", "\\windows\\temp\\", "\\temp\\", "\\tmp\\")
def _is_temp_path(path: str) -> bool:
    low = str(path).lower()
    return any(m in low for m in _TEMP_MARKERS)
def copy_map(map_path):
    if not map_path:
        mp = SETTINGS / "MapPath.txt"
        if mp.exists():
            map_path = mp.read_text(encoding="utf-8").strip()
    src = Path(map_path) if map_path else None
    if not src or not src.exists():
        return False
    targets = [
        BASE / "Webserver" / "www" / ".127.0.0.1" / "asset" / "1818",
        BASE / "Webserver" / "www" / ".localhost" / "asset" / "1818",
        SHARED / "content" / "place.rbxl",
        SHARED / "content" / "1818",
        CLIENTS / "2014M" / "content" / "temp.rbxl",
    ]
    for dest in targets:
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest.unlink()
            shutil.copy2(src, dest)
        except Exception:
            pass
    return True
def find_all_settings(client, target="client"):
    client = (client or "").strip()
    found = []
    seen = set()
    def add(path):
        try:
            path = Path(path)
            if not path.is_file() or _is_temp_path(path):
                return
            key = str(path).lower()
            if key in seen: return
            seen.add(key)
            found.append(path)
        except Exception:
            pass
    walk_roots = []
    client_dir = CLIENTS / client
    if client and client_dir.exists():
        walk_roots.append(client_dir)
    shared_client = SHARED / client
    if client and shared_client.exists():
        walk_roots.append(shared_client)
    if target == "host":
        known = [
            CLIENTS / client / "RCCService" / "ClientSettings" / "ClientAppSettings.json",
            CLIENTS / client / "RCCService" / "ClientAppSettings.json",
            CLIENTS / client / "RCCService" / "AppSettings.json",
            SHARED / client / "RCCService" / "ClientSettings" / "ClientAppSettings.json",
            SHARED / "RCCService" / "ClientSettings" / "ClientAppSettings.json",
            SETTINGS / "HostAppSettings.json",
            SETTINGS / client / "HostAppSettings.json",
        ]
    else:
        known = [
            CLIENTS / client / "ClientSettings" / "ClientAppSettings.json",
            CLIENTS / client / "Player" / "ClientSettings" / "ClientAppSettings.json",
            CLIENTS / client / "ClientAppSettings.json",
            CLIENTS / client / "AppSettings" / "ClientAppSettings.json",
            SHARED / client / "ClientSettings" / "ClientAppSettings.json",
            SHARED / "ClientSettings" / "ClientAppSettings.json",
            SETTINGS / "ClientAppSettings.json",
            SETTINGS / client / "ClientAppSettings.json",
        ]
    for path in known:
        add(path)
    skip_dirs = {".git", "node_modules", "__pycache__", "content", "extra content", "extracontent",
                 "temp", "tmp", "logs", "cache", "cache2", "crashdumps"}
    for root in walk_roots:
        try:
            for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
                pruned = []
                for d in dirnames:
                    if d.lower() in skip_dirs: continue
                    full = Path(dirpath) / d
                    if _is_reparse_point(full): continue
                    pruned.append(d)
                dirnames[:] = pruned
                if _is_temp_path(dirpath): continue
                lower_map = {f.lower(): f for f in filenames}
                for name in FFLAG_NAMES:
                    real = lower_map.get(name.lower())
                    if real: add(Path(dirpath) / real)
                for f in filenames:
                    fl = f.lower()
                    if fl.endswith(".json") and (
                        "clientappsettings" in fl or fl in ("clientsettings.json", "appsettings.json")
                        or (target == "host" and "host" in fl)
                    ):
                        add(Path(dirpath) / f)
        except Exception:
            pass
    found.sort(key=lambda x: (
        0 if x.name.lower() == "clientappsettings.json" else 1,
        0 if "rcc" in str(x).lower() and target == "host" else 1,
        len(str(x)), str(x).lower()
    ))
    return found
def find_settings_path(client, preferred="", target="client"):
    if preferred:
        path = Path(preferred)
        if path.exists(): return path
    found = find_all_settings(client, target)
    if found: return found[0]
    return preferred_settings_path(client, target)
TYPE_NAMES = {2:"T-Shirt",8:"Hat",11:"Shirt",12:"Pants",17:"Head",18:"Face",27:"Torso",
              28:"Right arm",29:"Left arm",30:"Left leg",31:"Right leg",32:"Package",
              41:"Hair",42:"Face accessory",43:"Neck",44:"Shoulder",45:"Front",46:"Back",47:"Waist"}
SINGLE_SLOT_TYPES = {2,11,12,18,17,27,28,29,30,31,32}
_DETAILS = {}
def _asset_details(aid):
    aid = int(aid)
    if aid in _DETAILS: return _DETAILS[aid]
    try:
        d = _http_json(f"https://economy.roblox.com/v2/assets/{aid}/details")
        year = str(d.get("Created") or "")[:4]
        out = {"id":aid,"name":d.get("Name") or f"Item {aid}","typeId":d.get("AssetTypeId"),
               "year":int(year) if year.isdigit() else 0,"price":d.get("PriceInRobux"),
               "onSale":bool(d.get("IsForSale"))}
        _DETAILS[aid] = out
        return out
    except Exception:
        return None
def _asset_details_many(ids):
    ids = list(dict.fromkeys(int(i) for i in ids))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(_asset_details, ids))
    return {i: _DETAILS.get(i) for i in ids}
def _asset_thumbs(ids):
    out = {}
    for i in range(0, len(ids), 40):
        chunk = ids[i:i+40]
        try:
            r = _http_json("https://thumbnails.roblox.com/v1/assets?assetIds=" + ",".join(str(x) for x in chunk)
                           + "&returnPolicy=PlaceHolder&size=150x150&format=Png&isCircular=false")
            for row in r.get("data") or []:
                if row.get("imageUrl"):
                    out[int(row["targetId"])] = row["imageUrl"]
        except Exception: pass
    return out
def _read_meta():
    try: return json.loads((SETTINGS / "OutfitMeta.json").read_text(encoding="utf-8"))
    except Exception: return {}
def _write_meta(meta):
    ensure_settings()
    (SETTINGS / "OutfitMeta.json").write_text(json.dumps(meta), encoding="utf-8")
def read_outfit_ids():
    f = SETTINGS / "Appearence.ini"
    try: text = f.read_text(encoding="utf-8") if f.exists() else ""
    except Exception: text = ""
    ids = []
    for m in re.finditer(r"id=(\d+)", text):
        i = int(m.group(1))
        if i != 1111111 and i not in ids: ids.append(i)
    return ids
def write_outfit_ids(ids):
    write_setting("Appearence.ini", ";".join(f"http://localhost/asset/?id={i}" for i in ids))
def _outfit_payload(ids, extra=None):
    meta = _read_meta()
    missing = [i for i in ids if str(i) not in meta]
    if missing:
        for i, d in _asset_details_many(missing).items():
            if d: meta[str(i)] = {"name": d["name"], "typeId": d["typeId"]}
        _write_meta(meta)
    thumbs = _asset_thumbs(ids)
    items = []
    for i in ids:
        m = meta.get(str(i), {})
        items.append({"id":i,"name":m.get("name") or f"Item {i}","typeId":m.get("typeId"),
                      "type":TYPE_NAMES.get(m.get("typeId"),"Item"),"thumb":thumbs.get(i,"")})
    out = {"ok": True, "items": items}
    out.update(extra or {})
    return json.dumps(out)
def _intro_flag():
    return SETTINGS / "IntroSeen.txt"
class Api:
    def get_local_ip(self):
        return get_local_ip()
    def get_character(self):
        return json.dumps({"colors": read_colors(), "bodytype": read_body_type()})
    def save_character(self, colors_json, bodytype):
        try:
            colors = json.loads(colors_json or "{}")
            write_colors(colors)
            if bodytype in ("R6", "R15"):
                write_setting("BodyType.txt", bodytype)
            return json.dumps({"ok": True, "message": "Saved"})
        except Exception as e:
            return json.dumps({"ok": False, "message": f"Could not save: {e}"})
    def scan_servers(self, primary_port="53640"):
        return json.dumps(scan_lan(primary_port))
    def get_clients(self):
        defaults = ["2022M","2021E","2020L","2019M","2018M","2017M","2016L","2015L","2015M","2014M","2013L","2013","2008M"]
        found = {}
        def record(name): found.setdefault(name.lower(), name)
        if CLIENTS.exists():
            for d in CLIENTS.iterdir():
                if d.is_dir(): record(d.name)
        if SHARED.exists():
            for p in SHARED.iterdir():
                if p.is_dir(): record(p.name)
                elif p.suffix.lower() in (".bat",".exe"): record(p.stem)
        items, seen = [], set()
        for name in defaults:
            real = found.get(name.lower(), name)
            items.append({"id": real, "name": real, "available": name.lower() in found})
            seen.add(name.lower())
        for lname in sorted(found):
            if lname not in seen:
                items.append({"id": found[lname], "name": found[lname], "available": True})
        return json.dumps(items)
    def debug_paths(self):
        try:
            clients_found = sorted(d.name for d in CLIENTS.iterdir() if d.is_dir()) if CLIENTS.exists() else []
        except Exception:
            clients_found = []
        return json.dumps({
            "frozen": getattr(sys, "frozen", False),
            "BASE": str(BASE), "CLIENTS": str(CLIENTS), "CLIENTS_exists": CLIENTS.exists(),
            "SHARED": str(SHARED), "SHARED_exists": SHARED.exists(),
            "WEBSERVER": str(WEBSERVER), "WEBSERVER_exists": WEBSERVER.exists(),
            "SETTINGS": str(SETTINGS), "SETTINGS_exists": SETTINGS.exists(),
            "clients_found": clients_found,
        })
    def start_uwamp(self):
        exe = None
        for base in (WEBSERVER, BASE / "WebServer", BASE / "UwAmp", BASE / "uwamp"):
            candidate = base / "UwAmp.exe"
            if candidate.exists():
                exe = candidate
                break
        if exe is None:
            for base in (WEBSERVER, BASE / "WebServer", BASE / "UwAmp", BASE / "uwamp"):
                if not base.exists():
                    continue
                for p in base.rglob("UwAmp.exe"):
                    exe = p
                    break
                if exe:
                    break
        if exe is None:
            return json.dumps({
                "ok": False,
                "message": "UwAmp.exe not found under Webserver/"
            })
        try:
            if os.name == "nt":
                flags = 0x08000000 | 0x00000008
                subprocess.Popen(
                    [str(exe)],
                    cwd=str(exe.parent),
                    creationflags=flags,
                    close_fds=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                subprocess.Popen(
                    [str(exe)],
                    cwd=str(exe.parent),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return json.dumps({
                "ok": True,
                "message": f"UwAmp started ({exe.name})"
            })
        except Exception as e:
            return json.dumps({"ok": False, "message": f"UwAmp launch failed: {e}"})
    def stop_uwamp(self):
        if os.name != "nt":
            try:
                subprocess.run(
                    ["pkill", "-f", "UwAmp"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                return json.dumps({"ok": True, "message": "UwAmp stopped"})
            except Exception as e:
                return json.dumps({"ok": False, "message": f"Stop failed: {e}"})
        try:
            result = subprocess.run(
                ["taskkill", "/F", "/IM", "UwAmp.exe", "/T"],
                creationflags=0x08000000,          
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=10,
            )
            killed_any = False
            out = (result.stdout or b"").decode("utf-8", "ignore").lower()
            err = (result.stderr or b"").decode("utf-8", "ignore").lower()
            if "success" in out or "success" in err:
                killed_any = True
            for name in ("httpd.exe", "mysqld.exe", "UwAmpService.exe"):
                subprocess.run(
                    ["taskkill", "/F", "/IM", name, "/T"],
                    creationflags=0x08000000,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                )
            if killed_any:
                return json.dumps({"ok": True, "message": "UwAmp stopped"})
            return json.dumps({
                "ok": True,
                "message": "UwAmp was not running (nothing to stop)"
            })
        except Exception as e:
            return json.dumps({"ok": False, "message": f"Stop failed: {e}"})
    def pick_map(self):
        try:
            result = webview.windows[0].create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=("Roblox Place (*.rbxl;*.rbxlx)",),
            )
            if result and len(result) > 0:
                path = result[0]
                write_setting("MapPath.txt", path)
                return json.dumps({"ok": True, "path": path})
            return json.dumps({"ok": False, "path": ""})
        except Exception as e:
            return json.dumps({"ok": False, "path": "", "message": str(e)})
    def fflag_load(self, client, path="", target="client"):
        target = (target or "client").lower()
        if target not in ("client", "host"): target = "client"
        paths = find_all_settings(client, target)
        path_obj = find_settings_path(client, path, target)
        path_list = [str(p) for p in paths]
        if not path_obj.exists():
            return json.dumps({
                "ok": False, "path": str(path_obj), "paths": path_list,
                "data": {}, "message": f"Not found for {target} under {client}",
            })
        try:
            data = json.loads(path_obj.read_text(encoding="utf-8"))
            if not isinstance(data, dict): data = {}
            return json.dumps({"ok": True, "path": str(path_obj), "paths": path_list, "data": data})
        except Exception as e:
            return json.dumps({"ok": False, "path": str(path_obj), "paths": path_list, "data": {}, "message": str(e)})
    def launch_studio(self, map_path=""):
        client = "2022M"
        studio = CLIENTS / client / "RobloxStudioBeta.exe"
        if not studio.exists():
            return json.dumps({
                "ok": False,
                "message": f"Studio not found: {studio}"
            })
        map_path = (map_path or "").strip()
        if not map_path:
            return json.dumps({"ok": False, "message": "No place file selected"})
        place = Path(map_path)
        if not place.exists():
            return json.dumps({"ok": False, "message": f"Place file not found: {place}"})
        try:
            write_setting("StudioMapPath.txt", str(place))
        except Exception:
            pass
        cmd = f'"{studio}" -localPlaceFile "{place}"'
        try:
            if os.name == "nt":
                subprocess.Popen(
                    cmd,
                    shell=True,
                    cwd=str(studio.parent),
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008,
                )
            else:
                subprocess.Popen(cmd, shell=True, cwd=str(studio.parent))
            return json.dumps({
                "ok": True,
                "message": f"Launched Studio with {place.name}"
            })
        except Exception as e:
            return json.dumps({"ok": False, "message": f"Launch failed: {e}"})
    def fflag_create(self, client, path="", target="client"):
        target = (target or "client").lower()
        path_obj = Path(path) if path else preferred_settings_path(client, target)
        try:
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            if not path_obj.exists():
                path_obj.write_text("{}", encoding="utf-8")
            return json.dumps({"ok": True, "path": str(path_obj), "message": f"Ready ({target}): {path_obj}"})
        except Exception as e:
            return json.dumps({"ok": False, "message": str(e)})
    def fflag_save(self, client, data_json, path="", target="client"):
        target = (target or "client").lower()
        path_obj = find_settings_path(client, path, target)
        try:
            data = json.loads(data_json)
            if not isinstance(data, dict):
                return json.dumps({"ok": False, "message": "Data must be a JSON object"})
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            path_obj.write_text(json.dumps(data, indent=2), encoding="utf-8")
            return json.dumps({
                "ok": True, "path": str(path_obj), "data": data,
                "message": f"Saved {len(data)} flags to {path_obj} ({target})"
            })
        except Exception as e:
            return json.dumps({"ok": False, "message": str(e)})
    def get_intro_seen(self):
        return json.dumps({"seen": _intro_flag().exists()})
    def set_intro_seen(self):
        write_setting("IntroSeen.txt", "1")
        return json.dumps({"ok": True})
    def host_server(self, client, port, filtering, map_path=""):
        ensure_settings()
        write_setting("HostPort.txt", port)
        write_setting("FilteringToggle.txt", filtering)
        write_setting("SelectedClient.txt", client)
        if map_path:
            write_setting("MapPath.txt", map_path)
        copy_map(map_path)
        client = (client or "").strip()
        port = (port or "53640").strip()
        if client == "2022M":
            studio = CLIENTS / "2022M" / "RobloxStudioBeta.exe"
            place = SHARED / "content" / "place.rbxl"
            if map_path and Path(map_path).exists():
                place = Path(map_path)
            if not studio.exists():
                return json.dumps({"ok": False, "message": f"Missing {studio}"})
            ok, msg = run_exe(studio, args=f'-localPlaceFile "{place}" -task StartServer -port {port}', cwd=studio.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client in ("2016L", "2015L", "2015M"):
            bat = SHARED / f"{client}.bat"
            if bat.exists():
                ok, msg = run_bat(bat, cwd=SHARED)
                return json.dumps({"ok": ok, "message": msg})
            return json.dumps({"ok": False, "message": f"Missing shared/{client}.bat"})
        if client == "2017M":
            bat = SHARED / "2017M.bat"
            if bat.exists():
                ok, msg = run_bat(bat, cwd=SHARED, args="-Console -verbose -placeid:1818 -port 64989")
                return json.dumps({"ok": ok, "message": msg})
            return json.dumps({"ok": False, "message": "Missing shared/2017M.bat"})
        if client in ("2021E", "2020L", "2019M"):
            raw = SETTINGS / "gameserverraw.json"
            if raw.exists():
                text = raw.read_text(encoding="utf-8").replace("%port%", port)
                out = SHARED / "gameserver.json"
                if client == "2019M":
                    out = CLIENTS / "2019M" / "gameserver.json"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(text, encoding="utf-8")
            if client == "2019M":
                bat = CLIENTS / "2019M" / "2019M.bat"
                ok, msg = run_bat(bat, cwd=bat.parent if bat.exists() else CLIENTS / "2019M")
            else:
                bat = SHARED / f"{client}.bat"
                ok, msg = run_bat(bat, cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        if client in ("2014M", "2013L"):
            rcc = CLIENTS / client / "RCCService.exe"
            if not rcc.exists():
                return json.dumps({"ok": False, "message": f"Missing {rcc}"})
            ok, msg = run_exe(rcc, args=f'-a "http://localhost/www.civdefn.tk/" -j "http://localhost/www.civdefn.tk/game/host.php?port={port}" -t "1"', cwd=rcc.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2008M":
            host_src = SHARED / "2008hostoriginal.txt"
            if host_src.exists():
                text = host_src.read_text(encoding="utf-8").replace("%port%", port)
                (SHARED / "2008host.txt").write_text(text, encoding="utf-8")
            bat = CLIENTS / "2008M" / "RCCService" / "RCCService.bat"
            if not bat.exists():
                bat = CLIENTS / "2008M" / "RCCService.bat"
            ok, msg = run_bat(bat, cwd=bat.parent if bat.exists() else CLIENTS / "2008M")
            return json.dumps({"ok": ok, "message": msg})
        if client == "2013":
            host_src = SHARED / "2008hostoriginal.txt"
            if host_src.exists():
                text = host_src.read_text(encoding="utf-8").replace("%port%", port)
                dest = CLIENTS / "2013" / "Player" / "content" / "2014host.txt"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
            bat = CLIENTS / "2013" / "Player" / "RCCService.bat"
            ok, msg = run_bat(bat, cwd=bat.parent if bat.exists() else CLIENTS / "2013")
            return json.dumps({"ok": ok, "message": msg})
        bat = SHARED / f"{client}.bat"
        if bat.exists():
            ok, msg = run_bat(bat, cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        exe = SHARED / f"{client}.exe"
        if exe.exists():
            ok, msg = run_exe(exe, args=f"-Console -verbose -placeid:1818 -port {port}", cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        return json.dumps({"ok": False, "message": f"No host launcher found for {client}"})
    def join_server(self, client, ip, port, username):
        ensure_settings()
        write_setting("username.txt", username)
        write_setting("ip.txt", ip)
        write_setting("clientport.txt", port)
        write_setting("SelectedClient.txt", client)
        client = (client or "").strip()
        ip = (ip or "127.0.0.1").strip()
        port = (port or "53640").strip()
        username = (username or "Player").strip()
        num = abs(hash(username)) % 100000000
        appearence = ""
        app_file = SETTINGS / "Appearence.ini"
        if app_file.exists():
            appearence = "".join(app_file.read_text(encoding="utf-8").split())
        app_ini = appearence
        colors = colors_string()
        charapp = f"{app_ini}|{colors}"
        appearence = f"{app_ini};password={num}|{colors}"
        if client in ("2021E", "2020L", "2019M"):
            appearence = appearence.replace("1111111", "")
        if client in ("2014M", "2013L"):
            appearence = appearence.replace("localhost", "localhost/www.civdefn.tk/")
        if client == "2022M":
            studio = CLIENTS / "2022M" / "RobloxStudioBeta.exe"
            if not studio.exists():
                return json.dumps({"ok": False, "message": f"Missing {studio}"})
            try:
                write_2022_login_script(app_ini, colors, username)
            except Exception as e:
                return json.dumps({"ok": False, "message": f"Could not write appearance script: {e}"})
            ok, msg = run_exe(studio, args=f'-task StartClient -server "{ip}" -port {port}', cwd=studio.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2015M":
            exe = SHARED / "2015Player.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/login/negotiate.ashx" -j "http://localhost/game/placelaunchrrr.php/?placeid=1818&ip={ip}&port={port}&id={num}&user={username}&app={appearence}" -t "1"', cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2016L":
            exe = SHARED / "2016Player.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/login/negotiate.ashx" -j "http://localhost/game/placelaunchrrr.php/?placeid=1818&ip={ip}&port={port}&id={num}&app={appearence}&user={username}" -t "1"', cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2017M":
            exe = SHARED / "2017Player.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/login/negotiate.ashx" -j "http://localhost/game/join.php/?placeid=1818&ip={ip}&port={port}&id={num}&app={appearence}&user={username}" -t "1"', cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        if client in ("2014M", "2013L"):
            exe = CLIENTS / client / "RobloxPlayerBeta.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/www.civdefn.tk/" -j "http://localhost/www.civdefn.tk/game/join.php?port={port}&app={appearence}&ip={ip}&username={username}&id={num}&mode=1" -t "1"', cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2021E":
            exe = CLIENTS / "2021E" / "RCCService" / "RobloxPlayerBeta.exe"
            if not exe.exists():
                exe = CLIENTS / "2021E" / "RobloxPlayerBeta.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": "Missing player for 2021E"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/2021/login/negotiate.ashx" -j "http://localhost/2021/game/placelauncher.ashx?placeid=1818&ip={ip}&user={username}&port={port}&id={num}&app={appearence}" -t "1"', cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2020L":
            exe = CLIENTS / "2020L" / "RobloxPlayerBeta.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/2021/login/negotiate.ashx" -j "http://localhost/2021/game/placelauncher.ashx?placeid=1818&ip={ip}&user={username}&port={port}&id={num}&app={appearence}" -t "1"', cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2019M":
            exe = CLIENTS / "2019M" / "RobloxPlayerBeta.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args=f'-a "http://localhost/2021/login/negotiate.ashx" -j "http://localhost/2021/game/placelauncher.ashx?placeid=1818&ip={ip}&user={username}&port={port}&id={num}&app={appearence}" -t "1"', cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2008M":
            join_src = CLIENTS / "2008M" / "join.txt"
            if join_src.exists():
                text = join_src.read_text(encoding="utf-8")
                text = text.replace("%port%", port).replace("%ip%", ip).replace("%name%", username).replace("%id%", str(num))
                text = f"charapp = [[{charapp}]]\n" + text
                dest = CLIENTS / "2008M" / "Player" / "content" / "join.txt"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
            exe = CLIENTS / "2008M" / "Player" / "Roblox.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args="-script \"dofile('rbxasset://join.txt')\"", cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        if client == "2013":
            join_src = CLIENTS / "2013" / "join.txt"
            if join_src.exists():
                text = join_src.read_text(encoding="utf-8")
                text = text.replace("%port%", port).replace("%ip%", ip).replace("%name%", username).replace("%id%", str(num))
                text = f"charapp = [[{charapp}]]\n" + text
                dest = CLIENTS / "2013" / "Player" / "content" / "join.txt"
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
            exe = CLIENTS / "2013" / "Player" / "Roblox.exe"
            if not exe.exists():
                return json.dumps({"ok": False, "message": f"Missing {exe}"})
            ok, msg = run_exe(exe, args="-script \"dofile('rbxasset://join.txt')\"", cwd=exe.parent)
            return json.dumps({"ok": ok, "message": msg})
        player = CLIENTS / client / "Player" / "RobloxPlayerBeta.exe"
        if player.exists():
            ok, msg = run_exe(player, args=f'-a "http://localhost/login/negotiate.ashx" -j "http://localhost/game/placelauncher.ashx?&year=2018&placeid=1818&ip={ip}&port={port}&id={num}&app={appearence}&user={username}" -t "1"', cwd=player.parent)
            return json.dumps({"ok": ok, "message": msg})
        shared_player = SHARED / f"{client}Player.exe"
        if shared_player.exists():
            ok, msg = run_exe(shared_player, args=f'-a "http://localhost/login/negotiate.ashx" -j "http://localhost/game/placelauncher.ashx?placeid=1818&ip={ip}&port={port}&id={num}&app={appearence}&user={username}" -t "1"', cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        bat = SHARED / f"{client}.bat"
        if bat.exists():
            ok, msg = run_bat(bat, cwd=SHARED)
            return json.dumps({"ok": ok, "message": msg})
        return json.dumps({"ok": False, "message": f"No player found for {client}"})
    def lookup_avatar(self, query, mode="name", equip_items=True, equip_body=True):
        return json.dumps({"ok": False, "message": "lookup_avatar: paste your original implementation here"})
    def outfit_get(self):
        return _outfit_payload(read_outfit_ids())
    def outfit_add(self, asset_id):
        try: aid = int(str(asset_id).strip())
        except Exception:
            return json.dumps({"ok": False, "message": "Enter a numeric asset ID"})
        d = _asset_details(aid)
        if not d:
            return json.dumps({"ok": False, "message": "Could not read that asset from Roblox"})
        t = d["typeId"]
        if t not in (EQUIP_ASSET_TYPES | BODY_ASSET_TYPES):
            return json.dumps({"ok": False, "message": f"{TYPE_NAMES.get(t,'That kind of asset')} can't be equipped"})
        ids = read_outfit_ids()
        meta = _read_meta()
        if t in SINGLE_SLOT_TYPES:
            keep = []
            for i in ids:
                if i != aid and meta.get(str(i), {}).get("typeId") == t: pass
                else: keep.append(i)
            ids = keep
        if aid not in ids: ids.append(aid)
        meta[str(aid)] = {"name": d["name"], "typeId": t}
        _write_meta(meta)
        write_outfit_ids(ids)
        return _outfit_payload(ids, {"message": f"Added {d['name']}", "added": aid})
    def outfit_remove(self, asset_id):
        try: aid = int(str(asset_id).strip())
        except Exception:
            return json.dumps({"ok": False, "message": "Bad asset ID"})
        ids = [i for i in read_outfit_ids() if i != aid]
        write_outfit_ids(ids)
        return _outfit_payload(ids, {"message": "Removed"})
    def outfit_clear(self):
        write_outfit_ids([])
        return _outfit_payload([], {"message": "Outfit cleared"})
    def search_catalog(self, keyword, type_id=0, before_year=2019, cursor=""):
        keyword = (keyword or "").strip()
        if len(keyword) < 2:
            return json.dumps({"ok": False, "message": "Type at least 2 characters"})
        return json.dumps({"ok": True, "items": [], "cursor": "", "message": "Catalog search ready – paste full implementation if needed"})
def main():
    api = Api()
    start_uwamp()
    webview.create_window(
        title="Better RFD",
        html=HTML,
        width=1080,
        height=700,
        min_size=(880, 580),
        background_color="
        js_api=api,
    )
    webview.start(debug=False)
if __name__ == "__main__":
    main()
