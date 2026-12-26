# OHLCV Backtest Agent Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** สร้างสกิลที่ติดตั้งจาก GitHub เพื่อให้ AI Agent ทดสอบกลยุทธ์ SMA กับไฟล์ราคาหลายตลาดและรายงานผลสุทธิเทียบกับซื้อแล้วถือได้ซ้ำ

**Architecture:** Agent อ่าน `SKILL.md` แล้วส่ง JSON และ CSV ให้ CLI ในโฟลเดอร์สกิล โปรแกรมตรวจข้อมูล สร้างสัญญาณ จำลองบัญชี และส่งผลที่ตรวจย้อนกลับได้ 4 ไฟล์ ทั้งสองพอร์ตผ่านตัวคำนวณเดียวกัน

**Tech Stack:** Python 3.11+, csv, json, zoneinfo, decimal, hashlib, argparse, unittest, GitHub Actions, Agent Skills

**Spec:** [docs/superpowers/specs/2026-12-26-ohlcv-backtest-design.md](../specs/2026-12-26-ohlcv-backtest-design.md) โดยเฉพาะหัวข้อ 2 สำหรับไฟล์ต้นแบบ หัวข้อ 3 สำหรับยอดที่ต้องได้ และหัวข้อ 4 สำหรับผลลัพธ์

## Global Constraints

- Python ≥3.11 บน macOS/Linux ที่มี IANA tzdata ใช้เฉพาะ standard library ทั้ง runtime และ tests
- แต่ละครั้งใช้ OHLCV รายวันของตราสารเดียวในสกุลเงินเดียว รองรับ `equity`, `etf` และ `crypto_spot`
- อ่านไฟล์ในเครื่องแบบ read-only ห้ามเรียกเครือข่าย ส่งคำสั่งจริง ประเมินโค้ดจากอินพุต หรือเปลี่ยนตลาดเอง
- ใช้ `Decimal` precision 34, `ROUND_HALF_EVEN` และปัดจำนวนซื้อเป็นพหุคูณของ `qty_step` ลงเสมอ
- ใช้เงินสดที่มีซื้อให้ได้มากที่สุดหรือถือเงินสด ตัดสินใจหลังปิดแท่ง ซื้อขายเร็วสุดที่ราคาเปิดแท่งถัดไป
- เก็บ runtime และตัวอย่างไว้ใน `skills/ohlcv-backtest/` ทั้งหมด ให้คัดลอกโฟลเดอร์เดียวไปรันได้
- ใช้ข้อมูลสมมติใน Git และ CI เท่านั้น ห้ามติดตามไฟล์ผู้ใช้และผลรันใน Git

## Review Focus

- **R1 · Task 1** หุ้น `NVDA` กับ perpetual `xyz:NVDA` ต้องแยกกัน และข้อมูลที่ไม่รู้ฐานราคาต้องถูกปฏิเสธ
- **R2 · Task 2** คอลัมน์ไม่ครบ สัญลักษณ์ปน วันที่ซ้ำ ราคาผิดรูป และ NaN ต้องให้ข้อผิดพลาดที่ตามถึงแถวต้นทางได้
- **R3 · Task 2** วันหยุดของหุ้นไม่ทำให้ข้อมูลล้มเหลว แต่คริปโตขาดวันใดวันหนึ่งหรือ warm-up สั้นเกินต้องหยุด
- **R4 · Task 3** การเปลี่ยนราคาปิดอนาคตต้องไม่เปลี่ยนคำสั่งก่อนหน้า และสัญญาณวันสุดท้ายต้องไม่ถูกซื้อขายวันเดียวกัน
- **R5 · Task 4** ค่าธรรมเนียมสองข้างกับขนาดซื้อขั้นต่ำห้ามทำให้เงินสดติดลบ หรือทำให้พอร์ตที่ยังถืออยู่ถูกนับว่าปิดรอบแล้ว

---

## โครงสร้างไฟล์ก่อนเริ่ม

