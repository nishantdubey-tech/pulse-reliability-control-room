const services = [
  {name:'checkout-api',glyph:'↗',status:'Healthy',rps:'8,402',latency:84,error:'0.08%'},
  {name:'identity-service',glyph:'◈',status:'Healthy',rps:'5,218',latency:62,error:'0.02%'},
  {name:'event-pipeline',glyph:'⌁',status:'Degraded',rps:'4,891',latency:186,error:'0.42%'},
  {name:'catalog-api',glyph:'▦',status:'Healthy',rps:'3,764',latency:71,error:'0.05%'},
  {name:'recommendation-engine',glyph:'✳',status:'Healthy',rps:'1,945',latency:112,error:'0.11%'},
  {name:'media-edge',glyph:'◉',status:'Healthy',rps:'671',latency:39,error:'0.01%'}
];
const events = [
  {type:'warning',title:'Consumer lag above threshold',detail:'event-pipeline · partition 12 · 2,841 messages behind',time:'12s ago'},
  {type:'success',title:'Autoscaling group expanded',detail:'checkout-api · 4 → 6 instances · ap-south-1a',time:'38s ago'},
  {type:'success',title:'Deployment completed',detail:'identity-service · v2.18.4 · 0 downtime',time:'2m ago'},
  {type:'warning',title:'Latency threshold approaching',detail:'recommendation-engine · p95 at 186ms (target 200ms)',time:'3m ago'},
  {type:'success',title:'Circuit breaker recovered',detail:'catalog-api → inventory-service · closed after 30s',time:'5m ago'}
];
const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];
function renderServices(){ $('#serviceRows').innerHTML=services.map(s=>`<tr><td><span class="service-name"><span class="service-icon">${s.glyph}</span>${s.name}</span></td><td><span class="health-pill ${s.status==='Degraded'?'warn':''}">${s.status}</span></td><td>${s.rps}</td><td class="latency-cell">${s.latency} ms</td><td>${s.error}</td><td class="row-arrow">›</td></tr>`).join(''); }
function renderEvents(target=$('#eventList'), limit=5){target.innerHTML=events.slice(0,limit).map(e=>`<div class="event-item"><i class="event-glyph ${e.type==='warning'?'warning':e.type==='error'?'error':''}"></i><div class="event-text"><strong>${e.title}</strong><small>${e.detail}</small></div><time class="event-time">${e.time}</time></div>`).join('');}
renderServices();renderEvents();
let toastTimer;
function toast(message){const el=$('#toast');el.textContent=message;el.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('show'),3000);}
function addEvent(event){events.unshift({...event,time:'just now'});renderEvents();}
$('#simulateBtn').addEventListener('click',()=>{
  const incident=Math.random()>.45;
  const factor=incident?1.35:1.16;
  const current=Number($('#rps').textContent.replaceAll(',',''));
  $('#rps').textContent=Math.round(current*factor).toLocaleString('en-US');
  $('#chartRps').textContent=(Math.round(current*factor/100)/10).toFixed(1)+'k';
  $('#latency').textContent=incident?'214':'96';$('#chartLatency').textContent=(incident?'214':'96')+' ms';
  $('#errorRate').textContent=incident?'0.86':'0.14';
  $('#eventsProcessed').textContent=incident?'1.48':'1.44';
  if(incident){const pipeline=services.find(s=>s.name==='event-pipeline');pipeline.status='Degraded';pipeline.latency=214;pipeline.error='0.86%';pipeline.rps='6,201';renderServices();addEvent({type:'error',title:'Latency SLO breached',detail:'event-pipeline · p95 at 214ms · anomaly detector triggered',time:'just now'});$('.system-banner strong').textContent='Elevated latency detected';$('.system-banner small').textContent='event-pipeline is above its 200ms latency SLO. Mitigation is in progress.';$('.system-banner').style.borderColor='#604a2a';$('.banner-check').textContent='!';$('.banner-check').style.color='#efc578';$('.banner-check').style.background='#3b301c';toast('Spike simulated · SLO breach detected');}
  else{addEvent({type:'warning',title:'Traffic spike absorbed',detail:'checkout-api · autoscaler added 2 instances · no SLO impact',time:'just now'});toast('Spike simulated · autoscaler responded');}
});
$('#bannerDismiss').addEventListener('click',()=>$('.system-banner').classList.add('hidden'));
$$('.segmented button').forEach(button=>button.addEventListener('click',()=>{$$('.segmented button').forEach(b=>b.classList.remove('selected'));button.classList.add('selected');toast(`Showing traffic for ${button.dataset.range}`);}));
const ingest=$('#ingestDialog');$('#ingestBtn').addEventListener('click',()=>ingest.showModal());
$('#sampleEvent').addEventListener('click',()=>{$('#payloadPreview').textContent=JSON.stringify({event_id:'evt_demo_7f31',idempotency_key:'idem_demo_a19c',timestamp:new Date().toISOString(),labels:{source:'pulse-demo',region:'ap-south-1'}});});
$('#eventForm').addEventListener('submit',ev=>{if(ev.submitter?.id==='sampleEvent')return;ev.preventDefault();const form=new FormData(ev.currentTarget);const service=form.get('service');const type=form.get('type');const severity=form.get('severity');const serviceData=services.find(s=>s.name===service);const now=Date.now();const last=Number(sessionStorage.getItem('pulse-last-event')||0);if(now-last<900){ingest.close();toast('429 rate limited · retry in 1 second');return;}const idempotency=`idem_${service}_${type}`;if(sessionStorage.getItem(idempotency)){ingest.close();toast('409 duplicate · idempotency key already processed');return;}sessionStorage.setItem(idempotency,'1');sessionStorage.setItem('pulse-last-event',String(now));addEvent({type:severity==='critical'?'error':severity==='warning'?'warning':'success',title:`${type} ingested`,detail:`${service} · ${severity} · event id evt_${Math.random().toString(16).slice(2,8)}`,time:'just now'});if(severity==='critical'){serviceData.status='Degraded';serviceData.latency=Math.max(serviceData.latency,231);serviceData.error='1.12%';renderServices();$('.system-banner strong').textContent=`${service} requires attention`;$('.system-banner small').textContent=`Critical ${type} event received. Check the event stream for details.`;$('.system-banner').style.borderColor='#604a2a';$('.banner-check').textContent='!';$('.banner-check').style.color='#efc578';$('.banner-check').style.background='#3b301c';}ingest.close();toast(`202 accepted · ${type} queued for processing`);});
$('#viewEvents').addEventListener('click',()=>{renderEvents($('#modalEvents'),events.length);$('#eventsDialog').showModal();});$$('[data-close-events]').forEach(b=>b.addEventListener('click',()=>$('#eventsDialog').close()));
// Live clock keeps the product surface fresh without polling a server.
setInterval(()=>{const node=$('.updated');if(node)node.innerHTML='<i></i> Updated just now';},30000);
