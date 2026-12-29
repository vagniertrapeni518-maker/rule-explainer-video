
const PAL={red:'#FF5A5F',orange:'#FF8A3D',yellow:'#FFC93C',green:'#34C77B',teal:'#1FB8B0',blue:'#3D8BFF',purple:'#8B6CF6',pink:'#FF6FA8'};
const C=c=>PAL[c]||c||PAL.blue;
const FONT='"Noto Sans CJK SC","Microsoft YaHei","微软雅黑","PingFang SC","SimHei",sans-serif';
let S, cv, g, W, H, V, img, F;
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const ease=x=>{x=clamp(x);return x<.5?2*x*x:1-Math.pow(-2*x+2,2)/2};
const lerp=(a,b,t)=>a+(b-a)*t;
const back=x=>{x=clamp(x);const c=1.6;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
function mix(hex,w){const n=parseInt(hex.slice(1),16);let r=n>>16,gg=(n>>8)&255,b=n&255;const f=v=>Math.round(w>0?v+(255-v)*w:v*(1+w));return 'rgb('+f(r)+','+f(gg)+','+f(b)+')'}
function rr(x,y,w,h,r,fill,stroke,lw){g.beginPath();g.roundRect(x,y,w,h,Math.min(r,w/2,h/2));if(fill){g.fillStyle=fill;g.fill()}if(stroke){g.strokeStyle=stroke;g.lineWidth=lw||3;g.stroke()}}
function circ(x,y,r,fill,stroke,lw){g.beginPath();g.arc(x,y,Math.max(.1,r),0,Math.PI*2);if(fill){g.fillStyle=fill;g.fill()}if(stroke){g.strokeStyle=stroke;g.lineWidth=lw||3;g.stroke()}}
function font(sz,wt){g.font=(wt||700)+' '+sz+'px '+FONT}
function text(s,x,y,sz,col,al,wt){font(sz,wt);g.fillStyle=col;g.textAlign=al||'left';g.textBaseline='middle';g.fillText(s,x,y)}
function tw(s,sz,wt){font(sz,wt);return g.measureText(s).width}
function wrap(s,sz,mw,wt){font(sz,wt);const out=[];let cur='';for(const ch of s){if(g.measureText(cur+ch).width>mw&&cur){if('，。；、！？）'.includes(ch)){cur+=ch;continue}out.push(cur);cur=ch}else cur+=ch}if(cur)out.push(cur);return out}
function pill(s,x,y,sz,bg,fg){const w=tw(s,sz)+sz*1.1,h=sz*1.7;rr(x-w/2,y-h/2,w,h,h/2,bg);text(s,x,y+sz*.04,sz,fg,'center');return w}
function shadow(on){g.shadowColor=on?'rgba(40,50,90,.18)':'transparent';g.shadowBlur=on?24:0;g.shadowOffsetY=on?8:0}

async function setup(scene,w,h){
  S=scene;W=w;H=h;V=h>w;cv=document.getElementById('c');cv.width=w;cv.height=h;g=cv.getContext('2d');
  if(S.photo){img=new Image();img.src=S.photo;await img.decode()}
  try{await Promise.race([document.fonts.load('700 40px '+FONT),new Promise(r=>setTimeout(r,2000))])}catch(e){}
  F=S.field;F.Z={};F.G={};F.P={};
  F.zones.forEach(z=>F.Z[z.id]=z);F.groups.forEach(x=>F.G[x.id]=x);F.props.forEach(p=>F.P[p.id]=p);
  theme=C(S.meta.theme);
  F.users={};F.lanes={};
  for(const e of S.events)if(e.op==='move'&&F.Z[e.to]){(F.users[e.to]=F.users[e.to]||[]);if(!F.users[e.to].includes(e.who))F.users[e.to].push(e.who)}
  for(const k in F.users){const ms=S.events.filter(e=>e.op==='move'&&e.to===k&&e.who);
    const par=ms.some((a,i)=>ms.some((b,j)=>j>i&&a.who!==b.who&&b.t0<a.t1&&a.t0<b.t1));
    if(par||F.Z[k].kind==='finish'){const gs=F.users[k].map(u=>F.G[u]);F.lanes[k]=[gs.reduce((s,q)=>s+q.X,0)/gs.length,gs.reduce((s,q)=>s+q.Y,0)/gs.length];
      F.users[k].sort((a,b)=>F.G[a].Y-F.G[b].Y||F.G[a].X-F.G[b].X)}
    else if(!(F.Z[k].shape==='line'||F.Z[k].enter))delete F.users[k];else{F.users[k].sort((a,b)=>F.G[a].Y-F.G[b].Y)}}
}
let theme;
function itemCols(p){return (p.colors&&p.colors.length?p.colors:[p.color]).map(C)}
function initState(){
  const st={perf:{},docked:{},g:{},p:{},inv:{},fly:[],hl:[],route:[],sig:[],count:0,tStart:null,tStop:null,cntT:-9,zoneHit:{}};
  for(const x of F.groups){st.g[x.id]={x:x.X,y:x.Y,hx:x.X,hy:x.Y,tag:null,done:false,moving:false,dir:1}}
  for(const p of F.props){
    if(p.role==='item'){const n=p.count||1;const arr=[];for(let i=0;i<n;i++)arr.push(i);st.inv[p.id]={};st.inv[p.id][p.at]=arr;continue}
    if(p.role==='container'||p.role==='tool'){
      const s={holder:null,x:0,y:0};
      if(F.G[p.at]){s.holder=p.at}
      else{const z=F.Z[p.at];const pk=(z.park||[]).find(q=>q[0]===p.id);s.x=z.X+(pk?pk[1]:0);s.y=z.Y+(pk?pk[2]:0)}
      st.p[p.id]=s;
    }
  }
  return st;
}
function propPos(st,id){const s=st.p[id];if(s.holder){const q=st.g[s.holder];return [q.x,q.y]}return [s.x,s.y]}
function locPos(st,id){if(F.Z[id])return [F.Z[id].X,F.Z[id].Y];if(F.G[id])return [st.g[id].x,st.g[id].y];if(st.p[id])return propPos(st,id);
  const p=F.P[id];if(p){if(p.role==='item'){const k=Object.keys(st.inv[id]).find(k=>st.inv[id][k].length)||p.at;return locPos(st,k)}return locPos(st,p.at)}return [F.W/2,F.H/2]}
function held(st,gid){return Object.keys(st.p).filter(k=>st.p[k].holder===gid)}
function gr(st,gid){const G=F.G[gid];let r=G.R;for(const k of held(st,gid))if(F.P[k].shape!=='band')r=Math.max(r,Math.min(9,(F.P[k].size||12)/2)+4);return r}
function dock(st,gid,to,fx,fy){
  const q=st.g[gid];
  if(to==='home'||to===F.G[gid].zone)return [q.hx,q.hy];
  const z=F.Z[to];
  if(z.kind==='point')return [z.X,z.Y];
  const users=(F.users&&F.users[to])||[];const ui=users.indexOf(gid);const spread=(users.length>1&&ui>=0)?(ui-(users.length-1)/2):0;
  if(z.shape==='line'){const ex=F.G[gid].ex||8,ey=F.G[gid].ey||8;const side=F.G[gid].X<z.X?1:-1;
    const x=z.kind==='finish'?z.X+side*(ex+1.5):z.X;const y=clamp(F.G[gid].Y,z.Y-(z.Lr||z.R),z.Y+(z.Lr||z.R));
    return [clamp(x,ex,F.W-ex),clamp(y,ey,F.H-ey)]}
  if(z.enter||z.kind==='finish'){const ex=F.G[gid].ex||8,ey=F.G[gid].ey||8;
    return [clamp(z.X,ex,F.W-ex),clamp(z.Y+spread*Math.min(ey*2.2,F.H/(users.length+0.5)),ey,F.H-ey)]}
  let dx=fx-z.X,dy=fy-z.Y;const d=Math.hypot(dx,dy)||1;dx/=d;dy/=d;
  const G0=gr(st,gid);const m=G0;
  if(z.shape==='rect'){const sg=dx>=0?1:-1;let x2=z.X+sg*(z.R*1.2+G0*1.05);if(x2<m||x2>F.W-m)x2=z.X-sg*(z.R*1.2+G0*1.05);const yo=(F.lanes&&F.lanes[to])?spread*G0*1.8:0;return [clamp(x2,m,F.W-m),clamp(z.Y+yo,m,F.H-m)]}
  if(spread&&F.lanes&&F.lanes[to]){const an=Math.atan2(F.lanes[to][1]-z.Y,F.lanes[to][0]-z.X)+spread*.9;dx=Math.cos(an);dy=Math.sin(an)}
  const off=z.R+G0*.95;let x=z.X+dx*off,y=z.Y+dy*off;
  x=clamp(x,m,F.W-m);y=clamp(y,m,F.H-m);return [x,y]}
function obstaclePts(p){const z=F.Z[p.at];const n=p.count||1;const [cx,cy]=z?[z.X,z.Y]:[F.G[p.at].X,F.G[p.at].Y];const out=[];const sp=p.spread||n*8;
  for(let i=0;i<n;i++){const u=n===1?0:i/(n-1)-.5;
    if(p.arrangement==='hline')out.push([cx+u*sp,cy]);else if(p.arrangement==='vline')out.push([cx,cy+u*sp]);
    else if(n===1)out.push([cx,cy]);else{const a=i*2.4;const r=(z?z.R:10)*.6*Math.sqrt((i+.5)/n);out.push([cx+Math.cos(a)*r,cy+Math.sin(a)*r])}}
  return out}
function pathFor(st,e){
  const q=st.g[e.who];let pts=[[q.x,q.y]];
  for(const v of (e.via||[]).filter(v=>F.Z[v])){const [lx,ly]=pts[pts.length-1];pts.push(dock(st,e.who,v,lx,ly))}
  let [lx,ly]=pts[pts.length-1];const dest=dock(st,e.who,e.to,lx,ly);
  if(e.path==='around'&&F.Z[e.around]){const z=F.Z[e.around];const R=z.R+Math.min(gr(st,e.who)*.8,9);const a0=Math.atan2(ly-z.Y,lx-z.X);for(let i=0;i<=24;i++){const a=a0+i/24*Math.PI*2;pts.push([z.X+Math.cos(a)*R,z.Y+Math.sin(a)*R])}[lx,ly]=pts[pts.length-1];pts.push(dock(st,e.who,e.to,lx,ly));return pts}
  if(e.path==='slalom'){
    let obs=e.obstacles&&F.P[e.obstacles]?obstaclePts(F.P[e.obstacles]):null;
    const dx=dest[0]-lx,dy=dest[1]-ly,d=Math.hypot(dx,dy)||1,nx=-dy/d,ny=dx/d;
    if(obs&&obs.length){obs=[...obs].sort((a,b)=>((a[0]-lx)*dx+(a[1]-ly)*dy)-((b[0]-lx)*dx+(b[1]-ly)*dy));
      obs.forEach((o,i)=>{const s=(i%2?1:-1)*(gr(st,e.who)+3);pts.push([o[0]+nx*s,o[1]+ny*s])})}
    else for(let i=1;i<6;i++){const u=i/6,s=(i%2?1:-1)*6;pts.push([lx+dx*u+nx*s,ly+dy*u+ny*s])}
  }
  pts.push(dest);return pts}
function along(pts,u){let L=0;const seg=[];for(let i=1;i<pts.length;i++){const l=Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]);seg.push(l);L+=l}
  if(L<1e-6)return [pts[0],0];let r=clamp(u)*L;for(let i=0;i<seg.length;i++){if(r<=seg[i]||i===seg.length-1){const k=seg[i]?r/seg[i]:0;const a=pts[i],b=pts[i+1];return [[lerp(a[0],b[0],k),lerp(a[1],b[1],k)],b[0]-a[0]]}r-=seg[i]}}
