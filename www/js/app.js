const THEME_KEY = 'lacta_predict_theme_v1';
function applyTheme(theme){
  const safeTheme = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.setAttribute('data-theme', safeTheme);
  const icon = document.getElementById('themeIcon');
  const label = document.getElementById('themeLabel');
  if(icon) icon.textContent = safeTheme === 'dark' ? '🌙' : '☀️';
  if(label) label.textContent = safeTheme === 'dark' ? 'Mode Gelap' : 'Mode Terang';
  try{ localStorage.setItem(THEME_KEY, safeTheme); }catch(e){}
}
function toggleTheme(){
  const current = document.documentElement.getAttribute('data-theme') || 'light';
  applyTheme(current === 'dark' ? 'light' : 'dark');
}
(function initTheme(){
  let saved = 'light';
  try{ saved = localStorage.getItem(THEME_KEY) || 'light'; }catch(e){}
  document.documentElement.setAttribute('data-theme', saved === 'dark' ? 'dark' : 'light');
})();

// Data ternak dipisah per akun (uid). Versi v2 menyimpan kolom sesuai dataset model AI.
const STORE_KEY = 'lacta_predict_cows_v2';
let cows = [];
let storeKey = null;

// Kelompok genetik yang dikenali model AI (nilai = genetic_group pada dataset).
const GENETIC_GROUPS = [
  {value:'Local',  label:'Local (sapi lokal / PO)'},
  {value:'HF50',   label:'HF50 (½ Friesian Holstein)'},
  {value:'HF62.5', label:'HF62.5 (⅝ FH)'},
  {value:'HF75',   label:'HF75 (¾ FH)'},
  {value:'HF87.5', label:'HF87.5 (⅞ FH, potensi tinggi)'}
];
const BEEF_BREEDS = ['Limousin','Simmental','Brahman','Angus','PO (Peranakan Ongole)','Madura'];

