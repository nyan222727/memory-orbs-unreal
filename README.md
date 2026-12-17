# 可遊可居｜Memory Orbs

## 這輪先做什麼

- **記憶球這邊**：先用預設記憶，把球的外觀、內容、預覽和選擇做起來。
- **場景這邊**：先做人社一館的 3DGS 場景，讓它收到球的參數後，能改明暗、色溫或環境音。

先放兩顆球試玩，看看選不同的球，場景有沒有明顯的變化。角色換裝、玩家自己輸入回憶、即時天氣都可以晚點再聊。

## 一起改 Unreal

- 直接在 `main` 上做。動手前先 pull，推上去前先確認專案開得起來、能試玩，commit 裡簡單寫一下改了什麼。
- 如果要動到同一張地圖、同一個 Blueprint 或材質，先在群組說一聲。LFS 管的是大檔，兩個人改了同一份還是得另外處理（能先避開就省一點事）。
- 搬素材或改名時，從 Unreal 的 Content Browser 操作，比較不容易弄斷引用。

## 記憶球的說明

- [怎麼改參數、怎麼放球](Content/MemoryOrbs/README.md)
- [記憶球參數格式](Content/MemoryOrbs/記憶球參數格式.md)：有哪些參數、怎麼寫、範圍多少

## 素材放哪裡

Unreal 資產和 3DGS 大檔依 [`.gitattributes`](.gitattributes) 的設定走 Git LFS；暫存和快取由 [`.gitignore`](.gitignore) 排除。
