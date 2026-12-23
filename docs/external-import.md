# External observations

UTF-8 CSV must have the exact header:

```csv
timestamp_utc,temperature_tenths_c,energy_wh
2025-01-06T00:00:00Z,183,950
2025-01-06T01:00:00Z,172,820
```

Use ascending hourly UTC timestamps without gaps or duplicates. Temperature is
an integer between -900 and 700 (tenths °C), and consumption is an integer
between 0 and 1,000,000,000 Wh per hour. The import supports 1–8760 rows and
at most 1 MiB; forecast methods retain their own minimum history requirements.
Provide a non-sensitive source description. Original CSV bytes are preserved
and a canonical manifest is checked on each load. No imputation or automatic
timezone conversion occurs. External provenance is self-reported, not a
verified claim of real meter measurements. Synthetic directories independently
replay their generator as before.