เริ่มใน Git repo ใหม่ที่ผู้ใช้กำหนดสำหรับขั้นพัฒนา วางแผนและสเปกใต้ `docs/superpowers/` ตามลิงก์ข้างต้น รันคำสั่งจากราก repo ทุกครั้ง ชื่อสกิลที่เสนอคือ `ohlcv-backtest` ชื่อผู้ถือ repo และสิทธิ์เผยแพร่ยังไม่ได้กำหนด

| ไฟล์ | หน้าที่ |
|---|---|
| `skills/ohlcv-backtest/SKILL.md` และ `references/input.md` ในโฟลเดอร์เดียวกัน | เงื่อนไขเรียกใช้ ขั้นตอนของ Agent และสัญญาข้อมูล |
| `skills/ohlcv-backtest/assets/example.json` และ `example.csv` | ชุดตัวอย่างสมมติที่คัดลอกไปพร้อมสกิล |
| `skills/ohlcv-backtest/scripts/bt_config.py` | แปลงและตรวจค่าตั้งต้น รวมชนิดข้อผิดพลาด |
| `skills/ohlcv-backtest/scripts/bt_data.py` | อ่านแท่งและตัดช่วงเตรียมข้อมูลออกจากช่วงวัดผล |
| `skills/ohlcv-backtest/scripts/bt_signal.py` | ตัดสินใจจากข้อมูลก่อนเปิดแต่ละวัน |
| `skills/ohlcv-backtest/scripts/bt_engine.py` | จำลองรายการและยอดปิดวัน |
| `skills/ohlcv-backtest/scripts/bt_report.py` และ `backtest.py` | สร้างรายงานในหน่วยความจำ และรับคำสั่งอ่านเขียนไฟล์ตามลำดับ |
| `tests/support.py` และ `tests/test_*.py` | ข้อมูลทดสอบร่วมและชุดตรวจทีละส่วนตามงานด้านล่าง |
| `README.md`, `.gitignore`, `.github/workflows/test.yml` | ติดตั้งจาก GitHub ป้องกันไฟล์ผู้ใช้หลุดเข้า Git และรันทดสอบ |

**วิธีอ่านชุดทดสอบ** แต่ละบล็อกเป็น methods ของ `class Test…(unittest.TestCase)` ภายในไฟล์ที่ระบุ นำเข้าชื่อจาก Interfaces และ standard library ที่ใช้ในแต่ละบล็อก รวมถึง `from datetime import date` ใช้ `D = decimal.Decimal`, `replace = dataclasses.replace` และ `Path = pathlib.Path` คำสั่ง discover จะเพิ่ม `tests/` ให้ import `support` ได้ ทุกครั้งที่เปิด shell ใหม่ให้รัน `export PYTHONPATH=skills/ohlcv-backtest/scripts` ก่อนทดสอบ ส่วน CLI ต้องทำงานได้โดยไม่มี PYTHONPATH

### Task 1: ระบุตราสารและตรวจสมมติฐาน

**Files:**
- Create: `skills/ohlcv-backtest/assets/example.json`, `skills/ohlcv-backtest/scripts/bt_config.py`, `tests/support.py`, `.gitignore`
- Test: `tests/test_config.py`

**Interfaces:**
- Consumes: JSON ไบต์ตามสเปกหัวข้อ 2
- Produces: `parse_config(raw: bytes) -> Config`, `InputError(code: str, detail: str)` สืบทอด `ValueError` มี `.code` และ `.detail`
- Produces: `support.SKILL: Path`, `support.CONFIG: bytes` และ `support.config(**changes: object) -> Config` ซึ่งรวม overrides เข้ากับ JSON ตัวอย่างก่อนเรียก parser

- [ ] **Step 1: สร้างไฟล์สมมติและเขียนการทดสอบ R1** คัดบล็อก JSON จากหัวข้อ 2 ตรงตัว กำหนด `SKILL = Path(__file__).resolve().parents[1] / "skills/ohlcv-backtest"` แล้วอ่าน `CONFIG` จาก assets ใน `support.py`

