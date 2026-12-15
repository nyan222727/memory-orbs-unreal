"""memories.json -> DA_Base、DA_Awake、DA_Orb_B03…（BPDA_Memory 資料資產）
改完 JSON 後：UE 選單 Tools > Execute Python Script > 選這個檔案。
場景參數沒寫 = 這顆球不改變該項。任何一筆有錯，就整批不匯入。格式見 MemoryOrbs/接口格式.md。"""
import json, os, re
import unreal

ROOT = "/Game/MemoryOrbs"
OUT = ROOT + "/Data/Orbs"
WEATHER_DIR = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets"
BITS = {"time": 1, "weather": 2, "brightness": 4, "color_temp": 8, "saturation": 16, "sound": 32}
RANGES = {"time": (0, 24), "brightness": (0, 1), "color_temp": (2000, 12000), "saturation": (0, 2), "mini_scale": (0.1, 5)}
# 情緒圖例的色碼：填色（淺）= 主要情緒，外框（深）= 另一種感受
FILL = {"Y": "FDF3B9", "B": "E1EEFF", "P": "EDE4FF", "G": "E3F6D7", "R": "FCE1D9"}
EDGE = {"Y": "DDAE00", "B": "528ADC", "P": "9361D1", "G": "68A347", "R": "D54F41"}
KINDS = {"normal": 0, "ending": 1, "landmine": 2}
ITEMS = {"train": 1, "plane": 2}
EFFECTS = {"pixel": 1, "sketch": 2, "invert": 3}
ORB_KEYS = ("id", "name", "type", "main", "rim", "note", "item", "effect", "mini", "mini_scale")


