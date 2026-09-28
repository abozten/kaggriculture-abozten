// Fast, exact-engine screen of late liquidation rules against recorded loss tapes.
// The unit and opponent action tapes remain fixed; this is diagnostic, not a live gate.
#include "../../../fastsim_cpp/trace.hpp"
#include <cstdio>
#include <cstdlib>
#include <string>

using namespace kag;

struct Rule { int from; int min_ratio; };

static Action order_rule(const Action& recorded, const State& state, int seat, Rule r) {
    Action a = recorded;
    if (state.step < r.from) return a;
    int count = 0;
    for (int i = 0; i < recorded.n_orders; ++i)
        if (recorded.orders[i].op != M_SELL && count < 10)
            a.orders[count++] = recorded.orders[i];
    const Farm& f = state.farms[seat];
    for (int item = 0; item < N_PRODUCTS && count < 10; ++item) {
        if (f.shed[item] <= 0) continue;
        if (state.market.prices[item] * 100 < MARKET[item].base * r.min_ratio) continue;
        a.orders[count++] = Order{M_SELL, static_cast<uint8_t>(item), f.shed[item]};
    }
    a.n_orders = count;
    return a;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: sell_screen TRACE...\n"); return 2; }
    const Rule rules[] = {{480, 0}, {576, 0}, {624, 0}, {672, 0}, {696, 0},
                          {480, 100}, {576, 100}, {624, 100}, {672, 100},
                          {480, 50}, {576, 50}, {624, 50}};
    double delta[sizeof(rules)/sizeof(rules[0])] = {};
    int flips[sizeof(rules)/sizeof(rules[0])] = {};
    int n = 0;
    for (int arg = 1; arg < argc; ++arg) {
        Trace tr;
        if (!load_trace(argv[arg], tr)) return 2;
        std::string path = argv[arg];
        int seat = path.find("seat1") != std::string::npos ? 1 : 0;
        Sim baseline(tr.cfg);
        for (auto& turn : tr.turns) baseline.step(turn.a[0], turn.a[1]);
        double base = baseline.st.farms[seat].money - baseline.st.farms[1-seat].money;
        if (baseline.st.farms[0].money != tr.money.back()[0] ||
            baseline.st.farms[1].money != tr.money.back()[1]) {
            std::fprintf(stderr, "baseline mismatch: %s\n", argv[arg]); return 1;
        }
        std::printf("%s baseline %+.0f", argv[arg], base);
        for (size_t j = 0; j < sizeof(rules)/sizeof(rules[0]); ++j) {
            Sim sim(tr.cfg);
            for (auto& turn : tr.turns) {
                Action ours = order_rule(turn.a[seat], sim.st, seat, rules[j]);
                if (seat == 0) sim.step(ours, turn.a[1]);
                else sim.step(turn.a[0], ours);
            }
            double m = sim.st.farms[seat].money - sim.st.farms[1-seat].money;
            delta[j] += m - base;
            flips[j] += m > 0;
            std::printf(" %+.0f", m - base);
        }
        std::printf("\n"); ++n;
    }
    for (size_t j = 0; j < sizeof(rules)/sizeof(rules[0]); ++j)
        std::printf("from=%d ratio=%d mean_delta=%+.0f flips=%d/%d\n",
                    rules[j].from, rules[j].min_ratio, delta[j] / n, flips[j], n);
}
