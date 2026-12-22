import json
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import requests
import streamlit as st

# =====================================================
# 1. 頁面設定
# =====================================================

st.set_page_config(
    page_title="臺灣港群 UKC 動態評估系統",
    page_icon="🚢",
    layout="wide",
)

TW = ZoneInfo("Asia/Taipei")

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; }
      .ukc-card {
        border-radius: 16px;
        padding: 24px 20px;
        text-align: center;
        border: 1px solid rgba(0,0,0,0.06);
        margin-bottom: 16px;
      }
      .ukc-eyebrow {
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 6px;
      }
      .ukc-value {
        font-size: 48px;
        font-weight: 800;
        line-height: 1.1;
        margin: 4px 0;
      }
      .ukc-status {
        font-size: 17px;
        font-weight: 700;
        margin-top: 6px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🚢 臺灣港群 UKC 動態評估系統")
st.caption("Taiwan Ports Dynamic UKC Assessment · Streamlit Cloud Ready")


# =====================================================
# 2. 系統設定（1.台北 ～ 8.蘇澳）
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

PORTS = {
    "1. 台北港": {
        "code": "TP",
        "tide_url": None,
        "local_json": "台北.json",
        "locations": {"主航道（待補水深）": 15.0},
        "info": "尚未提供水深與即時潮汐 JSON，可先使用本機/上傳 JSON 測試。",
    },
    "2. 基隆港": {
        "code": "KL",
        "tide_url": None,
        "local_json": "基隆.json",
        "locations": {"主航道（待補水深）": 15.0},
        "info": "尚未提供水深與即時潮汐 JSON，可先使用本機/上傳 JSON 測試。",
    },
    "3. 台中港": {
        "code": "TC",
        "tide_url": None,
        "local_json": "台中.json",
        "locations": {"主航道（待補水深）": 15.0},
        "info": "尚未提供水深與即時潮汐 JSON，可先使用本機/上傳 JSON 測試。",
    },
    "4. 布袋港": {
        "code": "BD",
        "tide_url": None,
        "local_json": "布袋.json",
        "locations": {"主航道（待補水深）": 8.0},
        "info": "尚未提供水深與即時潮汐 JSON，可先使用本機/上傳 JSON 測試。",
    },
    "5. 安平港": {
        "code": "AP",
        "tide_url": None,
        "local_json": "安平.json",
        "locations": {"主航道（待補水深）": 12.0},
        "info": "尚未提供水深與即時潮汐 JSON，可先使用本機/上傳 JSON 測試。",
    },
    "6. 高雄港": {
        "code": "KH",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=KH&format=XML",
        "local_json": "高雄.json",
        "locations": {
            "一港口": 12.5,
            "二港口": 17.6,
            "過港隧道頂": 14.0,
        },
        "info": "支援線上 XML 開放資料；若 Repo 內有高雄.json 也可切換本機 JSON。",
    },
    "7. 花蓮港": {
        "code": "HL",
        "tide_url": None,
        "local_json": "花蓮.json",
        "locations": {
            "港區入口/防波堤段（-16.4~-19.6m 代表值）": 16.4,
            "外港迴船池（-14~-16.5m 代表值）": 14.0,
        },
        "info": "東、西防波堤共長 4,147m，朝 S23.5°W，堤頭最短距離約 275m、有效寬 240m；測站：9號碼頭。",
    },
    "8. 蘇澳港": {
        "code": "SA",
        "tide_url": None,
        "local_json": "蘇澳.json",
        "locations": {
            "外廓/主航道（-16~-25m 代表值）": 16.0,
            "南/北迴船池（-12~-16m 代表值）": 12.0,
        },
        "info": "外廓設施總長 2,961m，朝 E22.5°S，堤頭間距 250m、有效寬 240m；測站：3號碼頭。",
    },
}

TREND_SAMPLE_COUNT = 5
MAX_EXTRAPOLATION_MINUTES = 15
MAX_FUTURE_MINUTES = 5


# =====================================================
# 3. XML / JSON 解析輔助函式
# =====================================================

def get_tag_name(tag):
    """去除 XML namespace。"""
    return tag.split("}")[-1].strip()


def parse_tw_datetime(raw_value):
    """解析 YYYYMMDDHHMMSS 字串或數字為台灣當地時間。"""
    text = str(raw_value).strip()
    if len(text) >= 14:
        text = text[:14]
    return datetime.strptime(text, "%Y%m%d%H%M%S").replace(tzinfo=TW)


def parse_tide_xml(content_bytes):
    """解析既有 XML 潮汐資料。"""
    root = ET.fromstring(content_bytes)
    records = []
    item_count = 0
    errors = []

    for item in root.iter():
        if get_tag_name(item.tag) != "Tide_Item":
            continue
        item_count += 1
        data = {}
        for child in list(item):
            name = get_tag_name(child.tag)
            value = child.text.strip() if child.text else ""
            data[name] = value

        try:
            date_text = data.get("DateTime")
            tide_text = data.get("Tide_REF_m")
            if not date_text or not tide_text:
                continue
            date_value = parse_tw_datetime(date_text)
            tide_value = float(tide_text)
            if tide_value == -999:
                continue
            records.append({"time": date_value, "tide": tide_value})
        except (ValueError, TypeError) as error:
            if len(errors) < 3:
                errors.append(str(error))

    if not records:
        raise ValueError(
            f"找不到有效潮汐資料。Tide_Item 數量：{item_count}；解析錯誤：{errors}"
        )
    return records


def parse_tide_json(payload, tide_field="Tide_REF_m"):
    """解析港務/運研所格式的潮汐 JSON（根層為 list 或 dict）。"""
    if isinstance(payload, list):
        if not payload:
            raise ValueError("JSON 陣列為空。")
        dataset = payload[0]
    elif isinstance(payload, dict):
        dataset = payload
    else:
        raise ValueError("不支援的 JSON 根層格式。")

    datas = dataset.get("Datas")
    if not isinstance(datas, list) or not datas:
        raise ValueError("JSON 缺少有效的 Datas 陣列。")

    records = []
    errors = []
    meta = {
        "port": dataset.get("Port", ""),
        "station": dataset.get("Station_Info", ""),
        "declare": dataset.get("Declare", ""),
    }

    for row in datas:
        if not isinstance(row, dict):
            continue
        try:
            date_raw = row.get("DateTime")
            tide_raw = row.get(tide_field)
            if date_raw is None or tide_raw is None:
                continue
            tide_value = float(tide_raw)
            if tide_value == -999 or tide_value == -999.0:
                continue
            date_value = parse_tw_datetime(date_raw)
            records.append({"time": date_value, "tide": tide_value})
        except (ValueError, TypeError) as error:
            if len(errors) < 3:
                errors.append(str(error))

    if not records:
        raise ValueError(
            f"JSON 中找不到有效潮汐資料（欄位：{tide_field}）；解析錯誤：{errors}"
        )
    return records, meta


def normalize_records(records):
    """排序並依時間去重。"""
    records = sorted(records, key=lambda x: x["time"])
    unique_records = {}
    for record in records:
        unique_records[record["time"]] = record
    return list(unique_records.values())


# =====================================================
# 4. 讀取潮汐資料
# =====================================================

@st.cache_data(ttl=60)
def get_tide_data(port_label, source_mode, tide_field="Tide_REF_m"):
    port_cfg = PORTS[port_label]
    meta = {"port": port_label, "station": "", "declare": ""}

    if source_mode == "本機 JSON（Repo 檔案）":
        json_path = BASE_DIR / port_cfg["local_json"]
        if not json_path.exists():
            raise FileNotFoundError(
                f"找不到本機潮汐檔案：{port_cfg['local_json']}。"
                "請將 JSON 檔放在與 app.py 相同的 GitHub Repo 資料夾中。"
            )
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        records, meta = parse_tide_json(payload, tide_field=tide_field)
        return normalize_records(records), meta

    tide_url = port_cfg.get("tide_url")
    if not tide_url:
        raise ValueError(
            f"{port_label} 尚未設定線上 API 網址，請改用「本機 JSON（Repo 檔案）」或「手動上傳 JSON」。"
        )

    response = requests.get(
        tide_url,
        timeout=20,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    response.raise_for_status()

    content_text = response.text.lstrip()
    if content_text.startswith("{") or content_text.startswith("["):
        payload = response.json()
        records, meta = parse_tide_json(payload, tide_field=tide_field)
    else:
        records = parse_tide_xml(response.content)

    return normalize_records(records), meta


# =====================================================
# 5. 潮位變化率及目前潮高推算
# =====================================================

def estimate_current_tide(records, now, allow_historical_demo=False):
    latest = records[-1]
    latest_time = latest["time"]
    latest_tide = latest["tide"]

    elapsed_minutes = (now - latest_time).total_seconds() / 60

    if elapsed_minutes < -MAX_FUTURE_MINUTES:
        raise ValueError("潮汐資料時間晚於目前時間，請檢查資料來源時間。")

    if elapsed_minutes < 0:
        elapsed_minutes = 0

    effective_elapsed = elapsed_minutes
    if elapsed_minutes > MAX_EXTRAPOLATION_MINUTES:
        if allow_historical_demo:
            effective_elapsed = 0.0
        else:
            raise ValueError(
                f"最新潮汐資料已經過了 {elapsed_minutes:.1f} 分鐘，"
                "超過推算時間限制，暫停推算。（可勾選「歷史 JSON 展示模式」）"
            )

    recent = records[-TREND_SAMPLE_COUNT:]
    if len(recent) < 2:
        raise ValueError("有效潮汐紀錄不足，無法推算潮位變化率。")

    base_time = latest_time
    x_values = [(r["time"] - base_time).total_seconds() / 60 for r in recent]
    y_values = [r["tide"] for r in recent]

    x_mean = mean(x_values)
    y_mean = mean(y_values)
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    if denominator == 0:
        raise ValueError("潮汐紀錄時間重複，無法計算變化率。")

    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values)) / denominator
    rate = slope
    estimated_tide = latest_tide + rate * effective_elapsed

    if rate > 0.001:
        tide_status = "漲潮中"
    elif rate < -0.001:
        tide_status = "退潮中"
    else:
        tide_status = "潮位變化不明顯"

    return {
        "latest_tide": latest_tide,
        "latest_time": latest_time,
        "estimated_tide": estimated_tide,
        "rate": rate,
        "elapsed": elapsed_minutes,
        "effective_elapsed": effective_elapsed,
        "status": tide_status,
    }


