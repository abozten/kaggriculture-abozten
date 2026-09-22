// Local research adapter around the already validated 1.32.7 C++ simulator.
// It is not packaged with the Kaggle agent.
#include "../../../rl/engine/core/sim.hpp"
#include <sstream>
#include <string>
#include <cstdio>

using namespace kag;

static const char* ITEMS[] = {"WHEAT","CARROT","TOMATO","STRAWBERRY","MELON","EGG","MILK","WOOL","FERTILIZER","GOOSE","COW","SHEEP"};
static const char* SHOPS[] = {"BAKERY","BRUNCH_SPOT","FARMERS_MARKET","ICE_CREAM_SHOP","PET_CAFE","PIZZA_SHOP","SMOOTHIE_SHOP","YARN_STORE"};
static const char* QUADS[] = {"NW","NE","SW","SE"};

struct Bridge {
    Sim sim; std::string buffer;
    int crop_losses[2]={0,0}, escapes[2]={0,0}, missed_hires[2]={0,0};
    Bridge(uint64_t seed) : sim(Config{}) { sim.cfg.seed=seed; sim.reset(); }
};

static void item_dict(std::ostringstream& out, const int16_t* items, int size, bool seeds=false) {
    out << '{';
    for (int i=0;i<size;i++) {
        if (i) out << ',';
        out << '"' << ITEMS[i] << "\":" << items[i];
    }
    out << '}';
}
static void inventory(std::ostringstream& out, const Farm& f, int unit) {
    out << '{';
    bool first=true;
    for (int k=0;k<f.inv_nkeys[unit];k++) {
        int item=f.inv_keys[unit][k];
        if (f.inv[unit][item] <= 0) continue;
        if (!first) out << ',';
        first=false;
        out << '"' << ITEMS[item] << "\":" << f.inv[unit][item];
    }
    out << '}';
}
static void tile_json(std::ostringstream& out, const Tile& t) {
    if (t.kind==T_EMPTY) {out << "null";return;}
    if (t.kind==T_LOCKED) {out << "\"LOCKED\"";return;}
    if (t.kind==T_WEED) {out << "{\"kind\":\"WEED\"}";return;}
    if (t.kind==T_PLANT) {
        out << "{\"kind\":\"PLANT\",\"crop\":\"" << ITEMS[t.what]
            << "\",\"planted_day\":" << t.planted_day
            << ",\"watered_today\":" << (t.watered_today?"true":"false")
            << ",\"consecutive_unwatered\":" << int(t.consecutive_dry)
            << ",\"yield_units\":" << int(t.yield_units)
            << ",\"max_lifespan_step\":" << t.max_lifespan_step
            << ",\"fertilized_until_day\":" << t.fertilized_until_day << '}';
        return;
    }
    out << "{\"kind\":\"" << (t.kind==T_COOP?"COOP":"PASTURE") << '"';
    if (t.has_animal) out << ",\"animal\":\"" << ITEMS[t.what] << '"';
    out << ",\"placed_day\":" << t.planted_day
        << ",\"yield_units\":" << int(t.yield_units)
        << ",\"fed_today\":" << (t.fed_today?"true":"false")
        << ",\"consecutive_unfed\":" << int(t.consecutive_dry)
        << ",\"cared_today\":" << (t.cared_today?"true":"false")
        << ",\"fertilizer_available\":" << (t.fertilizer_available?"true":"false")
        << ",\"pending_care_bonus\":" << int(t.pending_care_bonus) << '}';
}
static void farm_json(std::ostringstream& out, const Farm& f) {
    out << "{\"money\":" << f.money << ",\"farmer\":[" << int(f.pos_x[0]) << ',' << int(f.pos_y[0]) << "],\"hands\":[";
    for (int u=1;u<f.n_units;u++) {if(u>1)out<<',';out<<'['<<int(f.pos_x[u])<<','<<int(f.pos_y[u])<<']';}
    out << "],\"hires_today\":" << f.hires_today << ",\"unlocked_quadrants\":[";
    for (int i=0;i<f.n_quadrants;i++) {if(i)out<<',';out<<'"'<<QUADS[i]<<'"';}
    out << "],\"tiles\":[";
    for (int y=0;y<10;y++) {
        if(y)out<<',';out<<'[';
        for(int x=0;x<10;x++){if(x)out<<',';tile_json(out,f.tiles[y][x]);}
        out<<']';
    }
    out << "]}";
}

