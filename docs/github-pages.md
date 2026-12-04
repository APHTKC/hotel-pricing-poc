# GitHub 免費部署操作

此模式不需要 Google Cloud、信用卡或本機 Python。

## 建立 repository

1. 登入 GitHub，右上角 `+` → `New repository`。
2. Repository name 填 `hotel-pricing-poc`。
3. 選 `Public`。不要勾選新增 README、`.gitignore` 或 license，以免和現有專案衝突。
4. 建立後上傳本專案檔案。

## 開啟 Pages

1. Repository → `Settings` → `Pages`。
2. `Build and deployment` 的 Source 選 `GitHub Actions`。
3. Repository → `Actions`。
4. 左側選 `Daily Capella Taipei rates`，按 `Run workflow`。
5. 首次執行通常需要數分鐘。完成後從 `Settings → Pages` 開啟網址。

## 權限檢查

若 workflow 無法把資料寫回 repository：

1. `Settings` → `Actions` → `General`。
2. 在 `Workflow permissions` 選 `Read and write permissions`。
3. 儲存後重新執行 workflow。

## 安全原則

- Repository 不放公司名稱、內部資料、email、密碼或金鑰。
- 房價紀錄與 dashboard 都是公開的。
- 不要上傳 `.env`、service-account JSON 或瀏覽器 cookie。
- 若未來改成 private repository，先確認 GitHub Pages 與 Actions 的方案限制。

## 官網查價診斷

### 和苑三井花園飯店 台北忠孝（2026-12-03 核實）