function moveAlong(q,pts,u,live){const [p,dx]=along(pts,ease(u));q.x=p[0];q.y=p[1];q.moving=live&&u<1;if(Math.abs(dx)>.5)q.dir=dx>0?1:-1}

function transfer(st,e,u,live,src,dst,kind){
  const inv=st.inv[e.item];if(!inv)return 0;inv[src]=inv[src]||[];inv[dst]=inv[dst]||[];
  const n=Math.min(e.count||1,inv[src].length);const take=inv[src].splice(inv[src].length-n,n);
  let landed=0;const a=locPos(st,src),b=locPos(st,dst);
  // 最后一个也在动作结束前落下，计数随之更新
  const span=.88, each=Math.min(.5,1.6/Math.max(n,1)+.15);
  take.forEach((c,i)=>{const s0=n===1?0:(span-each)*i/(n-1);const k=clamp((u-s0)/each);
    if(!live||k>=1){inv[dst].push(c);landed++}
    else if(k<=0){inv[src].push(c)}
    else st.fly.push({item:e.item,c,x:lerp(a[0],b[0],ease(k)),y:lerp(a[1],b[1],ease(k)),h:Math.sin(k*Math.PI)*(kind==='throw'?14:5)})});
  // keep pending ones ordered at the end
  return landed}