extern "C" {
__declspec(dllexport) Bridge* bridge_create(uint64_t seed) {return new Bridge(seed);}
__declspec(dllexport) void bridge_destroy(Bridge* p) {delete p;}
__declspec(dllexport) void bridge_reset(Bridge* p, uint64_t seed) {
    p->sim.cfg.seed=seed;p->sim.reset();
    for(int s=0;s<2;s++) p->crop_losses[s]=p->escapes[s]=p->missed_hires[s]=0;
}
__declspec(dllexport) int bridge_done(Bridge* p) {return p->sim.st.done?1:0;}
__declspec(dllexport) double bridge_money(Bridge* p,int seat) {return p->sim.st.farms[seat].money;}
// Test-only state setters. The search path always starts from reset().
__declspec(dllexport) void bridge_set_step(Bridge* p,int step) {
    p->sim.st.step=step;p->sim.st.day=step/p->sim.cfg.turns_per_day;
    p->sim.st.hour=step%p->sim.cfg.turns_per_day;
}
__declspec(dllexport) void bridge_set_money(Bridge* p,int seat,double money) {p->sim.st.farms[seat].money=money;}
__declspec(dllexport) void bridge_set_market(Bridge* p,int item,int inventory) {
    p->sim.st.market.inventory[item]=inventory;
    p->sim.st.market.prices[item]=market_price(item,inventory);
}
__declspec(dllexport) void bridge_set_shed(Bridge* p,int seat,int item,int qty) {
    Farm& f=p->sim.st.farms[seat];f.shed_total+=qty-f.shed[item];f.shed[item]=qty;
}
__declspec(dllexport) void bridge_set_seed(Bridge* p,int seat,int item,int qty) {p->sim.st.farms[seat].seeds[item]=qty;}
__declspec(dllexport) void bridge_set_worker(Bridge* p,int seat,int unit,int x,int y) {
    Farm& f=p->sim.st.farms[seat];f.n_units=std::max(f.n_units,unit+1);
    f.pos_x[unit]=x;f.pos_y[unit]=y;f.inv_clear(unit);
}
__declspec(dllexport) void bridge_set_shops(Bridge* p,const int* shops,int n) {
    p->sim.st.n_shops=std::min(n,MAX_SHOP_INSTANCES);
    for(int i=0;i<p->sim.st.n_shops;i++)p->sim.st.shops[i]=shops[i];
}
__declspec(dllexport) void bridge_set_plant(Bridge* p,int seat,int x,int y,int crop,int dry) {
    Tile& t=p->sim.st.farms[seat].tiles[y][x];t=Tile{};t.kind=T_PLANT;t.what=crop;
    t.planted_day=0;t.consecutive_dry=dry;t.yield_units=1;
    t.max_lifespan_step=(CROPS[crop].max_yield_day+1)*p->sim.cfg.turns_per_day;
}
__declspec(dllexport) void bridge_set_animal(Bridge* p,int seat,int x,int y,int animal,int dry) {
    Tile& t=p->sim.st.farms[seat].tiles[y][x];t=Tile{};
    t.kind=ANIMALS[animal-GOOSE].structure==ST_COOP?T_COOP:T_PASTURE;
    t.what=animal;t.has_animal=true;t.consecutive_dry=dry;
}
__declspec(dllexport) const char* bridge_metrics(Bridge* p,int seat) {
    const Farm& f=p->sim.st.farms[seat];std::ostringstream out;
    out.precision(17);
    out << "{\"money\":" << f.money << ",\"sell_revenue\":" << f.sell_revenue
        << ",\"hire_spend\":" << f.hire_spend << ",\"land_spend\":" << f.land_spend
        << ",\"total_spend\":" << f.total_spend << ",\"shed_total\":" << f.shed_total
        << ",\"crop_losses\":" << p->crop_losses[seat] << ",\"escapes\":" << p->escapes[seat]
        << ",\"missed_hires\":" << p->missed_hires[seat]
        << ",\"discarded\":{";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<',';out<<'"'<<ITEMS[i]<<"\":"<<f.discarded[i];}
    out << "},\"produced\":{";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<',';out<<'"'<<ITEMS[i]<<"\":"<<f.produced[i];}
    out << "},\"sold_units\":{";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<',';out<<'"'<<ITEMS[i]<<"\":"<<f.sold_units[i];}
    out << "},\"item_revenue\":{";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<',';out<<'"'<<ITEMS[i]<<"\":"<<f.item_revenue[i];}
    out << "},\"item_spend\":{";
    for(int i=0;i<N_ITEMS;i++){if(i)out<<',';out<<'"'<<ITEMS[i]<<"\":"<<f.item_spend[i];}
    out << "}}";p->buffer=out.str();return p->buffer.c_str();
}
__declspec(dllexport) const char* bridge_observe(Bridge* p,int seat) {
    auto& st=p->sim.st;std::ostringstream out;
    out.precision(17);
    out << "{\"player\":" << seat << ",\"step\":" << st.step << ",\"day\":" << st.day << ",\"hour\":" << st.hour << ",\"farms\":[";
    farm_json(out,st.farms[0]);out<<',';farm_json(out,st.farms[1]);
    out << "],\"private\":{\"shed\":";
    item_dict(out,st.farms[seat].shed,N_ITEMS);
    out << ",\"seeds\":";item_dict(out,st.farms[seat].seeds,N_CROPS,true);
    out << ",\"inventories\":[";
    for(int u=0;u<st.farms[seat].n_units;u++){if(u)out<<',';inventory(out,st.farms[seat],u);}
    out << "]},\"market\":{\"inventory\":{\"";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<",\"";out<<ITEMS[i]<<"\":"<<st.market.inventory[i];}
    out << "},\"prices\":{\"";
    for(int i=0;i<N_PRODUCTS;i++){if(i)out<<",\"";out<<ITEMS[i]<<"\":"<<st.market.prices[i];}
    out << "}},\"town\":{\"unlocked_shops\":[";
    for(int i=0;i<st.n_shops;i++){if(i)out<<',';out<<'"'<<SHOPS[st.shops[i]]<<'"';}
    out << "]}}";
    p->buffer=out.str();return p->buffer.c_str();
}
// Four integer arrays: unit count and flattened [op,item,n] for each seat,
// order count and flattened [op,item,n] for each seat.
__declspec(dllexport) void bridge_step(Bridge* p,const int* u0,int nu0,const int* m0,int nm0,
                                       const int* u1,int nu1,const int* m1,int nm1) {
    Action a[2];const int* us[]={u0,u1};const int* ms[]={m0,m1};int nus[]={nu0,nu1};int nms[]={nm0,nm1};
    for(int s=0;s<2;s++) {
        a[s].n_units=std::min(nus[s],MAX_UNITS);a[s].n_orders=std::min(nms[s],16);
        for(int i=0;i<a[s].n_units;i++) a[s].units[i]={(uint8_t)us[s][3*i],(uint8_t)us[s][3*i+1],(int16_t)us[s][3*i+2]};
        for(int i=0;i<a[s].n_orders;i++) a[s].orders[i]={(uint8_t)ms[s][3*i],(uint8_t)ms[s][3*i+1],ms[s][3*i+2]};
    }
    int prior_hires[2]={p->sim.st.farms[0].hires_today,p->sim.st.farms[1].hires_today};
    int step=p->sim.st.step;
    Tile prior[2][BOARD][BOARD];
    for(int s=0;s<2;s++) for(int y=0;y<BOARD;y++) for(int x=0;x<BOARD;x++)
        prior[s][y][x]=p->sim.st.farms[s].tiles[y][x];
    p->sim.step(a[0],a[1]);
    for(int s=0;s<2;s++) {
        int requested=0;
        for(int k=0;k<std::min(a[s].n_orders,p->sim.cfg.max_orders);k++)
            if(a[s].orders[k].op==M_HIRE) requested++;
        if((step+1)%p->sim.cfg.turns_per_day!=0)
            p->missed_hires[s]+=std::max(0,requested-(p->sim.st.farms[s].hires_today-prior_hires[s]));
        for(int y=0;y<BOARD;y++) for(int x=0;x<BOARD;x++) {
            const Tile& before=prior[s][y][x];
            const Tile& after=p->sim.st.farms[s].tiles[y][x];
            if(before.kind==T_PLANT && after.kind==T_WEED) p->crop_losses[s]++;
            if((before.kind==T_COOP || before.kind==T_PASTURE) && before.has_animal && !after.has_animal) p->escapes[s]++;
        }
    }
}
}
