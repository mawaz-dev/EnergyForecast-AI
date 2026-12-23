# Native metric benchmark

A C++17 executable consumes bounded integer pairs (actual Wh, forecast Wh)
from stdin. It sums absolute, squared and signed errors and actual demand
using signed 64-bit integers. The largest permitted sum of squares is
8760 × 10^12, safely within the type. Python independently checks parity
against the evaluation metrics. Both kernels repeat the same work and
rotate input order; their checksums must match. Measured elapsed nanoseconds
exclude CSV/JSON parsing, model execution, compilation and process startup.
Use a locally compiled trusted executable only. Timing is machine-dependent
and one run is not sufficient for a general performance claim.
