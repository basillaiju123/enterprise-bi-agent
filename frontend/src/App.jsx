import React,{useEffect,useRef,useState} from 'react';
import {currentAccessToken,readAuthSession,saveAuthSession,supabaseAuth} from './supabaseAuth';
import {Activity,ArrowDownToLine,Check,CheckCircle2,ChevronDown,Code2,Database,History,Home,LayoutDashboard,LockKeyhole,Menu,MessageSquare,Plus,Send,ShieldCheck,Sparkles,Table2,Terminal,Workflow,X,AlertTriangle,RefreshCw,Bot,Bell,UserCircle,BarChart3,FileText,Network,Clock3} from 'lucide-react';
const API=(import.meta.env.VITE_API_BASE_URL||'https://enterprise-bi-agent.onrender.com').replace(/\/$/,'');
const SUGGESTIONS=['How many customers are from India?','Show the top 5 customers by order count','What is the average order value for completed orders?','Which products are available in the warehouse?'];
const rowsOf=(data)=>Array.isArray(data)?data.map(r=>Array.isArray(r)?r:(r&&typeof r==='object'?Object.values(r):[r])):[];
const cell=(v)=>v==null?'—':typeof v==='object'?JSON.stringify(v):String(v);

function Orka3D({mood='idle',small=false,onClick,className=''}) {
 const host=useRef(null);
 const onPointerMove=e=>{
  if(!host.current||small)return;
  const r=host.current.getBoundingClientRect();
  const x=(e.clientX-r.left)/r.width-.5;
  const y=(e.clientY-r.top)/r.height-.5;
  host.current.style.setProperty('--orka-tilt-x',(-y*9).toFixed(2)+'deg');
  host.current.style.setProperty('--orka-tilt-y',(x*12).toFixed(2)+'deg');
 };
 const reset=()=>{if(host.current){host.current.style.setProperty('--orka-tilt-x','0deg');host.current.style.setProperty('--orka-tilt-y','0deg');}};
 return <div ref={host} className={'orka-scene orka-image-scene '+(small?'orka-scene-small ':'')+(mood==='think'?'orka-image-think ':mood==='listen'?'orka-image-listen ':'')+className}
   role={onClick?'button':'img'} tabIndex={onClick?0:undefined} aria-label="Orka interactive orca mascot"
   onPointerMove={onPointerMove} onPointerLeave={reset}
   onClick={onClick} onKeyDown={e=>{if(onClick&&(e.key==='Enter'||e.key===' ')){e.preventDefault();onClick();}}}>
   <img src="/images/orka-mascot.png" alt="Orka.ai friendly 3D orca mascot" draggable="false"/>
 </div>;
}
function Robot({mood='idle',small=false,onClick,className=''}) {return <Orka3D mood={mood} small={small} onClick={onClick} className={className}/>;}
function OrcaWidget({thinking,listening,resultReady,onOpenChat}) {
 const [bubble,setBubble]=useState(true);
 const [position,setPosition]=useState(null);
 const drag=useRef(null);
 useEffect(()=>{
  setBubble(true);
  const timer=setTimeout(()=>setBubble(false),5000);
  return ()=>clearTimeout(timer);
 },[thinking,listening,resultReady]);
 const onPointerDown=e=>{
  if(e.button!==0)return;
  const rect=e.currentTarget.getBoundingClientRect();
  drag.current={pointerId:e.pointerId,startX:e.clientX,startY:e.clientY,left:rect.left,top:rect.top,moved:false};
  e.currentTarget.setPointerCapture(e.pointerId);
 };
 const onPointerMove=e=>{
  if(!drag.current||drag.current.pointerId!==e.pointerId)return;
  const dx=e.clientX-drag.current.startX,dy=e.clientY-drag.current.startY;
  if(Math.abs(dx)+Math.abs(dy)>4)drag.current.moved=true;
  if(drag.current.moved){
   const width=84,height=84;
   setPosition({left:Math.max(0,Math.min(window.innerWidth-width,drag.current.left+dx)),top:Math.max(0,Math.min(window.innerHeight-height,drag.current.top+dy))});
  }
 };
 const onPointerUp=e=>{
  if(drag.current?.pointerId===e.pointerId)drag.current=null;
 };
 const style=position?{left:position.left,top:position.top,right:'auto',bottom:'auto'}:undefined;
 return <div className={'orca-widget '+(thinking?'thinking ':'')+(listening?'listening ':'')+(bubble?'show-bubble':'')} style={style}>
  <div className="orca-bubble">{thinking?'Thinking... analyzing your data':resultReady?'Here’s what I found!':listening?'I’m listening.':'Welcome back! How can I help you today?'}</div>
  <div className="orca-float"><button className="orca-tilt" type="button" aria-label="Drag Orka assistant or click to open chat" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp} onClick={()=>{if(drag.current?.moved)return;setBubble(v=>!v);onOpenChat?.();}}><Orka3D mood={thinking?'think':listening?'listen':'idle'} small/><span className="orca-shadow"/></button></div>
 </div>;
}