function state(t){
  const st=initState();
  for(const e of S.events){
    if(e.t0>t)continue;
    const u=clamp((t-e.t0)/Math.max(1e-3,e.t1-e.t0));const live=t<e.t1;
    const q=st.g[e.who];
    if(!q&&['move','hold','release','pick','drop','throw','done','perform'].includes(e.op))continue;
    if(e.op==='move'&&e.to!=='home'&&!F.Z[e.to])continue;
    if(e.op==='handoff'&&(!st.g[e.from]||!st.g[e.to]))continue;
    switch(e.op){
    case 'move':{const pts=pathFor(st,e);moveAlong(q,pts,u,live);if(live)st.route.push({pts,col:C(F.G[e.who].color),u});break}
    case 'hold':{const s=st.p[e.prop];if(!s)break;if(s.holder===e.who)break;const [x,y]=propPos(st,e.prop);
      if(live){s.holder=null;s.transit=e.who;s.tk=ease(u);s.x=lerp(x,q.x,ease(u));s.y=lerp(y,q.y,ease(u));s.lift=Math.sin(u*Math.PI)}else{s.holder=e.who;s.transit=null;s.lift=0}break}
    case 'release':{const s=st.p[e.prop];if(!s)break;const z=F.Z[e.to];const tx=z?z.X:q.x+gr(st,e.who),ty=z?z.Y:q.y;
      const [x,y]=propPos(st,e.prop);s.holder=null;s.x=lerp(x,tx,ease(u));s.y=lerp(y,ty,ease(u));break}
    case 'pick':{transfer(st,e,u,live,e.from,e.into||e.who,'pick');break}
    case 'drop':case 'throw':{const inv=st.inv[e.item]||{};let src=held(st,e.who).find(k=>inv[k]&&inv[k].length)||e.who;
      const n=transfer(st,e,u,live,src,e.to,e.op);if(e.score){st.count+=n;if(live)st.cntT=t}break}
    case 'handoff':{const a=st.g[e.from],b=st.g[e.to],s=st.p[e.prop];
      const far=Math.hypot(a.x-a.hx,a.y-a.hy)>1;const k1=far?.4:0;
      if(far){const pts=[[a.x,a.y],[a.hx,a.hy]];moveAlong(a,pts,clamp(u/k1),live);if(live&&u<k1)st.route.push({pts,col:C(F.G[e.from].color),u:u/k1})}
      const v=clamp((u-k1)/(1-k1));const ah=[a.hx,a.hy],bh=[b.hx,b.hy];
      if(live){if(v>0){const sx=ease(clamp((v-.35)/.65));const dx=bh[0]-ah[0],dy=bh[1]-ah[1],d=Math.hypot(dx,dy)||1;const nx=-dy/d*Math.sin(sx*Math.PI)*6,ny=dx/d*Math.sin(sx*Math.PI)*6;
          a.x=lerp(ah[0],bh[0],sx)+nx;a.y=lerp(ah[1],bh[1],sx)+ny;b.x=lerp(bh[0],ah[0],sx)-nx;b.y=lerp(bh[1],ah[1],sx)-ny;a.moving=b.moving=sx>0&&sx<1;
          if(s){const f=ease(clamp(v/.45));s.holder=null;s.transit=f<.5?e.from:e.to;s.tk=1;s.x=lerp(a.x,b.x,f);s.y=lerp(a.y,b.y,f);s.lift=Math.sin(clamp(v/.45)*Math.PI)}
          st.hl.push({x:(a.x+b.x)/2,y:(a.y+b.y)/2,r:12,text:(e.prop?'交接'+((F.P[e.prop]||{}).label||''):'交接'),u:v})}}
      else{b.hx=ah[0];b.hy=ah[1];b.x=ah[0];b.y=ah[1];a.hx=bh[0];a.hy=bh[1];a.x=bh[0];a.y=bh[1];if(s){s.holder=e.to;s.transit=null;s.lift=0}}
      break}
    case 'tag':{const ws=e.who==='all'?Object.keys(st.g):Array.isArray(e.who)?e.who:[e.who];for(const w of ws)if(st.g[w]){st.g[w].tag=e.text;st.g[w].tagT=e.t0}break}
    case 'highlight':if(live){const [x,y]=locPos(st,e.target);let r=8;if(F.Z[e.target])r=F.Z[e.target].shape==='line'?8:F.Z[e.target].R;else if(F.G[e.target])r=gr(st,e.target);else if(F.P[e.target]){const p=F.P[e.target];r=p.role==='item'||p.role==='obstacle'?(F.Z[p.at]?F.Z[p.at].R*.8:8):Math.min(9,(p.size||12)/2)+1}st.hl.push({x,y,r,text:e.text,u})}break;
    case 'signal':if(live)st.sig.push({text:e.text,u});break;
    case 'timer':if(e.state==='start'){st.tStart=e.t0;st.tStop=null}else st.tStop=e.t0;break;
    case 'count':st.count+=e.delta||0;st.cntT=e.t0;break;
    case 'done':q.done=true;break;
    case 'follow':break;
    case 'perform':{const n=Math.max(1,e.count||3);
      if(e.score){const k=live?Math.min(n,Math.floor(u/.9*n)):n;st.count+=k;if(live)st.cntT=t}
      if(live){st.perf[e.who]={style:e.style||'jump',n,u,prop:e.prop,item:e.item};
        if(e.text)st.hl.push({x:q.x,y:q.y,r:gr(st,e.who),text:e.text,u})}break}
    }
  }
  return st}

let fx,fy,K;
const X=x=>fx+x*K, Y=y=>fy+y*K, R=r=>r*K;

function layoutRects(){
  if(!V){const fw=1250,fh=fw*F.H/F.W>790?790:fw*F.H/F.W;const k=fh/F.H;return {f:[48,128,F.W*k,fh],p:[48+F.W*k+32,128,W-(48+F.W*k+32)-48,fh]}}
  const fw=W-40,fh=fw*F.H/F.W;return {f:[20,270,fw,fh],p:[32,270+fh+24,W-64,H-270-(270+fh+24)]};
}

function drawItem(p,c,x,y,s){
  const col=itemCols(p)[c%itemCols(p).length];const r=s;
  g.save();g.translate(x,y);
  if(p.shape==='box'){rr(-r*.85,-r*.85,r*1.7,r*1.7,r*.3,col,'#fff',Math.max(1.5,r*.25))}
  else if(p.shape==='oval'){g.rotate((c%5-2)*.3);g.beginPath();g.ellipse(0,0,r*1.15,r*.8,0,0,7);g.fillStyle=col;g.fill();g.strokeStyle='#fff';g.lineWidth=Math.max(1.5,r*.25);g.stroke()}
  else circ(0,0,r,col,'#fff',Math.max(1.5,r*.25));
  g.fillStyle='rgba(255,255,255,.55)';g.beginPath();g.arc(-r*.3,-r*.3,r*.25,0,7);g.fill();
  g.restore();
}
function slot(i,cap,rad,inner){// phyllotaxis
  const u=(i+.5)/Math.max(cap,1);const a=i*2.39996;const lo=inner/rad;const rr_=Math.sqrt(lo*lo+(1-lo*lo)*u)*rad;return [Math.cos(a)*rr_,Math.sin(a)*rr_]}
function capOf(pid,loc){
  F.caps=F.caps||{};const key=pid+'|'+loc;if(F.caps[key]!==undefined)return F.caps[key];
  let n=F.P[pid].at===loc?(F.P[pid].count||1):0;
  for(const e of S.events)if((e.op==='drop'||e.op==='throw')&&e.item===pid&&e.to===loc)n+=e.count||1;
  return F.caps[key]=Math.max(n,1)}
