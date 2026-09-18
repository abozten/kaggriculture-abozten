#include "../rl/engine/core/agent25.hpp"
#include <iostream>
#include <memory>
using namespace kag;
int main(int argc,char**argv) {
    if(argc<5)return 2;
    AgentData a,b;a.load(argv[1]);b.load(argv[2]);Config cfg;cfg.seed=std::stoull(argv[3]);int seat=std::stoi(argv[4]);
    auto sim=std::make_unique<Sim>(cfg);auto us=std::make_unique<Agent25>(&a,seat),them=std::make_unique<Agent25>(&b,1-seat);
    for(;;){auto&s=sim->st;
        if(s.step%24==0||s.done){std::cout<<"step "<<s.step;
            for(int p:{seat,1-seat}){const Farm&f=s.farms[p];int animals=0;
                for(auto&row:f.tiles)for(auto&t:row)animals+=t.has_animal;
                std::cout<<" | money "<<f.money<<" animals "<<animals<<" wheat "<<f.shed[WHEAT]<<" disc "<<f.discarded[WHEAT];
            }std::cout<<"\n";}
        if(s.done)break;
        PyAction pa=us->act(s),pb=them->act(s);
        for(int p:{seat,1-seat}){const Farm&f=s.farms[p];const PyAction&act=p==seat?pa:pb;
            int avail=f.shed[WHEAT];
            for(int u=0;u<std::min(f.n_units,act.units.size());++u){const Cmd&c=act.units[u];
                if(c.pre2(OP_PICKUP,WHEAT)&&shed_adjacent(f.pos_x[u],f.pos_y[u])){if(c.qty()>avail)std::cout<<"SHORT pickup step "<<s.step<<" seat "<<p<<" actor "<<u<<" need "<<c.qty()<<" have "<<avail<<"\n";avail=std::max(0,avail-c.qty());}
                if(c.eq1(OP_FEED)&&!f.inv[u][WHEAT])std::cout<<"EMPTY feed step "<<s.step<<" seat "<<p<<" actor "<<u<<"\n";
            }
        }
        Action ea,eb;to_engine(pa,ea);to_engine(pb,eb);if(seat==0)sim->step(ea,eb);else sim->step(eb,ea);
    }
    std::cout<<"shops";for(int i=0;i<sim->st.n_shops;++i)std::cout<<' '<<int(sim->st.shops[i]);std::cout<<std::endl;
}
