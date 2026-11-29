# 返修翻盤圖譜 · RebuttalAtlas

> 基於公開頂會（ICLR）數千篇真實審稿意見與最終錄取結果的大規模結構化實證檔案庫。透過 OpenAI 5 折 Batch API 拆解「高頻致命批評、邊緣分數翻盤策略、領域錄取規律與原文證據」，離線匯出為零伺服器成本的純靜態情報站，並無縫銜接 `rebuttal-diff` 返修工作台。

## 資料管線

```bash
# 1. 從 HuggingFace 公開資料集抓取並正規化 ICLR 真實評審語料（免費、斷點續傳）
python3 pipeline/fetch_iclr.py --max-rows 4000 --max-corpus 3500

# 2. 預估 5 折 Batch API 成本
python3 pipeline/analyze_batch.py --dry-run

# 3. 先跑 10 篇小樣本實測單價與品質
python3 pipeline/analyze_batch.py --mode sync --limit 10

# 4. 全量送出 5 折 Batch API 任務
python3 pipeline/analyze_batch.py --mode batch --action submit
```
