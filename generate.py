import json
import random
import math
import urllib.request
from datetime import datetime, timezone, timedelta
import ephem
from PIL import Image, ImageDraw, ImageFont

# 台北市士林區座標與台灣時區 (UTC+8)
LAT, LON = 25.0933, 121.5250
TW_TZ = timezone(timedelta(hours=8))

# 畫面尺寸 (Kindle Paperwhite 4: 1072 x 1448)
WIDTH, HEIGHT = 1072, 1448


def get_solar_term(dt_utc):
    """計算當下最接近或所處的二十四節氣（太陽黃經法）"""
    terms = [
        "春分", "清明", "穀雨", "立夏", "小滿", "芒種",
        "夏至", "小暑", "大暑", "立秋", "處暑", "白露",
        "秋分", "寒露", "霜降", "立冬", "小雪", "大雪",
        "冬至", "小寒", "大寒", "立春", "雨水", "驚蟄"
    ]
    sun = ephem.Sun(ephem.Date(dt_utc))
    ecl = ephem.Ecliptic(sun)
    lon_deg = math.degrees(ecl.lon) % 360
    idx = int(lon_deg // 15)
    return terms[idx]


def get_moon_info(dt_utc):
    """計算士林區當下月相與下一次月出／月落時間（台灣時間）"""
    obs = ephem.Observer()
    obs.lat = str(LAT)
    obs.lon = str(LON)
    obs.elevation = 20
    obs.date = ephem.Date(dt_utc)

    moon = ephem.Moon(obs)
    phase = moon.phase  # 0~100 照亮比例

    # 計算月齡判斷盈虧
    prev_new = ephem.previous_new_moon(obs.date)
    next_new = ephem.next_new_moon(obs.date)
    age_ratio = (obs.date - prev_new) / (next_new - prev_new)

    if age_ratio < 0.03 or age_ratio > 0.97:
        phase_name = "新月"
    elif age_ratio < 0.22:
        phase_name = "眉月"
    elif age_ratio < 0.28:
        phase_name = "上弦月"
    elif age_ratio < 0.47:
        phase_name = "盈凸月"
    elif age_ratio < 0.53:
        phase_name = "滿月"
    elif age_ratio < 0.72:
        phase_name = "虧凸月"
    elif age_ratio < 0.78:
        phase_name = "下弦月"
    else:
        phase_name = "殘月"

    try:
        next_rise = obs.next_rising(ephem.Moon())
        next_set = obs.next_setting(ephem.Moon())
        if next_rise < next_set:
            rise_tw = ephem.Date(next_rise).datetime().replace(tzinfo=timezone.utc).astimezone(TW_TZ)
            event_str = f"月出 {rise_tw.strftime('%H:%M')}"
        else:
            set_tw = ephem.Date(next_set).datetime().replace(tzinfo=timezone.utc).astimezone(TW_TZ)
            event_str = f"月落 {set_tw.strftime('%H:%M')}"
    except Exception:
        event_str = f"月照 {int(phase)}%"

    return f"{phase_name} ・ {event_str}"


def get_weather_and_sky(now_tw):
    """抓取士林區天氣並判斷天色時段（含重試機制避免 API 偶發逾時）"""
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
        "&current=temperature_2m,weather_code&daily=sunrise,sunset&timezone=Asia%2FTaipei&forecast_days=1"
    )
    data = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "KindleYeatsBoard/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                break
        except Exception:
            continue

    if not data:
        # 備援預設值（若氣象站短暫維護）
        temp = 20
        w_code = 2
        sunrise = now_tw.replace(hour=6, minute=20, second=0)
        sunset = now_tw.replace(hour=17, minute=10, second=0)
    else:
        temp = round(data["current"]["temperature_2m"])
        w_code = data["current"]["weather_code"]
        sunrise = datetime.fromisoformat(data["daily"]["sunrise"][0]).replace(tzinfo=TW_TZ)
        sunset = datetime.fromisoformat(data["daily"]["sunset"][0]).replace(tzinfo=TW_TZ)

    # 判斷天色時段
    if (sunrise - timedelta(minutes=40)) <= now_tw < sunrise:
        sky_label = "拂曉"
        is_night = False
    elif sunrise <= now_tw < now_tw.replace(hour=12, minute=0, second=0):
        sky_label = "晨間"
        is_night = False
    elif now_tw.replace(hour=12, minute=0, second=0) <= now_tw < (sunset - timedelta(minutes=60)):
        sky_label = "午後"
        is_night = False
    elif (sunset - timedelta(minutes=60)) <= now_tw <= (sunset + timedelta(minutes=30)):
        sky_label = "傍晚"
        is_night = True
    else:
        sky_label = "入夜"
        is_night = True

    # 氣溫體感描述
    if temp <= 15:
        feel = "微寒"
    elif temp <= 21:
        feel = "微涼"
    elif temp <= 27:
        feel = "舒爽"
    else:
        feel = "暖晴"

    # 天氣狀態與選詩分類
    if w_code in [0, 1]:
        weather_desc = f"晴朗{feel}"
        category = "night" if is_night else "clear"
    elif w_code in [2, 3, 45, 48]:
        weather_desc = f"多雲{feel}"
        category = "night" if is_night else "cloudy"
    else:
        weather_desc = f"微雨{feel}"
        category = "rain"

    return f"士林 ・ {weather_desc} {temp}°C", sky_label, category