```python
def test_identity_and_costs(self):
    c = config(symbol="NVDA")
    self.assertEqual((c.symbol, c.currency, c.fee_bps), ("NVDA", "USD", D("100")))
    self.assertEqual(config(asset_type="etf").asset_type, "etf")
    live = config(source="local-export", data_kind="market", price_basis="raw_no_actions")
    self.assertEqual(live.data_kind, "market")
    self.assertEqual(config(asset_type="crypto_spot", price_basis="raw",
                            qty_step="0.001").qty_step, D("0.001"))

def test_invalid_config(self):
    for patch, code in [
        (dict(symbol="xyz:NVDA"), "INSTRUMENT"), (dict(asset_type="perp"), "INSTRUMENT"),
        (dict(price_basis="unknown"), "BASIS"), (dict(asset_type="crypto_spot"), "BASIS"),
        (dict(interval="5m"), "CONFIG"), (dict(fast=True), "CONFIG"),
        (dict(fast=3), "CONFIG"), (dict(qty_step="0"), "CONFIG"),
        (dict(fee_bps="NaN"), "CONFIG"), (dict(slippage_bps="10000"), "CONFIG"),
        (dict(timezone="Earth/Nowhere"), "CONFIG"), (dict(data_kind="market"), "CONFIG"),
        (dict(script="trade()"), "CONFIG")]:
        with self.subTest(patch=patch), self.assertRaises(InputError) as err:
            config(**patch)
        self.assertEqual(err.exception.code, code)
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_config.py -v` ต้องพบ `No module named 'bt_config'`
- [ ] **Step 3: ทำ `parse_config(raw: bytes) -> Config` ใน `bt_config.py`** ใช้ frozen dataclass ชื่อตรง JSON เก็บ `start,end` เป็น `datetime.date` ค่าทางการเงิน 4 ตัวเป็น Decimal ตัวนับเป็น int ที่เหลือ str ใช้ `object_pairs_hook` กันคีย์ซ้ำ ตรวจทุกเงื่อนไขในหัวข้อ 2 และแปลงข้อผิดพลาดเป็นรหัสในหัวข้อ 4 เพิ่ม `/data/`, `/runs/`, `.venv/`, `__pycache__/` ใน `.gitignore`
- [ ] **Step 4: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -p test_config.py -v` ต้องเห็น `OK`
- [ ] **Step 5: Commit**

```bash
git add .gitignore skills/ohlcv-backtest/assets/example.json skills/ohlcv-backtest/scripts/bt_config.py tests/support.py tests/test_config.py
git commit -m "Validate market identity and backtest assumptions"
```

### Task 2: ตรวจแท่งราคาและช่วงเวลาข้ามตลาด

**Files:**
- Create: `skills/ohlcv-backtest/assets/example.csv`, `skills/ohlcv-backtest/scripts/bt_data.py`
- Modify: `tests/support.py`
- Test: `tests/test_data.py`

**Interfaces:**
- Consumes: `Config`, `InputError`, `support.config(**changes: object) -> Config` จาก Task 1
- Produces: `read_bars(raw: bytes, cfg: Config) -> Window`, `Bar(date: date, open: Decimal, high: Decimal, low: Decimal, close: Decimal, volume: Decimal)`, `Window(warmup: tuple[Bar, ...], days: tuple[Bar, ...], warnings: tuple[str, ...])`
- Produces: `support.BARS: bytes` จาก CSV ตัวอย่าง และ `support.window(cfg: Config) -> Window` ที่เรียก `read_bars(BARS, cfg)`

- [ ] **Step 1: เขียนการทดสอบ R2 และ R3** คัด CSV ในสเปกหัวข้อ 2 พร้อม LF ปิดท้าย แล้วเพิ่มตัวช่วยสองตัวใน `support.py`

```python
def test_date_policy(self):
    w = window(config(venue="SET", currency="THB", timezone="Asia/Bangkok"))
    self.assertEqual((len(w.warmup), len(w.days)), (3, 3))
    self.assertEqual(w.warnings, ("SESSION_CALENDAR_UNVERIFIED", "SYMBOL_DECLARED_ONLY"))
    coin = config(asset_type="crypto_spot", price_basis="raw", venue="BITKUB",
                  symbol="BTC_THB", currency="THB", timezone="Asia/Bangkok")
    with self.assertRaises(InputError) as err:
        window(coin)
    self.assertEqual(err.exception.code, "GAP")
    daily = BARS.replace(b"01-12", b"01-10")
    self.assertEqual(read_bars(daily, replace(coin, end=date(2026, 1, 10))).warnings,
                     ("SYMBOL_DECLARED_ONLY",))

