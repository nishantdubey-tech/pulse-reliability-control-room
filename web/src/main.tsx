import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

type Service = { name: string; status: string; events_5m: number; p95_latency_ms: number | null; error_rate: number };
type Event = { id: string; service: string; type: string; severity: string; value: number; region: string; status: string; created_at: string };
const sampleServices: Service[] = [
  ['checkout-api', 'Healthy', 12840, 142, .06], ['identity-service', 'Healthy', 8910, 96, .02],
  ['event-pipeline', 'Degraded', 24200, 318, .72], ['catalog-api', 'Healthy', 15670, 121, .04],
  ['recommendation-engine', 'Healthy', 6340, 188, .11], ['media-edge', 'Healthy', 38600, 83, .01],
].map(([name,status,events_5m,p95_latency_ms,error_rate]) => ({name:String(name),status:String(status),events_5m:Number(events_5m),p95_latency_ms:Number(p95_latency_ms),error_rate:Number(error_rate)}));
const sampleEvents: Event[] = [
  {id:'evt_92df01',service:'event-pipeline',type:'request.latency',severity:'critical',value:318,region:'ap-south-1',status:'demo',created_at:new Date().toISOString()},
  {id:'evt_92df00',service:'checkout-api',type:'queue.backpressure',severity:'warning',value:72,region:'ap-south-1',status:'demo',created_at:new Date(Date.now()-48000).toISOString()},
  {id:'evt_92de99',service:'identity-service',type:'deployment.completed',severity:'info',value:0,region:'ap-south-1',status:'demo',created_at:new Date(Date.now()-120000).toISOString()},
];
const initialApi = import.meta.env.VITE_API_BASE || '';
function App() {
  const [api, setApi] = useState(localStorage.getItem('pulse-api') ?? initialApi);
  const [connected, setConnected] = useState(false), [services, setServices] = useState(sampleServices), [events, setEvents] = useState(sampleEvents), [criticalCount, setCriticalCount] = useState(1);
  const [notice, setNotice] = useState('Demo data is illustrative. Connect a local API for live pipeline data.'), [busy, setBusy] = useState(false);
  const [settings, setSettings] = useState(false), [endpoint, setEndpoint] = useState(api), [token, setToken] = useState('');
  const base = api.replace(/\/$/, '');
  async function load() {
    if (!base) { setConnected(false); return; }
    try {
      const [health, overview, recent] = await Promise.all([fetch(`${base}/readyz`),fetch(`${base}/api/v1/overview`),fetch(`${base}/api/v1/events/recent?limit=12`)]);
      if (!health.ok || !overview.ok || !recent.ok) throw new Error(`API returned ${overview.status}`);
      const o=await overview.json(), r=await recent.json(); setServices(o.services); setEvents(r.items); setCriticalCount(o.critical_events_5m); setConnected(true);
      setNotice(`Live API connected · ${o.events_5m} events in the last 5 minutes · ${o.pending_delivery} awaiting delivery`);
    } catch { setConnected(false); setNotice('API unavailable. Showing sample data; start the local stack with docker compose up --build.'); }
  }
  useEffect(()=>{void load();const t=setInterval(()=>void load(),10000);return()=>clearInterval(t);},[base]);
  const p95=useMemo(()=>Math.max(0,...services.map(s=>s.p95_latency_ms??0)),[services]);
  async function scenario() {
    setBusy(true);
    let resultNotice='Scenario finished.';
    try {
      if (connected) { const r=await fetch(`${base}/api/v1/scenarios/spike`,{method:'POST',headers:token?{Authorization:`Bearer ${token}`}:{}});if(!r.ok)throw new Error(await r.text());const d=await r.json();resultNotice=`${d.accepted} synthetic events queued (${d.batch_id}); no external system received traffic.`; }
      else { setEvents(e=>[{id:`evt_${Math.random().toString(16).slice(2,8)}`,service:'event-pipeline',type:'request.latency',severity:'critical',value:318,region:'ap-south-1',status:'demo',created_at:new Date().toISOString()},...e].slice(0,12)); resultNotice='Demo spike added to the browser preview. Connect the API to publish through Kafka.'; }
      await load();setNotice(resultNotice);
    } catch {setNotice('Scenario request failed. Check the API address and authorization token.');} finally {setBusy(false);}
  }
  async function ingest() {
    setBusy(true); const key=`ui-${crypto.randomUUID()}`;
    try {const r=await fetch(`${base}/api/v1/events`,{method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key,...(token?{Authorization:`Bearer ${token}`}:{})},body:JSON.stringify({service:'checkout-api',event_type:'request.latency',severity:'info',value:142,region:'ap-south-1',labels:{source:'pulse-ui'},idempotency_key:key})});if(!r.ok)throw new Error(await r.text());await load();setNotice(`Event accepted (${r.status}) and written to the durable outbox.`);}
    catch {setNotice(connected?'Event rejected. Review API response, quota, and token.':'Connect the local API to ingest a durable event.');} finally {setBusy(false);}
  }
  function saveSettings(e:React.FormEvent){e.preventDefault();const clean=endpoint.trim().replace(/\/$/,'');localStorage.setItem('pulse-api',clean);setApi(clean);setToken(token.trim());setSettings(false);setNotice(clean?'Checking API connection…':'Disconnected. Showing illustrative demo data.');}
  return <main className="shell">
    <header className="top"><a className="brand" href="#top" aria-label="Pulse home"><span className="brand-icon">P</span><span>PULSE<small>NETWORK RELIABILITY</small></span></a><nav aria-label="Main navigation"><a className="active" href="#overview">Overview</a><a href="#services">Services</a><a href="#events">Event stream</a></nav><div className="top-actions"><span className={`connection ${connected?'online':''}`}><i/> {connected?'LIVE API':'DEMO MODE'}</span><button className="icon-button" onClick={()=>{setEndpoint(api);setSettings(true)}} aria-label="Configure API connection">⚙</button></div></header>
    <section id="overview" className="intro"><div><p className="eyebrow">PLATFORM OPERATIONS <span>·</span> MUMBAI REGION <span className="live-dot"/></p><h1>Network control room</h1><p className="sub">A clear view of service health, event flow and reliability signals.</p></div><div className="actions"><button className="secondary" onClick={ingest} disabled={busy}>＋ Ingest event</button><button className="primary" onClick={scenario} disabled={busy}>↗ {busy?'Working…':'Simulate spike'}</button></div></section>
    <div className="notice" role="status" aria-live="polite"><span>ⓘ</span>{notice}</div>
    <section className="metric-grid" aria-label="Reliability overview"><Metric label="Events · 5 min" value={connected?services.reduce((n,s)=>n+s.events_5m,0).toLocaleString():'106.6k'} detail={connected?'from persisted telemetry':'illustrative traffic volume'} icon="◉"/><Metric label="Peak service P95" value={p95?`${p95} ms`:'—'} detail="service target under 200 ms" icon="◷" alert={p95>200}/><Metric label="Service health" value={`${services.filter(s=>s.status==='Healthy').length} / ${services.length}`} detail="services meeting current checks" icon="⌁"/><Metric label="Critical events" value={String(connected?criticalCount:events.filter(e=>e.severity==='critical').length).padStart(2,'0')} detail="in the last five minutes" icon="△" alert/></section>
    <section id="services" className="panel"><div className="panel-head"><div><p className="eyebrow">SERVICE MAP</p><h2>Platform services</h2></div><span className="muted">{connected?'PostgreSQL · refreshed every 10s':'Illustrative preview'}</span></div><div className="table-wrap"><table><thead><tr><th scope="col">Service</th><th scope="col">State</th><th scope="col">Events · 5m</th><th scope="col">P95 latency</th><th scope="col">Error rate</th></tr></thead><tbody>{services.map(s=><tr key={s.name}><td className="service-name"><span className="service-icon">{s.name.slice(0,1).toUpperCase()}</span>{s.name}</td><td><span className={`pill ${s.status==='Healthy'?'good':'warn'}`}><i/>{s.status}</span></td><td>{s.events_5m.toLocaleString()}</td><td>{s.p95_latency_ms==null?'—':`${s.p95_latency_ms} ms`}</td><td className={s.error_rate>.5?'text-warn':''}>{s.error_rate}%</td></tr>)}</tbody></table></div></section>
    <section id="events" className="panel event-panel"><div className="panel-head"><div><p className="eyebrow">TELEMETRY</p><h2>Recent event stream</h2></div><span className="stream-state"><i/>{connected?'Consumer connected':'Sample events'}</span></div><div className="events">{events.length?events.map(e=><article className="event" key={e.id}><span className={`severity ${e.severity}`}/><div className="event-main"><strong>{e.type.replaceAll('.',' ')}</strong><span>{e.service} · {e.region} · {e.id}</span></div><span className={`tag ${e.severity}`}>{e.severity}</span><time>{new Date(e.created_at).toLocaleTimeString()}</time></article>):<p className="empty">No events recorded yet. Ingest a sample to see the pipeline.</p>}</div></section>
    <footer><span>Pulse · built to make reliability signals easier to act on.</span><span>{base&&<a href={`${base}/api/docs`} target="_blank" rel="noreferrer">API docs</a>}<a href="https://github.com/nishantdubey-tech/pulse-reliability-control-room" target="_blank" rel="noreferrer">Source code ↗</a></span></footer>
    {settings&&<div className="scrim" onKeyDown={e=>e.key==='Escape'&&setSettings(false)} onMouseDown={e=>e.target===e.currentTarget&&setSettings(false)}><form className="dialog" role="dialog" aria-modal="true" aria-labelledby="settings-title" onSubmit={saveSettings}><button type="button" className="close" aria-label="Close settings" onClick={()=>setSettings(false)}>×</button><p className="eyebrow">CONNECTION</p><h2 id="settings-title">Connect your Pulse API</h2><p>Run <code>docker compose up --build</code> and use <code>http://localhost:8000</code>. Your endpoint is saved in this browser. Token stays in memory only.</p><label>API base URL<input type="url" autoFocus placeholder="http://localhost:8000" value={endpoint} onChange={e=>setEndpoint(e.target.value)}/></label><label>Bearer token <span className="muted">(optional)</span><input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} placeholder="Only needed if API auth is enabled"/></label><div className="dialog-actions"><button type="button" className="secondary" onClick={()=>{setEndpoint('');setToken('');localStorage.removeItem('pulse-api');setApi('');setSettings(false)}}>Use demo mode</button><button className="primary">Connect API</button></div></form></div>}
  </main>
}
function Metric({label,value,detail,icon,alert=false}:{label:string;value:string;detail:string;icon:string;alert?:boolean}){return <article className="metric"><div className="metric-top"><span>{label}</span><span className={`metric-icon ${alert?'icon-alert':''}`}>{icon}</span></div><strong>{value}</strong><small>{detail}</small></article>}
createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>);
