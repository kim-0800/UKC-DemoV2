import json
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import requests
import streamlit as st

# =====================================================
# 1. 頁面設定（首頁直接操作、不依賴側邊欄）
# =====================================================

st.set_page_config(
    page_title="臺灣港群 UKC 動態評估系統",
    page_icon="🚢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TW = ZoneInfo("Asia/Taipei")

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.25rem; padding-bottom: 2.5rem; max-width: 1140px; }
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
      .spec-box {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 14px;
        font-size: 14px;
        line-height: 1.65;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🚢 臺灣港群 UKC 動態評估系統")
st.caption("Taiwan Ports Dynamic UKC Assessment · CDL 潮位基準（cm→m 自動換算）")


# =====================================================
# 2. 系統設定（1.臺北 ～ 8.蘇澳）
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_TIDE_FIELD = "Tide_CDL_m"

FALLBACK_TIDE_SERIES = {
    "TP": [("20261221080000", 0.40), ("20261221083000", 0.52), ("20261221090000", 0.65), ("20261221093000", 0.77), ("20261221100000", 0.88)],
    "KL": [("20261221080000", 0.35), ("20261221083000", 0.44), ("20261221090000", 0.53), ("20261221093000", 0.61), ("20261221100000", 0.68)],
    "TC": [("20261221080000", 0.80), ("20261221083000", 1.02), ("20261221090000", 1.25), ("20261221093000", 1.46), ("20261221100000", 1.64)],
    "BD": [("20261221080000", 0.55), ("20261221083000", 0.72), ("20261221090000", 0.90), ("20261221093000", 1.06), ("20261221100000", 1.19)],
    "AP": [("20261221080000", 0.30), ("20261221083000", 0.41), ("20261221090000", 0.52), ("20261221093000", 0.62), ("20261221100000", 0.70)],
    "KH": [("20261221080000", 0.28), ("20261221083000", 0.37), ("20261221090000", 0.46), ("20261221093000", 0.54), ("20261221100000", 0.61)],
    "HL": [("20261221080000", 0.52), ("20261221083000", 0.64), ("20261221090000", 0.78), ("20261221093000", 0.91), ("20261221100000", 1.03), ("20261221103000", 1.12)],
    "SA": [("20261221080000", 0.45), ("20261221083000", 0.58), ("20261221090000", 0.71), ("20261221093000", 0.82), ("20261221100000", 0.90), ("20261221103000", 0.96)],
}

PORTS = {
    "1. 臺北港": {
        "code": "TP",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=TP&format=XML",
        "local_json": "台北.json",
        "locations": {
            "外航道（有效寬 400m，水深 -17.5m）": 17.5,
            "中航道（寬 400~523m，水深 -17.0m）": 17.0,
            "內港迴船池（直徑 720m，水深 -16.0m）": 16.0,
        },
        "summary": "北防波堤 5,263m、南外堤 1,550m、物流倉儲區海堤 1,424m；朝 W 向，堤間最短約 600m。",
        "details": [
            "外廓設施：北防波堤 5,263m，南外堤 1,550m，物流倉儲區海堤 1,424m",
            "港嘴：朝 W 向，兩堤間最短距離約 600m",
            "航道與迴船池：外航道寬 400m（-17.5m）；中航道寬 400~523m（-17.0m）；內港迴船池直徑 720m（-16.0m）",
        ],
    },
    "2. 基隆港": {
        "code": "KL",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=KL&format=XML",
        "local_json": "基隆.json",
        "locations": {
            "內/外航道下限代表值（-15.0m）": 15.0,
            "內/外航道上限代表值（-15.5m）": 15.5,
        },
        "summary": "東、西防波堤共 1,260m；朝 NW 向，最短約 290m、淨寬約 275.6m；迴船池直徑約 650m。",
        "details": [
            "外廓設施：東、西防波堤共長 1,260m",
            "港嘴：朝 NW 向，最短距離約 290m，淨寬約 275.6m",
            "航道與迴船池：分內、外航道，水深 -15m~-15.5m；迴船池直徑約 650m",
        ],
    },
    "3. 臺中港": {
        "code": "TC",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=TC&format=XML",
        "local_json": "台中.json",
        "locations": {
            "南北向主航道與迴船池（寬 400m，水深 -16.0m）": 16.0,
        },
        "summary": "南、北防波堤共 4,215m；朝 WNW 向，最短約 400m；北迴船池 1,000m、南迴船池 1,100m。",
        "details": [
            "外廓設施：南、北防波堤共長 4,215m",
            "港嘴：朝 WNW 向，最短距離約 400m",
            "航道與迴船池：主航道有效寬 400m，北迴船池直徑 1,000m、南迴船池直徑 1,100m，水深約 -16m",
        ],
    },
    "4. 布袋港": {
        "code": "BD",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=BD&format=XML",
        "local_json": "布袋.json",
        "locations": {
            "外航道（設計水深 -3.5m）": 3.5,
            "內航道（設計水深 -3.0m）": 3.0,
        },
        "summary": "外航道設計水深 -3.5m，內航道設計水深 -3.0m。",
        "details": [
            "外航道設計水深：-3.5m",
            "內航道設計水深：-3.0m",
        ],
    },
    "5. 安平港": {
        "code": "AP",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=AP&format=XML",
        "local_json": "安平.json",
        "locations": {
            "港口/航道/迴船池（有效寬 180m，水深 -12.0m）": 12.0,
        },
        "summary": "南、北防波堤總長 3,892m；朝 W30°S 向，堤頭有效寬 180m；迴船池直徑約 500m。",
        "details": [
            "外廓設施：南、北防波堤總長 3,892m",
            "港嘴：朝 W30°S 向，堤頭有效寬 180m，水深 -12m",
            "航道與迴船池：航道有效寬 180m（-12.0m）；迴船池直徑約 500m（-12.0m）",
        ],
    },
    "6. 高雄港": {
        "code": "KH",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=KH&format=XML",
        "local_json": "高雄.json",
        "locations": {
            "一港口航道/迴船池（長 2,230m，寬 98m，水深 -12.5m）": 12.5,
            "二港口航道（長 2,815m，寬 183m，水深 -17.6m）": 17.6,
            "二港口迴船池（直徑 600m，水深 -17.0m）": 17.0,
        },
        "summary": "一港口共 1,876.8m（NW，寬 98m，-12.5m）；二港口共 3,511.6m（SW，寬 183m，-17.6m）。",
        "details": [
            "一港口：防波堤共 1,876.8m，朝 NW 向，最短約 343m、有效寬 98m、水深約 -12.5m；航道長 2,230m、迴船池直徑約 400m（-12.5m）",
            "二港口：防波堤共 3,511.6m，朝 SW 向，最短約 417m、有效寬 183m、水深約 -17.6m；航道長 2,815m（-17.6m）、迴船池直徑約 600m（-17m）",
        ],
    },
    "7. 花蓮港": {
        "code": "HL",
        "tide_url": "https://isohe.ihmt.gov.tw/opendata/Tide?port=HL&format=XML",
        "local_json": "花蓮.json",
        "locations": {
            "港區入口/防波堤段（-16.4~-19.6m 保守值）": 16.4,
            "外港迴船池（直徑約 700m，-14~-16.5m 保守值）": 14.0,
        },
        "summary": "東、西防波堤共 4,147m；朝 S23.5°W 向，最短約 275m、有效寬 240m、水深 -16.4~-19.6m。",
        "details": [
            "外廓設施：東、西防波堤共長 4,147m",
            "港嘴：朝 S23.5°W 向，最短距離約 275m，有效寬 240m，水深 -16.4~-19.6m",
            "迴船池：外港迴船池直徑約 700m，水深 -14~-16.5m",
        ],
    },
    "8. 蘇澳港": {
        "code": "SA",
        "tide_url": "https://isohe.ihmt.gov.tw/station/OpenData/XML/GetSAStationXML.aspx",
        "local_json": "蘇澳.json",
        "locations": {
            "外廓/主航道（寬 240m，-16~-25m 保守值）": 16.0,
            "南、北迴船池（直徑約 600m，-12~-16m 保守值）": 12.0,
        },
        "summary": "外廓設施總長 2,961m；朝 E22.5°S 向，堤頭間距 250m、有效寬 240m、水深 -16~-25m。",
        "details": [
            "外廓設施：北外廓防波堤、碎波堤及漁港防波堤合計總長 2,961m",
            "港嘴：朝 E22.5°S 向，堤頭間距 250m，有效寬 240m，水深 -16~-25m",
            "航道與迴船池：主航道寬 240m（-16~-25m）；南、北迴船池直徑約 600m（-12~-16m）",
        ],
    },
}

TREND_SAMPLE_COUNT = 5
MAX_EXTRAPOLATION_MINUTES = 15
MAX_FUTURE_MINUTES = 5


# =====================================================
# 3. XML / JSON 解析、單位換算與正規化
# =====================================================

def get_tag_name(tag):
    return tag.split("}")[-1].strip()


def parse_tw_datetime(raw_value):
    text = str(raw_value).strip()
    for fmt in ("%Y%m%d%H%M%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).replace(tzinfo=TW)
        except ValueError:
            continue
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) >= 14:
        return datetime.strptime(digits[:14], "%Y%m%d%H%M%S").replace(tzinfo=TW)
    raise ValueError(f"無法解析時間格式：{raw_value}")


def is_missing_tide(val):
    return val <= -900.0


def cdl_to_meters(raw_val, unit_mode="auto"):
    """
    將 CDL 潮位換算為公尺（m）。
    - auto：若 |val| > 10（例如高雄 JSON 中 88.881），視為公分（cm），除以 100；否則視為已是公尺。
    - cm：強制除以 100。
    - m：不換算。
    """
    val = float(raw_val)
    if unit_mode == "cm":
        return val / 100.0, True
    if unit_mode == "m":
        return val, False
    if abs(val) > 10.0:
        return val / 100.0, True
    return val, False


def parse_tide_xml(content_bytes, unit_mode="auto"):
    root = ET.fromstring(content_bytes)
    records = []
    converted_any = False

    # 格式 A：opendata/Tide?port=XX&format=XML（<Tide_Item>）
    for item in root.iter():
        if get_tag_name(item.tag) != "Tide_Item":
            continue
        data = {get_tag_name(c.tag): (c.text.strip() if c.text else "") for c in list(item)}
        date_text = data.get("DateTime")
        tide_text = data.get("Tide_CDL_m") or data.get("Tide_REF_m")
        if not date_text or not tide_text:
            continue
        try:
            raw_val = float(tide_text)
            if is_missing_tide(raw_val):
                continue
            tide_m, was_cm = cdl_to_meters(raw_val, unit_mode=unit_mode)
            if was_cm:
                converted_any = True
            records.append({"time": parse_tw_datetime(date_text), "tide": tide_m})
        except (ValueError, TypeError):
            continue

    if records:
        return records, converted_any

    # 格式 B：GetSAStationXML.aspx（<TideData>）
    for item in root.iter():
        if get_tag_name(item.tag) != "TideData":
            continue
        data = {get_tag_name(c.tag): (c.text.strip() if c.text else "") for c in list(item)}
        date_text = data.get("Date_Time") or data.get("DateTime")
        tide_text = data.get("TideValue") or data.get("Tide_CDL_m") or data.get("Tide_REF_m")
        status_text = data.get("Status", "")
        if not date_text or not tide_text:
            continue
        try:
            raw_val = float(tide_text)
            if is_missing_tide(raw_val):
                continue
            if status_text and status_text not in ("0", "OK", "ok"):
                continue
            tide_m, was_cm = cdl_to_meters(raw_val, unit_mode=unit_mode)
            if was_cm:
                converted_any = True
            records.append({"time": parse_tw_datetime(date_text), "tide": tide_m})
        except (ValueError, TypeError):
            continue

    if not records:
        raise ValueError("XML 中找不到有效潮汐資料。")
    return records, converted_any


def parse_tide_json(payload, unit_mode="auto"):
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

    meta = {
        "port": dataset.get("Port", ""),
        "station": dataset.get("Station_Info", ""),
        "declare": dataset.get("Declare", ""),
    }
    records = []
    converted_any = False

    for row in datas:
        if not isinstance(row, dict):
            continue
        try:
            date_raw = row.get("DateTime")
            tide_raw = row.get("Tide_CDL_m")
            if tide_raw is None:
                tide_raw = row.get("Tide_REF_m")
            if date_raw is None or tide_raw is None:
                continue
            raw_val = float(tide_raw)
            if is_missing_tide(raw_val):
                continue
            tide_m, was_cm = cdl_to_meters(raw_val, unit_mode=unit_mode)
            if was_cm:
                converted_any = True
            records.append({"time": parse_tw_datetime(date_raw), "tide": tide_m})
        except (ValueError, TypeError):
            continue

    if not records:
        raise ValueError("JSON 中找不到有效 CDL 潮汐資料。")
    return records, meta, converted_any


def normalize_records(records):
    records = sorted(records, key=lambda x: x["time"])
    unique = {r["time"]: r for r in records}
    return list(unique.values())


def get_fallback_records(port_code):
    series = FALLBACK_TIDE_SERIES.get(port_code) or FALLBACK_TIDE_SERIES["HL"]
    records = [{"time": parse_tw_datetime(ts), "tide": val} for ts, val in series]
    meta = {
        "port": port_code,
        "station": "內建展示備援序列（非即時觀測）",
        "declare": "未偵測到線上 API 或 Repo JSON 時自動啟用。",
    }
    return records, meta, "內建展示資料", False


# =====================================================
# 4. 自動讀取潮汐資料（線上 API -> Repo JSON -> 內建備援）
# =====================================================

@st.cache_data(ttl=60)
def load_tide_automatic(port_label, unit_mode="auto"):
    port_cfg = PORTS[port_label]
    tide_url = port_cfg.get("tide_url")

    if tide_url:
        try:
            resp = requests.get(tide_url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
            resp.raise_for_status()
            txt = resp.text.lstrip()
            if txt.startswith("{") or txt.startswith("["):
                records, meta, converted = parse_tide_json(resp.json(), unit_mode=unit_mode)
            else:
                records, converted = parse_tide_xml(resp.content, unit_mode=unit_mode)
                meta = {"port": port_label, "station": "IHMT 線上 XML", "declare": ""}
            return normalize_records(records), meta, "線上 API", converted
        except Exception:
            pass

    json_path = BASE_DIR / port_cfg["local_json"]
    if json_path.exists():
        try:
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            records, meta, converted = parse_tide_json(payload, unit_mode=unit_mode)
            return normalize_records(records), meta, f"Repo JSON（{port_cfg['local_json']}）", converted
        except Exception:
            pass

    records, meta, label, converted = get_fallback_records(port_cfg["code"])
    return normalize_records(records), meta, label, converted


# =====================================================
# 5. 潮位變化率及目前潮高推算
# =====================================================

def estimate_current_tide(records, now, allow_historical_demo=True):
    latest = records[-1]
    latest_time, latest_tide = latest["time"], latest["tide"]
    elapsed_minutes = (now - latest_time).total_seconds() / 60

    if elapsed_minutes < -MAX_FUTURE_MINUTES:
        raise ValueError("潮汐資料時間晚於目前時間。")
    if elapsed_minutes < 0:
        elapsed_minutes = 0

    effective_elapsed = 0.0 if (elapsed_minutes > MAX_EXTRAPOLATION_MINUTES and allow_historical_demo) else elapsed_minutes
    if elapsed_minutes > MAX_EXTRAPOLATION_MINUTES and not allow_historical_demo:
        raise ValueError(f"最新潮汐資料已經過了 {elapsed_minutes:.1f} 分鐘，超過推算時間限制。")

    recent = records[-TREND_SAMPLE_COUNT:]
    if len(recent) < 2:
        raise ValueError("有效潮汐紀錄不足。")

    x_vals = [(r["time"] - latest_time).total_seconds() / 60 for r in recent]
    y_vals = [r["tide"] for r in recent]
    x_mean, y_mean = mean(x_vals), mean(y_vals)
    denom = sum((x - x_mean) ** 2 for x in x_vals)
    if denom == 0:
        raise ValueError("潮汐紀錄時間重複。")

    rate = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_vals, y_vals)) / denom
    estimated_tide = latest_tide + rate * effective_elapsed

    if rate > 0.001:
        status = "漲潮中"
    elif rate < -0.001:
        status = "退潮中"
    else:
        status = "潮位變化不明顯"

    return {
        "latest_tide": latest_tide,
        "latest_time": latest_time,
        "estimated_tide": estimated_tide,
        "rate": rate,
        "elapsed": elapsed_minutes,
        "status": status,
    }


