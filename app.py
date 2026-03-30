#!/usr/bin/env python3
"""
NIL Wire - Web Server for Render.com
Password protected, uses feedparser for reliable RSS parsing
"""

from flask import Flask, jsonify, render_template_string, request, session, redirect
import feedparser, threading, time, re, os
from datetime import datetime, timezone

app = Flask(__name__)

# ── PASSWORD CONFIG ───────────────────────────────────────────────────────────
# Change this to whatever password you want your team to use
# You can also set it as an environment variable on Render for extra security
APP_PASSWORD = os.environ.get('NIL_PASSWORD', 'nilwire2026')
app.secret_key = os.environ.get('SECRET_KEY', 'nilwire-secret-key-change-me')

# ── FEEDS ─────────────────────────────────────────────────────────────────────
FEEDS = [
    {"id":"deals",    "label":"NIL Deals",      "url":"https://news.google.com/rss/search?q=NIL+deal+college+athlete+name+image+likeness&hl=en-US&gl=US&ceid=US:en"},
    {"id":"transfer", "label":"NIL Transfer",    "url":"https://news.google.com/rss/search?q=NIL+transfer+portal+college+sports&hl=en-US&gl=US&ceid=US:en"},
    {"id":"policy",   "label":"NCAA Policy",     "url":"https://news.google.com/rss/search?q=NCAA+NIL+policy+rule+college+sports&hl=en-US&gl=US&ceid=US:en"},
    {"id":"collect",  "label":"NIL Collective",  "url":"https://news.google.com/rss/search?q=NIL+collective+college+football+basketball&hl=en-US&gl=US&ceid=US:en"},
    {"id":"revenue",  "label":"Revenue Sharing", "url":"https://news.google.com/rss/search?q=House+settlement+college+athlete+revenue+sharing&hl=en-US&gl=US&ceid=US:en"},
    {"id":"general",  "label":"NIL General",     "url":"https://news.google.com/rss/search?q=%22name+image+likeness%22+college+sports&hl=en-US&gl=US&ceid=US:en"},
]

# ── CATEGORY DETECTION ────────────────────────────────────────────────────────
def detect_cat(text):
    t = text.lower()
    if re.search(r'transfer|portal|commit|decommit|flip', t): return 'transfer'
    if re.search(r'deal|sign|contract|endorse|sponsor|brand|\$\d|million|thousand|paid', t): return 'deal'
    if re.search(r'lawsuit|court|legal|ruling|settlement|house|injunction|policy|legislation|law|bill|congress|judge', t): return 'legal'
    if re.search(r'\bplayer\b|\bathlete\b|quarterback|\bqb\b|forward|guard|pitcher|recruit', t): return 'athlete'
    return 'general'

# ── FETCH ALL FEEDS ───────────────────────────────────────────────────────────
def fetch_all():
    all_items, errors = [], []
    for feed in FEEDS:
        try:
            print(f"  Fetching {feed['label']}...")
            d = feedparser.parse(feed['url'])
            if d.bozo and not d.entries:
                raise Exception(f"Feed error: {d.bozo_exception}")
            items = []
            for entry in d.entries[:20]:
                title  = entry.get('title', '').strip()
                link   = entry.get('link', entry.get('id', '')).strip()
                desc   = re.sub(r'<[^>]+>', '', entry.get('summary', '')).strip()
                source = entry.get('source', {}).get('title', '') or feed['label']
                pub    = entry.get('published_parsed') or entry.get('updated_parsed')
                dt     = datetime(*pub[:6], tzinfo=timezone.utc) if pub else datetime.now(timezone.utc)
                if not title or len(title) < 8: continue
                items.append({
                    'id': f"{feed['id']}_{len(items)}",
                    'title': title, 'link': link, 'desc': desc[:350],
                    'source': source, 'category': detect_cat(title + ' ' + desc),
                    'feedLabel': feed['label'], 'pubDate': dt.isoformat(), 'ts': dt.timestamp(),
                })
            print(f"  ✓ {feed['label']}: {len(items)} stories")
            all_items.extend(items)
        except Exception as e:
            print(f"  ✗ {feed['label']}: {e}")
            errors.append({'feed': feed['label'], 'error': str(e)})

    seen, deduped = set(), []
    for item in all_items:
        key = item['title'][:60].lower()
        if key not in seen:
            seen.add(key); deduped.append(item)
    deduped.sort(key=lambda x: x['ts'], reverse=True)
    return deduped, errors

