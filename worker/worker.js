// Cotações quase em tempo real para elima2024.github.io/acoes-quantfury
const A={IBOV:"^BVSP",SPX:"^GSPC",NDX:"^NDX",MXX:"^MXX",SX5E:"^STOXX50E",USDBRL:"BRL=X",USDJPY:"JPY=X",EURUSD:"EURUSD=X",GOLD:"GC=F",SILVER:"SI=F",WTI:"CL=F",BRENT:"BZ=F",BTC:"BTC-USD"};
const day=(ts,tz)=>new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(ts));
async function one(sym){
  const r=await fetch("https://query1.finance.yahoo.com/v8/finance/chart/"+encodeURIComponent(sym)+"?range=15d&interval=1d",{headers:{"User-Agent":"Mozilla/5.0"}});
  const x=(await r.json()).chart.result[0],m=x.meta,tz=m.exchangeTimezoneName||"UTC",hoje=day(Date.now(),tz);
  const cl=x.indicators.quote[0].close;let c1=null;
  x.timestamp.forEach((t,i)=>{if(cl[i]!=null&&day(t*1000,tz)<hoje)c1=cl[i]});
  const p=m.regularMarketPrice,aberto=day(m.regularMarketTime*1000,tz)===hoje;
  return {atual_pct:aberto&&p&&c1?Math.round((p/c1-1)*10000)/100:null,hora:m.regularMarketTime};
}
let AUTH=null;
async function auth(){
  if(AUTH&&Date.now()-AUTH.t<3600e3)return AUTH;
  const r=await fetch("https://fc.yahoo.com/",{headers:{"User-Agent":"Mozilla/5.0"},redirect:"manual"});
  const ck=(r.headers.get("set-cookie")||"").split(";")[0];
  const c=await (await fetch("https://query1.finance.yahoo.com/v1/test/getcrumb",{headers:{"User-Agent":"Mozilla/5.0",cookie:ck}})).text();
  AUTH={ck,c,t:Date.now()};return AUTH;
}
async function quotes(list){
  const a=await auth();
  const u="https://query1.finance.yahoo.com/v7/finance/quote?fields=regularMarketChangePercent,regularMarketTime&crumb="+encodeURIComponent(a.c)+"&symbols="+encodeURIComponent(list.join(","));
  const r=await fetch(u,{headers:{"User-Agent":"Mozilla/5.0",cookie:a.ck}});
  if(r.status===401){AUTH=null;throw new Error("auth")}
  const res=(await r.json()).quoteResponse.result,out={},now=Date.now();
  for(const q of res){const tz=q.exchangeTimezoneName||"UTC";const hoje=q.regularMarketTime&&day(q.regularMarketTime*1000,tz)===day(now,tz);
    out[q.symbol]=hoje&&q.regularMarketChangePercent!=null?Math.round(q.regularMarketChangePercent*100)/100:null}
  return out;
}
export default {
  async fetch(req,env,ctx){
    const cors={"Access-Control-Allow-Origin":"*","Content-Type":"application/json; charset=utf-8","Cache-Control":"public, max-age=20"};
    const url=new URL(req.url);
    if(url.pathname==="/k"){
      const s=url.searchParams.get("s")||"",i=url.searchParams.get("i")||"5m",r=url.searchParams.get("r")||"5d";
      if(!/^[\w.^=&\-]{1,24}$/.test(s)||!/^(1m|2m|5m|15m|30m|60m|1d|1wk)$/.test(i)||!/^\d{1,2}(d|mo|y)$/.test(r))return new Response(JSON.stringify({erro:"parametros"}),{status:400,headers:cors});
      const ck=new Request("https://cache.local/k?"+s+"|"+i+"|"+r),c0=caches.default,h0=await c0.match(ck);
      if(h0)return new Response(h0.body,{headers:cors});
      try{const y=await fetch("https://query1.finance.yahoo.com/v8/finance/chart/"+encodeURIComponent(s)+"?interval="+i+"&range="+r+"&includePrePost=false",{headers:{"User-Agent":"Mozilla/5.0"}});
        const R=(await y.json()).chart.result[0],q=R.indicators.quote[0],t=R.timestamp||[],o={t:[],o:[],h:[],l:[],c:[],v:[]};
        for(let k=0;k<t.length;k++){const c=q.close[k];if(c==null)continue;o.t.push(t[k]*1000);o.c.push(c);o.o.push(q.open[k]??c);o.h.push(q.high[k]??c);o.l.push(q.low[k]??c);o.v.push(q.volume[k]??0)}
        o.meta={price:R.meta.regularMarketPrice,time:R.meta.regularMarketTime,cur:R.meta.currency,tz:R.meta.exchangeTimezoneName};
        const ttl=i==="1m"?10:i==="1d"||i==="1wk"?120:20,res=new Response(JSON.stringify(o),{headers:{...cors,"Cache-Control":"public, max-age="+ttl}});
        ctx.waitUntil(c0.put(ck,res.clone()));return res}
      catch(e){return new Response(JSON.stringify({erro:"sem dados"}),{status:502,headers:cors})}
    }
    if(url.pathname==="/q"){
      const list=(url.searchParams.get("s")||"").split(",").filter(Boolean).slice(0,150);
      try{return new Response(JSON.stringify(await quotes(list)),{headers:cors})}
      catch(e){try{return new Response(JSON.stringify(await quotes(list)),{headers:cors})}catch(e2){return new Response(JSON.stringify({erro:String(e2)}),{status:502,headers:cors})}}
    }
    const cache=caches.default,key=new Request("https://cache.local/cotacoes");
    let hit=await cache.match(key);
    if(hit)return new Response(hit.body,{headers:cors});
    const out={ativos:{},gerado_em:new Date().toISOString()};
    await Promise.all(Object.entries(A).map(async([k,s])=>{try{out.ativos[k]=await one(s)}catch(e){out.ativos[k]={atual_pct:null,erro:true}}}));
    const res=new Response(JSON.stringify(out),{headers:cors});
    ctx.waitUntil(cache.put(key,res.clone()));
    return res;
  }
};
