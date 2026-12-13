"""memories.json -> DA_Base、DA_Orb_01…（BPDA_Memory 資料資產）
改完 JSON 後：UE 選單 Tools > Execute Python Script > 選這個檔案。
JSON 沒寫的項目 = 這顆球不改變該項。任何一筆有錯，就整批不匯入。"""
import json, os
import unreal

ROOT = "/Game/MemoryOrbs"
OUT = ROOT + "/Data/Orbs"
WEATHER_DIR = "/Game/UltraDynamicSky/Blueprints/Weather_Effects/Weather_Presets"
BITS = {"time": 1, "weather": 2, "brightness": 4, "color_temp": 8, "saturation": 16, "sound": 32}
RANGES = {"time": (0, 24), "brightness": (0, 1), "color_temp": (2000, 12000), "saturation": (0, 2)}


def parse(entry, label, errors):
    v = {"DisplayName": str(entry.get("name", label))}
    mask = 0
    for key in entry:
        if key not in BITS and key not in ("id", "name"):
            errors.append("%s: 不認得的欄位 %s" % (label, key))
    for key, bit in BITS.items():
        if key not in entry:
            continue
        x = entry[key]
        if key in RANGES:
            lo, hi = RANGES[key]
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi:
                errors.append("%s: %s 要是 %s 到 %s 的數字，現在是 %r" % (label, key, lo, hi, x))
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
        elif key == "sound":
            if x == "none":
                v["Sound"] = None
            else:
                path = x if str(x).startswith("/Game/") else ROOT + "/Sounds/" + str(x)
                snd = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
                if not isinstance(snd, unreal.SoundBase):
                    errors.append("%s: 找不到聲音 %s" % (label, path))
                v["Sound"] = snd
        mask |= bit
    v["ProvidedMask"] = mask
    return v


def run():
    src = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()),
                       "MemoryOrbs", "Data", "memories.json")
    with open(src, encoding="utf-8-sig") as f:
        data = json.load(f)
    errors, jobs, ids = [], [], set()
    base = parse(data["base"], "base", errors)
    if base["ProvidedMask"] != 63:
        errors.append("base: 六項參數都要寫")
    jobs.append(("DA_Base", base))
    for n, e in enumerate(data["orbs"], 1):
        oid = str(e.get("id", ""))
        if not oid.isalnum() or oid in ids:
            errors.append("第 %d 顆球: id 空白、重複或含特殊字元" % n)
        ids.add(oid)
        jobs.append(("DA_Orb_" + oid, parse(e, "球 " + oid, errors)))
    if errors:
        for e in errors:
            unreal.log_error("[MemoryOrbs] " + e)
        unreal.log_error("[MemoryOrbs] 有 %d 個錯誤，沒有匯入任何資料" % len(errors))
        return errors
    cls = unreal.load_class(None, ROOT + "/Blueprints/BPDA_Memory.BPDA_Memory_C")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    empty = {"TimeOfDay": 0.0, "Weather": None, "Brightness": 1.0, "ColorTemp": 6500.0, "Saturation": 1.0, "Sound": None}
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
    unreal.log("[MemoryOrbs] 匯入完成：初始場景 + %d 顆球" % (len(jobs) - 1))
    return []


if __name__ == "__main__":
    run()