// Jembatan ke auth.js: dipanggil saat status login berubah.
const App = {
  user: null,
  onSignedIn(user){
    const changed = !this.user || this.user.uid !== user.uid;
    this.user = user;
    document.getElementById('greetText').textContent = greetText(user);
    if(changed){
      storeKey = STORE_KEY + '_' + user.uid;
      loadCows();
      updateBreedOptions();
      renderCow();
    }
  },
  onSignedOut(){
    this.user = null; storeKey = null; cows = [];
  }
};
function greetText(user){
  const h = new Date().getHours();
  const sapa = h<11 ? 'Selamat pagi' : h<15 ? 'Selamat siang' : h<18 ? 'Selamat sore' : 'Selamat malam';
  const nama = (user.displayName || (user.email||'').split('@')[0] || '').trim();
  return nama ? sapa + ', ' + nama : sapa;
}
function escapeHtml(v){
  return String(v==null?'':v).replace(/[&<>"']/g, ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}
function cuid(){ return Math.random().toString(36).slice(2,9); }
function fmt1(n){ return Number(n).toFixed(1).replace('.', ','); }

// Akun baru diberi 3 sapi contoh (skala dataset v2: produksi ~1-10 L, DMI ~6-13 kg).
function defaultCows(){
  return [
    {id:cuid(), nama:'Sapi A-017', kategori:'perah', ras:'HF75',   genetic_group:'HF75',   kandang:'Kandang B', usia:52, tahap:'Tengah', prev:8.2, dmi:12.4, suhu:26.5, rh:70},
    {id:cuid(), nama:'Sapi A-022', kategori:'perah', ras:'HF50',   genetic_group:'HF50',   kandang:'Kandang A', usia:48, tahap:'Awal',   prev:5.4, dmi:9.8,  suhu:29.0, rh:76},
    {id:cuid(), nama:'Sapi A-031', kategori:'perah', ras:'Local',  genetic_group:'Local',  kandang:'Kandang C', usia:58, tahap:'Akhir',  prev:1.6, dmi:6.3,  suhu:31.5, rh:80},
  ];
}

function loadCows(){
  let raw = null;
  try{ raw = storeKey ? localStorage.getItem(storeKey) : null; }catch(e){}
  if(raw === null){ cows = defaultCows(); saveCows(); return; }
  try{
    const parsed = JSON.parse(raw);
    cows = Array.isArray(parsed) ? parsed.filter(c=>c && typeof c==='object' && c.id && c.nama) : [];
  }catch(e){ cows = []; }
}
function saveCows(){
  if(!storeKey) return;
  try{ localStorage.setItem(storeKey, JSON.stringify(cows)); }catch(e){}
}

// Indeks suhu-kelembaban (THI) — sama dengan formula di backend (common.thi_from).
function thiOf(suhu, rh){
  const t = Number(suhu), h = Math.max(0, Math.min(100, Number(rh)));
  if(!isFinite(t) || !isFinite(h)) return NaN;
  return (1.8*t + 32) - (0.55 - 0.0055*h) * (1.8*t - 26);
}

const PUBLIC_SCREENS = ['s-loading','s-login','s-verify'];
function go(id){
  if(!App.user && PUBLIC_SCREENS.indexOf(id)===-1){
    const pending = window.firebase && firebase.apps.length && firebase.auth().currentUser;
    id = pending ? 's-verify' : 's-login';
  }
  document.querySelectorAll('.screen').forEach(s=>s.classList.remove('active'));
  const el = document.getElementById(id);
  el.classList.add('active');
  // retrigger animasi masuk layar
  el.style.animation = 'none'; void el.offsetWidth; el.style.animation = '';
  const ph = el.closest('.phone');
  if(ph) ph.scrollTop = 0;
  if(id==='s-ternak') renderList();
  if(id==='s-dash' || id==='s-detail') renderCow();
}

function fillSelect(){
  const sel = document.getElementById('cowSelect');
  const keep = sel.value;
  const dairy = cows.filter(c=>(c.kategori||'perah')==='perah');
  sel.innerHTML = dairy.map(c=>`<option value="${escapeHtml(c.id)}">${escapeHtml(c.nama)} · ${escapeHtml(c.kandang)}</option>`).join('');
  if(!dairy.length) sel.innerHTML = '<option value="">Belum ada sapi perah</option>';
  else if(dairy.some(c=>c.id===keep)) sel.value = keep;
}

function renderCow(){
  fillSelect();
  const sel = document.getElementById('cowSelect');
  const cow = cows.find(c=>c.id===sel.value && (c.kategori||'perah')==='perah');
  if(cow) renderCowAI(cow); else clearPrediction();
}

function clearPrediction(){
  document.getElementById('predBesok').textContent = '-';
  document.getElementById('predDelta').textContent = '-';
  document.getElementById('alertBox').className = 'alert-box ok';
  document.getElementById('alertIcon').textContent = '🐄';
  document.getElementById('alertTitle').textContent = 'Belum ada data sapi perah';
  document.getElementById('alertSub').textContent = 'Tambahkan sapi perah di menu Data Ternak untuk melihat prediksi AI.';
  document.getElementById('cowMeta').textContent = 'Belum ada sapi perah dipilih';
  document.getElementById('detailBesok').textContent = '-';
  const badge = document.getElementById('detailBadge');
  badge.textContent = '-'; badge.style.background = 'rgba(255,255,255,.18)';
  ['Prev','Pakan','Suhu'].forEach(k=>{
    document.getElementById('bar'+k+'Val').textContent = '-';
    document.getElementById('bar'+k).style.width = '0%';
  });
  document.getElementById('segVal').textContent = '-';
  document.getElementById('trendSolid').setAttribute('points','');
  document.getElementById('trendDash').setAttribute('points','');
}

// Bar faktor dihitung dari INPUT pengguna (bukan prediksi) — hanya ilustrasi kondisi sapi.
function setFactorBars(cow){
  const eff = cow.dmi>0 ? cow.prev/cow.dmi : 0;          // efisiensi pakan (L susu per kg)
  const thi = thiOf(cow.suhu, cow.rh);
  const comfort = isFinite(thi) ? Math.max(0, Math.min(100, (85 - thi)/(85-65)*100)) : 0;
  const bars = [
    ['Prev',  Math.max(0, Math.min(100, (cow.prev/12)*100)),  fmt1(cow.prev)+' L'],
    ['Pakan', Math.max(0, Math.min(100, (eff/0.9)*100)),       eff.toFixed(2)+' L/kg'],
    ['Suhu',  Math.round(comfort),                             isFinite(thi)?('THI '+Math.round(thi)):'-']
  ];
  bars.forEach(([k,w,val])=>{
    document.getElementById('bar'+k+'Val').textContent = val;
    const el = document.getElementById('bar'+k);
    el.style.width = Math.round(w)+'%';
  });
}

function renderCowAI(cow){
  document.getElementById('cowMeta').textContent = cow.nama + ' (' + (cow.genetic_group||cow.ras) + ' · ' + (cow.tahap||'-') + ') · ' + cow.kandang;
  setFactorBars(cow);
  // Tidak ada perhitungan prediksi lokal: angka produksi HANYA dari model AI (Supabase/predictions).
  if(window.LactaSync){
    LactaSync.overlay(cow);        // tampilkan hasil AI tersimpan, atau status "menunggu/gagal"
    LactaSync.refreshCow(cow);     // ambil/segarkan prediksi dari backend bila perlu
  }
}

function renderList(){
  const wrap = document.getElementById('cowList');
  if(!cows.length){
    wrap.innerHTML = `<div class="hint" style="margin-top:6px">Belum ada sapi tercatat. Tap "+ Tambah Sapi" di atas untuk mulai mencatat.</div>`;
    return;
  }
  wrap.innerHTML = cows.map((c,i)=>{
    const beef=(c.kategori||'perah')==='potong';
    const m = c.model;
    let status = 'AI', cls='badge-good';
    if(beef){ status='Inventaris'; }
    else if(m && m.preds && m.preds.length){ status = m.warn ? 'Perlu cek' : 'Baik'; cls = m.warn ? 'badge-warn' : 'badge-good'; }
    else { status='Menunggu AI'; cls='badge-good'; }
    return `<div class="cow-item" style="animation-delay:${i*40}ms" onclick="selectCow(${i})">
      <div style="flex:1;min-width:0"><div class="ci-name">${escapeHtml(c.nama)}</div><div class="ci-sub">${escapeHtml(c.genetic_group||c.ras)} · ${escapeHtml(c.kandang)} · ${beef?'Sapi potong':'Sapi perah'}</div></div>
      <div class="ci-badge ${cls}">${status}</div>
      ${beef ? '' : `<button type="button" class="ci-log" aria-label="Catat log harian ${escapeHtml(c.nama)}" onclick="event.stopPropagation();openLog('${escapeHtml(c.id)}')">+ Catat</button>`}
      <button type="button" class="ci-del" aria-label="Hapus ${escapeHtml(c.nama)}" onclick="event.stopPropagation();deleteCow(${i})">Hapus</button>
    </div>`;
  }).join('') + `<div class="hint" style="margin-top:6px">Tap sapi untuk lihat prediksi AI-nya. Tekan "+ Catat" setiap hari untuk mengisi log harian (produksi, pakan, suhu, kelembaban) agar prediksinya ikut diperbarui.</div>`;
}

function deleteCow(i){
  const c = cows[i]; if(!c) return;
  if(!window.confirm('Hapus "'+c.nama+'" dari daftar ternak? Data tidak bisa dikembalikan.')) return;
  cows.splice(i,1);
  saveCows();
  renderList();
  renderCow();
}

function selectCow(i){
  if(!cows[i]) return;
  if((cows[i].kategori||'perah')==='potong'){ alert('Sapi potong tersimpan di inventaris, tetapi tidak dimasukkan ke prediksi produksi susu.'); return; }
  document.getElementById('cowSelect').value = cows[i].id;
  renderCow();
  go('s-detail');
}

function openForm(){
  ['f-nama','f-kandang','f-usia','f-prev','f-pakan','f-suhu','f-rh'].forEach(id=>document.getElementById(id).value='');
  document.getElementById('f-kategori').value='perah';
  document.getElementById('f-tahap').value='Tengah';
  updateBreedOptions();
  go('s-form');
}

function updateBreedOptions(){
  const kategori=document.getElementById('f-kategori').value;
  const ras=document.getElementById('f-ras');
  const lab=document.getElementById('lab-ras');
  const dairy = kategori==='perah';
  if(dairy){
    lab.textContent = 'Kelompok Genetik';
    ras.innerHTML = GENETIC_GROUPS.map(g=>`<option value="${g.value}">${g.label}</option>`).join('');
    document.getElementById('breedHint').textContent='Kelompok genetik dipakai model AI untuk memperkirakan potensi produksi.';
  } else {
    lab.textContent = 'Jenis / Ras Sapi';
    ras.innerHTML = BEEF_BREEDS.map(x=>`<option value="${x}">${x}</option>`).join('');
    document.getElementById('breedHint').textContent='Sapi potong dicatat sebagai inventaris, tetapi tidak dihitung dalam prediksi produksi susu.';
  }
  document.getElementById('dairy-fields').style.display = dairy ? '' : 'none';
}

function submitForm(){
  const nama = document.getElementById('f-nama').value.trim();
  const ras = document.getElementById('f-ras').value;
  const kategori = document.getElementById('f-kategori').value;
  const kandang = document.getElementById('f-kandang').value.trim() || '-';

  if(kategori==='potong'){
    if(!nama){ alert('Isi nama / ID sapi.'); return; }
    cows.push({id:cuid(), nama, kategori, ras, genetic_group:ras, kandang, usia:0, tahap:'-', prev:0, dmi:0, suhu:0, rh:0});
    saveCows();
    alert('Data sapi potong berhasil ditambahkan ke inventaris. Sapi ini tidak masuk ke prediksi produksi susu.');
    go('s-ternak');
    return;
  }

  const usia = parseFloat(document.getElementById('f-usia').value);
  const tahap = document.getElementById('f-tahap').value;
  const prev = parseFloat(document.getElementById('f-prev').value);
  const dmi  = parseFloat(document.getElementById('f-pakan').value);
  const suhu = parseFloat(document.getElementById('f-suhu').value);
  const rh   = parseFloat(document.getElementById('f-rh').value);

  if(!nama || [usia,prev,dmi,suhu,rh].some(v=>isNaN(v))){
    alert('Lengkapi nama sapi, umur, produksi susu hari ini, pakan (DMI), suhu, dan kelembaban kandang.');
    return;
  }
  if(!(usia>0 && usia<=200)){ alert('Umur sapi harus 1–200 bulan.'); return; }
  const err = validateDaily({prev, dmi, suhu, rh});
  if(err){ alert(err); return; }

  // Data kondisi saat didaftarkan = log harian pertama (dikirim ke daily_logs saat sinkron).
  const first = {tanggal:todayISO(), prev, dmi, suhu, rh, synced:false, at:Date.now()};
  const cow = {id:cuid(), nama, kategori, ras, genetic_group:ras, kandang, usia, tahap, prev, dmi, suhu, rh, logs:[first]};
  cows.push(cow);
  saveCows();
  fillSelect();
  document.getElementById('cowSelect').value = cow.id;
  renderCowAI(cow);
  go('s-detail');
  if(window.LactaSync) LactaSync.syncAfterSave(cow); // simpan ke Supabase -> backend AI -> tampilkan hasil
}

// ===================== CATAT LOG HARIAN (sapi yang sudah terdaftar) =====================
// Satu log = kondisi sapi pada satu tanggal. Disimpan ke Supabase `daily_logs`, lalu backend
// memprediksi produksi H+1..H+3 dari log TERBARU. Model tidak perlu dilatih ulang tiap hari.
const DATA_RANGE = {             // rentang dataset lacta_predict_dataset_clean_v2.csv (lihat laporan/)
  prev:[0.25,12.35,'Produksi susu','L'], dmi:[3.99,15.97,'Pakan DMI','kg'],
  suhu:[20,33.6,'Suhu','°C'],            rh:[60,84.9,'Kelembaban','%']
};
let logCowId = null;

function todayISO(){
  const d = new Date(), p = n=>String(n).padStart(2,'0');
  return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate());
}
function fmtDate(iso){
  const [y,m,d] = String(iso).split('-').map(Number);
  if(!y) return iso;
  return new Date(y, m-1, d).toLocaleDateString('id-ID', {weekday:'short', day:'numeric', month:'short'});
}
// Validasi keras (ditolak). Kembalikan pesan galat atau '' bila valid.
function validateDaily(v){
  if([v.prev,v.dmi,v.suhu,v.rh].some(x=>typeof x!=='number' || isNaN(x))) return 'Lengkapi produksi susu, pakan (DMI), suhu, dan kelembaban.';
  if(!(v.prev>=0 && v.prev<=50)) return 'Produksi susu tidak wajar (0–50 L).';
  if(!(v.dmi>0 && v.dmi<=50)) return 'Pakan (DMI) harus lebih dari 0 dan maksimal 50 kg.';
  if(!(v.suhu>=10 && v.suhu<=50)) return 'Suhu kandang antara 10–50 °C.';
  if(!(v.rh>=0 && v.rh<=100)) return 'Kelembaban kandang antara 0–100 %.';
  if(v.tanggal !== undefined){
    if(!/^\d{4}-\d{2}-\d{2}$/.test(v.tanggal)) return 'Isi tanggal log.';
    if(v.tanggal > todayISO()) return 'Tanggal log tidak boleh di masa depan.';
  }
  if(v.usia !== undefined && !(v.usia>0 && v.usia<=200)) return 'Umur sapi harus 1–200 bulan.';
  return '';
}
// Peringatan lunak: nilai di luar rentang data latih -> model berekstrapolasi.
function rangeWarnings(v){
  return Object.keys(DATA_RANGE).filter(k=>isFinite(v[k]) && (v[k]<DATA_RANGE[k][0] || v[k]>DATA_RANGE[k][1]))
    .map(k=>{ const [lo,hi,name,u]=DATA_RANGE[k]; return `${name} ${fmt1(v[k])} ${u} di luar rentang data latih (${fmt1(lo)}–${fmt1(hi)} ${u})`; });
}
function sortLogs(cow){
  cow.logs = (cow.logs||[]).sort((a,b)=> a.tanggal<b.tanggal ? 1 : a.tanggal>b.tanggal ? -1 : (b.at||0)-(a.at||0));
  return cow.logs;
}
function readLogForm(){
  const num = id=>{ const s=String(document.getElementById(id).value).trim().replace(',', '.'); return s==='' ? NaN : parseFloat(s); };
  return {
    tanggal: document.getElementById('l-tanggal').value,
    prev: num('l-prev'), dmi: num('l-pakan'), suhu: num('l-suhu'), rh: num('l-rh'),
    tahap: document.getElementById('l-tahap').value, usia: num('l-usia')
  };
}
function showLogMsg(text, kind){
  const el = document.getElementById('logMsg');
  el.hidden = !text; el.className = 'msg' + (kind ? ' '+kind : ''); el.textContent = text || '';
}

function openLog(id){
  fillSelect();
  const sel = document.getElementById('cowSelect');
  const cow = cows.find(c=>c.id===(id || sel.value));
  if(!cow){ alert('Pilih sapi perah dulu di Data Ternak.'); return; }
  if((cow.kategori||'perah')==='potong'){ alert('Sapi potong tidak masuk prediksi produksi susu.'); return; }
  logCowId = cow.id;
  sel.value = cow.id;
  document.getElementById('logCowMeta').textContent = cow.nama + ' (' + (cow.genetic_group||cow.ras) + ') · ' + cow.kandang;
  const t = document.getElementById('l-tanggal');
  t.max = todayISO(); t.value = todayISO();
  // Nilai terakhir ditampilkan sebagai petunjuk (placeholder), bukan diisi otomatis,
  // supaya data kemarin tidak terkirim ulang tanpa sengaja.
  const last = sortLogs(cow)[0] || cow;
  [['l-prev',last.prev,'L'],['l-pakan',last.dmi,'kg'],['l-suhu',last.suhu,'°C'],['l-rh',last.rh,'%']].forEach(([id,v,u])=>{
    const el = document.getElementById(id); el.value = '';
    el.placeholder = isFinite(v) && v>0 ? 'terakhir: '+fmt1(v)+' '+u : '';
  });
  document.getElementById('l-tahap').value = cow.tahap && cow.tahap!=='-' ? cow.tahap : 'Tengah';
  document.getElementById('l-usia').value = cow.usia || '';
  showLogMsg('');
  previewLog();
  renderLogHistory(cow);
  go('s-log');
}

// Pratinjau fitur turunan yang akan dihitung backend (THI & efisiensi pakan).
function previewLog(){
  const v = readLogForm();
  const el = document.getElementById('logPreview');
  const parts = [];
  const thi = thiOf(v.suhu, v.rh);
  if(isFinite(thi)) parts.push(`THI <b>${thi.toFixed(1).replace('.', ',')}</b> ${thi>72?'(tekanan panas)':'(nyaman)'}`);
  if(isFinite(v.prev) && v.dmi>0) parts.push(`efisiensi pakan <b>${(v.prev/v.dmi).toFixed(2).replace('.', ',')} L/kg</b>`);
  const warns = rangeWarnings(v);
  el.innerHTML = (parts.length ? 'Dihitung untuk model: ' + parts.join(' · ') : 'Isi data untuk melihat THI & efisiensi pakan.')
    + (warns.length ? `<div class="log-warn">⚠️ ${warns.map(escapeHtml).join('<br>⚠️ ')}. Prediksi tetap dihitung, tetapi kurang akurat.</div>` : '');
}

function renderLogHistory(cow){
  const wrap = document.getElementById('logHistory');
  const logs = sortLogs(cow).slice(0, 14);
  if(!logs.length){
    wrap.innerHTML = '<div class="hint">Belum ada log di perangkat ini.</div>';
    return;
  }
  wrap.innerHTML = logs.map((l,i)=>`<div class="log-row" style="animation-delay:${i*30}ms">
      <div class="lr-date">${escapeHtml(fmtDate(l.tanggal))}</div>
      <div class="lr-vals"><b>${fmt1(l.prev)} L</b> · DMI ${fmt1(l.dmi)} kg · ${fmt1(l.suhu)}°C / ${fmt1(l.rh)}%</div>
      <div class="ci-badge ${l.synced?'badge-good':'badge-warn'}">${l.synced?'Terkirim':'Belum terkirim'}</div>
    </div>`).join('');
}

async function submitLog(){
  const cow = cows.find(c=>c.id===logCowId);
  if(!cow){ go('s-ternak'); return; }
  const v = readLogForm();
  const err = validateDaily(v);
  if(err){ showLogMsg(err, 'err'); return; }

  // Simpan di perangkat dulu (aman bila sinyal hilang). Tanggal sama = koreksi (yang terbaru dipakai).
  const entry = {tanggal:v.tanggal, prev:v.prev, dmi:v.dmi, suhu:v.suhu, rh:v.rh, synced:false, at:Date.now()};
  cow.logs = (cow.logs||[]).filter(l=>!(l.tanggal===v.tanggal && !l.synced));
  cow.logs.push(entry);
  const latest = sortLogs(cow)[0];
  Object.assign(cow, {prev:latest.prev, dmi:latest.dmi, suhu:latest.suhu, rh:latest.rh});
  const attrChanged = v.tahap!==cow.tahap || v.usia!==Number(cow.usia);
  cow.tahap = v.tahap; cow.usia = v.usia;
  cow.model = null;                              // prediksi lama sudah tidak berlaku
  if(cow.logs.length > 60) cow.logs.length = 60;
  saveCows();
  renderLogHistory(cow);

  const btn = document.getElementById('logSubmit');
  btn.disabled = true;
  showLogMsg('Menyimpan log ke Supabase & memanggil model AI…');
  try{
    if(!window.LactaSync) throw new Error('Modul sinkronisasi tidak termuat.');
    const res = await LactaSync.submitDailyLog(cow, {attrChanged});
    renderLogHistory(cow);
    if(res.note) alert(res.note);
    document.getElementById('cowSelect').value = cow.id;
    go('s-detail');
  }catch(e){
    renderLogHistory(cow);
    showLogMsg('Log tersimpan di perangkat, tetapi belum terkirim/diprediksi: ' + ((e && e.message) || e) +
      ' — tekan "Simpan Log" lagi untuk mengirim ulang.', 'err');
  }finally{
    btn.disabled = false;
  }
}

// Data ternak baru dimuat setelah login (lihat App.onSignedIn di atas dan js/auth.js).
applyTheme(document.documentElement.getAttribute('data-theme') || 'light');
updateBreedOptions();

// Daftarkan service worker (offline + bisa di-install)
if('serviceWorker' in navigator && location.protocol!=='file:'){
  window.addEventListener('load',()=>{navigator.serviceWorker.register('sw.js').catch(()=>{});});
}