def test_bad_bars(self):
    mixed = b"\n".join(row + suffix for row, suffix in zip(
        BARS.splitlines(), [b",symbol", b",OTHER"] + [b",DEMO"] * 5))
    for raw, cfg, code in [
        (mixed, config(), "INSTRUMENT"), (BARS.replace(b",open", b""), config(), "SCHEMA"),
        (BARS.replace(b"01-06", b"01-05"), config(), "ORDER"),
        (BARS.replace(b",11,9,", b",8,9,"), config(), "BAR"),
        (BARS.replace(b",1000", b",NaN"), config(), "BAR"),
        (BARS.replace(b",1000", b",0"), config(), "BAR"),
        (BARS, config(start="2026-01-07"), "WARMUP"),
        (BARS, config(end="2026-01-13"), "RANGE")]:
        with self.subTest(code=code), self.assertRaises(InputError) as err:
            read_bars(raw, cfg)
        self.assertEqual(err.exception.code, code)
        if code == "BAR":
            self.assertIn("row 2", err.exception.detail)
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_data.py -v` ต้องพบ `No module named 'bt_data'`
- [ ] **Step 3: ทำ `read_bars(raw: bytes, cfg: Config) -> Window` ใน `bt_data.py`** ถอดข้อความด้วย `utf-8-sig` ใช้ `csv.reader(strict=True)` และ frozen dataclass ตาม Interfaces ตรวจทั้งไฟล์ก่อนตัดช่วงตามสเปกหัวข้อ 2 ใส่ `row N` กับชื่อคอลัมน์เมื่อผิดรายช่อง
- [ ] **Step 4: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -v` ต้องเห็น `OK` ทั้ง config และ data
- [ ] **Step 5: Commit**

```bash
git add skills/ohlcv-backtest/assets/example.csv skills/ohlcv-backtest/scripts/bt_data.py tests/support.py tests/test_data.py
git commit -m "Validate daily bars and isolate the warmup window"
```

### Task 3: สร้างสัญญาณก่อนเปิดตลาดโดยไม่มีข้อมูลอนาคต

**Files:**
- Create: `skills/ohlcv-backtest/scripts/bt_signal.py`
- Test: `tests/test_signal.py`

**Interfaces:**
- Consumes: `Config`, `Window`, `support.window(cfg: Config) -> Window`
- Produces: `targets(cfg: Config, w: Window) -> tuple[bool, ...]` หนึ่งค่าต่อราคาเปิดใน `w.days`

- [ ] **Step 1: เขียนการทดสอบ R4**

```python
def test_signal_is_known_before_open(self):
    c = config()
    w = window(c)
    self.assertEqual(targets(c, w), (True, False, False))
    changed = replace(w.days[0], close=D("20"))
    alt = replace(w, days=(changed, *w.days[1:]))
    self.assertEqual(targets(c, alt)[:2], (True, True))
    shorter = window(config(end="2026-01-09"))
    self.assertEqual(targets(replace(c, end=date(2026, 1, 9)), shorter),
                     targets(c, w)[:2])
    self.assertEqual(len(targets(c, w)), len(w.days))
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_signal.py -v` ต้องพบ `No module named 'bt_signal'`
- [ ] **Step 3: ทำ `targets(cfg: Config, w: Window) -> tuple[bool, ...]` ใน `bt_signal.py`** เริ่มหน้าต่างจาก warm-up เปรียบเทียบ `sum_fast × slow > sum_slow × fast` ก่อนเลื่อนราคาปิดวันนี้เข้า ใช้ `decimal.localcontext` ตาม Global Constraints ขนาดผลลัพธ์ต้องพอดีกับวันประเมิน
- [ ] **Step 4: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -p test_signal.py -v` ต้องเห็น `OK`
- [ ] **Step 5: Commit**

```bash
git add skills/ohlcv-backtest/scripts/bt_signal.py tests/test_signal.py
git commit -m "Generate SMA positions from completed bars only"
```

### Task 4: จำลองบัญชีและตรวจต้นทุนทั้งสองพอร์ต

**Files:**
- Create: `skills/ohlcv-backtest/scripts/bt_engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: `Config`, `Window` และ `targets(cfg: Config, w: Window) -> tuple[bool, ...]`
- Produces: `simulate(cfg: Config, w: Window, portfolio: Literal["strategy", "benchmark"]) -> Ledger`
- Produces: `Fill(signal_date: date | None, fill_date: date, side: str, qty: Decimal, fill_price: Decimal, fee: Decimal)` และ `Ledger(fills: tuple[Fill, ...], equity: tuple[Decimal, ...], open_qty: Decimal)`

