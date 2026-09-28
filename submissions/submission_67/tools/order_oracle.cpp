// Search single market-order edits with the exact C++ engine and fixed future tapes.
#include "../../../fastsim_cpp/trace.hpp"
#include <cstdio>
#include <cstdlib>
#include <string>

using namespace kag;

static Action edit(const Action& a, int index, int variant) {
    Action b = a;
    if (variant == 0) {
        for (int k = index; k + 1 < b.n_orders; ++k) b.orders[k] = b.orders[k + 1];
        --b.n_orders;
    } else if (variant == 1) b.orders[index].n = std::max(1, a.orders[index].n / 2);
    else if (variant == 2) b.orders[index].n = std::min(200, a.orders[index].n * 2);
    return b;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: order_oracle TRACE...\n"); return 2; }
    std::puts("episode,seat,step,order,op,item,count,variant,own_money,opp_money,own_units,own_sheep,own_cow,price,delta");
    for (int arg = 1; arg < argc; ++arg) {
        Trace tr;
        if (!load_trace(argv[arg], tr)) return 2;
        std::string path = argv[arg];
        int seat = path.find("seat1") != std::string::npos ? 1 : 0;
        int ep = std::atoi(path.substr(path.find_last_of("/\\") + 1).c_str());
        Sim sim(tr.cfg);
        double base = tr.money.back()[seat] - tr.money.back()[1-seat];
        for (size_t t = 0; t < tr.turns.size(); ++t) {
            const Action& a = tr.turns[t].a[seat];
            for (int j = 0; j < a.n_orders; ++j) {
                Order order = a.orders[j];
                if (order.op == M_SELL || order.op == M_NONE) continue;
                int sheep = 0, cow = 0;
                for (int y = 0; y < BOARD; ++y)
                    for (int x = 0; x < BOARD; ++x) {
                        const Tile& tile = sim.st.farms[seat].tiles[y][x];
                        sheep += tile.has_animal && tile.what == SHEEP;
                        cow += tile.has_animal && tile.what == COW;
                    }
                int variants = order.op == M_HIRE || order.op == M_BUY_LAND ? 1 : 3;
                for (int v = 0; v < variants; ++v) {
                    if (v == 1 && order.n <= 1) continue;
                    if (v == 2 && order.n >= 200) continue;
                    Action b = edit(a, j, v);
                    Sim branch = sim;
                    if (seat == 0) branch.step(b, tr.turns[t].a[1]);
                    else branch.step(tr.turns[t].a[0], b);
                    for (size_t k = t + 1; k < tr.turns.size(); ++k)
                        branch.step(tr.turns[k].a[0], tr.turns[k].a[1]);
                    double margin = branch.st.farms[seat].money - branch.st.farms[1-seat].money;
                    int price = order.item < N_PRODUCTS ? sim.st.market.prices[order.item] : 0;
                    std::printf("%d,%d,%zu,%d,%d,%d,%d,%d,%.0f,%.0f,%d,%d,%d,%d,%.0f\n",
                                ep, seat, t, j, order.op, order.item, order.n, v,
                                sim.st.farms[seat].money, sim.st.farms[1-seat].money,
                                sim.st.farms[seat].n_units, sheep, cow, price, margin - base);
                }
            }
            sim.step(tr.turns[t].a[0], tr.turns[t].a[1]);
        }
        if (sim.st.farms[0].money != tr.money.back()[0] || sim.st.farms[1].money != tr.money.back()[1]) {
            std::fprintf(stderr, "baseline mismatch: %s\n", argv[arg]); return 1;
        }
    }
}
