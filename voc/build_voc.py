"""지원단 VOC 현황관리 V2(claude.ai 아티팩트용 HTML)를 GitHub Pages + Supabase용 index.html로 변환합니다.

사용법:
    python voc/build_voc.py "<원본 V2 html 경로>"

- window.claude.use('db')  → Supabase app_data 테이블(key='voc/<컬렉션>/<문서ID>') 어댑터
- window.claude.use('downloads') → 브라우저 기본 다운로드
- 헤더에 공유 저장 상태/설정 버튼 추가
Supabase URL·anon key는 배포 시 GitHub Actions가 __SUPABASE_URL__/__SUPABASE_ANON_KEY__ 자리에 넣습니다.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1])
OUT = HERE / "index.html"

html = SRC.read_text(encoding="utf-8")


def sub(old: str, new: str, count: int = 1) -> None:
    global html
    n = html.count(old)
    if n != count:
        raise SystemExit(f"치환 대상 {n}개 발견(기대 {count}): {old[:80]!r}")
    html = html.replace(old, new)


# 1) 헤더: 공유 저장 상태 + 설정 버튼
sub(
    '<span class="meta">2023~2026 공단 송부 VOC 일지 4종 · 공단 검토결과 2종 · 커뮤니티 반영자료 4건 기준</span>',
    '<span class="meta">2023~2026 공단 송부 VOC 일지 4종 · 공단 검토결과 2종 · 커뮤니티 반영자료 4건 기준'
    ' <button type="button" id="sbBtn" class="sb-btn" title="공유 저장(Supabase) 설정">'
    '<i id="sbDot" class="sb-dot"></i><span id="sbLabel">연결 중…</span></button></span>',
)

# 2) 설정 대화상자 + 스타일 (header 바로 뒤)
DIALOG = r"""
<style>
.sb-btn{margin-left:8px;display:inline-flex;align-items:center;gap:6px;font:inherit;font-size:12px;padding:2px 10px;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--ink-2);cursor:pointer;vertical-align:middle}
.sb-btn:hover{border-color:var(--navy);color:var(--navy)}
.sb-dot{width:8px;height:8px;border-radius:50%;background:var(--mute)}
.sb-dot.on{background:var(--ok)}.sb-dot.err{background:var(--seal)}.sb-dot.wait{background:var(--warn)}
dialog.sb{border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);padding:20px;width:min(460px,calc(100% - 32px))}
dialog.sb::backdrop{background:rgba(10,20,40,.45)}
dialog.sb h3{margin:0 0 4px;font-size:16px}
dialog.sb p{margin:0 0 12px;font-size:12.5px;color:var(--ink-3)}
dialog.sb label{display:grid;gap:4px;font-size:12.5px;color:var(--ink-2);margin-bottom:10px}
dialog.sb input{font:inherit;font-size:13px;padding:7px 9px;border:1px solid var(--line-strong);border-radius:6px;background:var(--bg);color:var(--ink)}
dialog.sb .row{display:flex;gap:8px;justify-content:flex-end;align-items:center;flex-wrap:wrap}
dialog.sb .row .m{margin-right:auto;font-size:12px;color:var(--ink-3)}
</style>
<dialog class="sb" id="sbDlg">
  <form method="dialog" id="sbForm">
    <h3>공유 저장 설정 (Supabase)</h3>
    <p>후속조치·반영 개선사항·엑셀 업로드 VOC를 팀원과 함께 쓰는 저장소입니다. 공동훈련센터 현황관리와 같은 Supabase 프로젝트(Settings → API의 URL·anon key)를 쓰면 됩니다. 배포본에는 기본값이 들어 있어 보통은 입력하지 않아도 됩니다.</p>
    <label>Project URL<input id="sbUrl" placeholder="https://xxxxxxxx.supabase.co" autocomplete="off"></label>
    <label>anon public key<input id="sbKey" placeholder="eyJhbGciOi..." autocomplete="off"></label>
    <div class="row"><span class="m" id="sbMsg"></span>
      <button type="button" class="x" id="sbReset">기본값 사용</button>
      <button type="button" class="x" id="sbCancel">닫기</button>
      <button type="submit" class="btn" id="sbSave">저장 후 연결</button></div>
  </form>
