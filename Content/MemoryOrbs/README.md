# 記憶球：參數怎麼填、球怎麼接

## 1. 改參數
編輯 `Data/memories.json`，存檔後在 UE 執行 **Tools > Execute Python Script**，選 `Python/import_memories.py`。
Output Log 出現「匯入完成」就好。有任何一筆寫錯會列出原因，而且整批不匯入，舊資料不會壞。

| 欄位 | 意思 | 範圍 |
|---|---|---|
| `id` | 球的編號，例如 `B03` 對應 `DA_Orb_B03` | 情緒字母＋兩位數字，不可重複 |
| `name` | 記憶名稱 | 文字 |
| `time` | 時間（17.5 = 17:30），只有 `base` 和 `awake` 能寫 | 0–24 |
| `weather` | 天氣 | 見下方清單 |
| `brightness` | 整體亮度 | 0–1 |
| `color_temp` | 色溫，低 = 暖黃，高 = 冷藍，6500 = 不變 | 2000–12000 |
| `saturation` | 飽和度，0 = 黑白，1 = 原色 | 0–2 |
| `sound` | 環境音，放在 `Sounds/` 只寫檔名；`"none"` = 安靜 | 檔名或 `/Game/...` |

- 這裡只列場景參數。情緒編號、外框、結局、地雷、便條內文等欄位，以及地雷和便條紙的藍圖接口，見 [接口格式.md](接口格式.md)。
- 球的場景參數都可以省略，省略 = 這顆球不改變那一項。
- `base` 是遊戲開始時的場景，六項都要寫；`awake` 是走出白門後的場景，`time` 可省略（沿用 `base`），其他五項都要寫。
- 晚上會自動變暗（場景依時間控制夜色），所以夜晚的球 `brightness` 不用再壓低。
- 天氣：`Clear_Skies` `Partly_Cloudy` `Cloudy` `Overcast` `Foggy` `Rain_Light` `Rain` `Rain_Thunderstorm` `Snow_Light` `Snow` `Snow_Blizzard` `Sand_Dust_Calm` `Sand_Dust_Storm`

## 2. 做球的外觀
1. 球的顏色由資料自動套用。要換小 3DGS，把資產放進 `MiniSplats/`，在 JSON 寫 `mini`；沒有寫就顯示彩色點。
2. 把球放進地圖，在 Details 的 **Memory** 選一筆 `Data/Orbs/DA_Orb_B03` 這類資料。
3. 靠近就預覽並顯示「按 E 選擇」、離開就還原、按 **E** 選定，不用另外接線。
4. 提示的文字、字體、位置在 `UI/WBP_OrbPrompt` 修改；某顆球想用別的提示，換它的 `PromptClass`。

請不要直接改 `BP_MemoryOrb` 和 `BP_MemoryReceiver`，要改先在群組說一聲。

## 3. 遊戲設定（地圖裡的 BP_MemoryReceiver）
| 設定 | 預設 | 作用 |
|---|---|---|
| `PreviewCount` | 1 | 每次預覽隨機顯示幾項（1–5） |
| `KeepPrevious` | 開 | 開：球沒寫的參數沿用目前狀態；關：回到初始場景 |
| `TransitionSeconds` | 8 | 選定後漸變幾秒 |
| `PreviewSeconds` | 3 | 預覽與還原漸變幾秒 |
| `ShowDebug` | 開 | 左上角測試文字，正式版關掉 |

夜燈材質是 `Materials/M_PP_NightLights_Ground`。換角色時若視線高度不同，改裡面的 `EyeHeight`（預設 162，單位公分）。它需要專案根目錄的 `MPC_Night`。

地圖裡要有：Ultra Dynamic Sky、Ultra Dynamic Weather、BP_MemoryReceiver、BP_MemoryStory、BP_Landmine、BP_MemoryNote 各一個。

## 4. 需要另外安裝
Ultra Dynamic Sky 9.0B 是付費插件，不放在 repo，請各自安裝到 `Content/UltraDynamicSky`。

專案請用 UE 5.6、Third Person 範本，並加入 Starter Content（測試球的聲音和提示介面會用到）。

場景地圖、3DGS 和控制夜色的關卡藍圖目前不在 repo。沒有那張地圖時，時間、天氣、亮度、色溫、飽和度、聲音仍會套用，但「晚上自動變暗」不會作用。
