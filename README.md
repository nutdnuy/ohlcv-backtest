# ohlcv-backtest

ทดสอบกลยุทธ์ SMA จากไฟล์ OHLCV รายวันด้วย AI Agent แล้วเปรียบเทียบผลสุทธิหลังหักต้นทุนกับการซื้อแล้วถือ รองรับหุ้น ETF และคริปโต Spot ครั้งละหนึ่งตราสารในสกุลเงินเดียว

## ติดตั้งด้วย npx

เปิด Terminal ในโฟลเดอร์โปรเจกต์ที่ต้องการใช้สกิล แล้วรัน

```bash
npx skills add nutdnuy/ohlcv-backtest --skill ohlcv-backtest
```

เลือก Agent ที่ต้องการเมื่อเครื่องมือถาม หากใช้ Codex และต้องการติดตั้งเฉพาะโปรเจกต์นี้ ให้ใช้คำสั่งด้านล่างแทน

```bash
npx skills add nutdnuy/ohlcv-backtest --skill ohlcv-backtest --agent codex
```

ขั้นตอนติดตั้งใช้เครือข่ายและ [Skills CLI](https://github.com/vercel-labs/skills) ผ่าน Node.js 22.20 ขึ้นไป ตัวสกิลรันออฟไลน์ด้วย Python 3.11 ขึ้นไปบน macOS หรือ Linux ที่มีฐานข้อมูลเขตเวลา IANA และใช้เฉพาะไลบรารีมาตรฐานของ Python

## ลองสั่ง Agent

> ใช้ ohlcv-backtest รันไฟล์ตัวอย่างของสกิล แล้วเปรียบเทียบผลตอบแทนสุทธิและ Maximum Drawdown กับการซื้อแล้วถือ

เมื่อต้องการใช้ข้อมูลของตัวเอง ลองระบุไฟล์และสมมติฐานในคำขอเดียวกัน เช่น

> ใช้ไฟล์ data/PTT.csv กับ data/PTT.json ทดสอบ SMA 20/50 วัน เทียบกับซื้อแล้วถือ รายงานต้นทุนและจำนวนรอบที่ปิดไปแล้ว ถ้าค่าตั้งต้นขัดกับคำขอ ให้ถามก่อนรัน

ดู [รูปแบบ CSV](skills/ohlcv-backtest/assets/example.csv) และ [ตัวอย่าง JSON](skills/ohlcv-backtest/assets/example.json) ค่าธรรมเนียมและ slippage ในตัวอย่างตั้งไว้สูงเพื่อให้ตรวจการคำนวณได้ง่าย ควรใช้ต้นทุนตามสมมติฐานของคุณ

## ลองรันด้วยข้อมูลสมมติผ่าน Terminal

ตรวจรุ่นด้วย `python3 --version` หากต่ำกว่า 3.11 ให้ใช้ `python3.11` หรือ `python3.14` ที่ติดตั้งไว้แทน `python3` ในสองคำสั่งด้านล่าง

รันจากโปรเจกต์ที่ติดตั้งสกิลสำหรับ Codex แล้ว หากโคลน repo นี้มาโดยตรง ให้เปลี่ยนบรรทัดแรกเป็น `SKILL=skills/ohlcv-backtest` รันคำสั่ง `run` เฉพาะเมื่อฟิลด์ `status` มีค่า `valid` และเลือกโฟลเดอร์ผลลัพธ์ใหม่ทุกครั้ง

```bash
SKILL=.agents/skills/ohlcv-backtest
python3 "$SKILL/scripts/backtest.py" validate --config "$SKILL/assets/example.json" --bars "$SKILL/assets/example.csv"
python3 "$SKILL/scripts/backtest.py" run --config "$SKILL/assets/example.json" --bars "$SKILL/assets/example.csv" --out runs/example-01
```

**Illustrative example** จากข้อมูลสมมติ 8–12 มกราคม 2026 เงินเริ่มต้น 1,000 USD มูลค่าปลายงวดของกลยุทธ์เท่ากับ 720.6755 USD และซื้อแล้วถือเท่ากับ 980.302 USD ตัวเลขนี้ใช้ตรวจสอบการติดตั้ง

| ไฟล์ใน `runs/example-01/` | ใช้ตรวจอะไร |
|---|---|
| `summary.json` | ผลตอบแทนสุทธิ มูลค่าปลายงวด การขาดทุนสูงสุดจากจุดสูงสุด และค่าธรรมเนียม |
| `fills.csv` | วันส่งสัญญาณ วันซื้อขาย ราคา จำนวนหน่วย และต้นทุนแต่ละรายการ |
| `equity.csv` | มูลค่ารายวันของทั้งสองพอร์ต |
| `manifest.json` | ค่าตั้งต้น คำเตือน และ SHA-256 ของไฟล์ต้นทาง |

## ใช้ไฟล์ของคุณ

เก็บ CSV และ JSON ไว้ใน `data/` และผลรันใน `runs/` เก็บทั้งสองโฟลเดอร์ไว้นอก Git ตรวจ [ข้อกำหนดอินพุต](skills/ohlcv-backtest/references/input.md) แล้วส่งพาธไฟล์ให้ Agent พร้อมข้อมูลตลาด ฐานราคา วันสุดท้ายที่แท่งปิดสมบูรณ์ ช่วงทดสอบ จำนวนแท่ง SMA เงินตั้งต้น ขั้นซื้อ ค่าธรรมเนียมและ slippage ต่อข้าง ระบุศูนย์ให้ชัดเจนหากไม่มีต้นทุน

กลยุทธ์ใช้สัญญาณหลังปิดวันเพื่อซื้อหรือขายที่ราคาเปิดของแท่งถัดไป ส่วนพอร์ตซื้อแล้วถือเริ่มซื้อที่ราคาเปิดวันแรก ทั้งสองพอร์ตคิดต้นทุนแบบเดียวกันและตีมูลค่าหน่วยที่ยังถือด้วยราคาปิดวันสุดท้าย

รุ่นนี้ยังไม่รองรับ RSI การขายชอร์ต แท่งระหว่างวัน สัญญา perpetual หรือพอร์ตหลายสินทรัพย์ ไม่มีการดาวน์โหลดข้อมูล อัปโหลดไฟล์ หรือส่งคำสั่งจริง แบบจำลองไม่รวมปันผล การแปลงสกุลเงิน ภาษี และข้อจำกัดสภาพคล่อง

## ติดตั้งจากสำเนาในเครื่อง

จากราก repo ให้แทน `/path/to/project` ด้วยตำแหน่งโปรเจกต์ที่มีอยู่ แล้วคัดลอกทั้งโฟลเดอร์สกิลไปยังตำแหน่งที่ GitHub Copilot รองรับ [คู่มือ GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)

```bash
mkdir -p "/path/to/project/.agents/skills"
cp -R skills/ohlcv-backtest "/path/to/project/.agents/skills/"
```

## สำหรับผู้พัฒนา

จากราก repo รันชุดทดสอบออฟไลน์ด้วย Python 3.11 ขึ้นไป

```bash
PYTHONPATH=skills/ohlcv-backtest/scripts python3 -m unittest discover -s tests -v
```

[GitHub Actions](https://github.com/nutdnuy/ohlcv-backtest/actions/workflows/test.yml) รันชุดทดสอบบน Python 3.11 และ 3.14 ทุกครั้งที่ push หรือเปิด pull request

## สัญญาอนุญาต

[MIT License](LICENSE) · Copyright © 2026 nutdnuy
