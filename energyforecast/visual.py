"""Render an evidence-based, portable SVG chart without optional packages."""
from pathlib import Path


def interval_svg(report):
    rows = report["test_records"][:24]
    if len(rows) < 2:
        raise ValueError("Chart requires at least two held-out hours")
    width, height = 880, 420
    left, right, top, bottom = 72, 852, 94, 342
    ceiling = max(max(r["upper_wh"], r["actual_energy_wh"]) for r in rows)
    ceiling = max(500, ((ceiling+499)//500)*500)
    x = lambda i: left+(right-left)*i/(len(rows)-1)
    y = lambda v: bottom-(bottom-top)*v/ceiling
    path = lambda key: " ".join(f"{x(i):.2f},{y(row[key]):.2f}" for i,row in enumerate(rows))
    band = path("upper_wh") + " " + " ".join(f"{x(i):.2f},{y(rows[i]['lower_wh']):.2f}" for i in range(len(rows)-1,-1,-1))
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Synthetic test demand and forecast interval</title>',
        '<desc id="description">The first 24 held-out hours of the frozen ridge model interval study; actual consumption, predicted consumption and calibrated bounds in Wh.</desc>',
        '<rect width="880" height="420" rx="18" fill="#101b29"/>',
        '<g font-family="system-ui,sans-serif" fill="#eaf3fb">',
        '<text x="30" y="36" font-size="22" font-weight="700">Synthetic hourly demand: held-out forecast</text>',
        f'<text x="30" y="60" font-size="13" fill="#b4c7d8">Frozen ridge model · {report["nominal_coverage_percent"]}% nominal interval · {report["overall"]["coverage_percent"]:.1f}% observed coverage across test hours</text>',
        '<text x="30" y="83" font-size="12" fill="#b4c7d8">Wh per hour</text>',
    ]
    for value in range(0, ceiling+1, max(500, ceiling//5)):
        yy = y(value)
        lines.extend([f'<line x1="{left}" y1="{yy:.2f}" x2="{right}" y2="{yy:.2f}" stroke="#314358"/>',
                      f'<text x="{left-10}" y="{yy+4:.2f}" font-size="12" text-anchor="end" fill="#b4c7d8">{value}</text>'])
    lines += [f'<polygon points="{band}" fill="#a696db" opacity=".28"/>',
              f'<polyline points="{path("actual_energy_wh")}" fill="none" stroke="#5ce3bf" stroke-width="3"/>',
              f'<polyline points="{path("predicted_energy_wh")}" fill="none" stroke="#77aaff" stroke-width="3"/>']
    for index in sorted({0, len(rows)//4, len(rows)//2, 3*len(rows)//4, len(rows)-1}):
        label = rows[index]["timestamp_utc"][11:16]
        lines.append(f'<text x="{x(index):.2f}" y="363" font-size="12" text-anchor="middle" fill="#b4c7d8">{label}</text>')
    lines += ['<text x="440" y="382" text-anchor="middle" font-size="12" fill="#b4c7d8">UTC hour</text>',
              '<line x1="44" y1="398" x2="74" y2="398" stroke="#5ce3bf" stroke-width="3"/><text x="82" y="402" font-size="13">Actual</text>',
              '<line x1="210" y1="398" x2="240" y2="398" stroke="#77aaff" stroke-width="3"/><text x="248" y="402" font-size="13">Forecast</text>',
              '<rect x="400" y="391" width="30" height="13" fill="#a696db" opacity=".5"/><text x="438" y="402" font-size="13">Calibrated interval</text>',
              '</g></svg>']
    return "\n".join(lines)+"\n"