function drawTool(st,id,t){
  const p=F.P[id],s=st.p[id];const [x,y]=propPos(st,id);const col=C(p.color);const cols=itemCols(p);
  const r=R(Math.min(9,(p.size||(p.role==='tool'?7:12))/2))*(1+(s.lift||0)*.15);const cx=X(x),cy=Y(y);
  g.save();
  const pf=Object.values(st.perf).find(x=>x.prop===id);
  if(pf&&(pf.style==='bounce'||pf.style==='shake')){const ph=(pf.u*pf.n)%1;g.translate(pf.style==='shake'?Math.sin(ph*Math.PI*4)*4:0,0)}
  if(p.shape==='band'){const hd=s.holder||s.transit;const G=hd?F.G[hd]:null;const n=G?G.count:5;const pr=R(G?G.pr:3);
    const vert=G&&G.formation==='column';const q=G?st.g[G.id]:null;const L=pr*1.8*Math.max(1,n-1)+pr*3,T=pr*3.0;
    const along=vert?T:L*2;g.globalAlpha=.85;
    if(vert){rr(cx-pr*1.6,cy-L/2,pr*3.2,L,pr*1.6,col,mix(col,-.25),4)}else{const yy=q?cy+pr*.3:cy;rr(cx-L/2,yy-T/2,L,T,T/2,col,mix(col,-.25),4);
      g.strokeStyle=cols[1]||mix(col,.4);g.lineWidth=pr*.35;for(let k=-L/2+pr;k<L/2-pr*.5;k+=pr*1.4){g.beginPath();g.moveTo(cx+k,yy-T*.4);g.lineTo(cx+k+pr*.5,yy+T*.4);g.stroke()}}
    g.restore();return}
  circ(cx+r*.08,cy+r*.14,r*1.02,'rgba(30,40,70,.12)');
  if(p.shape==='drum'){g.fillStyle=mix(col,-.15);rr(cx-r,cy-r*.35,r*2,r*.9,r*.3,mix(col,-.15));g.beginPath();g.ellipse(cx,cy-r*.3,r,r*.6,0,0,7);g.fillStyle=cols[1]||mix(col,.6);g.fill();g.strokeStyle=col;g.lineWidth=r*.14;g.stroke();
    if(pf){const ph=(pf.u*pf.n)%1;circ(cx,cy-r*.3,r*(.2+ph*.7),null,'rgba(255,255,255,'+(1-ph)+')',3)}}
  else if(p.shape==='rope'){const hd=s.holder||s.transit;const G=hd?F.G[hd]:null;const L=R(G?Math.max(G.ex,6):8);
    g.strokeStyle='#8A6A3A';g.lineWidth=7;g.beginPath();g.moveTo(cx-L,cy+R(1.5));g.lineTo(cx+L,cy+R(1.5));g.stroke();circ(cx,cy+R(1.5),R(1.2),col)}
  else if(p.shape==='ring'||p.shape==='circle'){circ(cx,cy,r,col);const n=10;for(let i=0;i<n;i++){g.beginPath();g.moveTo(cx,cy);g.arc(cx,cy,r,i/n*Math.PI*2,(i+.5)/n*Math.PI*2);g.closePath();g.fillStyle=cols[1]||mix(col,.35);g.fill()}
    circ(cx,cy,r*.68,mix(col,.75));circ(cx,cy,r,null,mix(col,-.2),3)}
  else if(p.shape==='oval'){g.beginPath();g.ellipse(cx,cy,r*1.25,r*.8,0,0,7);g.fillStyle=col;g.fill();g.beginPath();g.ellipse(cx,cy,r*.95,r*.52,0,0,7);g.fillStyle=mix(col,.75);g.fill()}
  else if(p.shape==='baton'){g.translate(cx,cy);g.rotate(-.5);rr(-r*.8,-r*.18,r*1.6,r*.36,r*.18,col,'#fff',3);g.setTransform(1,0,0,1,0,0)}
  else if(p.shape==='ball'){circ(cx,cy,r*.7,col,'#fff',3)}
  else if(p.shape==='flag'){drawFlag(cx,cy,r,col)}
  else {rr(cx-r,cy-r*.75,r*2,r*1.5,r*.25,col,mix(col,-.2),3);rr(cx-r*.75,cy-r*.52,r*1.5,r*1.04,r*.15,mix(col,.75))}
  // contents
  for(const pid in st.inv){const arr=st.inv[pid][id];if(!arr||!arr.length)continue;if(pf&&pf.style==='bounce'&&(!pf.item||pf.item===pid)){const ph=(pf.u*pf.n)%1;const hgt=Math.sin(ph*Math.PI)*r*1.6;drawItem(F.P[pid],arr[0],cx,cy-r*.3-hgt,r*.32);continue}const ip=F.P[pid];
    const cap=Math.max(arr.length,5);const n=arr.length;arr.forEach((c,i)=>{const a=i/n*Math.PI*2-Math.PI/2;const d=n===1?0:r*.38;drawItem(ip,c,cx+Math.cos(a)*d,cy+Math.sin(a)*d,r*.2*Math.min(1,5/Math.max(5,n)))})}
  if(pf&&pf.style==='bounce'&&pf.item&&F.P[pf.item]&&!((st.inv[pf.item]||{})[id]||[]).length){const ph=(pf.u*pf.n)%1;drawItem(F.P[pf.item],0,cx,cy-r*.3-Math.sin(ph*Math.PI)*r*1.6,r*.32)}
  g.restore();
}
function drawFlag(x,y,r,col){g.strokeStyle='#34405E';g.lineWidth=4;g.beginPath();g.moveTo(x,y+r*.5);g.lineTo(x,y-r);g.stroke();g.beginPath();g.moveTo(x,y-r);g.lineTo(x+r*.8,y-r*.72);g.lineTo(x,y-r*.45);g.closePath();g.fillStyle=col;g.fill();circ(x,y+r*.5,r*.18,'#34405E')}
function drawObstacle(p,x,y){const col=C(p.color);const r=R(Math.min(8,(p.size||5)/2));const cx=X(x),cy=Y(y);
  switch(p.shape){
  case 'cone':g.beginPath();g.moveTo(cx,cy-r*1.3);g.lineTo(cx+r,cy+r*.7);g.lineTo(cx-r,cy+r*.7);g.closePath();g.fillStyle=col;g.fill();g.fillStyle='#fff';g.fillRect(cx-r*.55,cy-r*.1,r*1.1,r*.3);break;
  case 'pole':circ(cx,cy,r*.6,'rgba(30,40,70,.15)');rr(cx-r*.2,cy-r*1.6,r*.4,r*1.8,r*.2,col,'#fff',2);break;
  case 'box':rr(cx-r,cy-r*.6,r*2,r*1.2,r*.2,col,'#fff',3);break;
  case 'flag':drawFlag(cx,cy,r,col);break;
  case 'pillar':circ(cx,cy+r*.15,r*1.05,'rgba(30,40,70,.18)');circ(cx,cy,r,col,'#fff',3);circ(cx,cy,r*.55,mix(col,.35));break;
  default:circ(cx,cy,r,col,'#fff',3)}
}
function person(x,y,r,col,female,bob,done){
  g.save();g.globalAlpha*=done?.45:1;y-=bob;
  g.fillStyle='rgba(30,40,70,.15)';g.beginPath();g.ellipse(x,y+r*1.25+bob,r*.9,r*.32,0,0,7);g.fill();
  rr(x-r*.85,y-r*.1,r*1.7,r*1.35,r*.6,col,'#fff',Math.max(2,r*.14));
  const hy=y-r*.45;
  if(female){circ(x,hy-r*.62,r*.3,'#3B2F3F');}
  circ(x,hy,r*.62,'#FFD9B8','#fff',Math.max(2,r*.12));
  g.fillStyle='#3B2F3F';g.beginPath();g.arc(x,hy-r*.05,r*.64,Math.PI*1.05,Math.PI*1.95);g.closePath();g.fill();
  if(female){rr(x-r*.7,hy-r*.3,r*.25,r*.6,r*.12,'#3B2F3F');rr(x+r*.45,hy-r*.3,r*.25,r*.6,r*.12,'#3B2F3F')}
  g.fillStyle='#2B2B3A';circ(x-r*.2,hy+r*.12,r*.07,'#2B2B3A');circ(x+r*.2,hy+r*.12,r*.07,'#2B2B3A');
  g.restore()}