def load_font(paths, size):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def wrap_text(draw, text, font, max_width):
    lines = []
    for raw_line in text.split("\n"):
        if not raw_line:
            lines.append("")
            continue
        current = ""
        for ch in raw_line:
            test = current + ch
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current = test
            else:
                lines.append(current)
                current = ch
        if current:
            lines.append(current)
    return lines


def main():
    now_utc = datetime.now(timezone.utc)
    now_tw = now_utc.astimezone(TW_TZ)

    weather_left, sky_label, category = get_weather_and_sky(now_tw)
    solar_term = get_solar_term(now_utc)
    header_right = f"{solar_term} ・ {sky_label}"
    moon_sub = get_moon_info(now_utc)

    with open("poems.json", "r", encoding="utf-8") as f:
        poems_db = json.load(f)

    pool = poems_db.get(category) or poems_db.get("clear")
    poem = random.choice(pool)

    # 建立白底灰階畫布
    img = Image.new("L", (WIDTH, HEIGHT), 255)
    draw = ImageDraw.Draw(img)

    cjk_fonts = [
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    serif_fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ] + cjk_fonts

    font_header = load_font(cjk_fonts, 30)
    font_sub = load_font(cjk_fonts, 25)
    font_orig = load_font(serif_fonts, 36)
    font_zh = load_font(cjk_fonts, 34)
    font_footer = load_font(cjk_fonts, 26)

    margin_x = 96
    max_w = WIDTH - margin_x * 2

    # 1. 頂部第一行：左上天氣 + 右上節氣與天色
    draw.text((margin_x, 82), weather_left, font=font_header, fill=35)
    r_bbox = draw.textbbox((0, 0), header_right, font=font_header)
    r_w = r_bbox[2] - r_bbox[0]
    draw.text((WIDTH - margin_x - r_w, 82), header_right, font=font_header, fill=35)

    # 2. 頂部第二行：右對齊淡灰色細字月相與月出／月落
    m_bbox = draw.textbbox((0, 0), moon_sub, font=font_sub)
    m_w = m_bbox[2] - m_bbox[0]
    draw.text((WIDTH - margin_x - m_w, 128), moon_sub, font=font_sub, fill=115)

    # 頂部極細分隔線
    draw.line([(margin_x, 182), (WIDTH - margin_x, 182)], fill=205, width=2)

    # 3. 中央詩作排版（自動垂直置中保留充足留白）
    orig_lines = wrap_text(draw, poem["en"], font_orig, max_w)
    zh_lines = wrap_text(draw, poem["zh"], font_zh, max_w)

    orig_line_h = 54
    zh_line_h = 54
    gap_between = 56

    total_poem_h = len(orig_lines) * orig_line_h + gap_between + len(zh_lines) * zh_line_h
    usable_top = 220
    usable_bottom = HEIGHT - 150
    start_y = max(usable_top, usable_top + (usable_bottom - usable_top - total_poem_h) // 2)

    y = start_y
    for line in orig_lines:
        draw.text((margin_x, y), line, font=font_orig, fill=15)
        y += orig_line_h

    y += gap_between
    for line in zh_lines:
        draw.text((margin_x, y), line, font=font_zh, fill=55)
        y += zh_line_h

    # 4. 底部空間落款：望星心理諮商所
    footer_text = "望星心理諮商所"
    f_bbox = draw.textbbox((0, 0), footer_text, font=font_footer)
    f_w = f_bbox[2] - f_bbox[0]
    draw.text(((WIDTH - f_w) // 2, HEIGHT - 96), footer_text, font=font_footer, fill=110)

    img.save("display.png")


if __name__ == "__main__":
    main()