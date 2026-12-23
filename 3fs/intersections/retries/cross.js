"use strict";
// Independent fixed-window enumeration using the dual incidence table.
// No files or third-party packages. Run with node cross.js.
const assert = require("node:assert/strict");
const size = Array.from({length:2048},(_,i)=>i.toString(2).split("1").length-1);
const outside = [1,2,3].map(n=>size.slice(0,128).flatMap((w,x)=>w===n?[16*x]:[]));
const bits = Array.from({length:11},(_,i)=>1<<i);
const pairs = size.flatMap((w,x)=>w===2?[x]:[]);
const internal= [2,3].map(n=>size.slice(0,16).flatMap((w,x)=>w===n?[x]:[]));
const triple=outside[2];
const freq=(rows,y)=>rows.reduce((s,x)=>s+Number((x&y)===y),0);
const hist=(a,b)=>size[a&b];
function permutations(a){
    if(!a.length)return [[]];
    return a.flatMap((v,i)=>permutations(a.filter((_,j)=>j!==i)).map(x=>[v,...x]));
}
const renames=permutations([1,2,4,8]).map(p=>Array.from({length:16},(_,x)=>p.reduce((s,y,i)=>s+((x>>i&1)?y:0),0)));
function degreeOK(rows,t){
    for(const x of rows){
        let neighbors=0;
        for(const y of rows){
            if(!(x&y))return false;
            if(hist(x,y)===3 && ++neighbors>t)return false;
        }
    }
    return new Set(rows).size===rows.length;
}
function solve(seed,t,st){
    const need=bits.map(x=>8-freq(seed,x));
    let classes=[];
    for(let i=0;i<4;i++){
        let pool=[];
        for(let z of triple){
            let x=bits[i]|z;
            if(!degreeOK([...seed,x],t))continue;
            if(t===2 && pairs.some(y=>(x&y)===y && freq(seed,y)>=3))continue;
            pool.push(x);
        }
        if(pool.length<need[i])return false;
        classes.push([i,pool]);
    }
    st.enough++;
    // Enumerate an entire class, including every seed and internal triple bound.
    // At t=2 we require each cross incidence count for this label to be 2 or 3.
    classes.sort((a,b)=>a[1].length-b[1].length);
    const families=[];
    for(const [i,pool] of classes){
        const all=[];
        function grow(a,start){
            if(a.length===need[i]){
                if(t===2 && bits.slice(4).some(y=>{
                    const total=freq(seed,y|bits[i])+freq(a,y);
                    return total<2 || total>3;
                }))return;
                all.push(a.slice());
                return;
            }
            for(let j=start;j<=pool.length-need[i]+a.length;j++){
                const x=pool[j];
                if(!degreeOK([...seed,...a,x],t))continue;
                a.push(x);grow(a,j+1);a.pop();
            }
        }
        grow([],0);
        if(!all.length)return false;
        families.push(all);
    }
    st.full++;
    families.sort((a,b)=>a.length-b.length);
    // Match families via a bit set of outside triples. A chosen triple
    // forbids precisely the four triples in its four-point complement.
    let candidates=families.map(fams=>fams.map(rows=>{
        let lower=0,upper=0,banL=0,banU=0;
        for(let x of rows)for(let j=0;j<triple.length;j++){
            if((x&~15)===triple[j]){
                if(j<32)lower|=1<<j;else upper|=1<<(j-32);
            }
            if(!(x&triple[j])){
                if(j<32)banL|=1<<j;else banU|=1<<(j-32);
            }
        }
        return {lower,upper,banL,banU,weights:bits.slice(4).map(y=>freq(rows,y))};
    }));
    function join(rest,vals){
        const [pool,...tail]=rest;
        for(const f of pool){
            if(vals.some((x,j)=>x<f.weights[j]))continue;
            if(!tail.length){
                if(vals.every((x,j)=>x===f.weights[j]))return true;
                continue;
            }
            const next=[];
            for(const g of tail){
                const available=g.filter(z=>!(z.lower&f.banL)&&!(z.upper&f.banU));
                if(!available.length)break;
                next.push(available);
            }
            if(next.length===tail.length &&
                join(next.sort((a,b)=>a.length-b.length), vals.map((x,j)=>x-f.weights[j])))return true;
        }
        return false;
    }
    return join(candidates,need.slice(4));
}
function attempt(t){
    let st={t,unreduced:0,profiles:0,seeds:0,enough:0,full:0,survivors:0};
    // Derive inside profiles by raw Cartesian tuples. Discard repeated
    // orbits by hashing, with no requirement of canonical generation order.
    const seen=new Set();
    function inside(arr){
        if(arr.length!==7-t){
            const list=internal[Number(arr.length<t)];
            for(let y of list)inside([...arr,y]);
            return;
        }
        if(t===2 && pairs.filter(x=>x<16).some(x=>![1,2].includes(freq(arr,x))))return;
        st.unreduced++;
        const code=Math.min(...renames.map(f=>arr.map(x=>f[x]).sort((a,b)=>a-b).reduce((x,y)=>x*16+y,0)));
        if(seen.has(code))return;
        seen.add(code);st.profiles++;
        // Canonicalize the seven exterior columns by sorting incidence
        // signatures as rows are appended. This includes already used columns.
        function append(rows,sig){
            if(rows.length===arr.length+1){
                st.seeds++;
                if(solve(rows,t,st))st.survivors++;
                return;
            }
            const x=arr[rows.length-1];
            for(let ext of outside[3-size[x]]){
                const next=sig.map((s,i)=>2*s+((ext>>(i+4))&1));
                if(next.some((s,i)=>i>0&&s>next[i-1]))continue;
                const add=x|ext;
                if(!degreeOK([...rows,add],t))continue;
                if(t===2 && pairs.some(p=>(add&p)===p && freq(rows,p)>=3))continue;
                append([...rows,add],next);
            }
        }
        append([15],Array(7).fill(0));
    }
    inside([]);
    console.log(JSON.stringify(st));
    assert.equal(st.survivors,0);
    assert.equal(st.profiles,t===2?5:8);
    assert.ok(st.enough>0);
}
attempt(3);
attempt(2);