# =====================================================
# 6. 首頁直接操作區（已移除「參考水深」與「潮位基準欄位」選單）
# =====================================================

c1, c2, c3 = st.columns([1.4, 2.2, 1.1])
with c1:
    port_label = st.selectbox("選擇港口", list(PORTS.keys()), index=6)
    port_cfg = PORTS[port_label]
with c2:
    locations = port_cfg["locations"]
    location = st.selectbox("評估位置", list(locations.keys()))
with c3:
    draft = st.number_input("船舶吃水 (m)", min_value=0.1, max_value=30.0, value=10.0, step=0.1)

reference_depth = float(locations[location])

r1, r2 = st.columns([2.2, 0.8])
with r1:
    allow_historical_demo = st.checkbox("歷史資料展示模式（非即時資料以最新觀測點計算）", value=True)
with r2:
    if st.button("🔄 重新整理", use_container_width=True):
        load_tide_automatic.clear()

details_html = "<br>".join(f"• {item}" for item in port_cfg["details"])
st.markdown(
    f'<div class="spec-box"><strong>📌 {port_label} 港域與航道摘要</strong><br>{port_cfg["summary"]}<br>{details_html}</div>',
    unsafe_allow_html=True,
)

# =====================================================
# 7. 計算與呈現
# =====================================================

