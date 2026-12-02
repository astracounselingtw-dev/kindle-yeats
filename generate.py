import json
import random
import urllib.request
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

# 1. 設定台北時區與士林區座標 (望星心理諮商所周邊)
TW_TZ = timezone(timedelta(hours=8))
now = datetime.now(TW_TZ)
LAT, LON = 25.095, 121.525

# 2. 抓取 Open-Meteo 免金鑰即時氣象
url = f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&current=temperature_2m,weather_code,is_day&timezone=Asia%2FTaipei"
req = urllib.request.urlopen(url, timeout=15)
data = json.loads(req.read().decode("utf-8"))

temp = round(data["current"]["temperature_2m"])
wcode = data["current"]["weather_code"]
is_day = data["current"]["is_day"]

# 3. 判斷天氣狀態與詩句分類
if wcode in [51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99]:
    weather_text = "微雨" if wcode in [51, 53, 61, 80] else "有雨"
    category = "rain"
elif is_day == 0:
    weather_text = "夜晴" if wcode in [0, 1] else "夜雲"
    category = "night"
elif wcode in [0, 1]:
    weather_text = "晴朗"
    category = "clear"
else:
    weather_text = "多雲" if wcode in [2, 3] else "起霧"
    category = "cloudy"

# 4. 讀取詩句並隨機挑選一首
with open("poems.json", "r", encoding="utf-8") as f:
    poems = json.load(f)

poem = random.choice(poems[category])

# 5. 建立 Kindle Paperwhite 4 專用灰階畫布 (1072 x 1448)
W, H = 1072, 1448
img = Image.new("L", (W, H), 255)  # 純白底色
draw = ImageDraw.Draw(img)

# 載入字型 (GitHub Actions Linux 環境預設字型路徑)
font_zh_main = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 44)
font_en_main = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", 30)
font_header = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 28)
font_footer = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 26)

# 6. 繪製頂部極簡頁眉與細線
weekdays = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]
date_str = f"{now.month}月{now.day}日 {weekdays[now.weekday()]}  {now.strftime('%H:%M')}"
weather_str = f"士林區  {temp}°C · {weather_text}"

draw.text((90, 85), date_str, font=font_header, fill=90)
w_bbox = draw.textbbox((0, 0), weather_str, font=font_header)
draw.text((W - 90 - (w_bbox[2] - w_bbox[0]), 85), weather_str, font=font_header, fill=60)
draw.line([(90, 145), (W - 90, 145)], fill=180, width=2)

# 7. 繪製中央葉慈詩句 (繁中主詩 + 英文原詩)
y_cursor = 270
for line in poem["zh"].split("\n"):
    draw.text((95, y_cursor), line, font=font_zh_main, fill=15)
    y_cursor += 76

y_cursor += 55
draw.line([(95, y_cursor), (210, y_cursor)], fill=160, width=2)
y_cursor += 55

for line in poem["en"].split("\n"):
    draw.text((95, y_cursor), line, font=font_en_main, fill=75)
    y_cursor += 50

# 8. 繪製底部出處與空間落款
draw.line([(90, H - 155), (W - 90, H - 155)], fill=180, width=2)
draw.text((90, H - 120), "望星心理諮商所  ASTRA", font=font_header, fill=120)

title_str = f"— W.B. Yeats, {poem['title']}"
t_bbox = draw.textbbox((0, 0), title_str, font=font_footer)
draw.text((W - 90 - (t_bbox[2] - t_bbox[0]), H - 120), title_str, font=font_footer, fill=80)

# 9. 儲存為電子紙專用灰階 PNG
img.save("display.png", format="PNG")
print("Generated display.png successfully.")