</dialog>
"""
sub("</header>\n\n<div class=\"wrap\">\n<main>", "</header>\n" + DIALOG + "\n<div class=\"wrap\">\n<main>")

# 3) Supabase 어댑터 (메인 스크립트 앞)
ADAPTER = r"""<script>
/* ---------- Supabase 공유 저장 어댑터: claude db API(collection/doc/set/delete/onSnapshot) 호환 ---------- */
const SB = (() => {
  const DEF = { url: '__SUPABASE_URL__', key: '__SUPABASE_ANON_KEY__' };
  const K_URL = 'tc-supabase-url', K_KEY = 'tc-supabase-key';   // 공동훈련센터 현황관리와 같은 키(같은 사이트면 설정 공유)
  const PREFIX = 'voc/', POLL_MS = 20000;
  const ls = { get(k){ try { return localStorage.getItem(k) || ''; } catch { return ''; } },
               set(k, v){ try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch {} } };
  const valid = u => /^https:\/\/[^\s]+$/.test(u) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(u);
  function cfg(){
    let url = ls.get(K_URL), key = ls.get(K_KEY);
    if (!valid(url) || !key) { url = DEF.url; key = DEF.key; }
    if (!valid(url) || !key || key.startsWith('__')) return null;
    return { url: url.replace(/\/+$/, ''), key };
  }
  const H = c => ({ 'Content-Type': 'application/json', apikey: c.key, Authorization: `Bearer ${c.key}` });
  const enc = s => encodeURIComponent(s);
  async function fetchAll(c){
    const r = await fetch(`${c.url}/rest/v1/app_data?select=key,value&key=like.${enc(PREFIX + '*')}`, { headers: H(c), cache: 'no-store' });
    if (!r.ok) throw Object.assign(new Error('load ' + r.status), { code: 'http_' + r.status });
    return r.json();
  }
  async function del(c, k){
    const r = await fetch(`${c.url}/rest/v1/app_data?key=eq.${enc(k)}`, { method: 'DELETE', headers: H(c) });
    if (!r.ok) throw Object.assign(new Error('delete ' + r.status), { code: r.status === 401 || r.status === 403 ? 'invalid_argument' : 'http_' + r.status });
  }
  async function put(c, k, value){
    await del(c, k);
    const r = await fetch(`${c.url}/rest/v1/app_data`, { method: 'POST', headers: { ...H(c), Prefer: 'return=minimal' }, body: JSON.stringify({ key: k, value }) });
    if (!r.ok) throw Object.assign(new Error('save ' + r.status), { code: r.status === 401 || r.status === 403 ? 'invalid_argument' : 'http_' + r.status });
  }
  function connect(onStatus){
    const c = cfg(); if (!c) { onStatus('off'); return Promise.resolve(null); }
    const subs = {}; const last = {}; let timer = null, busy = false, again = false;
    async function poll(){
      if (busy) { again = true; return; } busy = true; again = false;
      try {
        const rows = await fetchAll(c); const by = {};
        rows.forEach(r => { const rest = r.key.slice(PREFIX.length); const i = rest.indexOf('/'); if (i < 0) return;
          (by[rest.slice(0, i)] ??= []).push({ id: rest.slice(i + 1), v: r.value }); });
        Object.entries(subs).forEach(([col, list]) => {
          const docs = (by[col] || []).sort((a, b) => a.id.localeCompare(b.id));
          const sig = JSON.stringify(docs); if (last[col] === sig) return; last[col] = sig;
          const snap = { docs: docs.map(d => ({ id: d.id, data: () => d.v })) };
          list.forEach(([ok]) => { try { ok(snap); } catch (e) { console.error(e); } });
        });
        onStatus('on');
      } catch (e) {
        onStatus('err'); Object.values(subs).flat().forEach(([, bad]) => bad && bad(e));
      } finally { busy = false; }
      if (again) return poll();
    }
    const kick = () => { clearTimeout(timer); poll().finally(() => { timer = setTimeout(kick, POLL_MS); }); };
    document.addEventListener('visibilitychange', () => { if (!document.hidden) kick(); });
    const db = {
      collection(col){
        return {
          doc(id){ const k = PREFIX + col + '/' + id;
            return { set: async v => { await put(c, k, v); kick(); }, delete: async () => { await del(c, k); kick(); } }; },
          onSnapshot(ok, bad){ (subs[col] ??= []).push([ok, bad]); delete last[col]; kick(); return () => {}; },
        };
      },
    };
    // 연결 확인 후 db 반환 (실패해도 db는 돌려주고 상태만 표시)
    return fetchAll(c).then(() => { onStatus('on'); return db; }, () => { onStatus('err'); return db; });
  }
  return { cfg, connect, DEF, K_URL, K_KEY, ls, valid };
})();
</script>
<script>
"""
# 메인 스크립트 시작(DATA 바로 앞의 <script>)
sub("<script>\nconst DATA = ", ADAPTER + "const DATA = ")

# 4) 다운로드: 브라우저 기본 다운로드로 교체
sub(
    "const getDL = () => (dlP ??= (window.claude ? window.claude.use('downloads').catch(() => null) : Promise.resolve(null)));",
    "const getDL = () => (dlP ??= Promise.resolve({ save: async ({filename, data}) => {"
    " const url = URL.createObjectURL(data instanceof Blob ? data : new Blob([data]));"
    " const a = document.createElement('a'); a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();"
    " setTimeout(() => URL.revokeObjectURL(url), 4000); } }));",
)
sub("setMsg(v, `${filename} 저장을 요청했습니다.`);", "setMsg(v, `${filename} 다운로드를 시작했습니다.`);")

# 5) DB 연결부 교체
sub(
    "  try { db = window.claude ? await window.claude.use('db') : null; } catch { db = null; }\n"
    "  if (!db){ $('#dbNote').textContent = '이 화면에서는 후속조치 공유 저장을 사용할 수 없어 읽기 전용으로 표시합니다.'; return; }",
    "  try { db = await SB.connect(sbStatus); } catch { db = null; }\n"
    "  if (!db){ $('#dbNote').textContent = '공유 저장(Supabase)이 설정되지 않아 읽기 전용으로 표시합니다. 상단의 공유 저장 버튼에서 연결하세요.'; return; }",
)

# 6) 상태 표시 + 설정 대화상자 동작 (메인 스크립트 끝)
UI = r"""
/* ---------- 공유 저장 상태/설정 ---------- */
function sbStatus(s){
  const map = { on: ['on', '공유 저장 연결됨'], err: ['err', '공유 저장 연결 오류'], off: ['', '공유 저장 미설정'], wait: ['wait', '연결 중…'] };
  const [cls, t] = map[s] || map.off; $('#sbDot').className = 'sb-dot ' + cls; $('#sbLabel').textContent = t;
}
sbStatus(SB.cfg() ? 'wait' : 'off');
$('#sbBtn').addEventListener('click', () => {
  $('#sbUrl').value = SB.ls.get(SB.K_URL); $('#sbKey').value = SB.ls.get(SB.K_KEY);
  const c = SB.cfg(); $('#sbMsg').textContent = c ? `현재: ${c.url.replace(/^https:\/\//, '')}` : '현재 연결 정보가 없습니다.';
  $('#sbDlg').showModal();
});
$('#sbCancel').addEventListener('click', () => $('#sbDlg').close());
$('#sbReset').addEventListener('click', () => { SB.ls.set(SB.K_URL, ''); SB.ls.set(SB.K_KEY, ''); location.reload(); });
$('#sbForm').addEventListener('submit', e => {
  const u = $('#sbUrl').value.trim(), k = $('#sbKey').value.trim();
  if (!SB.valid(u) || !k) { e.preventDefault(); $('#sbMsg').textContent = 'https://로 시작하는 URL과 key를 모두 입력하세요.'; return; }
  SB.ls.set(SB.K_URL, u); SB.ls.set(SB.K_KEY, k); location.reload();
});
</script>
"""
sub("})();\n</script>\n\n</body></html>", "})();\n" + UI + "\n</body></html>")

# 7) 문구: claude 전용 표현 정리
html = html.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")

OUT.write_text(html, encoding="utf-8")
print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes)")
