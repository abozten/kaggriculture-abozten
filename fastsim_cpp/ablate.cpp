// Attribute frontier's margin.
//
// The graft experiment can only ever reach a draw: replaying frontier's tape
// against frontier on symmetric farms is a mirror match. So it measures the size
// of the gap, not a way to win. This asks the complementary question, which does
// have an actionable answer: how much of frontier's edge IS the late land-and-
// sheep investment?
//
// Two cuts, both by deleting orders from a recorded tape:
//   opp   - strip the investment from frontier and replay OUR tape against it.
//           If our margin goes to zero, the investment is the whole story.
//   self  - strip it from frontier and play frontier against unmodified frontier.
//           This prices the investment on its own farm, free of who it is facing.
//
// Deleting BUY_LAND leaves the unit actions that would have worked that quadrant
// in place. They fail harmlessly against locked land, which is the honest
// counterfactual for "the gate did not fire": the labour is still spent.
#include "trace.hpp"
#include <cstdio>
#include <string>
#include <vector>

using namespace kag;

struct Cut { bool land, animal; int from; };

static std::vector<Action> strip(const std::vector<Action>& in, Cut c) {
    std::vector<Action> out = in;
    for (size_t t = 0; t < out.size(); ++t) {
        if ((int)t < c.from) continue;
        Action& a = out[t];
        int w = 0;
        for (int i = 0; i < a.n_orders; ++i) {
            const Order& o = a.orders[i];
            bool drop = (c.land && o.op == M_BUY_LAND) || (c.animal && o.op == M_BUY_ANIMAL);
            if (!drop) a.orders[w++] = o;
        }
        a.n_orders = w;
    }
    return out;
}

static std::vector<Action> seat(const Trace& tr, int p) {
    std::vector<Action> out(tr.turns.size());
    for (size_t t = 0; t < tr.turns.size(); ++t) out[t] = tr.turns[t].a[p];
    return out;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: ablate trace.txt [from]\n"); return 2; }
    int from = argc > 2 ? std::atoi(argv[2]) : 280;

    Trace tr;
    if (!load_trace(argv[1], tr)) return 2;
    std::vector<Action> ours = seat(tr, 0), theirs = seat(tr, 1);

    auto base = play(tr.cfg, ours, theirs);
    if (base[0] != tr.money.back()[0] || base[1] != tr.money.back()[1]) {
        std::printf("!! baseline does not reproduce %s -- aborting\n", argv[1]);
        return 1;
    }
    std::printf("%s  seed=%llu   baseline margin $%+8.0f  (us $%.0f them $%.0f)\n",
                argv[1], (unsigned long long)tr.seed, base[0] - base[1], base[0], base[1]);

    struct { const char* name; Cut cut; } cuts[] = {
        {"no land",        {true,  false, from}},
        {"no animals",     {false, true,  from}},
        {"no land+animal", {true,  true,  from}},
    };
    std::printf("   cut (from step %d)   us-vs-weakened   frontier self-cost\n", from);
    for (auto& c : cuts) {
        auto weak = strip(theirs, c.cut);
        auto r  = play(tr.cfg, ours, weak);          // our tape vs weakened frontier
        auto s  = play(tr.cfg, weak, theirs);        // weakened frontier vs real frontier
        std::printf("   %-16s margin $%+9.0f     $%+9.0f\n",
                    c.name, r[0] - r[1], s[0] - s[1]);
    }
    return 0;
}
