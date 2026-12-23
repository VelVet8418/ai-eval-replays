// Read the deterministic output of ten_graphs.py. GCC or Clang, C++17.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
using Mask = uint64_t;
using Sets = vector<int>;
static int count_bits(Mask x) { return __builtin_popcountll(x); }
static int first_bit(Mask x) { return __builtin_ctzll(x); }
static Mask bit(int i) { return Mask(1)<<i; }
static Sets subsets(int size) {
    Sets v;
    for(int i=0; i<256; ++i) if(count_bits(i)==size) v.push_back(i);
    return v;
}
static const Sets points=subsets(1), pairs8=subsets(2), triples=subsets(3), quads=subsets(4);

template<class F> Mask select_bits(const Sets& data,F f) {
    Mask z=0;
    for(int j=0; j<int(data.size()); ++j) if(f(data[j])) z|=bit(j);
    return z;
}

struct Branch {
    int n,m,k,h,s;
    Sets edges,R;
    array<int,8> lo{},hi{},need{};
    array<int,28> cap{};
    array<Mask,8> inc{},tc{};
    array<Mask,28> pairR{},tp{};
    array<Mask,56> compatible{};
    array<Mask,64> conf{},allowed{};
    array<int,256> edge{};
    Mask chosen[2]={0,0}, selected=0;
    Mask nodes=0,cases=0,tests=0,tries=0;

    Branch(int v,const Sets& e):n(v),m(int(e.size())),k(2*n/5),h(n-2*k+m),s(k-m),edges(e) {
        for(int x:e) {
            if(x<1 || x>255 || count_bits(x)!=2 || edge[x]) throw runtime_error("bad edge");
            edge[x]=1;
        }
        auto weight=[&](int q) {
            int w=0;
            for(int x:e) w+=count_bits(q&x);
            return w;
        };
        for(int q:quads)
            if(all_of(e.begin(),e.end(),[&](int x){return (x&q)!=0;})) R.push_back(q);
        stable_sort(R.begin(),R.end(),[&](int a,int b){return weight(a)>weight(b);});
        if(R.size()>=64) throw runtime_error("cover mask overflow");
        for(int i=0;i<8;++i) {
            int b=points[i],d=weight(b);
            lo[i]=k+d-2*m;
            hi[i]=k-d;
            inc[i]=select_bits(R,[&](int x){return x&b;});
            tc[i]=select_bits(triples,[&](int x){return x&b;});
        }
        for(int j=0;j<28;++j) {
            int p=pairs8[j];
            pairR[j]=select_bits(R,[&](int x){return (x&p)==p;});
            tp[j]=select_bits(triples,[&](int x){return (x&p)==p;});
        }
        for(int i=0;i<int(R.size());++i) {
            conf[i]=select_bits(R,[&](int x){return x&R[i];});
            allowed[i]=select_bits(triples,[&](int x){return x&R[i];});
        }
        for(int i=0;i<56;++i)
            compatible[i]=select_bits(triples,[&](int x){return x&triples[i];});
    }

    // The two classes contain one distinguished label each.
    bool fill(Mask A,Mask C,int a,int c,int side) {
        ++tries;
        if(a+c==0) return all_of(need.begin(),need.end(),[](int x){return x==0;});
        if(count_bits(A)<a || count_bits(C)<c) return false;
        for(int i=0;i<8;++i) {
            int u=count_bits(A&tc[i]),v=count_bits(C&tc[i]);
            if(need[i]>min(a,u)+min(c,v) ||
               a+c-need[i]>min(a,count_bits(A)-u)+min(c,count_bits(C)-v)) return false;
            if(need[i]==0) {A&=~tc[i]; C&=~tc[i];}
            if(need[i]==a+c) {A&=tc[i]; C&=tc[i];}
        }
        if(count_bits(A)<a || count_bits(C)<c) return false;
        if(a==0 || (c>0 && count_bits(A)-a>count_bits(C)-c))
            return fill(C,A,c,a,1-side);
        while(count_bits(A)>=a) {
            int i=first_bit(A);
            A&=A-1;
            Mask X=A,Y=C&compatible[i];
            for(int j=0;j<8;++j) if(triples[i]&points[j]) --need[j];
            for(int j=0;j<28;++j)
                if((triples[i]&pairs8[j])==pairs8[j] && --cap[j]==0) {
                    X&=~tp[j]; Y&=~tp[j];
                }
            chosen[side]|=bit(i);
            if(fill(X,Y,a-1,c,side)) return true;
            chosen[side]^=bit(i);
            for(int j=0;j<28;++j) if((triples[i]&pairs8[j])==pairs8[j]) ++cap[j];
            for(int j=0;j<8;++j) if(triples[i]&points[j]) ++need[j];
        }
        return false;
    }

