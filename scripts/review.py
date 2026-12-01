"""Review page: click a word = cut/restore, double-click = fix caption text, checkbox = whole phrase.
The preview plays work/proxy.mp4 and skips everything that is cut, so the user hears the cut live.
Pausing shows the time on the cut video + word id, to copy into chat.
"Lưu" POSTs overrides to the local server (work/edits.json); opened as a file it downloads edits.json instead."""
import http.server
import json
import os
import socketserver

import cut as C
from common import load_json, proj_paths, save_json

PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Duyệt bản cắt</title>
<style>
:root{--bg:#141414;--panel:#1f1f1f;--ink:#eee;--mute:#888;--cut:#ff6b6b;--acc:#ffb347;--flag:#4fc3f7}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,Segoe UI,sans-serif}
.wrap{display:flex;gap:16px;padding:16px;align-items:flex-start}
.left{position:sticky;top:16px;width:300px;flex:none}video{width:100%;border-radius:10px;background:#000}
.right{flex:1;min-width:0}.row{background:var(--panel);border-radius:8px;padding:8px 12px;margin-bottom:6px;display:flex;gap:10px}
.row.off{opacity:.45}.t{color:var(--mute);font-size:12px;width:52px;flex:none;cursor:pointer}
.w{cursor:pointer;border-radius:4px;padding:0 2px}.w:hover{background:#333}
.w.x{color:var(--cut);text-decoration:line-through}.w.now{background:var(--acc);color:#000}
.w.fixed{border-bottom:2px solid var(--acc)}.w.flag{border-bottom:2px dotted var(--flag)}
button{background:var(--acc);border:0;border-radius:8px;padding:10px 14px;font-weight:600;cursor:pointer;width:100%;margin-top:8px}
.help{color:var(--mute);font-size:13px}.stat{margin-top:8px;font-size:14px}#msg{color:var(--acc);margin-top:6px}
@media(max-width:700px){.wrap{flex-direction:column;padding:0 12px 12px}.left{top:0;width:100%;z-index:2;background:var(--bg);padding-top:8px}
video{max-height:38vh;width:auto;max-width:100%;display:block;margin:0 auto}.help{display:none}button{padding:8px}}
.left{width:380px;max-height:calc(100vh - 32px);overflow-y:auto}
#mark{display:none;background:var(--panel);border:1px solid var(--acc);border-radius:10px;padding:10px;margin-top:8px}
#mtime{font-size:20px;font-weight:700;color:var(--acc)}#msrc{color:var(--mute);font-size:12px;margin-left:6px}
#mtext{font-size:14px;margin:4px 0}#mtext b{background:var(--acc);color:#000;border-radius:4px;padding:0 3px}
#note{width:100%;background:#111;color:var(--ink);border:1px solid #444;border-radius:8px;padding:8px;font:inherit}
.btns{display:flex;gap:8px}.btns button{margin-top:6px}
#notes{margin-top:8px}.n{display:flex;gap:6px;font-size:13px;background:var(--panel);border-radius:6px;padding:6px 8px;margin-bottom:4px}
.n span{flex:1;cursor:pointer}.n a{cursor:pointer;color:var(--cut)}#copyall{display:none}
.w.now{scroll-margin:40vh}
@media(max-width:700px){.left{width:100%;max-height:75vh}}
</style></head><body><div class="wrap"><div class="left">
<video id="v" src="work/proxy.mp4" controls playsinline></video>
<div class="stat" id="stat"></div>
<button id="save">Lưu chỉnh sửa</button><div id="msg"></div>
<div id="mark"><span id="mtime"></span><span id="msrc"></span><div id="mtext"></div>
<input id="note" placeholder="Cần sửa gì? (Enter = thêm vào danh sách)">
<div class="btns"><button id="copyone">Copy dòng này</button><button id="add">+ Thêm</button></div></div>
<div id="notes"></div><button id="copyall">Copy tất cả</button>
<p class="help">Bấm 1 từ = cắt / lấy lại · Bấm đúp = sửa chữ phụ đề · Ô tick = giữ / bỏ cả cụm ·
Bấm giờ = nghe từ đó. Gạch đỏ = đang bị cắt, gạch chấm xanh = ngoài kịch bản (nên nghe lại).
Video xem thử tự nhảy qua chỗ bị cắt. Bấm dừng = lấy mốc giờ (trên bản đã cắt) để ghi chỗ cần sửa rồi copy dán vào chat. Lưu xong nhắn "xong" cho Claude.</p></div>
<div class="right" id="list"></div></div>
<script>
const D=__DATA__;const v=document.getElementById('v');
const W=D.words;const fix=Object.assign({},D.fix);
function render(){const L=document.getElementById('list');L.innerHTML='';let cur=-1,row,box;
 W.forEach(w=>{if(w.chunk!==cur){cur=w.chunk;row=document.createElement('div');row.className='row';
  const cb=document.createElement('input');cb.type='checkbox';cb.dataset.chunk=cur;
  cb.onchange=()=>{W.filter(x=>x.chunk==cb.dataset.chunk).forEach(x=>x.keep=cb.checked);render()};
  const t=document.createElement('span');t.className='t';t.textContent=w.s.toFixed(1)+'s';t.onclick=()=>{v.currentTime=w.s;v.play()};
  box=document.createElement('div');row.append(cb,t,box);L.append(row);row._cb=cb;row._ws=[]}
  const s=document.createElement('span');s.className='w'+(w.keep?'':' x')+(fix[w.i]?' fixed':'')+(w.flag&&w.keep?' flag':'');
  s.textContent=(fix[w.i]||w.w)+' ';s.title=(w.why||w.flag||'')+' #'+w.i;s.id='w'+w.i;
  s.onclick=e=>{if(e.detail>1)return;setTimeout(()=>{if(s._dbl){s._dbl=0;return}w.keep=!w.keep;render()},220)};
  s.ondblclick=()=>{s._dbl=1;const n=prompt('Chữ hiện trên phụ đề:',fix[w.i]||w.w);if(n!==null){if(n.trim()&&n.trim()!==w.w)fix[w.i]=n.trim();else delete fix[w.i];render()}};
  box.append(s);row._ws.push(w)});
 document.querySelectorAll('.row').forEach(r=>{const on=r._ws.some(w=>w.keep);r._cb.checked=on;r.classList.toggle('off',!on)});
 const ivs=intervals();const tot=ivs.reduce((a,b)=>a+b[1]-b[0],0);
 document.getElementById('stat').textContent=`Bản cắt ≈ ${tot.toFixed(1)}s (gốc ${D.dur.toFixed(1)}s)`}
function intervals(){const k=W.filter(w=>w.keep);const out=[];
 k.forEach((w,j)=>{const s=w.s-0.04,e=w.e+0.06;const p=out[out.length-1];
  if(p&&k[j-1].i===w.i-1&&s-p[1]<0.3)p[1]=e;else out.push([s,e])});return out}
let IV=[];setInterval(()=>{IV=intervals()},300);
function tick(){if(!v.paused){const t=v.currentTime;const iv=IV.find(x=>t<x[1]);
 if(!iv){v.pause()}else if(t<iv[0]-0.02){v.currentTime=iv[0]}
 const w=W.find(x=>x.keep&&t>=x.s&&t<x.e);document.querySelectorAll('.now').forEach(e=>e.classList.remove('now'));
 if(w){const el=document.getElementById('w'+w.i);el&&el.classList.add('now')}}requestAnimationFrame(tick)}tick();
document.getElementById('save').onclick=async()=>{
 if(mk&&$('note').value.trim())add();
 const body={drop:W.filter(w=>w.auto&&!w.keep).map(w=>w.i),keep:W.filter(w=>!w.auto&&w.keep).map(w=>w.i),fix,notes:notes.map(line)};
 const msg=document.getElementById('msg');
 try{const r=await fetch('save',{method:'POST',body:JSON.stringify(body)});if(!r.ok)throw 0;msg.textContent=`Đã gửi cho Claude (${body.notes.length} ghi chú). Nhắn "xong" cho Claude.`}
 catch(e){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(body)],{type:'application/json'}));
  a.download='edits.json';a.click();msg.textContent='Đã tải edits.json — gửi file này cho Claude.'}};
render();
const CUT=D.cut;
const $=id=>document.getElementById(id);
const KEY='xmai-notes:'+D.name;let notes=[],mk=null;
try{notes=JSON.parse(localStorage.getItem(KEY))||[]}catch(e){}
const fmt=t=>{const d=Math.round(t*10),m=Math.floor(d/600);return m+':'+((d-m*600)/10).toFixed(1).padStart(4,'0')};
// source time (player) -> time on the cut video, using the real intervals from cut.json
function cutTime(t){let acc=0;for(const [a,b] of CUT){if(t<a)return acc;if(t<=b)return acc+t-a;acc+=b-a}return acc}
function mark(){if(!v.paused||v.currentTime<0.05)return;const t=v.currentTime;
 let w=null;for(const x of W){if(x.keep&&x.s<=t+0.05)w=x}w=w||W.find(x=>x.keep);if(!w)return;
 const said=W.filter(x=>x.chunk===w.chunk&&x.keep),k=said.indexOf(w),near=said.slice(Math.max(0,k-6),k+7);
 mk={t,id:w.i,quote:said.slice(Math.max(0,k-2),k+3).map(x=>fix[x.i]||x.w).join(' ')};
 $('mark').style.display='block';$('mtime').textContent='⏱ '+fmt(cutTime(t));$('msrc').textContent='(bản gốc '+fmt(t)+') · từ #'+w.i;
 $('mtext').replaceChildren(...near.map(x=>{const e=document.createElement(x===w?'b':'span');e.textContent=(fix[x.i]||x.w);const f=document.createDocumentFragment();f.append(e,' ');return f}));
 highlight(w.i,true)}
function highlight(i,scroll){document.querySelectorAll('.now').forEach(e=>e.classList.remove('now'));const el=$('w'+i);
 if(el){el.classList.add('now');if(scroll&&innerWidth>700)el.scrollIntoView({block:'center',behavior:'smooth'})}}
const line=n=>`[${fmt(cutTime(n.t))} · từ #${n.id} "${n.quote}"] ${n.text}`.trim();
async function copy(text,btn){try{await navigator.clipboard.writeText(text)}catch(e){prompt('Copy dòng này:',text);return}
 const old=btn.textContent;btn.textContent='Đã copy ✓';setTimeout(()=>btn.textContent=old,1200)}
function list(){try{localStorage.setItem(KEY,JSON.stringify(notes))}catch(e){}
 $('notes').replaceChildren(...notes.map((n,j)=>{const d=document.createElement('div');d.className='n';
  const s=document.createElement('span');s.textContent=line(n);s.title='Bấm để quay lại chỗ này';
  s.onclick=()=>{const w=W[W.findIndex(x=>x.i===n.id)];v.pause();v.currentTime=w.s+0.02};
  const a=document.createElement('a');a.textContent='✕';a.onclick=()=>{notes.splice(j,1);list()};d.append(s,a);return d}));
 $('copyall').style.display=notes.length?'block':'none';$('copyall').textContent=`Copy tất cả (${notes.length})`}
function add(){if(!mk)return;notes.push({...mk,text:$('note').value.trim()});notes.sort((a,b)=>a.t-b.t);$('note').value='';list()}
v.addEventListener('pause',mark);v.addEventListener('seeked',mark);
v.addEventListener('play',()=>{$('mark').style.display='none'});
$('add').onclick=add;$('note').onkeydown=e=>{if(e.key==='Enter')add()};
$('copyone').onclick=e=>mk&&copy(line({...mk,text:$('note').value.trim()}),e.target);
$('copyall').onclick=e=>copy(notes.map(line).join('\n'),e.target);
list();
</script></body></html>"""


def write_page(P, words, st, edits, sentences):
    auto = C.decide(words, sentences, None)
    data = {"name": os.path.basename(P["root"]), "cut": load_json(P["cut"])["intervals"],
            "dur": load_json(P["meta"])["dur"], "fix": (edits or {}).get("fix", {}),
            "words": [{"i": w["i"], "w": w["w"], "s": w["s"], "e": w["e"], "chunk": st[w["i"]]["chunk"],
                       "keep": st[w["i"]]["keep"], "auto": auto[w["i"]]["keep"],
                       "why": st[w["i"]]["why"], "flag": st[w["i"]]["flag"]} for w in words]}
    with open(P["review"], "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False)))


def serve(proj, port=8770):
    P = proj_paths(proj)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=P["root"], **k)

        def do_GET(self):
            """Serve byte ranges (206) — Chrome cannot seek a <video> without them."""
            rng = self.headers.get("Range")
            path = self.translate_path(self.path)
            if not rng or not os.path.isfile(path):
                return super().do_GET()
            size = os.path.getsize(path)
            a, _, b = rng.replace("bytes=", "").partition("-")
            a = int(a or 0)
            b = min(int(b) if b else size - 1, size - 1)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.send_header("Content-Length", str(b - a + 1))
            self.end_headers()
            with open(path, "rb") as f:
                f.seek(a)
                left = b - a + 1
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        break
                    left -= len(chunk)

        def do_POST(self):
            if self.path.rstrip("/").endswith("gop-y"):     # storyboard feedback
                body = self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8")
                save_json(os.path.join(P["root"], "storyboard", "gop_y.json"), json.loads(body))
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
                print("Đã lưu storyboard/gop_y.json", flush=True)
            elif self.path.rstrip("/").endswith("save"):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
                e = load_json(P["edits"], {}) or {}
                e.pop("intervals", None)            # review page edits replace any CapCut re-cut
                e.update(drop=body.get("drop", []), keep=body.get("keep", []), fix=body.get("fix", {}),
                         notes=body.get("notes", []))
                save_json(P["edits"], e)
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
                print(f"Đã lưu work/edits.json ({len(e['notes'])} ghi chú)", flush=True)
            else:
                self.send_response(404); self.end_headers()

        def log_message(self, *a):
            pass

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), H) as httpd:
        print(f"Trang duyệt cắt: http://localhost:{port}/review.html", flush=True)
        if os.path.exists(os.path.join(P["root"], "storyboard", "index.html")):
            print(f"Storyboard:      http://localhost:{port}/storyboard/index.html", flush=True)
        print("(Ctrl+C để tắt)", flush=True)
        httpd.serve_forever()
