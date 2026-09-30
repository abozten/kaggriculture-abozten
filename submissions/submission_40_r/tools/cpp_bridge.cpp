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

static bool same_tile_state(const Tile& a, const Tile& b) {
    return a.kind==b.kind && a.what==b.what && a.has_animal==b.has_animal &&
        a.watered_today==b.watered_today && a.fed_today==b.fed_today &&
        a.cared_today==b.cared_today && a.fertilizer_available==b.fertilizer_available &&
        a.consecutive_dry==b.consecutive_dry && a.yield_units==b.yield_units &&
        a.pending_care_bonus==b.pending_care_bonus && a.planted_day==b.planted_day &&
        a.max_lifespan_step==b.max_lifespan_step && a.fertilized_until_day==b.fertilized_until_day;
}

static bool same_unit_state(const Farm& a, const Farm& b) {
    if (a.n_units!=b.n_units || a.hires_today!=b.hires_today) return false;
    for (int y=0;y<BOARD;y++) for (int x=0;x<BOARD;x++)
        if (!same_tile_state(a.tiles[y][x],b.tiles[y][x])) return false;
    for (int u=0;u<a.n_units;u++) {
        if (a.pos_x[u]!=b.pos_x[u] || a.pos_y[u]!=b.pos_y[u] ||
            a.inv_nkeys[u]!=b.inv_nkeys[u]) return false;
        for (int i=0;i<N_ITEMS;i++) if (a.inv[u][i]!=b.inv[u][i]) return false;
        for (int k=0;k<a.inv_nkeys[u];k++) if (a.inv_keys[u][k]!=b.inv_keys[u][k]) return false;
    }
    for (int i=0;i<N_ITEMS;i++) if (a.shed[i]!=b.shed[i]) return false;
    for (int i=0;i<N_CROPS;i++) if (a.seeds[i]!=b.seeds[i]) return false;
    return true;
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
// Direct Sub 67 v4 feature export (14x10x10 grid, 184 globals, 15 unit ints).
// This avoids serializing/parsing a full observation for every replay turn.
__declspec(dllexport) void bridge_encode(Bridge* p,int seat,int style,int8_t* grid,
                                         float* glob,int16_t* units,int* n_units) {
    const State& st=p->sim.st;
    const Farm& farm=st.farms[seat];
    const Farm& opp=st.farms[1-seat];
    std::fill(grid,grid+14*100,0);
    std::fill(glob,glob+184,0.0f);
    auto setg=[&](int c,int y,int x,int v){grid[c*100+y*10+x]=(int8_t)v;};
    auto cls=[](const Tile& t)->int {
        if(t.kind==T_LOCKED) return 0;
        if(t.kind==T_EMPTY) return 1;
        if(t.kind==T_WEED) return 2;
        if((t.kind==T_COOP || t.kind==T_PASTURE) && t.has_animal) return 10+int(t.what-GOOSE);
        if(t.kind==T_COOP) return 8;
        if(t.kind==T_PASTURE) return 9;
        if(t.what<N_CROPS) return 3+int(t.what);
        return 10+int(t.what-GOOSE);
    };
    auto tile=[&](const Tile& t,int day,int out[11]) {
        for(int i=0;i<11;i++) out[i]=0;
        out[0]=cls(t);
        if(t.kind==T_PLANT) {
            int age=day-t.planted_day, y=t.yield_units, fu=t.fertilized_until_day;
            int first=CROPS[t.what].first_yield_day;
            int maxday=CROPS[t.what].max_yield_day;
            out[1]=std::min(age,31);out[2]=std::min(y,15);out[3]=t.watered_today;
            out[4]=std::min<int>(t.consecutive_dry,3);out[5]=fu>=day;
            out[6]=std::max(0,std::min(fu-day+1,3));out[8]=(y>0 && age>=first);
            out[9]=std::max(0,std::min(first-age,15));
            if(t.what==WHEAT || t.what==CARROT || t.what==MELON)
                out[10]=((maxday+1)/2<=age && age<=maxday);
        } else if((t.kind==T_COOP || t.kind==T_PASTURE) && t.has_animal) {
            int age=day-t.planted_day, y=t.yield_units, ai=int(t.what-GOOSE);
            int first=ANIMALS[ai].first_yield_day;
            out[1]=std::min(age,31);out[2]=std::min(y,15);out[3]=t.fed_today;
            out[4]=std::min<int>(t.consecutive_dry,3);out[5]=t.cared_today;
            out[6]=t.fertilizer_available;out[7]=std::min<int>(t.pending_care_bonus,15);
            out[8]=y>0;out[9]=std::max(0,std::min(first-age,15));
        }
    };
    int vals[11];
    for(int y=0;y<10;y++) for(int x=0;x<10;x++) {
        tile(farm.tiles[y][x],st.day,vals);
        for(int c=0;c<10;c++) setg(c,y,x,vals[c]);
        setg(13,y,x,vals[10]);
        tile(opp.tiles[y][x],st.day,vals);setg(12,y,x,vals[0]);
    }
    for(int u=0;u<farm.n_units;u++) {
        int x=farm.pos_x[u],y=farm.pos_y[u];
        int v=grid[10*100+y*10+x];
        setg(10,y,x,std::min(v+1,15));
    }
    setg(11,4,4,1);setg(11,4,5,1);setg(11,5,4,1);setg(11,5,5,1);

    int o=0;
    glob[o+st.hour]=1;o+=24;glob[o+std::min(st.day,29)]=1;o+=30;
    double money=farm.money, omoney=opp.money;
    glob[o++]=float(std::log1p(std::max(money,0.0))/12.0);
    glob[o++]=float(std::min(money,20000.0)/5000.0);
    glob[o++]=float(std::log1p(std::max(omoney,0.0))/12.0);
    glob[o++]=float((money-omoney)/20000.0);glob[o++]=float(st.step/720.0);
    glob[o++]=float((st.day%3)/3.0);
    for(int q=0;q<4;q++) glob[o+q]=q<farm.n_quadrants?1.0f:0.0f;o+=4;
    glob[o++]=float(farm.hires_today/14.0);glob[o++]=float(farm.n_units/14.0);
    glob[o++]=float(opp.n_units>0?(opp.n_units-1)/14.0:0.0);
    for(int i=0;i<N_ITEMS;i++) {glob[o+i]=farm.shed[i]/20.0f;glob[o+N_ITEMS+i]=float(std::log1p(std::max<int>(farm.shed[i],0))/5.0);}
    o+=2*N_ITEMS;
    for(int i=0;i<N_CROPS;i++) glob[o+i]=farm.seeds[i]/5.0f;o+=N_CROPS;
    for(int i=0;i<N_PRODUCTS;i++) {
        const double base[9]={25,35,60,120,250,50,160,200,100};
        glob[o+i]=float(st.market.prices[i]/base[i]);
        glob[o+N_PRODUCTS+i]=float(std::max(-3.0,std::min(3.0,(st.market.inventory[i]-10000)/100.0)));
    }
    o+=2*N_PRODUCTS;
    int shop_counts[8]={0};for(int i=0;i<st.n_shops;i++) shop_counts[st.shops[i]]++;
    for(int i=0;i<8;i++) glob[o+i]=shop_counts[i]/2.0f;o+=8;
    glob[o++]=st.n_shops/8.0f;glob[o++]=(st.n_shops && st.shops[st.n_shops-1]==7)?1.0f:0.0f;
    glob[o++]=opp.n_quadrants/4.0f;
    double carried[3]={0,0,0};
    for(int u=0;u<farm.n_units;u++) for(int i=0;i<N_ITEMS;i++)
        carried[i<N_CROPS?0:(i>=GOOSE?1:2)]+=farm.inv[u][i];
    for(int i=0;i<3;i++) glob[o++]=float(carried[i]/20.0);
    glob[o+std::max(0,std::min(style,31))]=1;o+=32;
    for(int u=0;u<farm.n_units;u++) {
        bool at=(farm.pos_x[u]==4||farm.pos_x[u]==5)&&(farm.pos_y[u]==4||farm.pos_y[u]==5);
        for(int i=0;i<N_ITEMS;i++) {
            glob[o+i]+=farm.inv[u][i]/10.0f;
            if(at) glob[o+N_ITEMS+i]+=farm.inv[u][i]/10.0f;
        }
    }
    o+=2*N_ITEMS;
    *n_units=farm.n_units;
    for(int u=0;u<farm.n_units;u++) {
        units[u*15]=std::min(u,15);units[u*15+1]=farm.pos_x[u];units[u*15+2]=farm.pos_y[u];
        for(int i=0;i<N_ITEMS;i++) units[u*15+3+i]=std::min<int>(farm.inv[u][i],99);
    }
}
// Match dump.py's replay relabeling: flag unit actions that do not change the
// observable farm/private state, applying units in their engine order.
__declspec(dllexport) void bridge_noops(Bridge* p,int seat,const int* units,int n,int* out) {
    Farm work=p->sim.st.farms[seat];
    int demand[N_CROPS]={0};
    for (int i=0;i<n;i++) if (units[3*i]==OP_PLANT && units[3*i+1]<N_CROPS)
        demand[units[3*i+1]]++;
    bool blocked[N_CROPS];
    for (int c=0;c<N_CROPS;c++) blocked[c]=demand[c]>work.seeds[c];
    for (int i=0;i<n;i++) {
        UnitAction u={(uint8_t)units[3*i],(uint8_t)units[3*i+1],(int16_t)units[3*i+2]};
        // The Python labeler deliberately retains movement tokens (including
        // PASS), even when they leave the unit in the same place.
        if (u.op<=OP_WEST) {
            if (i<work.n_units) p->sim.apply_unit(work,i,u,p->sim.st.day);
            out[i]=0;
            continue;
        }
        if (u.op==OP_PLANT && u.arg<N_CROPS && blocked[u.arg]) {out[i]=1;continue;}
        if (i>=work.n_units) {out[i]=1;continue;}
        Farm before=work;
        p->sim.apply_unit(work,i,u,p->sim.st.day);
        out[i]=same_unit_state(before,work)?1:0;
    }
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