function formation(G,holding,hr){const n=G.count;const out=[];
  for(let i=0;i<n;i++){
    if(n===1){out.push(holding?[0,-hr*.2]:[0,0]);continue}
    if(holding){const a=Math.PI/2+i/n*Math.PI*2;out.push([Math.cos(a)*hr,Math.sin(a)*hr*.8])}
    else if(G.formation==='row'){const sp=Math.min(G.pr*1.8,48/n);out.push([(i-(n-1)/2)*sp,0])}
    else if(G.formation==='column'){const sp=Math.min(G.pr*1.8,48/n);out.push([0,(i-(n-1)/2)*sp])}
    else{const a=-Math.PI/2+i/n*Math.PI*2;const d=G.pr*.9+n*.75;out.push([Math.cos(a)*d*1.15,Math.sin(a)*d*.75])}}
  return out}
function zoneShape(z,fill,stroke,lw){const cx=X(z.X),cy=Y(z.Y),r=R(z.R);
  if(z.shape==='rect')rr(cx-r*1.2,cy-r*.85,r*2.4,r*1.7,r*.25,fill,stroke,lw);
  else if(z.shape==='line'){const L=R(z.Lr||z.R);rr(cx-R(1),cy-L,R(2),L*2,R(1),stroke);g.fillStyle='#fff';for(let y=cy-L;y<cy+L-1;y+=R(4))g.fillRect(cx-R(1),y,R(1),Math.min(R(2),cy+L-y))}
  else if(z.shape==='ring'){circ(cx,cy,r,fill,stroke,lw*3)}
  else circ(cx,cy,r,fill,stroke,lw)}
