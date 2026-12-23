// Compare exact sufficient statistics on a bounded synthetic forecast workload.
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

struct Pair { std::int64_t actual, predicted; };
struct Totals { std::int64_t absolute=0, squared=0, signed_error=0, actual=0; };

Totals calculate(const std::vector<Pair>& rows) {
    Totals out;
    for (auto row : rows) {
        auto error = row.predicted - row.actual;
        out.absolute += error < 0 ? -error : error;
        out.squared += error * error;
        out.signed_error += error;
        out.actual += row.actual;
    }
    return out;
}
int main() {
    int n, repeats;
    if (!(std::cin >> n >> repeats) || n < 1 || n > 8760 || repeats < 1 || repeats > 10000) {
        std::cerr << "Invalid row count or repetitions\n"; return 2;
    }
    std::vector<Pair> rows;
    rows.reserve(n);
    for (int i=0; i<n; ++i) {
        Pair row;
        if (!(std::cin >> row.actual >> row.predicted) || row.actual<0 || row.predicted<0 ||
            row.actual>1000000 || row.predicted>1000000) {
            std::cerr << "Invalid bounded reading\n"; return 2;
        }
        rows.push_back(row);
    }
    std::string extra;
    if (std::cin >> extra) { std::cerr << "Unexpected trailing data\n"; return 2; }
    const auto expected=calculate(rows);
    // Volatile consumption and an input rotation prevent removing repeated work.
    volatile std::int64_t checksum=0;
    auto start=std::chrono::steady_clock::now();
    for (int i=0;i<repeats;++i) {
        auto totals=calculate(rows);
        checksum = checksum ^ totals.absolute ^ totals.squared ^ totals.signed_error ^ totals.actual;
        std::swap(rows.front(), rows[static_cast<std::size_t>(i)%rows.size()]);
    }
    auto elapsed=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now()-start).count();
    std::cout << "{\"absolute_error_wh\":" << expected.absolute
              << ",\"squared_error_wh2\":" << expected.squared
              << ",\"signed_error_wh\":" << expected.signed_error
              << ",\"actual_total_wh\":" << expected.actual
              << ",\"elapsed_ns\":" << elapsed
              << ",\"checksum\":" << checksum << "}\n";
}
