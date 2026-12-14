import random, statistics, subprocess, sys, time
from pathlib import Path
from competitive_transpiler import compile_source

py = '''import sys
read = sys.stdin.readline
def run():
    n, mode = map(int, read().split())
    total = 0
    adj = [[] for _ in range(n * mode + 1)]
    for i in range(n-1):
        a,b = map(int, read().split())
        total += a
        if mode:
            adj[a].append(b)
            adj[b].append(a)
    steps = int(read())
    for j in range(steps):
        mark = [0]*(n+1)
        todo = [1]
        mark[1] = 1
        while todo:
            x = todo.pop()
            for y in adj[x]:
                if not mark[y]:
                    mark[y] = mark[x]+1
                    total += mark[y]
                    todo.append(y)
    return total
for i in range(int(read())):
    print(run())
'''
cpp = '''#include <bits/stdc++.h>
using namespace std;
int main(){ios::sync_with_stdio(false);cin.tie(nullptr);
int t;cin>>t;while(t--){long long n,m,a,b,s,total=0;cin>>n>>m;
vector<vector<long long>> g(n*m+1);
for(int i=1;i<n;i++){cin>>a>>b;total+=a;if(m){g[a].push_back(b);g[b].push_back(a);}}
cin>>s;while(s--){vector<long long> mark(n+1),todo{1};mark[1]=1;
while(!todo.empty()){auto x=todo.back();todo.pop_back();for(auto y:g[x])if(!mark[y]){
mark[y]=mark[x]+1;total+=mark[y];todo.push_back(y);}}}
cout<<total<<'\\n';}}
'''
def compile(name,code):
    Path(name+'.cpp').write_text(code,encoding='utf8')
    subprocess.run(['g++','-O2','-static','-w','-fno-diagnostics-show-caret','-DONLINE_JUDGE','-std=c++'+sys.argv[1][2:],name+'.cpp','-o',name+'.exe'],check=True)

code=compile_source(py,int_overflow='wrap',bounds_check='off',compact=True)
compile('generated',code)
compile('manual',cpp)
variants=['manual','generated']
plain=compile_source(py,int_overflow='wrap',bounds_check='off')
ctor='List() : items_(std::make_shared<std::vector<Slot>>()) {}'
assert ctor in plain
compile('pool','#include <memory_resource>\n'+plain.replace(ctor,'''List() {
  static std::pmr::unsynchronized_pool_resource pool;
  items_=std::allocate_shared<std::vector<Slot>>(std::pmr::polymorphic_allocator<std::vector<Slot>>(&pool));
}'''))
compile('batch',plain.replace(ctor,'''List() {
  using Block = std::array<std::vector<Slot>, 128>;
  static std::shared_ptr<Block> owner;
  static int i=128;
  if(i==128){owner=std::make_shared<Block>(); i=0;}
  items_ = std::shared_ptr<std::vector<Slot>>(owner, &(*owner)[i++]);
}'''))
variants.extend(['pool','batch'])
for shape,n,t in [('random',199999,3),('path',199999,3),('small',59,10000)]:
    for mode,steps in [(1,0),(1,2)]:
        rng=random.Random(517)
        with open('data.in','wb') as f:
            f.write(f'{t}\r\n'.encode())
            for _ in range(t):
                f.write(f'{n} {mode}\r\n'.encode())
                f.writelines(f'{i} {i-1 if shape=="path" else rng.randrange(1,i)}\r\n'.encode() for i in range(2,n+1))
                f.write(f'{steps}\r\n'.encode())
        times={v:[] for v in variants}; ref=None
        for r in range(6):
            for v in variants[::1 if r%2 else -1]:
                with open('data.in','rb') as f:
                    start=time.perf_counter(); out=subprocess.check_output([str(Path(v+'.exe').resolve())],stdin=f)
                    if r: times[v].append(round(1000*(time.perf_counter()-start)))
                    if ref is None: ref=out
                    assert out==ref,v
        print('BENCH',shape,mode,steps,{v:statistics.median(x) for v,x in times.items()},flush=True)