function Result({data,onCsv}){const rows=rowsOf(data.result);const singleValue=rows.length===1&&rows[0].length===1?rows[0][0]:null;return <div className="result-card"><div className="result-head"><div className="bot-avatar"><Bot size={17}/></div><div><b>orka.ai</b><small>ANALYSIS COMPLETE</small></div><span className="done"><CheckCircle2 size={12}/> Returned</span></div>{data.error&&<p className="warn"><AlertTriangle size={14}/>{data.error}</p>}{data.sql&&<details open className="sql"><summary><span><Terminal size={14}/> Generated SQL</span><ChevronDown size={14}/></summary><pre>{data.sql}</pre></details>}<div className="table-head"><div><b><Table2 size={15}/> Query results</b><small>{rows.length} rows returned</small></div>{rows.length>0&&<button onClick={()=>onCsv(data)}><ArrowDownToLine size={13}/> CSV</button>}</div>{singleValue!==null&&<div className="answer-highlight"><span>Result</span><strong>{cell(singleValue)}</strong><small>Returned by your data query</small></div>}{rows.length?<div className="table-scroll"><table><thead><tr>{rows[0].map((_,i)=><th key={i}>Column {i+1}</th>)}</tr></thead><tbody>{rows.slice(0,100).map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{cell(v)}</td>)}</tr>)}</tbody></table></div>:<div className="empty">No rows returned.</div>}<div className="result-meta"><span><CheckCircle2 size={12}/> Workflow finished</span><span>{data.retries||0} retries</span><span>{data.cache_hit?'Cache hit':'Fresh query'}</span></div></div>}