    bool finish(Mask A,Mask U) {
        ++cases;
        for(int i=0;i<8;++i) {
            need[i]=hi[i]-count_bits(A&inc[i]);
            if(need[i]==0) U&=~tc[i];
            if(need[i]==2*s) U&=tc[i];
        }
        if(count_bits(U)<s) return false;
        for(int j=0;j<28;++j) {
            cap[j]=m-edge[pairs8[j]]-count_bits(A&pairR[j]);
            if(cap[j]<0) return false;
            if(cap[j]==0) U&=~tp[j];
        }
        if(count_bits(U)<s) return false;
        for(int i=0;i<8;++i)
            if(2*count_bits(U&tc[i])<need[i] || 2*count_bits(U&~tc[i])<2*s-need[i]) return false;
        ++tests;
        selected=A;
        return fill(U,U,s,s,0);
    }

    // Choose h distinct intersecting four-covers among the eight remaining labels.
    bool walk(Mask A,Mask C,Mask U,int t) {
        ++nodes;
        if(count_bits(C)<t || count_bits(U)<s) return false;
        if(t==0) {
            for(int i=0;i<8;++i) {
                int d=count_bits(A&inc[i]);
                if(d<lo[i] || d>hi[i]) return false;
            }
            return finish(A,U);
        }
        for(int i=0;i<8;++i) {
            int d=count_bits(A&inc[i]);
            if(d+min(t,count_bits(C&inc[i]))<lo[i] || d+t-count_bits(C&~inc[i])>hi[i]
                || d>hi[i]) return false;
            if(d==hi[i]) C&=~inc[i];
            if(d+t==lo[i]) C&=inc[i];
        }
        if(count_bits(C)<t) return false;
        int j=first_bit(C);
        C&=C-1;
        return walk(A|bit(j),C&conf[j],U&allowed[j],t-1) || walk(A,C,U,t);
    }

    void verify_control() const {
        Sets rows;
        for(int x:edges) rows.push_back(x+768);
        for(int i=0;i<int(R.size());++i) if(selected&bit(i)) rows.push_back(R[i]);
        for(int side=0;side<2;++side) for(int i=0;i<56;++i)
            if(chosen[side]&bit(i)) rows.push_back(triples[i]+(256<<side));
        if(int(rows.size())!=n) throw runtime_error("control size");
        for(int b=1;b<1024;b*=2)
            if(count_if(rows.begin(),rows.end(),[&](int x){return x&b;})!=k)
                throw runtime_error("control degree");
        for(int i=0;i<n;++i) {
            if(count_bits(rows[i])!=4) throw runtime_error("control width");
            for(int j=0;j<i;++j)
                if(rows[i]==rows[j] || !(rows[i]&rows[j])) throw runtime_error("control pair");
        }
        cerr<<"control masks";
        for(int x:rows) cerr<<" "<<x;
        cerr<<"\n";
    }
};

int main() {
    int total;
    if(!(cin>>total) || total!=69) return 2;
    cout<<"v,m,edges,nodes,covers,tests,visits,found\n";
    for(int row=0;row<total;++row) {
        int n,m;
        if(!(cin>>n>>m) || m<4 || m>7 || (row==0?n!=20:(n!=25 && n!=30))) return 2;
        Sets edges(m);
        for(int& e:edges) if(!(cin>>e)) return 2;
        Branch b(n,edges);
        bool ok=b.walk(0,bit(int(b.R.size()))-1,bit(56)-1,b.h);
        cout<<n<<","<<m<<",";
        for(int j=0;j<m;++j) cout<<(j?"-":"")<<edges[j];
        cout<<","<<b.nodes<<","<<b.cases<<","<<b.tests<<","<<b.tries<<","<<ok<<endl;
        if(ok) b.verify_control();
        if(ok!=(row==0)) return 1;
    }
    string extra;
    if(cin>>extra) return 2;
    return 0;
}
