"""Review page for a FINISHED video: pause -> timestamp + spoken words -> note -> copy into chat.
Words are transcribed from the final file itself, so they stay in sync whatever the style skill added.
Output: PROJ/final_check/<video name>/ (re-transcribed when the file behind that name changes)."""
import json
import os
import shutil

import review
import transcribe
from common import load_json, proj_paths, save_json

PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Check bản final</title>
<style>
:root{--bg:#141414;--panel:#1f1f1f;--ink:#eee;--mute:#888;--cut:#ff6b6b;--acc:#ffb347}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,Segoe UI,sans-serif}
.wrap{display:flex;gap:16px;padding:16px;align-items:flex-start}
.left{position:sticky;top:16px;width:58%;flex:none;max-height:calc(100vh - 32px);overflow-y:auto}
video{width:100%;max-height:62vh;border-radius:10px;background:#000}.file{color:var(--mute);font-size:12px}
.right{flex:1;min-width:0}.row{background:var(--panel);border-radius:8px;padding:8px 12px;margin-bottom:6px;display:flex;gap:10px}
.t{color:var(--mute);font-size:12px;width:44px;flex:none}.w{cursor:pointer;border-radius:4px;padding:0 2px;scroll-margin:40vh}
.w:hover{background:#333}.w.now{background:var(--acc);color:#000}
button{background:var(--acc);border:0;border-radius:8px;padding:10px 14px;font-weight:600;cursor:pointer;width:100%;margin-top:6px}
#mark{background:var(--panel);border:1px solid var(--acc);border-radius:10px;padding:10px;margin-top:8px}
#mtime{font-size:20px;font-weight:700;color:var(--acc)}#mtext{font-size:14px;margin:4px 0}
#mtext b{background:var(--acc);color:#000;border-radius:4px;padding:0 3px}
#note{width:100%;background:#111;color:var(--ink);border:1px solid #444;border-radius:8px;padding:8px;font:inherit}
.btns{display:flex;gap:8px}#notes{margin-top:8px}
.n{display:flex;gap:6px;font-size:13px;background:var(--panel);border-radius:6px;padding:6px 8px;margin-bottom:4px}
.n span{flex:1;cursor:pointer}.n a{cursor:pointer;color:var(--cut)}#copyall{display:none}
@media(max-width:700px){.wrap{flex-direction:column;padding:0 12px 12px}.left{top:0;width:100%;max-height:75vh;z-index:2;background:var(--bg);padding-top:8px}video{max-height:34vh}}
</style></head><body><div class="wrap"><div class="left">
<video id="v" src="video.mp4" controls playsinline></video><div class="file" id="file"></div>
<div id="mark"><span id="mtime">⏱ 0:00.0</span><div id="mtext">Bấm dừng hoặc tua tới chỗ cần sửa.</div>
<input id="note" placeholder="Cần sửa gì? (Enter = thêm vào danh sách)">
<div class="btns"><button id="copyone">Copy dòng này</button><button id="add">+ Thêm</button></div></div>
<div id="notes"></div><button id="copyall"></button></div><div class="right" id="list"></div></div>
<script>
const D=__DATA__,W=D.words,$=id=>document.getElementById(id),v=$('v'),KEY='xmai-final:'+D.name;
$('file').textContent=D.name;
let notes=[],mk=null;try{notes=JSON.parse(localStorage.getItem(KEY))||[]}catch(e){}
const fmt=t=>{const d=Math.round(t*10),m=Math.floor(d/600);return m+':'+((d-m*600)/10).toFixed(1).padStart(4,'0')};
// phrases: break on pauses, sentence ends, or 20 words
const G=[];W.forEach((w,j)=>{const p=W[j-1];let g=G[G.length-1];
 if(!g||w.s-p.e>=0.45||/[.?!]$/.test(p.w)||g.length>=20)G.push(g=[]);g.push(w);w.g=G.length-1});
$('list').replaceChildren(...G.map(g=>{const r=document.createElement('div');r.className='row';
 const t=document.createElement('span');t.className='t';t.textContent=fmt(g[0].s).slice(0,-2);const box=document.createElement('div');
 g.forEach(w=>{const s=document.createElement('span');s.className='w';s.id='w'+w.i;s.textContent=w.w+' ';
  s.onclick=()=>{v.pause();v.currentTime=w.s+0.02};box.append(s)});r.append(t,box);return r}));
const wordAt=t=>{let r=W[0];for(const x of W){if(x.s<=t+0.05)r=x;else break}return r};
function highlight(w,scroll){document.querySelectorAll('.now').forEach(e=>e.classList.remove('now'));const el=w&&$('w'+w.i);
 if(el){el.classList.add('now');if(scroll&&innerWidth>700)el.scrollIntoView({block:'center',behavior:'smooth'})}}
function mark(){if(!v.paused)return;const t=v.currentTime,w=wordAt(t);let quote='';
 $('mtime').textContent='⏱ '+fmt(t);
 if(w){const g=G[w.g],k=g.indexOf(w);quote=g.slice(Math.max(0,k-2),k+3).map(x=>x.w).join(' ');
  $('mtext').replaceChildren(...g.slice(Math.max(0,k-6),k+7).flatMap(x=>{const e=document.createElement(x===w?'b':'span');e.textContent=x.w;return [e,' ']}));highlight(w,true)}
 mk={t,quote}}
const line=n=>`[final ${fmt(n.t)} · lời "${n.quote}"] ${n.text}`.trim();
async function copy(text,btn){try{await navigator.clipboard.writeText(text)}catch(e){prompt('Copy dòng này:',text);return}
 const old=btn.textContent;btn.textContent='Đã copy ✓';setTimeout(()=>btn.textContent=old,1200)}
const head='Sửa bản final "'+D.name+'":';
function list(){try{localStorage.setItem(KEY,JSON.stringify(notes))}catch(e){}
 $('notes').replaceChildren(...notes.map((n,j)=>{const d=document.createElement('div');d.className='n';
  const s=document.createElement('span');s.textContent=line(n);s.title='Bấm để quay lại chỗ này';s.onclick=()=>{v.pause();v.currentTime=n.t};
  const a=document.createElement('a');a.textContent='✕';a.onclick=()=>{notes.splice(j,1);list()};d.append(s,a);return d}));
 $('copyall').style.display=notes.length?'block':'none';$('copyall').textContent=`Copy tất cả (${notes.length})`}
function add(){if(!mk)mark();if(!mk)return;notes.push({...mk,text:$('note').value.trim()});notes.sort((a,b)=>a.t-b.t);$('note').value='';list()}
v.addEventListener('pause',mark);v.addEventListener('seeked',mark);
v.addEventListener('timeupdate',()=>{if(!v.paused)highlight(wordAt(v.currentTime),false)});
$('note').onfocus=()=>v.pause();$('note').onkeydown=e=>{if(e.key==='Enter')add()};$('add').onclick=add;
$('copyone').onclick=e=>{if(mk)copy(head+'\n'+line({...mk,text:$('note').value.trim()}),e.target)};
$('copyall').onclick=e=>copy([head,...notes.map(line)].join('\n'),e.target);
list();
</script></body></html>"""

def build(proj, video, hint=None, model="medium"):
    final = os.path.abspath(video)
    out = os.path.join(proj_paths(proj)["root"], "final_check", os.path.splitext(os.path.basename(final))[0])
    os.makedirs(out, exist_ok=True)
    local = os.path.join(out, "video.mp4")
    if os.path.exists(local):
        os.remove(local)                    # only our link / copy, never the source
    try:
        os.link(final, local)               # same drive: no extra disk space
    except OSError:
        shutil.copy2(final, local)
    info = os.stat(final)
    stamp = {"size": info.st_size, "mtime": int(info.st_mtime)}
    wj, wav, sj = (os.path.join(out, n) for n in ("words.json", "audio16k.wav", "source.json"))
    if load_json(sj) != stamp:              # new or re-rendered video: old words would be out of sync
        for p in (wj, wav):
            if os.path.exists(p):
                os.remove(p)
    if not os.path.exists(wj):
        transcribe.transcribe(final, wav, wj, model, hint)
    save_json(sj, stamp)
    data = {"name": os.path.basename(final),
            "words": [{k: w[k] for k in ("i", "w", "s", "e")} for w in load_json(wj)]}
    with open(os.path.join(out, "review.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    return out


def serve(proj, video, hint=None, port=8773):
    out = build(proj, video, hint)
    print("Trang check bản final (link bên dưới):", flush=True)
    review.serve(out, port)
