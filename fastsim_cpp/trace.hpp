// Loading a recorded Python episode: both seats' actions, the environment's own
// configuration, and the money/inventory trajectory it produced.
//
// Shared by validate (which checks the port against the trajectory) and graft
// (which keeps the trajectory only as a baseline and rewrites the actions).
#pragma once
#include "sim.hpp"
#include <array>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace kag {

struct Turn { Action a[2]; };

struct Trace {
    uint64_t seed = 0;
    Config cfg;
    std::vector<Turn> turns;
    std::vector<std::array<double, 2>> money;
    std::vector<std::array<int, N_PRODUCTS>> inv;
};

// Older trace files carry no CONFIG line. Peek for the token and rewind if it
// is absent, so both formats load.
inline void read_config(std::istream& in, Config& cfg) {
    std::streampos pos = in.tellg();
    std::string tok;
    if (!(in >> tok)) return;
    if (tok != "CONFIG") { in.clear(); in.seekg(pos); return; }
    in >> cfg.episode_steps >> cfg.board_size >> cfg.starting_money
       >> cfg.max_orders >> cfg.turns_per_day >> cfg.shed_capacity
       >> cfg.weed_chance >> cfg.shop_unlock_interval
       >> cfg.shop_sell_interval >> cfg.center_sell_interval >> cfg.hire_mult;
}

inline bool load_trace(const std::string& path, Trace& tr) {
    std::ifstream in(path);
    if (!in) { std::cerr << "cannot open " << path << "\n"; return false; }
    int n;
    in >> tr.seed >> n;
    read_config(in, tr.cfg);
    tr.cfg.seed = tr.seed;
    tr.turns.assign(n, Turn{});
    for (int t = 0; t < n; ++t)
        for (int p = 0; p < 2; ++p) {
            int nu, no; in >> nu >> no;
            Action& a = tr.turns[t].a[p];
            a.n_units = std::min(nu, MAX_UNITS);
            for (int i = 0; i < nu; ++i) {
                int op, arg, cnt; in >> op >> arg >> cnt;
                if (i < MAX_UNITS) {
                    a.units[i].op = static_cast<uint8_t>(op);
                    a.units[i].arg = static_cast<uint8_t>(arg);
                    a.units[i].n = static_cast<int16_t>(cnt);
                }
            }
            a.n_orders = std::min(no, 16);
            for (int i = 0; i < no; ++i) {
                int op, item, cnt; in >> op >> item >> cnt;
                if (i < 16) {
                    a.orders[i].op = static_cast<uint8_t>(op);
                    a.orders[i].item = static_cast<uint8_t>(item);
                    a.orders[i].n = cnt;
                }
            }
        }
    std::string tag; in >> tag;                 // "TRUTH"
    tr.money.clear(); tr.inv.clear();
    double m0, m1;
    while (in >> m0 >> m1) {
        tr.money.push_back({m0, m1});
        std::array<int, N_PRODUCTS> row{};
        for (int i = 0; i < N_PRODUCTS; ++i) in >> row[i];
        tr.inv.push_back(row);
    }
    return true;
}

// Play a full episode from explicit per-seat action tapes.
inline std::array<double, 2> play(const Config& cfg,
                                  const std::vector<Action>& p0,
                                  const std::vector<Action>& p1) {
    Sim sim(cfg);
    size_t n = std::min(p0.size(), p1.size());
    for (size_t t = 0; t < n; ++t) sim.step(p0[t], p1[t]);
    return {sim.st.farms[0].money, sim.st.farms[1].money};
}

}  // namespace kag