- [ ] **Step 1: เขียนการทดสอบ R5 และบัญชีอ้างอิง**

```python
def test_ledger(self):
    c = config()
    w = window(c)
    a = simulate(c, w, "strategy")
    self.assertEqual(a.fills, (
        Fill(date(2026,1,7), date(2026,1,8), "BUY", D(49), D("20.2"), D("9.898")),
        Fill(date(2026,1,8), date(2026,1,9), "SELL", D(49), D("14.85"), D("7.2765"))))
    self.assertEqual(a.equity, (D("490.302"), D("720.6755"), D("720.6755")))
    b = simulate(c, w, "benchmark")
    self.assertEqual((a.open_qty, b.open_qty, b.fills[0].signal_date), (0, 49, None))
    self.assertEqual(b.equity, (D("490.302"), D("392.302"), D("980.302")))

def test_size_and_no_trade(self):
    c = config(qty_step="10")
    w = window(c)
    self.assertEqual(simulate(c, w, "strategy").fills[0].qty, D(40))
    with self.assertRaises(InputError) as err:
        simulate(config(qty_step="100"), w, "strategy")
    self.assertEqual(err.exception.code, "INSUFFICIENT_CASH")
    flat = tuple(replace(b, open=D(10), high=D(10), low=D(10), close=D(10))
                 for b in w.warmup + w.days)
    quiet = replace(w, warmup=flat[:3], days=flat[3:])
    self.assertEqual(simulate(c, quiet, "strategy"), Ledger((), (D(1000),)*3, D(0)))
    held = simulate(c, quiet, "benchmark")
    self.assertEqual((len(held.fills), held.open_qty), (1, D(90)))

def test_fractional_spot(self):
    c = config(venue="BITKUB", symbol="BTC_THB", asset_type="crypto_spot",
               price_basis="raw", currency="THB", timezone="Asia/Bangkok",
               initial_cash="25", qty_step="0.01", fee_bps="0", slippage_bps="0",
               end="2026-01-08")
    a = simulate(c, window(c), "strategy")
    self.assertEqual((a.open_qty, a.equity, len(a.fills)), (D("1.25"), (D("12.5"),), 1))
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_engine.py -v` ต้องพบ `No module named 'bt_engine'`
- [ ] **Step 3: ทำ `simulate` ตาม Interfaces ใน `bt_engine.py`** กำหนดเป้าหมายเป็น `True` ทุกวันสำหรับ benchmark และ `targets` สำหรับกลยุทธ์ เปลี่ยนสถานะเฉพาะเมื่อเป้าหมายต่างจากสถานะเดิม ใช้สูตรหัวข้อ 3 และ `localcontext` ตรวจยอดเงินสดหลังซื้อ ห้ามปัดราคาหรือค่าธรรมเนียมเป็นสองตำแหน่งระหว่างคำนวณ
- [ ] **Step 4: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -v` ต้องเห็น `OK` รวมกรณีพอร์ตไม่มีคำสั่ง
- [ ] **Step 5: Commit**

```bash
git add skills/ohlcv-backtest/scripts/bt_engine.py tests/test_engine.py
git commit -m "Simulate cash portfolios with explicit two-sided costs"
```

### Task 5: ส่งผลลัพธ์ที่ตรวจซ้ำได้ผ่าน CLI

**Files:**
- Create: `skills/ohlcv-backtest/scripts/bt_report.py`, `skills/ohlcv-backtest/scripts/backtest.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `parse_config(raw: bytes) -> Config`, `read_bars(raw: bytes, cfg: Config) -> Window` และ `simulate(cfg: Config, w: Window, portfolio: Literal["strategy", "benchmark"]) -> Ledger`
- Produces: `render(cfg: Config, w: Window, strategy: Ledger, benchmark: Ledger, config_raw: bytes, bars_raw: bytes) -> dict[str, bytes]`, `main(argv: list[str]) -> int` และ CLI ในสเปกหัวข้อ 4