function drawField(st,t,rect){
  const [rx,ry,rw,rh]=rect;K=rw/F.W;fx=rx;fy=ry;
  shadow(true);rr(rx,ry,rw,rh,36,'#F4FBF4');shadow(false);
  g.save();g.beginPath();g.roundRect(rx,ry,rw,rh,36);g.clip();
  g.fillStyle='#EAF6EB';for(let i=0;i<F.W;i+=20)g.fillRect(X(i),Y(0),R(10),rh);
  g.strokeStyle='#FFFFFF';g.lineWidth=5;g.setLineDash([18,14]);rr(rx+26,ry+26,rw-52,rh-52,24,null,'rgba(255,255,255,.95)',5);g.setLineDash([]);
  for(const z of F.zones){const col=C(z.color);
    if(z.kind==='point'){circ(X(z.X),Y(z.Y),R(1.5),col);continue}
    if(z.kind==='start'&&z.fr){const gs=F.groups.filter(q=>q.zone===z.id);const xs=gs.map(q=>q.X),ys=gs.map(q=>q.Y);const mx=z.fx||z.fr,my=z.fy||z.fr;
      const x0=Math.min(...xs)-mx,x1=Math.max(...xs)+mx,y0=Math.min(...ys)-my,y1=Math.max(...ys)+my;
      g.setLineDash([14,10]);rr(X(x0),Y(y0),R(x1-x0),R(y1-y0),R(3),mix(col,.88),col,4);g.setLineDash([]);z._box=[x0,y0,x1,y1];continue}
    if(z.shape==='rect')zoneShape(z,mix(col,.78),col,6);
    else{zoneShape(z,col,mix(col,-.12),6);if(z.shape!=='line'){circ(X(z.X),Y(z.Y),R(z.R*.8),mix(col,.55));circ(X(z.X),Y(z.Y),R(z.R*.9),null,'rgba(255,255,255,.6)',4)}}
  }
  for(const rt of st.route){g.setLineDash([16,12]);g.lineDashOffset=-t*40;g.lineCap='round';g.lineJoin='round';g.strokeStyle=rt.col;g.globalAlpha=.7;g.lineWidth=7;g.beginPath();rt.pts.forEach((p,i)=>i?g.lineTo(X(p[0]),Y(p[1])):g.moveTo(X(p[0]),Y(p[1])));g.stroke();g.setLineDash([]);g.globalAlpha=1;
    const a=rt.pts[rt.pts.length-2],b=rt.pts[rt.pts.length-1];const an=Math.atan2(b[1]-a[1],b[0]-a[0]);g.save();g.translate(X(b[0]),Y(b[1]));g.rotate(an);g.fillStyle=rt.col;g.beginPath();g.moveTo(22,0);g.lineTo(-6,-16);g.lineTo(-6,16);g.closePath();g.fill();g.restore()}
  const obs=F.props.filter(p=>p.role==='obstacle'||p.role==='marker');
  obs.forEach(p=>obstaclePts(p).forEach(([x,y])=>drawObstacle(p,x,y)));
  for(const pid in st.inv){const p=F.P[pid];for(const loc in st.inv[pid]){const z=F.Z[loc];if(!z)continue;const arr=st.inv[pid][loc];if(!arr.length)continue;
    const cap=capOf(pid,loc);const center=obs.find(o=>o.at===loc&&(o.count||1)===1);const inner=center?Math.min(8,(center.size||5)/2)+1.5:0;
    const rad=z.R*(z.shape==='rect'?.7:.68);const s=R(clamp(Math.sqrt(Math.max(1,rad*rad-inner*inner)/cap)*.62,1.1,2.3));
    const gcd=(a,b)=>b?gcd(b,a%b):a;let mu=Math.max(1,Math.floor(cap*.618));while(gcd(mu,cap)!==1)mu++;if(z.shape==='rect'){const cols=Math.ceil(Math.sqrt(cap*1.4)),rows=Math.ceil(cap/cols);const gw=z.R*2.0/cols,gh=z.R*1.35/rows;const gs=R(Math.min(2.3,Math.min(gw,gh)*.36));
    arr.forEach((c,i)=>{const si=F.P[pid].at===loc?(c*mu)%cap:i;drawItem(p,c,X(z.X-z.R+gw*(si%cols+.5)),Y(z.Y-z.R*.675+gh*(Math.floor(si/cols)+.5)),gs)})}
    else arr.forEach((c,i)=>{const si=F.P[pid].at===loc?(c*mu)%cap:i;const [ox,oy]=slot(si,cap,Math.max(rad,inner+2),inner);drawItem(p,c,X(z.X+ox),Y(z.Y+oy),s)})}}
  for(const z of F.zones){if(z.kind==='point'||!z.label)continue;const col=C(z.color);const sz=K*2.8;
    const zz=z.shape==='line'?(z.Lr||z.R):z.R;let lx,ly;if(z._box){const [x0,y0,x1,y1]=z._box;const lw2=tw(z.label,sz)+sz*1.1;
      if(z.queue==='down'||z.queue==='up'){lx=x1>F.W*.6?X(x0)-lw2/2-6:X(x1)+lw2/2+6;ly=Y(z.queue==='down'?y1:y0)+(z.queue==='down'?-sz:sz)}else{lx=X((x0+x1)/2);ly=Y(y0)-sz*.9}}
    else{lx=X(z.X);ly=z.shape==='rect'?Y(z.Y-z.R*.85)-sz*.9:Y(z.Y+zz)}
    const lw3=tw(z.label,sz)+sz*1.1;lx=clamp(lx,rx+lw3/2+4,rx+rw-lw3/2-4);ly=clamp(ly,ry+sz,ry+rh-sz);pill(z.label,lx,ly,sz,mix(col,-.15),'#fff')}
  // groups + tools
  const order=F.groups.slice().sort((a,b)=>st.g[a.id].y-st.g[b.id].y);
  for(const id in st.p)if(!st.p[id].holder&&!st.p[id].transit)drawTool(st,id,t);
  for(const G of order){const q=st.g[G.id];const hs=Object.keys(st.p).filter(k=>(st.p[k].holder||st.p[k].transit)===G.id);const col=C(G.color);
    const pr=R(G.pr||3);
    const hp=hs.map(i=>F.P[i]);const big=hs.find(i=>!['band','rope','baton'].includes(F.P[i].shape)&&(F.P[i].role==='container'||(F.P[i].size||7)>=9));
    const hr=big?Math.max(Math.min(9,(F.P[big].size||12)/2)+G.pr*.6, G.count*G.pr*.36):0;
    if(big&&hr>Math.min(9,(F.P[big].size||12)/2)+G.pr*1.2){g.strokeStyle='rgba(90,70,50,.45)';g.lineWidth=3;for(let i=0;i<G.count;i++){const a=Math.PI/2+i/G.count*Math.PI*2;g.beginPath();g.moveTo(X(q.x),Y(q.y));g.lineTo(X(q.x+Math.cos(a)*hr),Y(q.y+Math.sin(a)*hr*.8));g.stroke()}}const pf=st.perf[G.id];
    const pos=formation(G,!!big,big&&st.p[big].transit?lerp(Math.min(hr,5),hr,st.p[big].tk??1):hr);
    const fem=G.female||0;const isF=i=>fem>0&&Math.floor((i+1)*fem/G.count)>Math.floor(i*fem/G.count);
    const draw=(i)=>{let [ox,oy]=pos[i];let bob=q.moving?Math.abs(Math.sin(t*14+i))*pr*.4:Math.sin(t*3+i)*pr*.05;
      if(pf){const ph=(pf.u*pf.n)%1;const w=Math.sin(ph*Math.PI);if(pf.style==='shake')ox+=Math.sin(pf.u*pf.n*Math.PI*4)*.6;else if(pf.style==='wave')bob=Math.max(0,Math.sin(pf.u*pf.n*Math.PI*2-i*.8))*pr*.8;else if(pf.style==='pull')ox-=w*1.2;else bob=w*pr*(pf.style==='jump'?.9:.4)}
      person(X(q.x+ox),Y(q.y+oy),pr,col,isF(i),bob,q.done)};
    const idx=[...Array(G.count).keys()].sort((a,b)=>pos[a][1]-pos[b][1]);
    const under=hs.filter(i=>F.P[i].shape==='band'),over=hs.filter(i=>F.P[i].shape!=='band');
    under.forEach(i=>drawTool(st,i,t));
    idx.filter(i=>pos[i][1]<0).forEach(draw);
    over.forEach(i=>drawTool(st,i,t));
    idx.filter(i=>pos[i][1]>=0).forEach(draw);
    if(pf&&pf.style==='bounce'&&pf.item&&F.P[pf.item]&&!pf.prop){const ph=(pf.u*pf.n)%1;drawItem(F.P[pf.item],0,X(q.x),Y(q.y-G.pr*1.5-Math.sin(ph*Math.PI)*7),R(2.4))}
    // hand items
    for(const pid in st.inv){const a=st.inv[pid][G.id];if(a&&a.length)a.forEach((c,i)=>drawItem(F.P[pid],c,X(q.x)+pr*1.2+i*pr*.5,Y(q.y)+pr*.5,pr*.5))}
    const top=Math.max(hr?hr-1.6:0,...pos.map(p=>-p[1]+G.pr*1.15))+1.2;
    const inb=hs.some(i=>F.P[i].shape==='band')?G.pr*.2:0;
    const lab=G.label+(q.done?' ✓':'');const sz=K*2.5;
    g.globalAlpha=q.done?.6:1;
    const lw_=tw(lab,sz)+sz*1.1;
        let lx=X(q.x), ly=Math.max(ry+sz,Y(q.y-top-inb)-sz*.3);lx=clamp(lx,rx+lw_/2+4,rx+rw-lw_/2-4);
    // 抱着大道具且左侧有空位时，标签放在侧边，避免压住前后小组
    
    pill(lab,lx,ly,sz,'#26324F','#fff');
    
    if(q.tag&&!q.done){const k=back((t-q.tagT)/.4);g.save();const ts=K*2.0;const tx0=lx+tw(lab,sz)/2+sz*.8;g.translate(tx0+tw(q.tag,ts)+ts>rx+rw-4?lx-tw(lab,sz)/2-sz*.8-tw(q.tag,ts)-ts:tx0,ly);g.scale(k,k);const w=tw(q.tag,ts)+ts;rr(0,-ts*.8,w,ts*1.6,ts*.5,'#FFF3C4','#F0B400',2);text(q.tag,w/2,1,ts,'#8A5A00','center');g.restore()}
    g.globalAlpha=1;
  }
  for(const id in st.p){const s=st.p[id];if(!s.holder&&!s.transit){const p=F.P[id];pill(p.label,X(s.x),Y(s.y)+R(Math.min(9,(p.size||12)/2))+K*2.4,K*2.3,'rgba(255,255,255,.92)',mix(C(p.color),-.35))}}
  for(const f of st.fly){circ(X(f.x),Y(f.y)+R(f.h)*.2,R(1.2),'rgba(0,0,0,.08)');drawItem(F.P[f.item],f.c,X(f.x),Y(f.y-f.h),R(2.3))}
  for(const h of st.hl){const k=back(h.u/.2);const a=clamp((1-h.u)/.12);g.globalAlpha=a;
    g.setLineDash([12,8]);g.lineDashOffset=t*-30;circ(X(h.x),Y(h.y),R(h.r+1.5+Math.sin(t*8)*.5),null,'#FF3D7F',6);g.setLineDash([]);
    if(h.text){const sz=K*2.9;const w=tw(h.text,sz)+sz*1.2;let bx=clamp(X(h.x),rx+w/2+16,rx+rw-w/2-16);let by=Y(h.y-h.r)-sz*1.6;if(by<ry+sz*1.2)by=Y(h.y+h.r)+sz*2.4;by=clamp(by,ry+sz,ry+rh-sz);
      g.save();g.translate(bx,by);g.scale(k,k);shadow(true);rr(-w/2,-sz*.9,w,sz*1.8,sz*.5,'#FF3D7F');shadow(false);text(h.text,0,sz*.05,sz,'#fff','center');g.restore()}
    g.globalAlpha=1}
  if(S.fast&&S.fast.some(f=>t>=f[0]&&t<f[1])){const sz=K*2.8;pill('▶▶ 快进示意',rx+rw-sz*5,ry+rh-sz*2,sz,'rgba(31,42,68,.85)','#fff')}
  for(const s of st.sig){const k=back(s.u/.22);const a=clamp((1-s.u)/.15);g.globalAlpha=a*.25;g.fillStyle='#1F2A44';g.fillRect(rx,ry,rw,rh);g.globalAlpha=a;
    g.save();g.translate(rx+rw/2,ry+rh*.5);g.scale(k,k);g.rotate(-.04);const sz=K*6.2;const w=tw(s.text,sz)+sz*1.4;shadow(true);rr(-w/2,-sz*1.05,w,sz*2.1,sz*1.05,'#1F2A44',theme,8);shadow(false);text(s.text,0,sz*.06,sz,'#fff','center');g.restore();g.globalAlpha=1}
  g.restore();
}

