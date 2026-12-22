# Synthetic hourly dataset

Each row represents one hour of simulated demand for a fictional site.
The data are not measurements, utility bills, or a benchmark of a real site.
The CSV uses UTC ISO-8601 timestamps, temperature in integer tenths of a
degree Celsius and energy consumed during the hour in integer watt-hours.
Divide Wh by 1,000 to express hourly consumption in kWh. These quantities
are not instantaneous power readings.

The generator combines fixed daily load profiles, weekday/weekend effects,
bounded synthetic temperature drift and heating/cooling demand, a small
time trend, and locally seeded noise. It emits 24 times the number of days,
with neither missing nor duplicated hours. The fixed epoch is Monday,
6 January 2025, 00:00 UTC. Valid inputs: 14–365 days and a 32-bit unsigned seed.

```sh
python -m energyforecast generate artifacts/demo --seed 2026 --days 90
python -m energyforecast verify artifacts/demo
```

A canonical JSON manifest records the exact schema, units, range, seed,
row count and the CSV byte count/SHA-256. Verification regenerates the
expected bytes and rejects extra files or modifications. This verifies
repeatability, not authenticity of a publisher or real-world data quality.
