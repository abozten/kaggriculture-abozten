// Streaming slim filter for Kaggriculture replay JSON (see __init__.py). Built by build.sh into replaylib.dll.
//
// A replay is ~30 MB, 93% of it the per-step tile grids, stored twice (both seats' observations carry the
// public farms). The filter copies the replay compactly (no whitespace) and drops
//   steps[t][seat].observation.farms[i].tiles
// except for seat 0 at t % every == 0, t % every == every - 1, and the last step. every <= 0 keeps no tiles;
// every == 1 keeps seat 0's tiles at every step. Everything else is copied byte for byte (strings keep their escapes,
// numbers keep their spelling), so a slim file parses to the full replay minus those tiles.
#include <atomic>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace {

enum State { OTHER, ROOT, STEPS, STEP, SEAT, OBS, FARMS, FARM };

struct Filter {
    const char *p, *end;
    std::string out;
    int every, last_step;
    bool err = false;

    void ws() {
        while (p < end && (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t')) ++p;
    }
    // raw string token [p, returned end) including quotes
    const char *str_end(const char *q) {
        ++q;
        while (q < end && *q != '"') q += (*q == '\\') ? 2 : 1;
        if (q >= end) { err = true; return end; }
        return q + 1;
    }
    bool keep_tiles(int t, int seat) const {
        if (seat != 0 || every <= 0) return false;
        if (t == last_step) return true;
        int r = t % every;
        return r == 0 || r == every - 1;
    }
    // copy (emit=true) or skip one value; state = where this value sits; t/seat carried down the steps path
    void value(bool emit, State st, int t, int seat) {
        ws();
        if (p >= end) { err = true; return; }
        char c = *p;
        if (c == '{') {
            ++p;
            if (emit) out += '{';
            bool first = true;
            for (;;) {
                ws();
                if (p >= end) { err = true; return; }
                if (*p == '}') { ++p; break; }
                if (*p == ',') { ++p; continue; }
                if (*p != '"') { err = true; return; }
                const char *k0 = p, *k1 = str_end(p);
                p = k1;
                ws();
                if (p >= end || *p != ':') { err = true; return; }
                ++p;
                size_t kl = k1 - k0 - 2;
                const char *k = k0 + 1;
                auto is = [&](const char *s) { return kl == strlen(s) && !memcmp(k, s, kl); };
                State child = OTHER;
                bool drop = false;
                if (st == ROOT && is("steps")) child = STEPS;
                else if (st == SEAT && is("observation")) child = OBS;
                else if (st == OBS && is("farms")) child = FARMS;
                else if (st == FARM && is("tiles")) drop = !keep_tiles(t, seat);
                bool e = emit && !drop;
                if (e) {
                    if (!first) out += ',';
                    out.append(k0, k1 - k0);
                    out += ':';
                    first = false;
                }
                value(e, child, t, seat);
                if (err) return;
            }
            if (emit) out += '}';
        } else if (c == '[') {
            ++p;
            if (emit) out += '[';
            int i = 0;
            for (;;) {
                ws();
                if (p >= end) { err = true; return; }
                if (*p == ']') { ++p; break; }
                if (*p == ',') { ++p; continue; }
                if (emit && i) out += ',';
                State child = OTHER;
                int ct = t, cs = seat;
                if (st == STEPS) { child = STEP; ct = i; }
                else if (st == STEP) { child = SEAT; cs = i; }
                else if (st == FARMS) child = FARM;
                value(emit, child, ct, cs);
                if (err) return;
                ++i;
            }
            if (emit) out += ']';
        } else if (c == '"') {
            const char *q = str_end(p);
            if (emit) out.append(p, q - p);
            p = q;
        } else {
            const char *q = p;
            while (q < end && *q != ',' && *q != '}' && *q != ']' && *q != ' ' && *q != '\n' && *q != '\r' && *q != '\t') ++q;
            if (q == p) { err = true; return; }
            if (emit) out.append(p, q - p);
            p = q;
        }
    }
};

// number of entries in the top-level "steps" array (cheap pre-pass: skip values without emitting)
int count_steps(const char *b, const char *e) {
    Filter f{b, e, {}, 0, -1};
    f.ws();
    if (f.p >= e || *f.p != '{') return -1;
    ++f.p;
    for (;;) {
        f.ws();
        if (f.p >= e) return -1;
        if (*f.p == '}') return -1;
        if (*f.p == ',') { ++f.p; continue; }
        const char *k0 = f.p, *k1 = f.str_end(f.p);
        f.p = k1;
        f.ws();
        ++f.p;  // ':'
        if (k1 - k0 == 7 && !memcmp(k0, "\"steps\"", 7)) {
            f.ws();
            if (*f.p != '[') return -1;
            ++f.p;
            int n = 0;
            for (;;) {
                f.ws();
                if (f.p >= e) return -1;
                if (*f.p == ']') return n;
                if (*f.p == ',') { ++f.p; continue; }
                f.value(false, OTHER, 0, 0);
                if (f.err) return -1;
                ++n;
            }
        }
        f.value(false, OTHER, 0, 0);
        if (f.err) return -1;
    }
}

bool read_file(const char *path, std::string &buf) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return false;
    fseek(fp, 0, SEEK_END);
    long n = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    buf.resize(n > 0 ? n : 0);
    size_t got = n > 0 ? fread(&buf[0], 1, n, fp) : 0;
    fclose(fp);
    return (long)got == n;
}

}  // namespace

extern "C" {

// Slim one replay. Returns 0 on success, 1 read error, 2 parse error, 3 write error.
__declspec(dllexport) int rl_slim(const char *in_path, const char *out_path, int every) {
    std::string buf;
    if (!read_file(in_path, buf)) return 1;
    const char *b = buf.data(), *e = b + buf.size();
    int n = count_steps(b, e);
    if (n < 0) return 2;
    Filter f{b, e, {}, every, n - 1};
    f.out.reserve(buf.size() / 8);
    f.value(true, ROOT, 0, 0);
    if (f.err) return 2;
    std::string tmp = std::string(out_path) + ".tmp";
    FILE *fp = fopen(tmp.c_str(), "wb");
    if (!fp) return 3;
    bool ok = fwrite(f.out.data(), 1, f.out.size(), fp) == f.out.size();
    ok = (fclose(fp) == 0) && ok;
    if (!ok) { remove(tmp.c_str()); return 3; }
    remove(out_path);
    if (rename(tmp.c_str(), out_path) != 0) { remove(tmp.c_str()); return 3; }
    return 0;
}

// Slim n replays on `threads` threads; codes[i] receives rl_slim's result. Returns the number of failures.
__declspec(dllexport) int rl_slim_many(const char **in_paths, const char **out_paths, int n, int every, int threads,
                                       int *codes) {
    std::atomic<int> next(0), fails(0);
    if (threads < 1) threads = 1;
    std::vector<std::thread> ts;
    for (int w = 0; w < threads; ++w)
        ts.emplace_back([&] {
            for (int i; (i = next++) < n;) {
                codes[i] = rl_slim(in_paths[i], out_paths[i], every);
                if (codes[i]) ++fails;
            }
        });
    for (auto &t : ts) t.join();
    return fails;
}

}  // extern "C"