function bg(){g.fillStyle='#FFF8F0';g.fillRect(0,0,W,H);g.globalAlpha=.10;circ(W*.95,H*.05,H*.35,theme);circ(W*.02,H*.98,H*.3,PAL.blue);g.globalAlpha=1}
function fmt(s){const m=Math.floor(s/60),x=Math.floor(s%60),d=Math.floor((s*10)%10);return String(m).padStart(2,'0')+':'+String(x).padStart(2,'0')+'.'+d}
function header(seg,t){
  const m=S.meta;const tt=(m.code?m.code+' · ':'')+m.title;
  if(!V){rr(48,36,tw(tt,46)+56,68,34,theme);text(tt,76,72,46,'#fff');text(m.players||'',48+tw(tt,46)+80,72,32,'#4A5573','left',500);
    text('规则示意',W-48,72,30,'#9AA2B5','right',500)}
  else{rr(32,44,tw(tt,52)+60,80,40,theme);text(tt,62,86,52,'#fff');text(m.players||'',44,168,36,'#4A5573','left',500);text('规则示意',W-36,168,32,'#9AA2B5','right',500);
    const n=S.steps.length;const bw=(W-64-(n-1)*10)/n;for(let i=0;i<n;i++)rr(32+i*(bw+10),218,bw,14,7,i<seg.i?mix(theme,.5):i===seg.i?theme:'#E6E1DA');}
}
function meters(st,t,x,y,w,h){
  const M=S.meter;const has=!!M.counter,tm=!!M.timer;if(!has&&!tm)return y;
  const parts=(has?1:0)+(tm?1:0);const gap=20;const cw=(w-gap*(parts-1))/parts;let cx=x;
  if(has){const c=M.counter;rr(cx,y,cw,h,24,'#fff');text(c.label,cx+28,y+h*.28,h*.19,'#6B7590','left',700);
    const bump=t-st.cntT<.15?1.12:1;text(String(st.count),cx+28,y+h*.66,h*.42*bump,theme);
    const nw=tw(String(st.count),h*.42*bump);text((c.total?'/ '+c.total:'')+(c.unit||''),cx+40+nw,y+h*.7,h*.22,'#34405E','left',700);
    if(c.total){rr(cx+28,y+h-18,cw-56,8,4,'#EEE');rr(cx+28,y+h-18,Math.max(8,(cw-56)*clamp(st.count/c.total)),8,4,theme)}
    cx+=cw+gap}
  if(tm){rr(cx,y,cw,h,24,'#fff');const run=st.tStart!=null&&st.tStop==null;const el=st.tStart==null?0:((st.tStop??t)-st.tStart);
    circ(cx+36,y+h*.28,10,run?PAL.red:st.tStop!=null?PAL.green:'#C5CAD6');
    text(st.tStop!=null?'计时结束':'计时（示意）',cx+56,y+h*.28,h*.19,'#6B7590');text(fmt(el),cx+28,y+h*.66,Math.min(h*.4,(cw-56)/4.2),'#1F2A44')}
  return y+h}
function curStep(seg,t,x,y,w){
  const k=ease((t-seg.t0)/.35);
  g.globalAlpha=k;rr(x,y,w,V?0:0,0);
  const r=34;circ(x+r,y+r,r,theme);text(String(seg.i+1),x+r,y+r+2,36,'#fff','center');
  text(seg.heading||'',x+86,y+r+2,V?46:42,'#1F2A44');
  g.globalAlpha=1;return y+r*2}
function legend(x,y,w,sz){
  const items=[];
  const fem=F.groups.some(q=>q.female>0);
  if(fem){items.push(['m','男队员']);items.push(['f','女队员'])}
  const seenL=new Set();for(const p of F.props){if(!p.label||p.legend===false||seenL.has(p.label))continue;seenL.add(p.label);items.push([p,p.label])}
  let cx=x,cy=y;const hgt=sz*1.9;
  for(const [p,l] of items){const iw=sz*1.8+tw(l,sz,500)+sz;if(cx+iw>x+w){cx=x;cy+=hgt}
    const ix=cx+sz*.6;
    if(p==='m'||p==='f')person(ix,cy-sz*.05,sz*.38,'#8C96B0',p==='f',0,false);
    else if(p.role==='item')drawItem(p,0,ix,cy,sz*.42);
    else {circ(ix,cy,sz*.45,C(p.color),'#fff',3);if(p.role==='container')circ(ix,cy,sz*.25,mix(C(p.color),.7))}
    text(l,cx+sz*1.4,cy,sz,'#4A5573','left',500);cx+=iw}
  return cy+hgt*.6}
function ruleBox(seg,x,y,w,maxH,sz){
  const r=S.rules[seg.rule];if(!r)return y;
  let lines=wrap(r,sz,w-56,500);while(lines.length*sz*1.5+sz*2.6>maxH&&sz>20){sz-=2;lines=wrap(r,sz,w-56,500)}
  const h=lines.length*sz*1.5+sz*2.4;rr(x,y,w,h,22,'#fff');rr(x,y+18,8,h-36,4,theme);
  text('规则原文 '+(seg.rule+1),x+30,y+sz*1.15,sz*.85,theme);
  lines.forEach((l,i)=>text(l,x+30,y+sz*2.3+i*sz*1.5,sz,'#3A4563','left',500));return y+h}
function panel(st,seg,t,rect){
  const [x,y,w,h]=rect;
  if(!V){let cy=y;
    cy=meters(st,t,x,cy,w,150)+30;
    cy=curStep(seg,t,x,cy,w)+24;
    // step list
    const n=S.steps.length;const lh=40;
    cy=ruleBox(seg,x,cy,w,230,28)+26;
    const lh2=Math.min(40,(y+h-130-cy)/n);cy=Math.max(cy,y+h-135-n*lh2);
    if(lh2>24){S.steps.forEach((s,i)=>{const on=i===seg.i,past=i<seg.i;circ(x+18,cy+i*lh2+16,10,on?theme:past?mix(theme,.55):'#DCD6CE');text(s,x+44,cy+i*lh2+17,Math.min(27,lh2-8),on?'#1F2A44':past?'#6B7590':'#A8AEBD','left',on?700:500)});}
    legend(x,y+h-80,w,24);
  }else{let cy=y;cy=meters(st,t,x,cy,w,136)+22;cy=curStep(seg,t,x,cy,w)+18;
    const end=ruleBox(seg,x,cy,w,Math.min(230,y+h-cy-150),32);
    const n=S.steps.length;const ly2=y+h-50-Math.ceil(n/3)*48+20;
    if(ly2>end+20){S.steps.forEach((s,i)=>{const cx2=x+(i%3)*(w/3),cy2=ly2+Math.floor(i/3)*48;const on=i===seg.i,past=i<seg.i;circ(cx2+16,cy2,11,on?theme:past?mix(theme,.55):'#DCD6CE');text(s,cx2+40,cy2+1,28,on?'#1F2A44':past?'#6B7590':'#A8AEBD','left',on?700:500)})}
    legend(x,y+h-10,w,28)}
}
function subtitle(t){
  const s=S.subs.find(s=>t>=s[0]&&t<s[1]);if(!s)return;
  const sz=V?50:48;const maxw=W-120;const lines=wrap(s[2],sz,maxw-80);const lh=sz*1.35;
  const bw=Math.max(...lines.map(l=>tw(l,sz)))+70,bh=lines.length*lh+30;const by=(V?H-170:H-78)-bh/2;
  rr(W/2-bw/2,by,bw,bh,22,'rgba(24,31,52,.86)');lines.forEach((l,i)=>text(l,W/2,by+15+lh*(i+.5)+2,sz,'#fff','center'))}