# =====================================================
# 6. 側邊欄與主控制區
# =====================================================

with st.sidebar:
    st.header("⚙️ 評估參數")
    port_label = st.selectbox("選擇港口", list(PORTS.keys()), index=6)
    port_cfg = PORTS[port_label]

    default_mode_idx = 0 if port_cfg.get("tide_url") else 1
    source_mode = st.radio(
        "資料來源",
        ["線上 API（XML/JSON）", "本機 JSON（Repo 檔案）", "手動上傳 JSON"],
        index=default_mode_idx,
    )

    tide_field = st.selectbox(
        "JSON 潮位基準欄位",
        ["Tide_REF_m", "Tide_CDL_m", "Tide_TWVD_m"],
        index=0,
    )

    locations = port_cfg["locations"]
    location = st.selectbox("評估位置", list(locations.keys()))
    reference_depth = st.number_input(
        "參考水深（m）",
        min_value=1.0,
        max_value=50.0,
        value=float(locations[location]),
        step=0.1,
    )
    draft = st.number_input(
        "船舶吃水（m）",
        min_value=0.1,
        max_value=30.0,
        value=10.0,
        step=0.1,
    )
    allow_historical_demo = st.checkbox(
        "歷史 JSON 展示模式",
        value=True,
        help="當 JSON 為歷史觀測時間時，以最新觀測時間計算而不中斷。",
    )
    if st.button("🔄 重新取得潮汐資料", use_container_width=True):
        get_tide_data.clear()

