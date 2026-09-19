// Paired, closed-loop and recorded-field evaluation. Variant rows override data
// parameters; every outcome is saved so wins, ties and regressions stay distinct.
#include "../rl/engine/core/agent25.hpp"
#include <atomic>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <mutex>
#include <sstream>
#include <thread>
using namespace kag;
struct TapeRow { std::string name; uint64_t seed; int seat; std::vector<PyAction> actions; };
int main(int argc,char**argv) {
    if(argc<8) {std::cerr<<"base opponent tapes variants seed count output [threads]\n";return 2;}
    AgentData base,opp; base.load(argv[1]); opp.load(argv[2]);
    std::vector<TapeRow> tapes;
    if(std::string(argv[3])!="-") for(auto &p:std::filesystem::directory_iterator(argv[3])) {
        if(p.path().extension()!=".tape")continue;
        TapeRow t; t.name=p.path().stem().string(); std::ifstream in(p.path());std::string tag;
        in>>tag>>t.seed>>t.seat;t.actions.resize(719);
        while(in>>tag){int s,nu,no;in>>s>>nu>>no;PyAction a;a.units.clear();
            for(int i=0;i<nu;++i)a.units.push(AgentData::read_cmd(in));
            for(int i=0;i<no;++i)a.market.push(AgentData::read_cmd(in));
            t.actions.at(s)=a;}
        tapes.push_back(std::move(t));
    }
    uint64_t start=std::stoull(argv[5]);int count=std::stoi(argv[6]);
    std::ofstream out(argv[7]);out<<"variant,field,game,seat,ours,theirs,margin\n";
    std::ifstream variants(argv[4]);std::string line;
    while(std::getline(variants,line)) {
        if(line.empty()||line[0]=='#')continue;
        AgentData d=base;std::istringstream row(line);std::string name;
        row>>name>>d.recovery>>d.carrot_ratio>>d.pump_from>>d.pump_max>>d.pump_room>>d.pump_cash>>d.pump_mode;
        if(!row)throw std::runtime_error("bad variant "+line);
        row>>d.refine;
        Macro macro; int block=0,hi=-1,hv=-1;
        if(row>>block>>macro.feed_mult>>macro.fert_floor>>hi>>hv) {
            macro.block_r51=block&1;macro.block_v219=block&2;
            macro.block_v233=block&4;macro.block_v231=block&8;
            if(hi==9)for(int &h:macro.horizon)h=hv;
            else if(hi>=0&&hi<9)macro.horizon[hi]=hv;
        }
        struct Stat{int n=0,w=0,t=0;double m=0;};Stat stats[2];
        std::atomic<int> next{0};std::mutex mu;std::vector<std::thread> workers;
        for(int th=0;th<(argc>8?std::stoi(argv[8]):8);++th)workers.emplace_back([&]{
            for(;;){int k=next++;if(k>=int(tapes.size())+2*count)return;
                bool tape=k<int(tapes.size());int j=k-int(tapes.size());
                int seat=tape?1-tapes[k].seat:j%2;uint64_t seed=tape?tapes[k].seed:start+j/2;
                Config cfg;cfg.seed=seed;auto sim=std::make_unique<Sim>(cfg);
                auto us=std::make_unique<Agent25>(&d,seat),them=std::make_unique<Agent25>(&opp,1-seat);
                us->macro=macro;
                while(!sim->st.done){PyAction a=us->act(sim->st),b=tape?tapes[k].actions[sim->st.step]:them->act(sim->st);
                    Action ea,eb;to_engine(a,ea);to_engine(b,eb);if(seat==0)sim->step(ea,eb);else sim->step(eb,ea);}
                double u=sim->st.farms[seat].money,v=sim->st.farms[1-seat].money;
                std::lock_guard<std::mutex> lock(mu);auto&s=stats[tape?0:1];++s.n;s.w+=u>v;s.t+=u==v;s.m+=u-v;
                out<<name<<','<<(tape?"tape":"duel")<<','<<(tape?tapes[k].name:std::to_string(seed))<<','<<seat<<','<<u<<','<<v<<','<<u-v<<'\n';
            }
        });
        for(auto&t:workers)t.join();out.flush();
        std::cout<<name;for(auto&s:stats)std::cout<<" | "<<s.w<<'/'<<s.n<<" wins "<<s.t<<" ties margin "<<(s.n?s.m/s.n:0);
        std::cout<<std::endl;
    }
}