function photo(x,y,w,h,zoom,r){
  if(!img)return;g.save();shadow(true);rr(x,y,w,h,r,'#ddd');shadow(false);g.beginPath();g.roundRect(x,y,w,h,r);g.clip();
  const s=Math.max(w/img.width,h/img.height)*zoom;const iw=img.width*s,ih=img.height*s;g.drawImage(img,x+(w-iw)/2,y+(h-ih)/2,iw,ih);g.restore();rr(x,y,w,h,r,null,'#fff',8)}
function intro(seg,t){
  const u=t-seg.t0,d=seg.t1-seg.t0;const m=S.meta;g.fillStyle=theme;g.fillRect(0,0,W,H);
  g.globalAlpha=.15;circ(W*.9,H*.1,H*.4,'#fff');circ(W*.05,H*.95,H*.35,'#fff');g.globalAlpha=1;
  const a=ease(u/.6),b=ease((u-.3)/.6),c=ease((u-.7)/.6);
  const ar=img?img.width/img.height:1.5;
  if(!V){const ph=640,pw=Math.min(1000,ph*ar);const px=110,py=170;
    g.globalAlpha=a;photo(px,py+(1-a)*40,pw,pw/ar>ph?ph:pw/ar,1+.06*u/d,32);g.globalAlpha=1;
    const tx=img?px+pw+80:W/2-360;g.globalAlpha=b;
    pill('规则与玩法说明',tx+150,300,34,'rgba(255,255,255,.22)','#fff');
    if(m.code)text(m.code,tx,400,80,'rgba(255,255,255,.75)');
    let sz=120;while(tw(m.title,sz)>W-tx-80)sz-=6;text(m.title,tx+(1-b)*40,520,sz,'#fff');
    g.globalAlpha=c;if(m.players){const pw2=tw(m.players,44)+60;rr(tx,630,pw2,84,42,'#fff');text(m.players,tx+30,674,44,mix(theme,-.2))}
    if(m.total&&m.total<=20){const gp=Math.min(58,(W-tx-100)/m.total);for(let i=0;i<m.total;i++){const f=i>=m.total-(m.female||0);const k=back((u-.9-i*.06)/.3);if(k>0){g.save();g.translate(tx+30+i*gp,800);g.scale(k,k);person(0,0,18,f?PAL.pink:PAL.blue,f,0,false);g.restore()}}}
    g.globalAlpha=1}
  else{const pw=W-120,ph=Math.min(820,pw/ar);
    g.globalAlpha=a;photo(60,220+(1-a)*40,pw,ph,1+.06*u/d,36);const ty=img?220+ph+120:640;g.globalAlpha=b;
    pill('规则与玩法说明',W/2,ty,40,'rgba(255,255,255,.22)','#fff');
    const title=(m.code?m.code+' · ':'')+m.title;let sz=110;while(tw(title,sz)>W-100)sz-=6;text(title,W/2,ty+150+(1-b)*30,sz,'#fff','center');
    g.globalAlpha=c;if(m.players)pill(m.players,W/2,ty+300,48,'#fff',mix(theme,-.2));
    if(m.total&&m.total<=20){const gap=Math.min(80,(W-120)/m.total);for(let i=0;i<m.total;i++){const f=i>=m.total-(m.female||0);const k=back((u-.9-i*.06)/.3);if(k>0){g.save();g.translate(W/2+(i-(m.total-1)/2)*gap,ty+450);g.scale(k,k);person(0,0,22,f?PAL.pink:PAL.blue,f,0,false);g.restore()}}}
    g.globalAlpha=1}
}
function trophy(x,y,s){g.save();g.translate(x,y);g.fillStyle='#FFC93C';g.strokeStyle='#FFC93C';g.lineWidth=s*.12;circ(-s*.55,-s*.35,s*.3,null,'#FFC93C',s*.12);circ(s*.55,-s*.35,s*.3,null,'#FFC93C',s*.12);
  g.beginPath();g.moveTo(-s*.6,-s*.75);g.lineTo(s*.6,-s*.75);g.quadraticCurveTo(s*.6,s*.3,0,s*.35);g.quadraticCurveTo(-s*.6,s*.3,-s*.6,-s*.75);g.fill();rr(-s*.1,s*.3,s*.2,s*.35,2,'#FFC93C');rr(-s*.4,s*.62,s*.8,s*.2,s*.06,'#E8A91C');g.restore()}
function outro(seg,t){
  const u=t-seg.t0;const o=S.outro;bg();
  const a=back(u/.5);const cw=V?W-120:1400,cx=W/2;
  const top=V?360:70;
  g.save();g.translate(cx,top+90);g.scale(a,a);circ(0,0,110,mix(theme,.85));trophy(0,0,90);g.restore();
  let y=top+270;g.globalAlpha=ease((u-.2)/.4);text((S.meta.title||'')+' · 排名规则',cx,y,V?42:38,'#6B7590','center');
  const sz=V?64:66;let lines=wrap(o.ranking,sz,cw-80);if(lines.length>1){const per=tw(o.ranking,sz)/lines.length;lines=wrap(o.ranking,sz,per+sz)}y+=V?130:110;
  const bh=lines.length*sz*1.4+70;shadow(true);rr(cx-cw/2,y-60,cw,bh,36,theme);shadow(false);
  lines.forEach((l,i)=>text(l,cx,y-60+35+sz*.7+i*sz*1.4,sz,'#fff','center'));y+=bh-20;g.globalAlpha=1;
  const pts=(o.points||[]).slice(0,3);
  pts.forEach((p,i)=>{const k=ease((u-.6-i*.3)/.4);g.globalAlpha=k;const yy=y+50+i*(V?130:100);const pw=V?cw:1100;rr(cx-pw/2,yy-44+(1-k)*20,pw,88,44,'#fff');circ(cx-pw/2+50,yy+(1-k)*20,24,PAL.green);
    g.strokeStyle='#fff';g.lineWidth=6;g.lineCap='round';g.beginPath();g.moveTo(cx-pw/2+39,yy+(1-k)*20);g.lineTo(cx-pw/2+47,yy+8+(1-k)*20);g.lineTo(cx-pw/2+62,yy-8+(1-k)*20);g.stroke();
    let ps=V?40:38;while(tw(p,ps)>pw-130)ps-=2;text(p,cx-pw/2+96,yy+2+(1-k)*20,ps,'#2E3855');g.globalAlpha=1});
}
function frame(t){
  const seg=S.segs.find(s=>t>=s.t0&&t<s.t1)||S.segs[S.segs.length-1];
  g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;g.setLineDash([]);shadow(false);
  if(seg.kind==='intro')intro(seg,t);
  else if(seg.kind==='outro')outro(seg,t);
  else{bg();const st=state(t);header(seg,t);const L=layoutRects();drawField(st,t,L.f);panel(st,seg,t,L.p)}
  subtitle(t);
  // crossfade flash at section boundaries
  const fi=S.segs[1]?S.segs[1].t0:0,fo=S.segs[S.segs.length-1].t0;
  for(const b of [fi,fo]){const d=Math.abs(t-b);if(d<.2){g.globalAlpha=1-d/.2;g.fillStyle='#FFF8F0';g.fillRect(0,0,W,H);g.globalAlpha=1}}
}
window.setup=setup;window.frame=frame;
window.shot=(t,type)=> (frame(t),cv.toDataURL(type||'image/jpeg',.93).split(',')[1]);