export default function App(){
 const [q,setQ]=useState(''),[messages,setMessages]=useState([]),[busy,setBusy]=useState(false),[listening,setListening]=useState(false),[health,setHealth]=useState('checking'),[pending,setPending]=useState(null),[toast,setToast]=useState(''),[menu,setMenu]=useState(false);
 const [session,setSession]=useState(()=>readAuthSession()),[authEmail,setAuthEmail]=useState(''),[authPassword,setAuthPassword]=useState(''),[authBusy,setAuthBusy]=useState(false),[authError,setAuthError]=useState(''),[authMode,setAuthMode]=useState('login');
 const input=useRef(null),bottom=useRef(null);
 useEffect(()=>{fetch(API+'/health').then(r=>{if(!r.ok)throw Error();setHealth('online')}).catch(()=>setHealth('offline'))},[]);
 useEffect(()=>{let active=true;currentAccessToken().then(token=>{if(active&&!token&&session)setSession(null)});return()=>{active=false}},[]);
 async function authenticate(e){e.preventDefault();setAuthBusy(true);setAuthError('');try{const data=authMode==='login'?await supabaseAuth('token?grant_type=password',{email:authEmail,password:authPassword}):await supabaseAuth('signup',{email:authEmail,password:authPassword});if(!data.access_token){setAuthError('Check your email to confirm your account, then sign in.');return}data.expires_at=Date.now()/1000+(data.expires_in||3600);saveAuthSession(data);setSession(data);setAuthPassword('')}catch(err){setAuthError(err.message)}finally{setAuthBusy(false)}}
 function signOut(){saveAuthSession(null);setSession(null);setMessages([]);setPending(null)}
 useEffect(()=>{bottom.current&&bottom.current.scrollIntoView({behavior:'smooth'})},[messages,busy,pending]);
 useEffect(()=>{if(toast){const t=setTimeout(()=>setToast(''),3500);return()=>clearTimeout(t)}},[toast]);
 async function ask(text){const question=(text||q).trim();if(!question||busy)return;const id=Date.now();setQ('');setBusy(true);setMessages(m=>m.concat([{id,question,answer:null}]));try{const token=await currentAccessToken();if(!token)throw Error('Your session expired. Please sign in again.');const r=await fetch(API+'/query',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({question})});const d=await r.json();if(!r.ok)throw Error(d.detail||'API request failed');setMessages(m=>m.map(x=>x.id===id?{...x,answer:d}:x));if(d.approval_required)setPending({threadId:d.thread_id,question,sql:d.sql});if(d.error)setToast(d.error)}catch(e){setMessages(m=>m.map(x=>x.id===id?{...x,error:e.message}:x));setToast(e.message)}finally{setBusy(false)}}
 async function approve(yes){if(!pending)return;setBusy(true);try{const u=new URL(API+'/approve');u.searchParams.set('thread_id',pending.threadId);const token=await currentAccessToken();if(!token)throw Error('Your session expired. Please sign in again.');const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({approved:yes})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Approval failed');setMessages(m=>m.map(x=>x.question===pending.question&&x.answer?.thread_id===pending.threadId?{...x,answer:{...x.answer,...d,approval_required:false}}:x));setPending(null);setToast(yes?'Approved. Query resumed.':'Query rejected.')}catch(e){setToast(e.message)}finally{setBusy(false)}}
 function csv(data){const rr=rowsOf(data.result);const txt=rr.map(r=>r.map(v=>'"'+cell(v).replaceAll('"','""')+'"').join(',')).join('\\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/csv'}));a.download='enterprise-bi-results.csv';a.click();URL.revokeObjectURL(a.href)}
 function reset(){setMessages([]);setPending(null);setQ('');input.current?.focus()}
 const actions=[{label:'Analyze Revenue',sub:'Get instant insights',icon:<BarChart3/>,question:'Show total revenue by month.'},{label:'Write SQL',sub:'Generate & validate SQL',icon:<Database/>,question:'Show me a SQL query for the top 10 customers by revenue.'},{label:'Build Workflow',sub:'Create AI workflows',icon:<Network/>,question:'Explain the agent workflow used to answer a business analytics question.'},{label:'Get Insights',sub:'Discover data patterns',icon:<Sparkles/>,question:'Give me useful insights from the available business data.'}];
 if(!session?.access_token)return <div style={{minHeight:'100vh',display:'grid',placeItems:'center',padding:24,background:'#07111f',color:'#eef5ff',fontFamily:'Inter,system-ui,sans-serif'}}><form onSubmit={authenticate} style={{width:'min(420px,100%)',padding:32,border:'1px solid #26384f',borderRadius:20,background:'#101d2d',display:'grid',gap:16}}><div style={{fontSize:26,fontWeight:800}}>orka.ai</div><h1 style={{fontSize:22,margin:0}}>{authMode==='login'?'Sign in':'Create your account'}</h1><p style={{margin:0,color:'#a9b9ca'}}>Sign in with your Orka.ai workspace account.</p><label style={{display:'grid',gap:7}}>Email<input required type="email" autoComplete="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} style={{padding:12,borderRadius:9,border:'1px solid #40536b',background:'#07111f',color:'white'}}/></label><label style={{display:'grid',gap:7}}>Password<input required type="password" minLength={8} autoComplete={authMode==='login'?'current-password':'new-password'} value={authPassword} onChange={e=>setAuthPassword(e.target.value)} style={{padding:12,borderRadius:9,border:'1px solid #40536b',background:'#07111f',color:'white'}}/></label>{authError&&<p role="alert" style={{color:'#ff9c9c',margin:0}}>{authError}</p>}<button disabled={authBusy} type="submit" style={{padding:13,border:0,borderRadius:9,background:'#3b82f6',color:'white',fontWeight:700,cursor:'pointer'}}>{authBusy?'Please wait…':authMode==='login'?'Sign in':'Sign up'}</button><button type="button" onClick={()=>{setAuthMode(authMode==='login'?'signup':'login');setAuthError('')}} style={{border:0,background:'transparent',color:'#9fc5ff',cursor:'pointer'}}>{authMode==='login'?'Need an account? Sign up':'Already registered? Sign in'}</button></form></div>;
 return <div className="hero-shell">
  <aside className={'hero-sidebar '+(menu?'open':'')}><div className="hero-brand"><div className="hero-brand-mark"><Robot small/></div><b>orka.ai</b><button className="close-menu" onClick={()=>setMenu(false)}><X/></button></div><nav><button className="selected"><MessageSquare/> Chat</button><button onClick={()=>setToast('Agent orchestration is powered by LangGraph.')}><Network/> Agents</button><button onClick={()=>setToast('Workflow orchestration is managed by LangGraph.')}><Workflow/> Workflows</button><button onClick={()=>setToast('Your analytics warehouse is powered by DuckDB.')}><Database/> Datasets</button><button onClick={()=>setToast('Ask orka.ai to generate an analytics report.')}><FileText/> Reports</button><button onClick={()=>setToast('Ask orka.ai to discover business insights.')}><Sparkles/> Insights</button></nav><div className="hero-profile"><span>BL</span><b>{session.user?.email||"Signed in"}</b><button onClick={signOut} title="Sign out" style={{marginLeft:"auto",background:"transparent",border:0,color:"inherit",cursor:"pointer"}}>Sign out</button></div></aside>
  {menu&&<button className="hero-scrim" onClick={()=>setMenu(false)}/>}
  <main className="hero-main"><header className="hero-top"><button className="hamb" onClick={()=>setMenu(true)}><Menu/></button><span className="top-spacer"/><button aria-label="Notifications"><Bell/></button><button aria-label="Profile"><UserCircle/></button></header>
   <section className="hero-content">
    <div className="hero-banner"><div className="hero-wave wave-one"/><div className="hero-wave wave-two"/><div className="hero-copy"><div className="hero-mascot"><Robot mood={busy?'think':listening?'listen':'idle'} className={!messages.length&&!busy?'orka-welcome-greeting':''} onClick={()=>input.current?.focus()}/></div><div className="hero-message"><h1>Hi Basil, I’m Orka<br/>Your Enterprise BI Assistant <span>👋</span></h1><p>Ask questions, analyze data, generate reports,<br/>or let me run end-to-end analytics for you.</p><div className="hero-api"><i className={'dot '+health}/>{health==='online'?'Connected and ready':health==='checking'?'Connecting to your API':'API connection unavailable'}</div></div></div>
     <form className="hero-search" onSubmit={e=>{e.preventDefault();ask()}}><Sparkles/><input ref={input} value={q} onChange={e=>setQ(e.target.value)} onFocus={()=>setListening(true)} onBlur={()=>setListening(false)} placeholder="Ask orka.ai anything about your data..." disabled={busy||!!pending}/><button type="submit" disabled={!q.trim()||busy||!!pending}><Send/></button></form>
     <div className="hero-actions">{actions.map(a=><button key={a.label} onClick={()=>ask(a.question)}><span>{a.icon}</span>{a.label}</button>)}</div>
    </div>
    {messages.length>0&&<section className="conversation"><div className="conversation-head"><div><span className="conversation-icon"><MessageSquare/></span><div><b>Conversation</b><small>Your analytics workspace</small></div></div><button onClick={reset}><Plus size={14}/> New chat</button></div>{messages.map(m=><article className="conversation-message" key={m.id}><div className="conversation-question"><span>BL</span><div><small>YOU · {new Date(m.id).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}</small><p>{m.question}</p></div></div>{m.error?<div className="warn"><AlertTriangle/>{m.error}</div>:m.answer?<Result data={m.answer} onCsv={csv}/>:<div className="conversation-thinking"><Robot small mood="think"/><div><b>orka.ai is thinking...</b><small>Retrieving context · Generating SQL · Validating query</small><div className="bars"><i/><i/><i/></div></div></div>}</article>)}
     {pending&&<div className="approval"><div><LockKeyhole/><div><b>Human approval required</b><small>This query is paused before execution.</small></div><span>PENDING</span></div><pre>{pending.sql||'SQL preview unavailable'}</pre><footer><button onClick={()=>approve(false)} disabled={busy}>Reject</button><button onClick={()=>approve(true)} disabled={busy}><Check size={14}/> Approve & run</button></footer></div>}
     {busy&&<div className="conversation-running"><i/> Agent workflow running <span>● ● ● ●</span></div>}<div ref={bottom}/></section>}
    <footer className="hero-footer"><span>© 2026 orka.ai</span><span><i className={'dot '+health}/> Secure, API-powered analytics</span></footer>
   </section>
  </main>
  <OrcaWidget thinking={busy} listening={listening} resultReady={!busy&&!!messages[messages.length-1]?.answer} onOpenChat={()=>input.current?.focus()}/>
  {toast&&<div className="toast"><CheckCircle2 size={16}/>{toast}<button onClick={()=>setToast('')}><X size={14}/></button></div>}
 </div>;
}
