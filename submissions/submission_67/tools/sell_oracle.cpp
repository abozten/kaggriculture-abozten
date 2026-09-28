// Exact-engine one-turn market-order counterfactuals on Sub 67 loss traces.
// CSV columns are a compact observation and final paired-margin delta.
#include "../../../fastsim_cpp/trace.hpp"
#include <cstdio>
#include <string>

using namespace kag;

static int sell_index(const Action& a, int item) {
    for (int i = 0; i < a.n_orders; ++i)
        if (a.orders[i].op == M_SELL && a.orders[i].item == item) return i;
    return -1;
}

static Action toggle(const Action& a, int item, int stock) {
    Action b = a;
    int index = sell_index(a, item);
    if (index >= 0) {
        for (int i = index; i + 1 < b.n_orders; ++i) b.orders[i] = b.orders[i + 1];
        --b.n_orders;
    } else if (stock > 0 && b.n_orders < 10) {
        b.orders[b.n_orders++] = Order{M_SELL, static_cast<uint8_t>(item), stock};
    }
    return b;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::fprintf(stderr, "usage: sell_oracle TRACE...\n"); return 2; }
    std::puts("episode,seat,step,item,had_sell,stock,amount,price,market_inv,own_money,opp_money,own_units,opp_units,own_sheep,opp_sheep,own_cow,opp_cow,shops,delta");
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
            if (t >= 360) for (int item = 0; item < N_PRODUCTS; ++item) {
                int index = sell_index(a, item);
                const Farm& f = sim.st.farms[seat];
                int stock = f.shed[item];
                if (index < 0 && (stock <= 0 || a.n_orders >= 10)) continue;
                Action b = toggle(a, item, stock);
                Sim branch = sim;
                if (seat == 0) branch.step(b, tr.turns[t].a[1]);
                else branch.step(tr.turns[t].a[0], b);
                for (size_t k = t + 1; k < tr.turns.size(); ++k)
                    branch.step(tr.turns[k].a[0], tr.turns[k].a[1]);
                double margin = branch.st.farms[seat].money - branch.st.farms[1-seat].money;
                int sheep[2] = {}, cow[2] = {};
                for (int p = 0; p < 2; ++p)
                    for (int y = 0; y < BOARD; ++y)
                        for (int x = 0; x < BOARD; ++x) {
                            const Tile& tile = sim.st.farms[p].tiles[y][x];
                            if (tile.has_animal && tile.what == SHEEP) ++sheep[p];
                            if (tile.has_animal && tile.what == COW) ++cow[p];
                        }
                std::printf("%d,%d,%zu,%d,%d,%d,%d,%d,%d,%.0f,%.0f,%d,%d,%d,%d,%d,%d,%d,%.0f\n",
                            ep, seat, t, item, index >= 0, stock, index >= 0 ? a.orders[index].n : stock,
                            sim.st.market.prices[item], sim.st.market.inventory[item],
                            f.money, sim.st.farms[1-seat].money, f.n_units, sim.st.farms[1-seat].n_units,
                            sheep[seat], sheep[1-seat], cow[seat], cow[1-seat], sim.st.n_shops, margin - base);
            }
            sim.step(tr.turns[t].a[0], tr.turns[t].a[1]);
        }
        if (sim.st.farms[0].money != tr.money.back()[0] || sim.st.farms[1].money != tr.money.back()[1]) {
            std::fprintf(stderr, "baseline mismatch: %s\n", argv[arg]); return 1;
        }
    }
}