| 欄位 | 觀察 |
| --- | --- |
| 飯店與來源 | `mitsui_garden_taipei_zhongxiao`，官網 SynXis（`chain=26262`、`hotel=31000`） |
| 最後一次 adapter 結果 | 2026-11-27 12:43（台北時間），`failed`，尚無成功紀錄。現有冷卻截至 2026-12-04 12:43:06（台北時間）。 |
| 官方維護公告 | `source_type=official`。[飯店日文官網公告](https://www.gardenhotels.co.jp/taipei-zhongxiao/?adid=let)列出 2026-11-27 與 2026-11-17 兩則通知。前者公告 12/1 09:00 至 12/2 09:00 暫停線上訂房作業，後者公告 12/5 18:00–20:40 暫停官網新訂、變更與取消。兩時段均為台北時間。 |
| 官網訂房路徑 | [集團訂房選單](https://www.gardenhotels.co.jp/eng/other/clause-tw/)中，台北忠孝館仍連到 SynXis；日本館使用的 Reservation.jp 未列出台北忠孝館。僅檢查選單，未開啟或重試查價引擎。 |
| 取消條件證據 | [台北忠孝館英文 FAQ](https://www.gardenhotels.co.jp/taipei-zhongxiao/eng/faq/)列有直接訂房的概括取消費；[住宿條款](https://www.gardenhotels.co.jp/eng/other/clause-tw/)另連結取消政策修訂公告。兩頁均未提供本次可對應到具體房價方案的精確取消截止時間，也無可對應的住宿日期、入住人數、房型、含餐、稅費或即時總價。保留待驗證。 |
| 後續判讀 | 11/27 的 adapter 失敗早於兩段維護，現有冷卻原因維持原判定。12/5 維護時段避開官網查價。官網列出的電話與電子郵件屬人工預訂管道，尚未確認另外的公開查價流程。本次只核對公告，無新房價或商品欄位可登錄。 |

### 台北晶華酒店（2026-12-03 核實）

| 欄位 | 觀察 |
| --- | --- |
| 飯店與來源 | 台北晶華酒店。依 [飯店官方 FAQ](https://www.regenttaiwan.com/news/faq) 核對直接訂房與飯店身分；[晶華集團公開入口](https://member.silkshotelgroup.com/en/RT) 頁尾標示該飯店，與受阻的 IHG 查價流程使用不同網域。 |
| 單次檢查 | 單次正常瀏覽公開入口，HTTP 200。頁面顯示預訂導覽及 Cookie 同意提示，初始畫面沒有可操作的搜尋欄位或房價商品。於此停止，未送出查價、登入或操作會員、票券、促銷碼與信用卡入口。 |
| 商品欄位與後續判讀 | 尚無同一商品的住宿日期、入住人數、穩定房型、早餐、取消類別與截止時間、稅費或即時總價。保留為候選來源，未新增每日追蹤及 strict parity 資料。 |

### 格拉斯麗台北飯店（2026-12-03 核實）

| 欄位 | 觀察 |
| --- | --- |
| 飯店與來源 | 格拉斯麗台北飯店 [日文官網空房頁](https://gracery.com/taipei/quickreserve/)。館方另列 [Reservation.jp 公開訂房入口](https://go-fujita-kanko.reservation.jp/ja/hotels/fkg046/searchInput)，飯店代碼為 `fkg046`。與既有 Fastbooking／D-EDGE 流程的發布入口不同。 |
| 日曆證據 | 2026-12-03 起的公開日曆顯示未來 14 日的空房旗標，提供單晚、單房、1 或 2 人切換。旗標代表有無空房，沒有對應的房型或房價商品。 |
| 單次檢查 | 從官網開啟公開訂房入口一次，檢索工具回報無法存取，無可確認的 HTTP 狀態碼。於此停止，未重試或切換至會員、企業合約與 D-EDGE 流程。 |
| 商品欄位與後續判讀 | 尚缺同一商品的住宿日期與入住人數、穩定房型、早餐、取消類別與精確期限、稅費及總價。保留為候選來源，需等公開流程有可驗證變化才再檢查。 |

### 台北美福大飯店（2026-12-04 核實）

| 欄位 | 觀察 |
| --- | --- |
| 官方證據 | [飯店首頁](https://www.grandmayfull.com/)回傳 HTTP 200，公告官網升級維護中，飯店服務仍正常提供。公告未列明維護結束時間。 |
| 訂房路徑 | 維護頁的「線上訂房」連結指向[既有 DirectOnline 飯店入口](https://book-directonline.com/properties/GrandMayfullHotelTaipeiDirect)，與每日 adapter 的實際查價入口相同。此次只讀取飯店首頁與連結，未開啟訂房引擎。 |
| 冷卻與缺欄 | 公開 adapter health 最後成功為 2026-10-26 08:34，最近結果為 failed，冷卻至 2026-12-04 12:26:51，均為台北時間。維護頁沒有即時房價或足以配對的日期、人數、房型、早餐、取消與稅費欄位。 |
| 後續判讀 | 主站維護與既有引擎失敗的因果關係仍待核實。官網連結未提供替代查價流程，維持既有冷卻及每日排程設定。 |

### JR 東日本大飯店 台北（2026-12-04 核實）

| 欄位 | 觀察 |
| --- | --- |
| 官方證據 | [飯店住宿方案頁](https://taipei.metropolitan.tw/stay/plan/)回傳 HTTP 200。頁面列出官網住宿專案，但一般訂房及帶方案代碼的連結均指向 SynXis 的同一飯店代碼（99659）。 |
| 可辨識的入口 | [一般訂房](https://be.synxis.com/?Hotel=99659&locale=zh-TW)與[限定方案](https://be.synxis.com/?Hotel=99659&rate=BARBHD)共用既有引擎。會員入口也在同一網域；頁面上的 Inline 連結用於餐廳訂位。本次僅檢視官網連結，未開啟查價引擎。 |
| 冷卻與商品欄位 | 公開 adapter health 最後成功為 2026-11-22 10:31，最近結果為 failed，冷卻至 2026-12-06 11:26:11，均為台北時間。方案連結可辨識飯店與方案代碼，但頁面未提供同一商品的住宿日期、人數、穩定房型、早餐、完整取消條款、稅費及即時總價。既有不指定房型方案的取消欄位審查維持原判定。 |

### 日勝生加賀屋國際溫泉飯店（2026-12-04 核實）

| 欄位 | 觀察 |
| --- | --- |
| 飯店與來源 | [官方冬曦御藏住宿專案](https://www.kagaya.com.tw/news/shiseido/)，適用入住日為 2026-11-24 至 2027-01-31。 |
| 明文商品條件 | 園景雅緻套房以每房兩人為基準，含兩客早餐及專案禮遇。平日起價 NT$15,500＋10%，假日另加 NT$3,000＋10%，12 月 31 日以官網訂房價格為準。 |
| 查價判定 | 頁面只列起價與加價條件，未顯示所選日期的即時房況、可訂總價、商品層級取消類別及精確期限。10% 只適用公告所列專案金額，不能補進其他報價。 |
| 既有流程 | 專案仍導向同一 EC-Hotel 網域；電話為人工訂房管道。本次只讀專案頁，未重試無房價資料的引擎。專案留作官方證據，等同商品欄位完整才可寫入房價事實表。 |

### 台北老爺酒店（2026-12-04 核實）

| 欄位 | 觀察 |
| --- | --- |
| 官方證據 | [2027 台灣高鐵永續旅遊專案](https://www.royal-taipei.com.tw/news-detail/0__163/)回傳 HTTP 200，公告適用期間為 2027-01-01 至 2027-12-23。專案為浮動房價，不含早餐，早餐可選購。 |
| 訂房路徑 | 公告頁列有[方案連結](https://tlathena.ec-hotel.net/webhotel-v4/0839/rmProjects/0012/lucky)，屬現有 EC-Hotel v4 飯店代碼 0839。本次只讀飯店公告及連結，未開啟引擎。 |
| 冷卻與欄位 | 公開 adapter health 最近一次成功為 2026-12-03 01:41，最新狀態 failed，冷卻至 2026-12-05 05:43:41（台北時間）。公告提供餐食條件，未提供某次指定入住日的完整可訂商品、取消類別、精確期限、稅費及總價。保留此證據供未來辨識該方案，既有房價、排程及 strict parity 維持原判定。 |