st.info(f"📌 {port_label}：{port_cfg['info']}")

uploaded_file = None
if source_mode == "手動上傳 JSON":
    uploaded_file = st.file_uploader(f"上傳 {port_label} 潮汐 JSON", type=["json"])

# =====================================================
# 7. 計算與呈現
# =====================================================

try:
    meta = {"port": port_label, "station": "", "declare": ""}

    if source_mode == "手動上傳 JSON":
        if uploaded_file is None:
            st.warning("請先上傳 JSON 檔案，或切換至「本機 JSON（Repo 檔案）」。")
            st.stop()
        payload = json.load(uploaded_file)
        records, meta = parse_tide_json(payload, tide_field=tide_field)
        records = normalize_records(records)
    else:
        records, meta = get_tide_data(port_label, source_mode, tide_field=tide_field)

    now = datetime.now(TW)
    result = estimate_current_tide(
        records,
        now,
        allow_historical_demo=allow_historical_demo,
    )

    estimated_tide = result["estimated_tide"]
    current_depth = reference_depth + estimated_tide
    ukc = current_depth - draft
    ukc_margin = (ukc / draft) * 100

    if ukc_margin >= 15:
        depth_bg, depth_color, safety_text = "#EAF7EE", "#168044", "🟢 安全（裕度 ≥ 15%）"
    elif ukc_margin >= 10:
        depth_bg, depth_color, safety_text = "#FFF6DF", "#B7791F", "🟡 注意（裕度 10%～15%）"
    else:
        depth_bg, depth_color, safety_text = "#FDECEC", "#C62828", "🔴 危險（裕度 < 10%）"

    st.markdown(
        f'<div class="ukc-card" style="background-color:{depth_bg};color:{depth_color};">'
        f'<div class="ukc-eyebrow">CURRENT WATER DEPTH · {port_label}</div>'
        f'<div class="ukc-value">{current_depth:.2f} m</div>'
        f'<div class="ukc-status">{safety_text}</div></div>',
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"推算潮高（{tide_field}）", f"{estimated_tide:.3f} m")
    m2.metric("參考水深", f"{reference_depth:.2f} m")
    m3.metric("船舶吃水", f"{draft:.2f} m")
    m4.metric("剩餘淨空 UKC", f"{ukc:.2f} m")

    st.divider()

    t1, t2, t3, t4 = st.columns(4)
    t1.metric("潮汐狀態", result["status"])
    t2.metric("潮位變化率", f"{result['rate'] * 60:.3f} m/hr")
    t3.metric("資料距今", f"{result['elapsed']:.1f} 分鐘")
    t4.metric("UKC 裕度", f"{ukc_margin:.1f}%")

    if meta.get("station"):
        st.caption(f"測站資訊：{meta['station']}")
    st.caption(
        f"最新觀測：{result['latest_time'].strftime('%Y-%m-%d %H:%M:%S')} "
        f"（{result['latest_tide']:.3f} m）｜系統時間：{now.strftime('%Y-%m-%d %H:%M:%S')}"
    )

    chart_data = {
        r["time"].strftime("%m-%d %H:%M"): r["tide"]
        for r in records[-72:]
    }
    st.line_chart(chart_data)

    with st.expander("查看最近 10 筆潮汐觀測紀錄"):
        for r in reversed(records[-10:]):
            st.write(f"{r['time'].strftime('%Y-%m-%d %H:%M:%S')} ｜ {r['tide']:.3f} m")

    if meta.get("declare"):
        st.caption(f"資料聲明：{meta['declare']}")

    st.warning(
        "注意：目前水深使用 Demo 參考水深與所選潮位欄位相加推算。"
        "航道水深圖與潮位垂直基準尚未完成正式核對，結果僅供研究與展示，不可作為正式航行或引水決策依據。"
    )

except requests.RequestException as error:
    st.error("無法連線至潮汐資料來源。")
    st.caption(str(error))
except ET.ParseError as error:
    st.error("潮汐 XML 格式解析失敗。")
    st.caption(str(error))
except json.JSONDecodeError as error:
    st.error("潮汐 JSON 格式解析失敗。")
    st.caption(str(error))
except Exception as error:
    st.error("目前無法完成潮高及水深推算。")
    st.caption(str(error))