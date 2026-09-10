// What is frontier's late-game land-and-livestock investment actually worth,
// and is it worth anything to US?
//
// Our tape and frontier's share the yhay81 lineage and are near-identical until
// roughly day 12, when frontier buys a third quadrant and stocks it with sheep.
// This splices frontier's tail onto our tape at a cutover step K and replays the
// episode against frontier unchanged, so the only thing that varies is our own
// production plan.
//
// Three splice modes separate the two halves of the investment:
//   units   - the farm work alone (build, place, feed, care, harvest)
//   orders  - the purchases alone (BUY_LAND, BUY_ANIMAL) plus their sales
//   both    - the whole plan
// Buying six sheep with no one to build a pasture for them is money set on fire,
// and doing the farm work with no sheep to place is a no-op, so the split is the
// point: it says whether the edge is the capital or the labour.
#include "trace.hpp"
#include <cstdio>
#include <string>
#include <vector>

using namespace kag;

enum Mode { M_UNITS, M_ORDERS, M_BOTH };

static std::vector<Action> splice(const Trace& tr, int K, Mode mode) {
    std::vector<Action> out(tr.turns.size());
    for (size_t t = 0; t < tr.turns.size(); ++t) {
        const Action& mine = tr.turns[t].a[0];
        const Action& theirs = tr.turns[t].a[1];
        if ((int)t < K) { out[t] = mine; continue; }
        switch (mode) {
            case M_BOTH: out[t] = theirs; break;
            case M_UNITS:
                out[t] = mine;
                out[t].n_units = theirs.n_units;
                for (int i = 0; i < theirs.n_units; ++i) out[t].units[i] = theirs.units[i];
                break;
            case M_ORDERS:
                out[t] = mine;
                out[t].n_orders = theirs.n_orders;
                for (int i = 0; i < theirs.n_orders; ++i) out[t].orders[i] = theirs.orders[i];
                break;
        }
    }
    return out;
}

static std::vector<Action> seat(const Trace& tr, int p) {
    std::vector<Action> out(tr.turns.size());
    for (size_t t = 0; t < tr.turns.size(); ++t) out[t] = tr.turns[t].a[p];
    return out;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: graft trace.txt [K ...]\n"); return 2; }
    std::vector<int> ks;
    for (int i = 2; i < argc; ++i) ks.push_back(std::atoi(argv[i]));
    if (ks.empty()) for (int k = 216; k <= 384; k += 12) ks.push_back(k);

    Trace tr;
    if (!load_trace(argv[1], tr)) return 2;
    std::vector<Action> ours = seat(tr, 0), theirs = seat(tr, 1);

    auto base = play(tr.cfg, ours, theirs);
    std::printf("%s  seed=%llu\n", argv[1], (unsigned long long)tr.seed);
    std::printf("  baseline            us $%9.0f  them $%9.0f  margin $%+9.0f\n",
                base[0], base[1], base[0] - base[1]);
    // Sanity: the replayed baseline must land on the trajectory the Python
    // episode actually produced, or every number below is measuring a bug.
    double truth0 = tr.money.back()[0], truth1 = tr.money.back()[1];
    if (base[0] != truth0 || base[1] != truth1) {
        std::printf("  !! baseline does not reproduce the trace (py %.0f/%.0f) -- aborting\n",
                    truth0, truth1);
        return 1;
    }
    // A full graft from step 0 is frontier's plan played against frontier: the
    // ceiling this experiment can reach, and a check that the tape is portable
    // between the two farms at all.
    auto mirror = play(tr.cfg, seat(tr, 1), theirs);
    std::printf("  frontier plan (K=0) us $%9.0f  them $%9.0f  margin $%+9.0f\n",
                mirror[0], mirror[1], mirror[0] - mirror[1]);

    const char* names[] = {"units", "orders", "both"};
    for (int m = 0; m < 3; ++m) {
        std::printf("  -- splice %s\n", names[m]);
        for (int k : ks) {
            auto r = play(tr.cfg, splice(tr, k, (Mode)m), theirs);
            std::printf("     K=%3d (day %2d)  us $%9.0f  margin $%+9.0f   vs base $%+9.0f\n",
                        k, k / tr.cfg.turns_per_day, r[0], r[0] - r[1],
                        (r[0] - r[1]) - (base[0] - base[1]));
        }
    }
    return 0;
}
