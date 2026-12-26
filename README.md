# ohlcv-backtest

ทดสอบกลยุทธ์ SMA ย้อนหลังจากไฟล์ OHLCV รายวันในเครื่อง เทียบผลสุทธิของการถือเมื่อ SMA เร็วสูงกว่า SMA ช้า กับการซื้อแล้วถือ ใช้ตราสารเดียวและสกุลเงินเดียวต่อครั้ง รองรับหุ้น ETF และคริปโต Spot

## ลองรันด้วยข้อมูลสมมติ

ใช้ macOS หรือ Linux ที่มีฐานข้อมูลเขตเวลา IANA และ Python 3.11 ขึ้นไป สกิลทำงานออฟไลน์โดยใช้ไลบรารีมาตรฐานของ Python เท่านั้น ตรวจรุ่นด้วย `python3 --version` หากต่ำกว่า 3.11 ให้ใช้ `python3.11` หรือ `python3.14` ที่ติดตั้งไว้แทน `python3` ในสองคำสั่งด้านล่าง

รันจากราก repo หรือเปลี่ยนบรรทัดแรกเป็น `SKILL=.agents/skills/ohlcv-backtest` เมื่อใช้ในโปรเจกต์ที่ติดตั้งสกิลแล้ว รันคำสั่งที่สองเฉพาะเมื่อฟิลด์ `status` มีค่า `valid` ในผลลัพธ์ของคำสั่งแรก และเลือกโฟลเดอร์ผลลัพธ์ใหม่ทุกครั้ง

```bash
SKILL=skills/ohlcv-backtest
python3 "$SKILL/scripts/backtest.py" validate --config "$SKILL/assets/example.json" --bars "$SKILL/assets/example.csv"
python3 "$SKILL/scripts/backtest.py" run --config "$SKILL/assets/example.json" --bars "$SKILL/assets/example.csv" --out runs/example-01
```

**Illustrative example** ข้อมูลสมมติเริ่มต้นที่ 1,000 USD มูลค่าปลายงวดใน `summary.json` ของกลยุทธ์เท่ากับ 720.6755 USD และซื้อแล้วถือเท่ากับ 980.302 USD ดูรายการซื้อขายใน `fills.csv` มูลค่ารายวันใน `equity.csv` และค่าตั้งต้นกับรหัส SHA-256 ของไฟล์ต้นทางใน `manifest.json`

## ติดตั้งในโปรเจกต์ใหม่

จากราก repo ให้แทน `/path/to/project` ด้วยตำแหน่งโปรเจกต์ที่มีอยู่ แล้วคัดลอกทั้งโฟลเดอร์สกิลไปยังตำแหน่งที่ GitHub Copilot รองรับ [คู่มือ GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)

```bash
mkdir -p "/path/to/project/.agents/skills"
cp -R skills/ohlcv-backtest "/path/to/project/.agents/skills/"
```

เมื่อเผยแพร่ repo บน GitHub แล้ว ใช้คำสั่งตัวอย่างนี้จากโปรเจกต์ปลายทาง โดยแทน `OWNER/REPO` ด้วยชื่อเจ้าของและชื่อ repo จริง ขั้นตอนติดตั้งผ่าน GitHub ต้องใช้เครือข่าย [คู่มือ Skills CLI](https://github.com/vercel-labs/skills)

```bash
npx skills add OWNER/REPO --skill ohlcv-backtest
```

## ใช้ไฟล์ของคุณ

เก็บ CSV และ JSON ไว้ใน `data/` และผลรันใน `runs/` เก็บทั้งสองโฟลเดอร์ไว้นอก Git ตรวจ [ข้อกำหนดอินพุต](skills/ohlcv-backtest/references/input.md) แล้วส่งพาธไฟล์ให้ Agent พร้อมข้อมูลตลาด ฐานราคา วันสุดท้ายที่แท่งปิดสมบูรณ์ ช่วงทดสอบ จำนวนแท่ง SMA เงินตั้งต้น ขั้นซื้อ ค่าธรรมเนียมและ slippage ต่อข้าง ระบุศูนย์ให้ชัดเจนหากไม่มีต้นทุน

กลยุทธ์ใช้สัญญาณหลังปิดวันเพื่อซื้อหรือขายที่ราคาเปิดของแท่งถัดไป ส่วนพอร์ตซื้อแล้วถือเริ่มซื้อที่ราคาเปิดวันแรก ทั้งสองพอร์ตคิดต้นทุนแบบเดียวกันและตีมูลค่าหน่วยที่ยังถือด้วยราคาปิดวันสุดท้าย

รุ่นนี้ยังไม่รองรับ RSI การขายชอร์ต แท่งระหว่างวัน สัญญา perpetual หรือพอร์ตหลายสินทรัพย์ ไม่มีการดาวน์โหลดข้อมูล อัปโหลดไฟล์ หรือส่งคำสั่งจริง แบบจำลองไม่รวมปันผล การแปลงสกุลเงิน ภาษี และข้อจำกัดสภาพคล่อง

## ตรวจชุดทดสอบ

จากราก repo ใช้ `PYTHONPATH=skills/ohlcv-backtest/scripts python3 -m unittest discover -s tests -v` หาก `python3` ต่ำกว่า 3.11 ให้เปลี่ยนเป็น `python3.11` หรือ `python3.14` เช่นเดียวกับตัวอย่างข้างต้น หลังเผยแพร่ repo ให้ตรวจผล GitHub Actions ทั้งสองรุ่นก่อนติดป้าย release
