# Local inputs

Use UTF-8 with optional BOM. See [example.json](../assets/example.json) and [example.csv](../assets/example.csv) for structure. All keys are required exactly once. No extras or defaults.

| JSON keys | Requirements |
|---|---|
| `version`, `fast`, `slow` | Integers, never booleans. Version 1 and 1 ≤ fast < slow. Windows count closing bars. |
| `interval`, `strategy` | Strings `1d` and `sma_regime`. |
| `source`, `venue`, `symbol` | Nonblank strings without control characters. Identify provider or file origin, market and instrument. No colon in symbol. |
| `data_kind` | `market` for real data or `example` for synthetic data. Reserve `synthetic-fixture` for examples. Never relabel examples as market data. |
| `asset_type`, `price_basis` | Strings. For `equity` or `etf`, confirm `split_adjusted` across all OHLC fields on one basis or `raw_no_actions` with no unit-changing events throughout the period including warm-up. Never mix adjusted close with raw prices. For `crypto_spot` use `raw` only. |
| `currency`, `timezone` | One currency for all amounts, 3–8 uppercase ASCII letters. Use a valid IANA zone for the bar cutoff, such as `Asia/Bangkok`. Keep dates in that zone without machine-local conversion. |
| `start`, `end` | Inclusive YYYY-MM-DD strings, start ≤ end. Both must exist in the CSV. |
| `initial_cash`, `qty_step` | Positive plain decimal strings. Step is the purchase increment on the chosen price basis. |
| `fee_bps`, `slippage_bps` | Plain decimal strings, each ≥ 0 and < 10000 per side. One bp equals 0.0001. |

Plain decimal strings use an optional decimal point with no commas or exponents, e.g. `"1"` or `"0.01"`.

## CSV

- Use exactly `date,open,high,low,close,volume` or append `,symbol` matching the config on every row. Each row must have the same field count.
- Use closed daily bars only. Confirm the last complete date. Validate the whole file, including rows outside the evaluation window. Dates must be valid YYYY-MM-DD and strictly increasing. Require finite numbers without surrounding whitespace or underscores, with 0 < low ≤ min(open, close) ≤ max(open, close) ≤ high and volume > 0.
- Supply `slow` bars immediately before start for warm-up. Only start through end counts toward results. Spot crypto requires every calendar day including weekends from the first warm-up bar through end.
- `SESSION_CALENDAR_UNVERIFIED` means equity and ETF gaps are allowed but holidays and missing sessions cannot be distinguished. `SYMBOL_DECLARED_ONLY` means the CSV lacks a symbol column and identity comes only from the config.

## Errors

Exit 2 returns JSON with `error` and `detail` on stderr. Cite the reported row and field where available. Ask for corrected inputs, never silently reorder, drop, merge or fabricate bars.

| Code | Correction |
|---|---|
| `CONFIG` | Check CLI arguments, Python version, JSON keys, types, values and timezone data. |
| `INSTRUMENT` | Confirm a supported instrument and matching symbols throughout the file. |
| `BASIS` | Confirm the price basis with the provider and supply consistent OHLC. |
| `SCHEMA` | Check UTF-8, CSV quoting, exact header and field counts. |
| `BAR` | Check the indicated date, OHLC bounds, volume and numeric format or range. |
| `ORDER` | Request a chronological file with one row per date. |
| `RANGE` | Confirm ordered boundaries present in the CSV. |
| `WARMUP` | Obtain sufficient prior bars or confirm a later start. |
| `GAP` | Obtain complete daily spot data for the missing dates. |
| `INSUFFICIENT_CASH` | Confirm cash and step against the cost of one step including slippage and fees. |
| `OUTPUT_EXISTS` | Choose a fresh destination without overwriting results. |
| `IO` | Check paths, read access, destination permissions and available space. |