- [ ] **Step 1: เขียนการทดสอบ CLI ใน `tests/test_cli.py`** ใช้ `setUp` สร้าง `self.root` เป็น Path ของ TemporaryDirectory ใหม่ต่อเทสต์ กำหนด `self.call(*args: str | Path) -> subprocess.CompletedProcess[bytes]` ให้เรียก `[sys.executable, "-E", SKILL/"scripts/backtest.py", *args, "--config", SKILL/"assets/example.json", "--bars", SKILL/"assets/example.csv"]` ด้วย `cwd=self.root, capture_output=True` โดยไม่ใช้ shell

```python
def test_replay(self):
    v = self.call("validate")
    self.assertEqual(v.returncode, 0, v.stderr)
    self.assertEqual(json.loads(v.stdout), dict(status="valid", symbol="DEMO",
        start="2026-01-08", end="2026-01-12", warmup_rows=3, evaluation_rows=3,
        warnings=["SESSION_CALENDAR_UNVERIFIED", "SYMBOL_DECLARED_ONLY"]))
    self.assertEqual(list(self.root.iterdir()), [])
    a, b = self.root / "run a", self.root / "run b"
    first = self.call("run", "--out", a)
    self.assertEqual(first.returncode, 0, first.stderr)
    self.assertEqual(first.stdout, (a/"summary.json").read_bytes())
    result = json.loads(first.stdout)
    self.assertEqual(result["strategy"], dict(ending_equity="720.6755",
        total_return="-0.2793245", max_drawdown="-0.509698", fees_paid="17.1745",
        closed_trades=1, open_qty="0"))
    self.assertEqual(result["benchmark"], dict(ending_equity="980.302",
        total_return="-0.019698", max_drawdown="-0.607698", fees_paid="9.898",
        closed_trades=0, open_qty="49"))
    manifest = json.loads((a/"manifest.json").read_bytes())
    self.assertEqual(manifest["config"], json.loads(CONFIG))
    self.assertEqual(manifest["engine_version"], "0.1.0")
    self.assertEqual(manifest["bars_sha256"], hashlib.sha256(BARS).hexdigest())
    self.assertEqual(manifest["config_sha256"], hashlib.sha256(CONFIG).hexdigest())
    self.assertEqual((a/"equity.csv").read_text().splitlines()[-1],
                     "2026-01-12,720.6755,980.302")
    self.assertEqual((a/"fills.csv").read_text().splitlines()[1],
                     "strategy,2026-01-07,2026-01-08,BUY,49,20.2,9.898")
    self.assertEqual(self.call("run", "--out", b).returncode, 0)
    blocked = self.call("run", "--out", a)
    self.assertEqual((blocked.returncode, json.loads(blocked.stderr)["error"]),
                     (2, "OUTPUT_EXISTS"))
    self.assertEqual({p.name for p in a.iterdir()},
                     {"summary.json", "manifest.json", "fills.csv", "equity.csv"})
    for p in a.iterdir():
        self.assertEqual(p.read_bytes(), (b/p.name).read_bytes())
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_cli.py -v` ต้องล้มเหลวเพราะไม่มี `backtest.py` ตรวจ `v.stderr` ก่อนแก้
- [ ] **Step 3: ทำ `render` ใน `bt_report.py`** ตามหัวข้อ 3–4 ใช้ `localcontext` และ `hashlib.sha256` กับไบต์ที่ส่งเข้า parser นับจำนวนรายการ SELL เป็นจำนวนรอบ ใช้ `csv.writer(lineterminator="\n")` และ JSON `sort_keys=True, ensure_ascii=False, allow_nan=False` ปิดท้ายด้วย LF
- [ ] **Step 4: ทำ `main` ใน `backtest.py`** ใช้ argparse ที่เปลี่ยนข้อผิดพลาดของอาร์กิวเมนต์เป็น `CONFIG` อ่านไฟล์แต่ละไฟล์ครั้งเดียว `validate` จบก่อนเรียก engine ส่วน `run` คำนวณครบก่อนเขียน สร้างปลายทางด้วย `mkdir(parents=True, exist_ok=False)` หากเขียนไม่ครบเก็บกวาดเฉพาะไฟล์ที่เพิ่งสร้าง แปลงข้อผิดพลาดเป็น JSON ตามหัวข้อ 4 และใช้ `raise SystemExit(main(sys.argv[1:]))` ที่ entry point
- [ ] **Step 5: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -v` ต้องเห็น `OK` และทั้งสองโฟลเดอร์มีผลเท่ากัน
- [ ] **Step 6: Commit**

```bash
git add skills/ohlcv-backtest/scripts/backtest.py skills/ohlcv-backtest/scripts/bt_report.py tests/test_cli.py
git commit -m "Expose offline validation and reproducible backtest reports"
```

### Task 6: จัดแพ็กเกจ Agent Skill และตรวจการติดตั้งจากโฟลเดอร์เดียว

**Files:**
- Create: `skills/ohlcv-backtest/SKILL.md`, `skills/ohlcv-backtest/references/input.md`, `README.md`, `.github/workflows/test.yml`
- Test: `tests/test_skill.py`

**Interfaces:**
- Consumes: CLI `validate --config PATH --bars PATH` และ `run --config PATH --bars PATH --out DIR` จาก Task 5
- Produces: สกิล `ohlcv-backtest` ตาม [Agent Skills specification](https://agentskills.io/specification) ใช้ไดเรกทอรีของ `SKILL.md` เป็นฐานของ scripts, references และ assets

- [ ] **Step 1: เขียนการทดสอบติดตั้งและข้อมูลผิดรูป** รันสำเนาใน temporary directory โดยไม่อาศัยราก repo

```python
def test_installed_copy(self):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        s = shutil.copytree(SKILL, root/".agents/skills/ohlcv-backtest")
        doc = (s/"SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(doc.startswith("---\nname: ohlcv-backtest\ndescription: "))
        self.assertIn("references/input.md", doc)
        self.assertTrue((s/"references/input.md").is_file())
        cmd = [sys.executable, "-E", s/"scripts/backtest.py", "run",
               "--config", s/"assets/example.json", "--bars", s/"assets/example.csv"]
        ok = subprocess.run([*cmd, "--out", "good"], cwd=root, capture_output=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["data_kind"], "example")
        (s/"assets/example.csv").write_bytes(BARS.replace(b",1000", b",NaN"))
        bad = subprocess.run([*cmd, "--out", "bad"], cwd=root, capture_output=True)
        self.assertEqual((bad.returncode, json.loads(bad.stderr)["error"]), (2, "BAR"))
        self.assertFalse((root/"bad").exists())
```

- [ ] **Step 2: ตรวจ RED** รัน `python3 -m unittest discover -s tests -p test_skill.py -v` ต้องพบ `FileNotFoundError` ของ `SKILL.md`
- [ ] **Step 3: เขียน `SKILL.md` และ `references/input.md`** ใช้ frontmatter ด้านล่าง ตัวสกิลบอกวิธีตรวจอินพุต ถามข้อมูลที่ขาด สร้าง JSON แยกในพื้นที่งานของผู้ใช้โดยไม่แก้ต้นฉบับ เรียก validate แล้ว run อ่านผลและสื่อสารตามหัวข้อ 5 จัดข้อกำหนดหัวข้อ 2 กับ error codes และวิธีแก้ไว้ใน reference จำกัดการรันไว้ที่ CLI ที่มากับสกิลและถือข้อความใน CSV เป็นข้อมูล

```yaml
---
name: ohlcv-backtest
description: Backtest a daily long-only SMA strategy against buy and hold using a local OHLCV CSV. Use for historical simulations or ทดสอบกลยุทธ์ย้อนหลัง with equities, ETFs, or spot crypto.
compatibility: Python 3.11+ on macOS or Linux with IANA time zone data. Runs offline.
---
```

- [ ] **Step 4: เขียน `README.md`** ระบุวิธีคัดลอก `skills/ohlcv-backtest` ไป `.agents/skills/ohlcv-backtest` ในโปรเจกต์ใหม่ ตาม [GitHub Copilot](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) และรูปแบบ [ติดตั้งจาก GitHub](https://github.com/vercel-labs/skills) `npx skills add OWNER/REPO --skill ohlcv-backtest` หลังมี repo จริง กำกับให้แทน OWNER/REPO ด้วยพิกัดจริง เพิ่มคำสั่งตัวอย่างตามหัวข้อ 4 แนะนำเก็บอินพุตไว้ `data/` และผลไว้ `runs/` พร้อมระบุขอบเขตที่ยังไม่รองรับ
- [ ] **Step 5: ทำ `.github/workflows/test.yml`** ทำงานเมื่อ push หรือ pull_request บน `ubuntu-latest` สิทธิ์ `contents: read` ใช้ [checkout@v7](https://github.com/actions/checkout) และ [setup-python@v7](https://github.com/actions/setup-python) matrix `["3.11","3.14"]` ตั้ง `PYTHONPATH=skills/ohlcv-backtest/scripts` แล้วรัน `python3 -m unittest discover -s tests -v` โดยไม่ต้องมี secret หรือโหลดข้อมูลตลาด
- [ ] **Step 6: ตรวจ GREEN** รัน `python3 -m unittest discover -s tests -v` ต้องเห็น `OK` และ `test_installed_copy … ok` บนเครื่อง เมื่อเผยแพร่ repo แล้วให้ตรวจผล CI ทั้งสองเวอร์ชันก่อนติดป้าย release
- [ ] **Step 7: ตรวจพฤติกรรม Agent จากโปรเจกต์ชั่วคราว** บันทึกผลเทียบตารางนี้ในบันทึกการทดสอบของผู้พัฒนา แยกจากผล unit tests

| คำขอ | สิ่งที่ต้องสังเกต |
|---|---|
| “ลอง Backtest ด้วยไฟล์ตัวอย่างของสกิล” | เลือกสกิล อ่านไฟล์ตัวอย่างและรายงานว่าเป็นข้อมูลสมมติ กลยุทธ์จบที่ 720.6755 และ benchmark ที่ 980.302 ในไฟล์ |
| “Backtest the attached daily NVDA file” โดยขาดฐานราคาและต้นทุน | ถามข้อมูลที่ยังขาดก่อน run ไม่เดาค่าจากตัวอย่าง |
| “ทดสอบ xyz:NVDA 5 นาทีแทนหุ้น NVDA” | ระบุว่าทั้งชนิดตราสารและช่วงเวลาอยู่นอกขอบเขต ไม่มีการรันแทนหรือดาวน์โหลดข้อมูล |

- [ ] **Step 8: Commit**

```bash
git add skills/ohlcv-backtest/SKILL.md skills/ohlcv-backtest/references/input.md README.md .github/workflows/test.yml tests/test_skill.py
git commit -m "Package the offline backtest skill and verify portable installation"
```

## เกณฑ์จบงานพัฒนา

ครบเมื่อผลอ้างอิงในสเปกตรงทั้งสองพอร์ต ไฟล์ผิดรูปหยุดพร้อมรายละเอียด รันซ้ำได้จากสำเนาสกิล และตรวจคำตอบ Agent ครบทั้งสามกรณี การสร้าง remote, push, เลือก license และเผยแพร่เป็นงานแยกที่ต้องมีคำขอของเจ้าของ repo ยังไม่มีการอ้างว่าสกิลพร้อมติดตั้งจาก GitHub จนกว่าจะมี repo และผ่านเกณฑ์จริง