unit_mode = "auto"

try:
    records, meta, source_label, converted = load_tide_automatic(port_label, unit_mode=unit_mode)
    now = datetime.now(TW)
    result = estimate_current_tide(records, now, allow_historical_demo=allow_historical_demo)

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
        f'<div class="ukc-eyebrow">CURRENT WATER DEPTH · {port_label} · {source_label}</div>'
        f'<div class="ukc-value">{current_depth:.2f} m</div>'
        f'<div class="ukc-status">{safety_text}</div></div>',
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("推算潮高（CDL）", f"{estimated_tide:.3f} m")
    m2.metric("預設水深", f"{reference_depth:.2f} m")
    m3.metric("船舶吃水", f"{draft:.2f} m")
    m4.metric("剩餘淨空 UKC", f"{ukc:.2f} m")

    t1, t2, t3, t4 = st.columns(4)
    t1.metric("潮汐狀態", result["status"])
    t2.metric("潮位變化率", f"{result['rate'] * 60:.3f} m/hr")
    t3.metric("資料距今", f"{result['elapsed']:.1f} 分鐘")
    t4.metric("UKC 裕度", f"{ukc_margin:.1f}%")

    unit_note = "已偵測公分數值並換算為 m（÷100）" if converted else "已是公尺單位（m）"
    st.caption(
        f"基準：{DEFAULT_TIDE_FIELD}（{unit_note}）｜資料來源：{source_label}｜"
        f"最新觀測：{result['latest_time'].strftime('%Y-%m-%d %H:%M:%S')} "
        f"（{result['latest_tide']:.3f} m）｜系統時間：{now.strftime('%Y-%m-%d %H:%M:%S')}"
    )

    chart_data = {r["time"].strftime("%m-%d %H:%M"): r["tide"] for r in records[-72:]}
    st.line_chart(chart_data)

    with st.expander("查看最近 10 筆潮汐觀測紀錄（m）"):
        for r in reversed(records[-10:]):
            st.write(f"{r['time'].strftime('%Y-%m-%d %H:%M:%S')} ｜ {r['tide']:.3f} m")

    with st.expander("進階：手動覆蓋水深或 CDL 單位換算"):
        override_depth = st.number_input(
            "自訂參考水深 (m)",
            min_value=1.0,
            max_value=50.0,
            value=reference_depth,
            step=0.1,
            key="adv_depth",
        )
        forced_unit = st.selectbox(
            "CDL 單位換算模式",
            ["auto（自動偵測 >10 視為 cm÷100）", "cm（強制 ÷100）", "m（不換算）"],
            index=0,
        )
        if override_depth != reference_depth or not forced_unit.startswith("auto"):
            mode_map = {"auto": "auto", "cm": "cm", "m": "m"}
            sel_mode = mode_map[forced_unit.split("（")[0]]
            r_ov, _, src_ov, conv_ov = load_tide_automatic(port_label, unit_mode=sel_mode)
            est_ov = estimate_current_tide(r_ov, now, allow_historical_demo=allow_historical_demo)
            depth_ov = override_depth + est_ov["estimated_tide"]
            ukc_ov = depth_ov - draft
            st.info(
                f"覆蓋試算（{src_ov}，換算={conv_ov}）：水深 {depth_ov:.2f} m、UKC {ukc_ov:.2f} m"
            )

    st.warning(
        "注意：CDL 數值若為公分（如 88.881 cm → 0.889 m）已自動除以 100 換算為公尺；"
        "水深區間採保守下限正值，結果僅供研究與展示，不可作為正式航行或引水決策依據。"
    )

except Exception as error:
    st.error("目前無法完成潮高及水深推算。")
    st.caption(str(error))