# UKC-DemoV2

# 臺灣港群 UKC 動態評估系統 Demo

以 Streamlit 建置的臺灣港群龍骨下餘裕水深（UKC）動態評估原型，支援：
- 1. 台北港、2. 基隆港、3. 台中港、4. 布袋港、5. 安平港、6. 高雄港、7. 花蓮港、8. 蘇澳港
- 線上 XML/JSON 抓取（高雄港保留既有 XML 端點）、本機 JSON 讀取、手動上傳 JSON
- 排除 `-999` 無效值、依時間排序與去重、近 5 筆線性迴歸短期推算與潮位趨勢圖

## 部署至 Streamlit Community Cloud
1. 將 `app.py`、`requirements.txt` 與各港口 JSON（例如 `花蓮.json`、`蘇澳.json`）上傳至 GitHub Repo 根目錄。
2. 前往 [share.streamlit.io](https://share.streamlit.io/) 連結 Repo，Main file path 填 `app.py` 即可部署。