# ── CACHE ─────────────────────────────────────────────────────────────────────
_cache = {'data': None, 'errors': [], 'at': 0}
_lock  = threading.Lock()
CACHE_TTL = 10 * 60

def get_articles():
    with _lock:
        if _cache['data'] is None or time.time() - _cache['at'] > CACHE_TTL:
            print('\n[NIL Wire] Fetching fresh news...')
            data, errors = fetch_all()
            _cache['data'] = data; _cache['errors'] = errors; _cache['at'] = time.time()
            print(f'[NIL Wire] Done — {len(data)} stories\n')
        return _cache['data'], _cache['errors']

# ── LOGIN PAGE ────────────────────────────────────────────────────────────────
LOGIN_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NIL Wire — Login</title>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@400;700&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{background:#0a0a0f;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:32px;font-family:'DM Sans',sans-serif}
.logo{font-family:'Bebas Neue',sans-serif;font-size:3.5rem;letter-spacing:6px;color:#f5a623;line-height:1}
.sub{font-family:'DM Mono',monospace;font-size:.65rem;color:#6b6b80;letter-spacing:3px;text-transform:uppercase;margin:8px 0 40px}
.box{background:#16161f;border:1px solid #1e1e2e;border-radius:6px;padding:40px;max-width:420px;width:100%}
.box h2{font-size:1rem;font-weight:800;color:#e8e8f0;margin-bottom:8px}
.box p{font-size:.82rem;color:#6b6b80;line-height:1.6;margin-bottom:24px}
input{width:100%;background:#111118;border:1px solid #1e1e2e;color:#e8e8f0;font-family:'DM Mono',monospace;font-size:.85rem;padding:13px 16px;border-radius:3px;outline:none;margin-bottom:14px;transition:border-color .2s}
input:focus{border-color:#f5a623}
input::placeholder{color:#6b6b80}
button{width:100%;background:#f5a623;color:#000;border:none;padding:13px;font-family:'Bebas Neue',sans-serif;font-size:1.05rem;letter-spacing:3px;cursor:pointer;border-radius:3px;transition:background .15s}
button:hover{background:#f0b84a}
.err{color:#e8441a;font-family:'DM Mono',monospace;font-size:.72rem;margin-bottom:12px;padding:10px 14px;background:rgba(232,68,26,.08);border:1px solid rgba(232,68,26,.2);border-radius:3px}
.lock{text-align:center;font-size:2rem;margin-bottom:20px}
</style>
</head>
<body>
<div class="logo">NIL WIRE</div>
<div class="sub">College Sports Intelligence</div>
<div class="box">
  <div class="lock">🔒</div>
  <h2>Team Access Required</h2>
  <p>This dashboard is for team members only. Enter the password to access live NIL news.</p>
  {% if error %}<div class="err">{{ error }}</div>{% endif %}
  <form method="POST" action="/login">
    <input type="password" name="password" placeholder="Enter team password…" autofocus autocomplete="current-password">
    <button type="submit">ACCESS NIL WIRE →</button>
  </form>
</div>
</body>
</html>"""

# ── DASHBOARD HTML ────────────────────────────────────────────────────────────
DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NIL Wire</title>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@400;500;700&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root{--bg:#0a0a0f;--sur:#111118;--card:#16161f;--bor:#1e1e2e;--gold:#f5a623;--gdim:#c47d0e;--red:#e8441a;--grn:#22c55e;--txt:#e8e8f0;--mut:#6b6b80;--tag:#1a1a28}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--txt);font-family:'DM Sans',sans-serif;min-height:100vh;overflow-x:hidden}
header{background:var(--sur);border-bottom:1px solid var(--bor);padding:0 28px;position:sticky;top:0;z-index:100;display:flex;align-items:center;justify-content:space-between;height:64px}
.logo{font-family:'Bebas Neue',sans-serif;font-size:2rem;letter-spacing:4px;color:var(--gold)}
.logo-sub{font-family:'DM Mono',monospace;font-size:.6rem;color:var(--mut);letter-spacing:2px;text-transform:uppercase;margin-left:12px}
.hright{display:flex;align-items:center;gap:16px}
.live{display:flex;align-items:center;gap:6px;font-family:'DM Mono',monospace;font-size:.65rem;color:var(--grn);letter-spacing:1px;text-transform:uppercase}
.dot{width:7px;height:7px;background:var(--grn);border-radius:50%;animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.4;transform:scale(.8)}}
.upd{font-family:'DM Mono',monospace;font-size:.62rem;color:var(--mut)}
.btn{background:var(--gold);color:#000;border:none;padding:8px 18px;font-family:'Bebas Neue',sans-serif;font-size:.95rem;letter-spacing:2px;cursor:pointer;border-radius:2px;transition:background .15s}
.btn:hover{background:#f0b84a}.btn:disabled{background:var(--bor);color:var(--mut);cursor:not-allowed}
.logout{background:none;border:1px solid var(--bor);color:var(--mut);padding:7px 14px;font-family:'DM Mono',monospace;font-size:.65rem;letter-spacing:1px;cursor:pointer;border-radius:2px;text-transform:uppercase;transition:all .15s;text-decoration:none}
.logout:hover{border-color:var(--red);color:var(--red)}
.ticker{background:var(--gold);color:#000;font-family:'DM Mono',monospace;font-size:.68rem;font-weight:600;letter-spacing:1px;padding:5px 0;overflow:hidden;white-space:nowrap}
.tick-track{display:flex;width:max-content;animation:tick 80s linear infinite}
.tick-seg{padding-right:80px;white-space:nowrap}
@keyframes tick{0%{transform:translateX(0)}100%{transform:translateX(-50%)}}
.main{max-width:1240px;margin:0 auto;padding:28px 24px}
.src-bar{background:var(--sur);border:1px solid var(--bor);border-radius:4px;padding:12px 18px;margin-bottom:14px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.src-lbl{font-family:'DM Mono',monospace;font-size:.6rem;color:var(--mut);text-transform:uppercase;letter-spacing:1.5px;margin-right:4px}
.pill{font-family:'DM Mono',monospace;font-size:.6rem;padding:3px 10px;border-radius:20px;border:1px solid var(--bor);color:var(--mut);background:var(--tag)}
.pill.ok{color:var(--grn);border-color:rgba(34,197,94,.3);background:rgba(34,197,94,.07)}
.pill.loading{color:var(--gold);border-color:rgba(245,166,35,.3);background:rgba(245,166,35,.07);animation:blink 1s infinite}
.pill.fail{color:var(--red);border-color:rgba(232,68,26,.3);background:rgba(232,68,26,.07)}
@keyframes blink{0%,100%{opacity:1}50%{opacity:.4}}
.sched{background:var(--sur);border:1px solid var(--bor);border-radius:4px;padding:12px 18px;margin-bottom:14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}
.sched-l{font-family:'DM Mono',monospace;font-size:.65rem;color:var(--mut);text-transform:uppercase;letter-spacing:1px}
.sched-times{display:flex;gap:8px;flex-wrap:wrap}
.st{font-family:'DM Mono',monospace;font-size:.65rem;color:var(--gold);background:rgba(245,166,35,.08);border:1px solid rgba(245,166,35,.2);padding:3px 10px;border-radius:2px}
.st.past{color:var(--mut);border-color:var(--bor);background:transparent;text-decoration:line-through}
.st.next{color:var(--grn);border-color:rgba(34,197,94,.3);background:rgba(34,197,94,.08)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px}
@media(max-width:600px){.stats{grid-template-columns:repeat(2,1fr)}}
.stat{background:var(--card);border:1px solid var(--bor);border-radius:4px;padding:14px 16px;text-align:center}
.stat-n{font-family:'Bebas Neue',sans-serif;font-size:2rem;color:var(--gold);line-height:1;letter-spacing:2px}
.stat-l{font-family:'DM Mono',monospace;font-size:.58rem;color:var(--mut);letter-spacing:1.5px;text-transform:uppercase;margin-top:4px}
.filters{display:flex;gap:8px;margin-bottom:18px;flex-wrap:wrap}
.fc{background:var(--tag);border:1px solid var(--bor);color:var(--mut);padding:6px 14px;border-radius:20px;font-size:.7rem;font-family:'DM Mono',monospace;letter-spacing:.5px;cursor:pointer;transition:all .15s;text-transform:uppercase;user-select:none}
.fc:hover,.fc.active{border-color:var(--gold);color:var(--gold);background:rgba(245,166,35,.08)}
.sh{display:flex;align-items:center;gap:14px;margin-bottom:18px}
.sh-lbl{font-family:'Bebas Neue',sans-serif;font-size:1.4rem;letter-spacing:3px;color:var(--txt)}
.sh-line{flex:1;height:1px;background:linear-gradient(to right,var(--bor),transparent)}
.sh-cnt{font-family:'DM Mono',monospace;font-size:.62rem;color:var(--mut);background:var(--tag);padding:3px 10px;border-radius:20px;letter-spacing:1px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
@media(max-width:1000px){.grid{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--bor);border-radius:4px;padding:22px;display:flex;flex-direction:column;gap:10px;cursor:pointer;transition:border-color .2s,transform .2s;animation:fadeIn .4s ease both}
.card:hover{border-color:var(--gdim);transform:translateY(-2px)}
@keyframes fadeIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
.ctop{display:flex;align-items:center;justify-content:space-between;gap:8px}
.tag{font-family:'DM Mono',monospace;font-size:.58rem;letter-spacing:2px;text-transform:uppercase;padding:3px 9px;border-radius:2px;font-weight:600}
.t-deal{background:rgba(245,166,35,.15);color:var(--gold)}.t-transfer{background:rgba(232,68,26,.15);color:var(--red)}
.t-legal{background:rgba(139,92,246,.15);color:#a78bfa}.t-athlete{background:rgba(34,197,94,.15);color:var(--grn)}
.t-general{background:rgba(107,114,128,.15);color:#9ca3af}
.ctime{font-family:'DM Mono',monospace;font-size:.58rem;color:var(--mut);white-space:nowrap}
.chtitle{font-size:.93rem;font-weight:700;line-height:1.4;color:var(--txt)}
.chdesc{font-size:.78rem;line-height:1.6;color:var(--mut);flex:1}
.cf{display:flex;align-items:center;justify-content:space-between;padding-top:10px;border-top:1px solid var(--bor);margin-top:auto;gap:6px}
.csrc{font-family:'DM Mono',monospace;font-size:.6rem;color:var(--mut);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:65%}
.crl{font-family:'DM Mono',monospace;font-size:.6rem;color:var(--gold);letter-spacing:1px;text-transform:uppercase;white-space:nowrap}
.skel{background:var(--card);border:1px solid var(--bor);border-radius:4px;height:210px;position:relative;overflow:hidden}
.skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.03),transparent);animation:shim 1.5s infinite}
@keyframes shim{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}
.empty{grid-column:1/-1;text-align:center;padding:60px 20px;color:var(--mut);font-family:'DM Mono',monospace;font-size:.78rem}
.errbox{grid-column:1/-1;text-align:center;padding:60px 20px}
.err-ico{font-size:2.5rem;margin-bottom:14px}
.err-ttl{font-family:'Bebas Neue',sans-serif;font-size:1.4rem;color:var(--red);letter-spacing:2px;margin-bottom:8px}
.err-msg{font-size:.82rem;color:var(--mut);max-width:500px;margin:0 auto 22px;line-height:1.7}
.mbg{display:none;position:fixed;inset:0;background:rgba(0,0,0,.87);z-index:200;align-items:center;justify-content:center;padding:22px}
.mbg.open{display:flex}
.modal{background:var(--card);border:1px solid var(--bor);border-radius:4px;max-width:640px;width:100%;max-height:88vh;overflow-y:auto;padding:34px;position:relative;animation:mIn .2s ease}
@keyframes mIn{from{transform:scale(.95);opacity:0}to{transform:scale(1);opacity:1}}
.mx{position:absolute;top:12px;right:12px;background:none;border:none;color:var(--mut);font-size:1.2rem;cursor:pointer;padding:4px 8px}
.mx:hover{color:var(--txt)}
.mhl{font-size:1.25rem;font-weight:800;line-height:1.35;color:var(--txt);margin:12px 0 14px}
.mmeta{display:flex;gap:14px;margin-bottom:16px;padding-bottom:14px;border-bottom:1px solid var(--bor);flex-wrap:wrap}
.mmeta span{font-family:'DM Mono',monospace;font-size:.63rem;color:var(--mut)}
.mbody{font-size:.88rem;line-height:1.75;color:#b0b0c8}
.mlink{display:inline-block;margin-top:18px;color:var(--gold);font-family:'DM Mono',monospace;font-size:.72rem;text-decoration:none;letter-spacing:1px;text-transform:uppercase;border-bottom:1px solid rgba(245,166,35,.3);padding-bottom:2px}
.mlink:hover{border-color:var(--gold)}
</style>
</head>
<body>
<header>
  <div><span class="logo">NIL WIRE</span><span class="logo-sub">Live RSS · Real News</span></div>
  <div class="hright">
    <div class="live"><div class="dot"></div>Live</div>
    <span class="upd" id="upd">—</span>
    <button class="btn" id="rbtn" onclick="load()">↻ REFRESH</button>
    <a class="logout" href="/logout">Sign Out</a>
  </div>
</header>
<div class="ticker"><div class="tick-track" id="ttrack">
  <span class="tick-seg">NIL WIRE — LOADING LIVE STORIES…</span>
  <span class="tick-seg" aria-hidden="true">NIL WIRE — LOADING LIVE STORIES…</span>
</div></div>
<div class="main">
  <div class="src-bar">
    <span class="src-lbl">📡 Sources:</span>
    <span class="pill loading" id="p-deals">NIL Deals</span>
    <span class="pill loading" id="p-transfer">NIL Transfer</span>
    <span class="pill loading" id="p-policy">NCAA Policy</span>
    <span class="pill loading" id="p-collect">NIL Collective</span>
    <span class="pill loading" id="p-revenue">Revenue Sharing</span>
    <span class="pill loading" id="p-general">NIL General</span>
  </div>
  <div class="sched">
    <span class="sched-l">⏰ Auto-Refresh</span>
    <div class="sched-times">
      <span class="st" id="s6">6:00 AM</span><span class="st" id="s9">9:00 AM</span>
      <span class="st" id="s12">12:00 PM</span><span class="st" id="s15">3:00 PM</span>
      <span class="st" id="s18">6:00 PM</span><span class="st" id="s21">9:00 PM</span>
    </div>
  </div>
  <div class="stats">
    <div class="stat"><div class="stat-n" id="sTotal">—</div><div class="stat-l">Live Stories</div></div>
    <div class="stat"><div class="stat-n" id="sSrc">6</div><div class="stat-l">RSS Sources</div></div>
    <div class="stat"><div class="stat-n" id="s24h">—</div><div class="stat-l">Last 24 Hours</div></div>
    <div class="stat"><div class="stat-n" id="sAge">—</div><div class="stat-l">Newest Story</div></div>
  </div>
  <div class="filters">
    <div class="fc active" onclick="setF('all',this)">ALL</div>
    <div class="fc" onclick="setF('deal',this)">💰 DEALS</div>
    <div class="fc" onclick="setF('transfer',this)">🔄 TRANSFER</div>
    <div class="fc" onclick="setF('legal',this)">⚖️ LEGAL / POLICY</div>
    <div class="fc" onclick="setF('athlete',this)">🏅 ATHLETE</div>
    <div class="fc" onclick="setF('general',this)">📰 GENERAL</div>
  </div>
  <div class="sh"><span class="sh-lbl">Latest Stories</span><div class="sh-line"></div><span class="sh-cnt" id="cnt">0 ARTICLES</span></div>
  <div class="grid" id="grid"><div class="empty">Loading live NIL news…</div></div>
</div>
<div class="mbg" id="mbg" onclick="if(event.target===this)cm()">
  <div class="modal">
    <button class="mx" onclick="cm()">✕</button>
    <div id="mcat"></div>
    <h2 class="mhl" id="mttl"></h2>
    <div class="mmeta"><span id="msrc"></span><span id="mdt"></span></div>
    <div class="mbody" id="mbdy"></div>
    <a class="mlink" id="mlnk" href="#" target="_blank" rel="noopener">Read Full Article →</a>
  </div>
</div>
<script>
const CC={deal:'t-deal',transfer:'t-transfer',legal:'t-legal',athlete:'t-athlete',general:'t-general'};
const CL={deal:'💰 Deal',transfer:'🔄 Transfer',legal:'⚖️ Legal',athlete:'🏅 Athlete',general:'📰 NIL'};
let all=[],disp=[],filt='all',tmr=null;
function ago(ts){const d=Math.floor((Date.now()/1000-ts)/60);if(d<1)return'Just now';if(d<60)return d+'m ago';if(d<1440)return Math.floor(d/60)+'h ago';return Math.floor(d/1440)+'d ago';}
function esc(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
async function load(){
  const btn=document.getElementById('rbtn'),grid=document.getElementById('grid');
  btn.disabled=true;btn.textContent='↻ LOADING…';
  grid.innerHTML=Array(9).fill('<div class="skel"></div>').join('');
  ['deals','transfer','policy','collect','revenue','general'].forEach(id=>{
    const p=document.getElementById('p-'+id);if(p)p.className='pill loading';
  });
  try{
    const res=await fetch('/api/articles?t='+Date.now());
    if(res.status===401){window.location='/login';return;}
    if(!res.ok)throw new Error('Server error '+res.status);
    const json=await res.json();
    all=json.articles||[];
    Object.entries(json.feedCounts||{}).forEach(([id,info])=>{
      const p=document.getElementById('p-'+id);if(!p)return;
      p.className=info.count>0?'pill ok':'pill fail';
      p.textContent=(info.count>0?'✓ ':'✗ ')+info.label+(info.count>0?' ('+info.count+')':'');
    });
    applyFilter();updateStats();updateTicker();updateSched();
    document.getElementById('upd').textContent='Updated '+new Date().toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
    if(tmr)clearTimeout(tmr);tmr=setTimeout(load,3*60*60*1000);
  }catch(e){
    grid.innerHTML=`<div class="errbox"><div class="err-ico">🔌</div><div class="err-ttl">Error</div><p class="err-msg">${esc(e.message)}</p><button class="btn" style="margin:0 auto;display:block" onclick="load()">↻ RETRY</button></div>`;
  }finally{btn.disabled=false;btn.textContent='↻ REFRESH';}
}
function applyFilter(){disp=filt==='all'?all:all.filter(a=>a.category===filt);render();}
function render(){
  const grid=document.getElementById('grid');
  document.getElementById('cnt').textContent=disp.length+' ARTICLES';
  if(!disp.length){grid.innerHTML='<div class="empty">No articles match this filter.</div>';return;}
  grid.innerHTML=disp.map((a,i)=>`<div class="card" onclick="om(${i})" style="animation-delay:${Math.min(i,15)*.045}s">
    <div class="ctop"><span class="tag ${CC[a.category]||'t-general'}">${CL[a.category]||'📰 NIL'}</span><span class="ctime">${ago(a.ts)}</span></div>
    <h3 class="chtitle">${esc(a.title)}</h3>
    ${a.desc?`<p class="chdesc">${esc(a.desc.slice(0,160))}${a.desc.length>160?'…':''}</p>`:''}
    <div class="cf"><span class="csrc">${esc(a.source)}</span><span class="crl">Read →</span></div>
  </div>`).join('');
}
function updateStats(){
  document.getElementById('sTotal').textContent=all.length||'—';
  const cut=Date.now()/1000-86400;
  document.getElementById('s24h').textContent=all.filter(a=>a.ts>cut).length||'—';
  document.getElementById('sAge').textContent=all.length?ago(all[0].ts):'—';
}
function updateTicker(){
  const txt=all.slice(0,25).map(a=>a.title).join('  ◆  ')+'  ◆  ';
  const t=document.getElementById('ttrack');
  t.innerHTML=`<span class="tick-seg">${esc(txt)}</span><span class="tick-seg">${esc(txt)}</span>`;
}
function updateSched(){
  const h=new Date().getHours();
  const slots=[{id:'s6',h:6},{id:'s9',h:9},{id:'s12',h:12},{id:'s15',h:15},{id:'s18',h:18},{id:'s21',h:21}];
  let nx=false;
  slots.forEach(s=>{const el=document.getElementById(s.id);el.className='st';if(s.h<h)el.classList.add('past');else if(!nx){el.classList.add('next');nx=true;}});
}
function setF(cat,el){filt=cat;document.querySelectorAll('.fc').forEach(c=>c.classList.remove('active'));el.classList.add('active');if(all.length)applyFilter();}
function om(i){
  const a=disp[i];if(!a)return;
  document.getElementById('mcat').innerHTML=`<span class="tag ${CC[a.category]||'t-general'}">${CL[a.category]||'📰 NIL'}</span>`;
  document.getElementById('mttl').textContent=a.title;
  document.getElementById('msrc').textContent='📰 '+a.source;
  document.getElementById('mdt').textContent='🕐 '+new Date(a.pubDate).toLocaleString();
  document.getElementById('mbdy').textContent=a.desc||'Click the link to read the full story.';
  const lnk=document.getElementById('mlnk');lnk.href=a.link;lnk.style.display=(a.link&&a.link!=='#')?'inline-block':'none';
  document.getElementById('mbg').classList.add('open');
}
function cm(){document.getElementById('mbg').classList.remove('open');}
document.addEventListener('keydown',e=>{if(e.key==='Escape')cm();});
updateSched();load();
</script>
</body>
</html>"""

# ── ROUTES ────────────────────────────────────────────────────────────────────
def logged_in():
    return session.get('authenticated') == True

@app.route('/')
def index():
    if not logged_in():
        return redirect('/login')
    return render_template_string(DASHBOARD_HTML)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        if request.form.get('password') == APP_PASSWORD:
            session['authenticated'] = True
            return redirect('/')
        return render_template_string(LOGIN_HTML, error='Incorrect password. Please try again.')
    return render_template_string(LOGIN_HTML, error=None)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/api/articles')
def articles():
    if not logged_in():
        return jsonify({'error': 'Unauthorized'}), 401
    data, errors = get_articles()
    fc = {}
    for feed in FEEDS:
        fc[feed['id']] = {'label': feed['label'], 'count': sum(1 for a in data if a['feedLabel'] == feed['label'])}
    return jsonify({'articles': data, 'feedCounts': fc, 'total': len(data), 'errors': errors})

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
