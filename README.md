# flight-price-report (Gemini Skill)

整合 [daghlny/flight-price-skill](https://github.com/daghlny/flight-price-skill) 與 [danny0926/flight-report](https://github.com/danny0926/flight-report) 打造的 Gemini 原生機票比價與連假規劃技能。

## 核心功能

- **即時真實票價查詢**：直接透過 Gemini 內建 Google Flights 查詢即時可訂航班，無需額外安裝本機爬蟲或 Playwright。
- **五大搜尋模式**：單程、固定來回、彈性來回（指定遊玩天數範圍自動配對）、連假請假最佳化、多目的地平行比價。
- **廉航行李公平比價**：自動辨識常見廉航並加計來回託運行李費用（預設 NT$2,000），與傳統航空以真實總價排序。
- **台灣請假天數精算**：含頭含尾計算天數，去程 22:00 後紅眼航班不計請假，支援排除台灣國定假日。
- **繁體中文決策報告**：直接給出最高 CP 值推薦、真實總價比較表與訂票注意事項。

## 安裝方式

### 方式 A：Gemini 技能管理介面匯入
1. 下載本專案的 `.zip` 壓縮檔（或 GitHub 右上角 `Code -> Download ZIP`）。
2. 開啟 Gemini 的「技能管理（Skills Manager）」介面，上傳 `flight-price-report.zip`。

### 方式 B：相容 Claude Code / 其他支援 SKILL.md 的工具
將 `flight-price-report/` 資料夾複製到 `~/.claude/skills/flight-price-report/` 即可使用。

## 檔案結構

```text
flight-price-report/
├── SKILL.md                      # 技能定義與執行流程
├── README.md                     # 專案說明文件
├── LICENSE                       # MIT License
├── .gitignore                    # Git 忽略清單
├── references/
│   ├── airport-codes.md          # 中英文城市與 IATA 機場代碼、廉航清單
│   └── report-template.md        # 繁體中文機票比價報告範本
└── scripts/
    └── combine_flights.py        # 去回程配對、廉航行李與請假天數計算腳本
```

## 使用範例

- 「桃園到福岡四月直飛玩 4~5 天便宜來回機票，去程希望中午前到」
- 「端午連假請 1 天假從台北飛大阪最少待 3 晚，怎麼飛最划算？」
- 「六月週末從桃園出發，東京、大阪、福岡哪裡最便宜？幫我算含廉航行李的真實總價」

## 致謝與授權

本技能受以下 MIT 開源專案啟發並針對 Gemini 原生環境整併改寫：
- `daghlny/flight-price-skill`
- `danny0926/flight-report`

採用 MIT License 授權。