def color(code):
    """色碼 -> UE 用的線性色"""
    s = [int(code[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return unreal.LinearColor(*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s])


def is_number(x, key):
    lo, hi = RANGES[key]
    return not isinstance(x, bool) and isinstance(x, (int, float)) and lo <= x <= hi


def load(path, cls):
    asset = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    return asset if isinstance(asset, cls) else None


def parse(entry, label, errors):
    """場景參數（base、awake、球共用）"""
    v = {"DisplayName": str(entry.get("name", label))}
    mask = 0
    for key, bit in BITS.items():
        if key not in entry:
            continue
        x = entry[key]
        if key in RANGES and not is_number(x, key):
            errors.append("%s: %s 要是 %s 到 %s 的數字，現在是 %r" % ((label, key) + RANGES[key] + (x,)))
            continue
        if key == "time":
            v["TimeOfDay"] = (float(x) % 24) * 100.0  # UDS 用 0-2400
        elif key == "brightness":
            v["Brightness"] = float(x)
        elif key == "color_temp":
            v["ColorTemp"] = float(x)
        elif key == "saturation":
            v["Saturation"] = float(x)
        elif key == "weather":
            path = "%s/%s" % (WEATHER_DIR, x)
            v["Weather"] = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
            if v["Weather"] is None:
                errors.append("%s: 找不到天氣 %s" % (label, x))
        elif key == "sound" and x != "none":
            path = x if str(x).startswith("/Game/") else ROOT + "/Sounds/" + str(x)
            v["Sound"] = load(path, unreal.SoundBase)
            if v["Sound"] is None:
                errors.append("%s: 找不到聲音 %s" % (label, path))
        mask |= bit
    v["ProvidedMask"] = mask
    return v


def parse_orb(e, n, ids, errors):
    """記憶球：編號、顏色、類型與各類型的必填欄位"""
    oid = str(e.get("id", ""))
    label = "球 " + (oid or "第 %d 顆" % n)
    if not re.match(r"^[YBPGRX][0-9][0-9]$", oid):
        errors.append("%s: id 要是情緒字母 Y/B/P/G/R/X 加兩位數字，例如 B03" % label)
    if oid in ids:
        errors.append("%s: id 重複" % label)
    ids.add(oid)
    for key in e:
        if key == "time":
            errors.append("%s: 時間固定在初始場景，球不能寫 time" % label)
        elif key not in BITS and key not in ORB_KEYS:
            errors.append("%s: 不認得的欄位 %s" % (label, key))
    v = parse(e, label, errors)
    v["OrbId"] = oid
    letter = oid[:1]
    kind = e.get("type", "normal")
    if kind not in KINDS:
        errors.append("%s: type 要是 normal、ending 或 landmine" % label)
    elif (letter == "X") != (kind == "landmine"):
        errors.append("%s: X 編號只給 landmine，landmine 也一定要用 X 編號" % label)
    if letter != "X" and "main" in e:
        errors.append("%s: 底色由編號字母決定，不用寫 main" % label)
    main = e.get("main", "P") if letter == "X" else letter
    rim = e.get("rim", main)
    for key, c in (("main", main), ("rim", rim)):
        if c not in FILL:
            errors.append("%s: %s 要是 Y、B、P、G、R 其中之一" % (label, key))
    v["MainColor"] = color(FILL.get(main, "000000"))
    v["RimColor"] = color(EDGE.get(rim, "000000"))
    v["Kind"] = KINDS.get(kind, 0)
    v["Note"] = str(e.get("note", ""))
    if kind == "ending":
        if not v["Note"].strip():
            errors.append("%s: ending 要寫 note（便條紙文字）" % label)
        if e.get("item") not in ITEMS:
            errors.append("%s: ending 要寫 item：train 或 plane" % label)
        v["Item"] = ITEMS.get(e.get("item"), 0)
    elif "item" in e:
        errors.append("%s: item 只給 ending 用" % label)
    if kind == "landmine":
        if e.get("effect") not in EFFECTS:
            errors.append("%s: landmine 要寫 effect：pixel、sketch 或 invert" % label)
        if v["ProvidedMask"]:
            errors.append("%s: landmine 只套用畫面特效，不能寫場景參數" % label)
        v["Effect"] = EFFECTS.get(e.get("effect"), 0)
    elif "effect" in e:
        errors.append("%s: effect 只給 landmine 用" % label)
    if "mini_scale" in e:
        if is_number(e["mini_scale"], "mini_scale"):
            v["MiniScale"] = float(e["mini_scale"])
        else:
            errors.append("%s: mini_scale 要是 0.1 到 5 的數字" % label)
    if e.get("mini"):
        path = e["mini"] if str(e["mini"]).startswith("/Game/") else ROOT + "/MiniSplats/" + str(e["mini"])
        v["MiniSplat"] = load(path, unreal.GaussianSplatAsset)
        if v["MiniSplat"] is None:
            errors.append("%s: 找不到小 3DGS %s" % (label, path))
    return "DA_Orb_" + oid, v


def run():
    src = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()),
                       "MemoryOrbs", "Data", "memories.json")
    with open(src, encoding="utf-8-sig") as f:
        data = json.load(f)
    errors, ids = [], set()
    for part in ("base", "awake"):
        for key in data[part]:
            if key not in BITS and key != "name":
                errors.append("%s: 不認得的欄位 %s" % (part, key))
    base = parse(data["base"], "base", errors)
    awake = parse({"time": data["base"].get("time"), **data["awake"]}, "awake", errors)
    for part, v in (("base", base), ("awake", awake)):
        if v["ProvidedMask"] != 63:
            errors.append("%s: 場景參數都要寫" % part)
    jobs = [("DA_Base", base), ("DA_Awake", awake)]
    for n, e in enumerate(data["orbs"], 1):
        jobs.append(parse_orb(e, n, ids, errors))
    if errors:
        for e in errors:
            unreal.log_error("[MemoryOrbs] " + e)
        unreal.log_error("[MemoryOrbs] 有 %d 個錯誤，沒有匯入任何資料" % len(errors))
        return errors
    cls = unreal.load_class(None, ROOT + "/Blueprints/BPDA_Memory.BPDA_Memory_C")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    empty = {"TimeOfDay": 0.0, "Weather": None, "Brightness": 1.0, "ColorTemp": 6500.0, "Saturation": 1.0, "Sound": None,
             "OrbId": "", "Kind": 0, "MainColor": unreal.LinearColor(1, 1, 1), "RimColor": unreal.LinearColor(1, 1, 1),
             "Note": "", "Item": 0, "Effect": 0, "MiniSplat": None, "MiniScale": 1.0}
    for name, values in jobs:
        path = OUT + "/" + name
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            asset = unreal.load_asset(path)
        else:
            fac = unreal.DataAssetFactory()
            fac.set_editor_property("data_asset_class", cls)
            asset = tools.create_asset(name, OUT, cls, fac)
        for k, x in {**empty, **values}.items():
            asset.set_editor_property(k, x)
        unreal.EditorAssetLibrary.save_loaded_asset(asset)
    names = [name for name, _ in jobs]
    for path in unreal.EditorAssetLibrary.list_assets(OUT):
        if path.split(".")[-1] not in names:  # 沒有顏色的舊資料會讓球變黑
            unreal.log_warning("[MemoryOrbs] JSON 裡已經沒有這筆，請刪掉或改用別筆：" + path.split(".")[-1])
    unreal.log("[MemoryOrbs] 匯入完成：初始場景、清醒場景 + %d 顆球" % (len(jobs) - 2))
    return []


if __name__ == "__main__":
    run()
