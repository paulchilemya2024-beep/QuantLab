#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <list>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using I = std::int64_t;
struct Event { std::string type; I id; char side; I price, qty; };
struct Order { I id, qty; };
struct Level { std::list<Order> fifo; I total=0; };
struct Location { char side; I price; std::list<Order>::iterator it; };
struct Fill { I index, taker, maker, price, qty; };
struct Snapshot { I index; std::string type; I id, filled, unfilled, rested, bid, bqty, ask, aqty; };

class Book {
    std::map<I,Level> bids, asks;
    std::unordered_map<I,Location> active;
    std::unordered_set<I> seen;
    I seq=0;
    auto& levels(char side) { return side=='B'?bids:asks; }
    I best(char side) {
        auto& m=levels(side);
        return m.empty()?0:(side=='B'?m.rbegin()->first:m.begin()->first);
    }
    I quantity(char side,I px) { return px?levels(side).at(px).total:0; }
    I remove(I id) {
        auto loc=active.at(id); auto& m=levels(loc.side); auto& level=m.at(loc.price);
        I qty=loc.it->qty; level.total-=qty; level.fifo.erase(loc.it);
        active.erase(id); if(level.fifo.empty())m.erase(loc.price); return qty;
    }
public:
    std::pair<std::vector<Fill>,Snapshot> process(const Event& e) {
        if(e.type=="CANCEL") {
            if(!active.count(e.id))throw std::runtime_error("cancel requires active order");
        } else if(!seen.insert(e.id).second)throw std::runtime_error("duplicate order ID");
        ++seq; std::vector<Fill> fills;
        I filled=0,unfilled=0,rested=0;
        if(e.type=="CANCEL")unfilled=remove(e.id);
        else {
            I rem=e.qty; char opp=e.side=='B'?'S':'B';
            while(rem) {
                I px=best(opp);
                if(!px || (e.type=="ADD" && (e.side=='B'?px>e.price:px<e.price)))break;
                auto& level=levels(opp).at(px); auto& maker=level.fifo.front();
                I id=maker.id,amount=std::min(rem,maker.qty);
                fills.push_back({seq,e.id,id,px,amount}); rem-=amount; filled+=amount;
                if(amount==maker.qty)remove(id);
                else { maker.qty-=amount; level.total-=amount; }
            }
            if(rem && e.type=="ADD") {
                auto& level=levels(e.side)[e.price];
                level.fifo.push_back({e.id,rem}); level.total+=rem;
                active.emplace(e.id,Location{e.side,e.price,std::prev(level.fifo.end())});
                rested=rem;
            } else unfilled=rem;
        }
        I b=best('B'),a=best('S');
        return {std::move(fills),{seq,e.type,e.id,filled,unfilled,rested,b,quantity('B',b),a,quantity('S',a)}};
    }
};

I integer(const std::string& s) {
    if(s.empty()||s.size()>10||s.find_first_not_of("0123456789")!=std::string::npos)
        throw std::runtime_error("invalid integer");
    I n=std::stoll(s); if(n>1000000000)throw std::runtime_error("integer out of range"); return n;
}
std::vector<Event> read(const std::string& path) {
    std::ifstream f(path); std::string line; std::vector<Event> events;
    auto strip=[](std::string& s){if(!s.empty()&&s.back()=='\r')s.pop_back();};
    if(!std::getline(f,line))throw std::runtime_error("missing input");
    strip(line);
    if(line!="event,id,side,price_ticks,quantity")throw std::runtime_error("invalid header");
    while(std::getline(f,line)) {
        strip(line); std::stringstream ss(line); std::string cell; std::vector<std::string> x;
        while(std::getline(ss,cell,',')) x.push_back(cell);
        if(x.size()!=5||x[2].size()!=1||line.back()==',')throw std::runtime_error("invalid row");
        Event e{x[0],integer(x[1]),x[2][0],integer(x[3]),integer(x[4])};
        if(!e.id)throw std::runtime_error("invalid ID");
        if(e.type=="CANCEL") {
            if(e.side!='-'||e.price||e.qty)throw std::runtime_error("invalid cancel");
        } else if((e.type!="ADD"&&e.type!="MARKET")||(e.side!='B'&&e.side!='S')||!e.qty||((e.type=="ADD")!=(e.price>0)))
            throw std::runtime_error("invalid order");
        events.push_back(e);
    }
    return events;
}
int main(int argc,char** argv) {
    try {
        if(argc!=4)throw std::runtime_error("usage: orderbook input.csv fills.csv snapshots.csv OR orderbook input.csv --bench repetitions");
        auto events=read(argv[1]);
        if(std::string(argv[2])=="--bench") {
            I n=integer(argv[3]); if(!n||n>10000||events.empty())throw std::runtime_error("invalid benchmark");
            I checksum=0;
            auto start=std::chrono::steady_clock::now();
            for(I i=0;i<n;i++) { Book b; for(const auto& e:events){ auto result=b.process(e); checksum+=result.second.filled; } }
            double sec=std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count();
            std::cout<<"{\"events\":"<<events.size()*n<<",\"seconds\":"<<sec<<",\"events_per_second\":"<<events.size()*n/sec<<",\"matched_quantity_checksum\":"<<checksum<<"}\n";return 0;
        }
        std::ofstream fills(argv[2]),snap(argv[3]);
        if(!fills||!snap)throw std::runtime_error("cannot open output");
        fills<<"event_index,taker_id,maker_id,price_ticks,quantity\n";
        snap<<"event_index,event,id,filled,unfilled,rested,bid_ticks,bid_qty,ask_ticks,ask_qty,spread_ticks\n";
        Book book;
        for(const auto& e:events) {
            auto [trades,s]=book.process(e);
            for(const auto& t:trades)fills<<t.index<<','<<t.taker<<','<<t.maker<<','<<t.price<<','<<t.qty<<'\n';
            snap<<s.index<<','<<s.type<<','<<s.id<<','<<s.filled<<','<<s.unfilled<<','<<s.rested<<','<<s.bid<<','<<s.bqty<<','<<s.ask<<','<<s.aqty<<',';
            if(s.bid&&s.ask)snap<<s.ask-s.bid;
            snap<<'\n';
        }
        if(!fills||!snap)throw std::runtime_error("output write error");
        return 0;
    } catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
