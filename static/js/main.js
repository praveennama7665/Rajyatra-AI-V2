/* RajYatra AI v3.0 — main.js */
'use strict';

const RJ = {
  user: null, location: null, chatHistory: [],
  allPlaces: [], currentCity: 'all', currentCategory: 'all',
  CITIES: ["Jaipur","Jodhpur","Udaipur","Jaisalmer","Pushkar","Ajmer","Bikaner","Kota","Alwar",
    "Bharatpur","Chittorgarh","Bundi","Sawai Madhopur","Sikar","Nagaur","Barmer","Jhunjhunu",
    "Tonk","Dholpur","Karauli","Baran","Jhalawar","Pratapgarh","Rajsamand","Pali","Sirohi",
    "Jalor","Hanumangarh","Sri Ganganagar","Dungarpur","Banswara","Dausa","Churu","Mount Abu",
    "Mandawa","Shekhawati","Ranthambore","Kumbhalgarh","Balotra","Beawar","Bhilwara","Nathdwara"]
};

/* ── Utilities ─────────────────────────────────── */
function showToast(msg, type='info', dur=4200) {
  let w = document.getElementById('tw');
  if (!w) { w = document.createElement('div'); w.id = 'tw'; document.body.appendChild(w); }
  const icons = {success:'✅', error:'❌', info:'ℹ️', warning:'⚠️'};
  const t = document.createElement('div');
  t.className = `toast t-${type}`;
  t.innerHTML = `<span>${icons[type]||'•'}</span><span style="flex:1">${esc(msg)}</span>`;
  w.appendChild(t);
  setTimeout(() => { t.classList.add('out'); t.addEventListener('animationend', () => t.remove(), {once:true}); }, dur);
}

async function api(url, opts={}) {
  try {
    const cfg = { credentials:'same-origin', headers:{'Content-Type':'application/json'}, ...opts };
    if (cfg.body instanceof FormData) delete cfg.headers['Content-Type'];
    else if (cfg.body && typeof cfg.body === 'object') cfg.body = JSON.stringify(cfg.body);
    const r = await fetch(url, cfg);
    const d = await r.json();
    return { ok: r.ok, status: r.status, data: d };
  } catch(e) {
    return { ok:false, status:0, data:{message:'Network error. Check your connection.'} };
  }
}

function esc(s) {
  const d = document.createElement('div');
  d.appendChild(document.createTextNode(String(s||'')));
  return d.innerHTML;
}

function setBtn(btn, loading, origText) {
  if (!btn) return;
  btn.disabled = loading;
  if (loading) { btn._orig = btn.innerHTML; btn.innerHTML = '<span class="sp"></span> Please wait...'; }
  else btn.innerHTML = origText || btn._orig || btn.textContent;
}

function deb(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
function fmt(n) { return '₹' + Number(n||0).toLocaleString('en-IN'); }

function formatMD(text) {
  return esc(text)
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/^## (.*)/gm, '<h3>$1</h3>')
    .replace(/^### (.*)/gm, '<h4>$1</h4>')
    .replace(/^- (.*)/gm, '<li>$1</li>')
    .replace(/(<li>[\s\S]*?<\/li>)+/g, s => `<ul>${s}</ul>`)
    .replace(/\n/g, '<br>');
}

/* ── Intersection animations ───────────────────── */
function initAnim() {
  const obs = new IntersectionObserver(es => {
    es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('visible'); obs.unobserve(e.target); } });
  }, { threshold:0.08, rootMargin:'0px 0px -30px 0px' });
  document.querySelectorAll('.fade-up').forEach(el => obs.observe(el));
}

/* ── Navbar ────────────────────────────────────── */
function initNav() {
  const nav = document.querySelector('.navbar');
  if (!nav) return;
  window.addEventListener('scroll', () => nav.classList.toggle('scrolled', window.scrollY > 20), {passive:true});
  const path = window.location.pathname;
  document.querySelectorAll('.nav-a, .mob-a').forEach(l => {
    if (l.getAttribute('href') === path) l.classList.add('active');
  });
  const ham = document.querySelector('.hamburger');
  const mn  = document.querySelector('.mob-nav');
  const mo  = document.querySelector('.mob-ov');
  const mc  = document.querySelector('.mob-close');
  const open  = () => { mn?.classList.add('open'); mo?.classList.add('open'); document.body.style.overflow='hidden'; };
  const close = () => { mn?.classList.remove('open'); mo?.classList.remove('open'); document.body.style.overflow=''; };
  ham?.addEventListener('click', open);
  mc?.addEventListener('click', close);
  mo?.addEventListener('click', close);
  loadMe();
}

async function loadMe() {
  const {ok, data} = await api('/api/auth/me');
  if (ok && data.authenticated) {
    RJ.user = data.user;
    document.querySelector('.nav-login-btn')?.style.setProperty('display','none');
    const um = document.querySelector('.nav-user');
    if (um) um.style.display = 'flex';
    const nn = document.querySelector('.nav-user-name');
    if (nn) nn.textContent = data.user.name.split(' ')[0];
    const av = document.querySelector('.nav-ava');
    if (av && data.user.profile_pic) av.src = data.user.profile_pic;
    if (data.user.role === 'admin' || data.user.role === 'super_admin') {
      document.querySelectorAll('.admin-only').forEach(e => e.style.display='flex');
    }
    if (data.user.role === 'super_admin') {
      document.querySelectorAll('.sa-only').forEach(e => e.style.display='flex');
    }
    if (data.user.role === 'guide' || data.user.role === 'admin' || data.user.role === 'super_admin') {
      document.querySelectorAll('.guide-only').forEach(e => e.style.display='flex');
    }
    // Auto-update location silently
    getLoc(async c => { await api('/api/location/update',{method:'POST',body:{latitude:c.lat,longitude:c.lng,consent:true}}); }, ()=>{});
  }
}

async function logout() { await api('/api/auth/logout'); window.location.href='/auth'; }

/* ── Geolocation ────────────────────────────────── */
function getLoc(onOk, onErr) {
  if (!navigator.geolocation) { onErr?.('Browser does not support geolocation'); return; }
  navigator.geolocation.getCurrentPosition(
    p => { const c={lat:p.coords.latitude,lng:p.coords.longitude}; RJ.location=c; onOk?.(c); },
    e => { const m={1:'Location denied.',2:'Position unavailable.',3:'Request timed out.'}; onErr?.(m[e.code]||'Location error'); },
    {enableHighAccuracy:true,timeout:10000,maximumAge:60000}
  );
}

/* ── Onboarding ─────────────────────────────────── */
function initOnboarding() {
  const slides = document.querySelectorAll('.slide');
  const dots   = document.querySelectorAll('.sw-dot');
  if (!slides.length) return;
  let cur=0, timer;
  const goTo = n => {
    slides[cur].classList.remove('active'); dots[cur]?.classList.remove('active');
    cur = Math.max(0, Math.min(n, slides.length-1));
    slides[cur].classList.add('active'); dots[cur]?.classList.add('active');
    document.querySelector('.sw-prev') && (document.querySelector('.sw-prev').disabled = cur===0);
    document.querySelector('.sw-next') && (document.querySelector('.sw-next').disabled = cur===slides.length-1);
    document.getElementById('pbar') && (document.getElementById('pbar').style.width = ((cur+1)/slides.length*100)+'%');
    document.getElementById('sc') && (document.getElementById('sc').textContent = `0${cur+1} / 0${slides.length}`);
    clearInterval(timer); timer = setInterval(() => { if(cur<slides.length-1) goTo(cur+1); else clearInterval(timer); }, 5000);
  };
  document.querySelector('.sw-next')?.addEventListener('click', () => goTo(cur+1));
  document.querySelector('.sw-prev')?.addEventListener('click', () => goTo(cur-1));
  dots.forEach((d,i) => d.addEventListener('click', () => goTo(i)));
  document.addEventListener('keydown', e => { if(e.key==='ArrowRight') goTo(cur+1); if(e.key==='ArrowLeft') goTo(cur-1); if(e.key==='Escape') window.location.href='/'; });
  let tx=0;
  document.addEventListener('touchstart', e => tx=e.changedTouches[0].clientX, {passive:true});
  document.addEventListener('touchend', e => { const d=tx-e.changedTouches[0].clientX; if(Math.abs(d)>50) d>0?goTo(cur+1):goTo(cur-1); });
  goTo(0);
}

/* ── Auth ───────────────────────────────────────── */
function initAuth() {
  if (!document.getElementById('login-panel')) return;
  const showP = id => {
    ['login-panel','reg-panel','otp-panel','forgot-panel','vr-panel','reset-panel'].forEach(p => {
      document.getElementById(p)?.classList.remove('active');
    });
    document.getElementById(id)?.classList.add('active');
  };
  document.getElementById('tab-login')?.addEventListener('click', () => {
    document.getElementById('tab-login').classList.add('active');
    document.getElementById('tab-reg')?.classList.remove('active');
    showP('login-panel');
  });
  document.getElementById('tab-reg')?.addEventListener('click', () => {
    document.getElementById('tab-reg').classList.add('active');
    document.getElementById('tab-login')?.classList.remove('active');
    showP('reg-panel');
  });
  document.getElementById('show-reg')?.addEventListener('click', () => document.getElementById('tab-reg')?.click());
  document.getElementById('show-login')?.addEventListener('click', () => document.getElementById('tab-login')?.click());
  document.getElementById('show-forgot')?.addEventListener('click', () => showP('forgot-panel'));
  document.querySelectorAll('.back-login').forEach(el => el.addEventListener('click', () => document.getElementById('tab-login')?.click()));

  // Login
  document.getElementById('login-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]');
    setBtn(btn, true);
    const {ok,data} = await api('/api/auth/login', {method:'POST', body:{email:f.email.value.trim(), password:f.password.value}});
    setBtn(btn, false);
    if (ok && data.success) { showToast(data.message,'success'); setTimeout(()=>window.location.href='/',800); }
    else showToast(data.message,'error');
  });

  // Register
  document.getElementById('reg-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]');
    if (f.pw.value !== f.cpw.value) { showToast('Passwords do not match','error'); return; }
    setBtn(btn, true);
    const {ok,data} = await api('/api/auth/register', {method:'POST', body:{name:f.uname.value.trim(), email:f.email.value.trim(), phone:f.phone?.value?.trim()||'', password:f.pw.value}});
    setBtn(btn, false);
    if (ok && data.success) {
      showToast(data.message,'success');
      if (data.dev_otp) showToast(`DEV OTP: ${data.dev_otp}`,'warning',12000);
      document.getElementById('otp-hint') && (document.getElementById('otp-hint').textContent=f.email.value.trim());
      initOtpInputs('.reg-otp'); showP('otp-panel'); startTimer(600,'otp-cd','otp-resend');
    } else showToast(data.message,'error');
  });

  // OTP verify
  document.getElementById('otp-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const otp = getOtp('.reg-otp');
    if (otp.length < 6) { showToast('Enter complete 6-digit OTP','error'); return; }
    const btn = e.target.querySelector('[type=submit]');
    setBtn(btn,true);
    const {ok,data} = await api('/api/auth/verify-otp', {method:'POST', body:{otp}});
    setBtn(btn,false);
    if (ok && data.success) { showToast(data.message,'success'); setTimeout(()=>window.location.href='/',800); }
    else showToast(data.message,'error');
  });

  // Forgot
  document.getElementById('forgot-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]'), email=f['fe'].value.trim();
    setBtn(btn,true);
    const {ok,data} = await api('/api/auth/forgot-password', {method:'POST', body:{email}});
    setBtn(btn,false);
    if (ok && data.success) {
      showToast(data.message,'success');
      if (data.dev_otp) showToast(`DEV OTP: ${data.dev_otp}`,'warning',12000);
      window._fe = email;
      document.getElementById('reset-hint') && (document.getElementById('reset-hint').textContent=email);
      initOtpInputs('.reset-otp'); showP('vr-panel'); startTimer(600,'vr-cd','vr-resend');
    } else showToast(data.message,'error');
  });

  // Verify reset OTP
  document.getElementById('vr-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const otp = getOtp('.reset-otp');
    if (otp.length < 6) { showToast('Enter complete OTP','error'); return; }
    const btn = e.target.querySelector('[type=submit]');
    setBtn(btn,true);
    const {ok,data} = await api('/api/auth/verify-reset-otp', {method:'POST', body:{email:window._fe, otp}});
    setBtn(btn,false);
    if (ok && data.success) { showToast('OTP verified!','success'); showP('reset-panel'); }
    else showToast(data.message,'error');
  });

  // Reset password
  document.getElementById('reset-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]');
    if (f.npw.value !== f.cpw.value) { showToast('Passwords do not match','error'); return; }
    setBtn(btn,true);
    const {ok,data} = await api('/api/auth/reset-password', {method:'POST', body:{password:f.npw.value}});
    setBtn(btn,false);
    if (ok && data.success) { showToast(data.message,'success'); setTimeout(()=>document.getElementById('tab-login')?.click(),1200); }
    else showToast(data.message,'error');
  });

  // Password toggles
  document.querySelectorAll('.pw-eye').forEach(btn => {
    btn.addEventListener('click', () => {
      const inp = btn.previousElementSibling || btn.parentElement?.querySelector('input');
      if (!inp) return;
      inp.type = inp.type==='password' ? 'text' : 'password';
      btn.textContent = inp.type==='password' ? '👁️' : '🙈';
    });
  });
}

function initOtpInputs(sel) {
  const inputs = [...document.querySelectorAll(sel)];
  inputs.forEach((inp, i) => {
    inp.addEventListener('input', e => {
      const v = e.target.value.replace(/\D/g,'');
      e.target.value = v.slice(-1);
      inp.classList.toggle('filled', !!v);
      if (v && i < inputs.length-1) inputs[i+1].focus();
    });
    inp.addEventListener('keydown', e => {
      if (e.key==='Backspace' && !inp.value && i>0) { inputs[i-1].focus(); inputs[i-1].classList.remove('filled'); }
    });
    inp.addEventListener('paste', e => {
      e.preventDefault();
      const p = (e.clipboardData||window.clipboardData).getData('text').replace(/\D/g,'');
      inputs.forEach((x,j) => { if(p[j]) { x.value=p[j]; x.classList.add('filled'); } });
      inputs[Math.min(p.length,inputs.length)-1]?.focus();
    });
  });
}
function getOtp(sel) { return [...document.querySelectorAll(sel)].map(i=>i.value).join(''); }

const _timers = {};
function startTimer(secs, cdId, resendId) {
  clearInterval(_timers[cdId]);
  let rem = secs;
  const el = document.getElementById(cdId), rs = document.getElementById(resendId);
  if (rs) rs.style.display = 'none';
  const upd = () => {
    if (!el) return;
    const m=Math.floor(rem/60), s=rem%60;
    el.textContent = `${m}:${s.toString().padStart(2,'0')}`;
    if (rem<=0) { clearInterval(_timers[cdId]); el.textContent='Expired'; if(rs)rs.style.display='inline'; }
    rem--;
  };
  upd(); _timers[cdId] = setInterval(upd, 1000);
}

/* ── Explore ────────────────────────────────────── */
function initExplore() {
  if (!document.querySelector('.places-grid')) return;
  loadPlaces();
  document.querySelector('.filter-in')?.addEventListener('click', e => {
    const chip = e.target.closest('.city-chip');
    if (!chip) return;
    document.querySelectorAll('.city-chip').forEach(c=>c.classList.remove('active'));
    chip.classList.add('active');
    RJ.currentCity = chip.dataset.city||'all';
    filterPlaces();
  });
  document.querySelectorAll('[data-cat]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-cat]').forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
      RJ.currentCategory = btn.dataset.cat;
      filterPlaces();
    });
  });
  document.getElementById('ps')?.addEventListener('input', deb(filterPlaces, 280));
  document.getElementById('near-me')?.addEventListener('click', function() {
    setBtn(this, true);
    getLoc(async c => {
      setBtn(this, false, '📍 Near Me');
      showToast('Sorting nearby places...','success');
      await api('/api/location/update',{method:'POST',body:{latitude:c.lat,longitude:c.lng,consent:true}});
      await loadPlaces(c.lat, c.lng);
    }, err => { setBtn(this, false, '📍 Near Me'); showToast(err,'error'); });
  });
}

async function loadPlaces(lat, lng) {
  const grid = document.querySelector('.places-grid');
  if (!grid) return;
  grid.innerHTML = '<div class="skel" style="height:260px;border-radius:14px"></div>'.repeat(6);
  let url='/api/places';
  const p=new URLSearchParams();
  if(lat) p.append('lat',lat); if(lng) p.append('lng',lng);
  if(p.toString()) url+='?'+p;
  const {ok,data} = await api(url);
  if (ok && data.success) {
    RJ.allPlaces = data.places;
    buildCityChips(data.cities);
    filterPlaces();
  } else {
    grid.innerHTML = '<div class="empty" style="grid-column:1/-1"><div class="empty-ico">🏜️</div><h3>Could not load places</h3><p>Please refresh</p></div>';
  }
}

function buildCityChips(cities) {
  const fi = document.querySelector('.filter-in');
  if (!fi) return;
  fi.innerHTML = '<button class="city-chip active" data-city="all">🗺️ All Cities</button>';
  cities.forEach(c => {
    const b = document.createElement('button');
    b.className='city-chip'; b.dataset.city=c; b.textContent=c; fi.appendChild(b);
  });
}

function filterPlaces() {
  let list = [...RJ.allPlaces];
  const q = (document.getElementById('ps')?.value||'').toLowerCase().trim();
  if (RJ.currentCity!=='all') list=list.filter(p=>p.city?.toLowerCase()===RJ.currentCity.toLowerCase());
  if (RJ.currentCategory!=='all') list=list.filter(p=>p.category===RJ.currentCategory);
  if (q) list=list.filter(p=>(p.title+p.city+p.description).toLowerCase().includes(q));
  renderPlaces(list);
}

function renderPlaces(places) {
  const grid = document.querySelector('.places-grid');
  if (!grid) return;
  const cnt = document.getElementById('places-count');
  if (cnt) cnt.textContent = `${places.length} place${places.length!==1?'s':''} found`;
  if (!places.length) {
    grid.innerHTML='<div class="empty" style="grid-column:1/-1"><div class="empty-ico">🔍</div><h3>No places found</h3><p>Try a different filter</p></div>';
    return;
  }
  grid.innerHTML = places.map(p => `
    <article class="pc fade-up" onclick="openPlaceModal(${JSON.stringify(p).replace(/"/g,'&quot;')})">
      <div class="pc-img-w">
        <img class="pc-img" src="${esc(p.image||'')}" alt="${esc(p.title)}" loading="lazy"
             onerror="this.src='https://images.unsplash.com/photo-1524492412937-b28074a5d7da?w=600&q=75'">
        <div class="pc-badges">
          <span class="badge ${p.category==='hidden'?'b-gold':'b-orange'}">${p.category==='hidden'?'💎 Hidden':'⭐ Famous'}</span>
          <span class="pc-rating">⭐ ${p.rating||'New'}</span>
        </div>
      </div>
      <div class="pc-body">
        <div class="pc-city">📍 ${esc(p.city)}</div>
        <h3 class="pc-title">${esc(p.title)}</h3>
        <p class="pc-desc">${esc(p.description)}</p>
      </div>
      <div class="pc-foot">
        <span style="font-size:.78rem;color:var(--green);font-weight:600">🎟️ ${esc(p.entry_fee||'Free')}</span>
        <span style="font-size:.76rem;color:var(--muted)">${p.review_count||0} reviews</span>
      </div>
    </article>`).join('');
  initAnim();
}

let _curPlace = null;
function openPlaceModal(p) {
  _curPlace = p;
  const ov = document.getElementById('place-mo');
  if (!ov) return;
  ov.querySelector('.m-img').src = p.image||'';
  ov.querySelector('.m-img').onerror = function() { this.src='https://images.unsplash.com/photo-1524492412937-b28074a5d7da?w=800&q=75'; };
  ov.querySelector('.m-city').textContent = '📍 '+p.city;
  ov.querySelector('.m-title').textContent = p.title;
  ov.querySelector('.m-desc').textContent = p.description;
  ov.querySelector('.m-fee').textContent = 'Entry: '+(p.entry_fee||'Free');
  ov.querySelector('.m-best').textContent = p.best_time ? '🗓️ Best: '+p.best_time : '';
  const mlink = ov.querySelector('.m-map');
  if (mlink && p.latitude && p.longitude) {
    mlink.href=`https://maps.google.com/?q=${p.latitude},${p.longitude}`;
    mlink.style.display='inline-flex';
  } else if (mlink) mlink.style.display='none';
  // Load reviews if hidden place
  const rid = String(p.id).startsWith('h') ? parseInt(p.id.slice(1)) : null;
  const revSection = ov.querySelector('.review-section');
  if (revSection) revSection.style.display = rid ? 'block' : 'none';
  if (rid) { loadPlaceReviews(rid); ov.querySelector('#submit-p-review')?.setAttribute('data-pid', rid); }
  ov.classList.add('open'); document.body.style.overflow='hidden';
}
function closePlaceModal() { document.getElementById('place-mo')?.classList.remove('open'); document.body.style.overflow=''; }

async function loadPlaceReviews(pid) {
  const el = document.getElementById('place-reviews-list');
  if (!el) return;
  el.innerHTML = '<div style="text-align:center;padding:16px;color:var(--muted)">Loading...</div>';
  const {ok,data} = await api(`/api/places/${pid}/reviews`);
  if (!ok) return;
  if (!data.reviews.length) { el.innerHTML='<p style="color:var(--muted);font-size:.84rem;text-align:center;padding:12px">No reviews yet. Be the first!</p>'; return; }
  el.innerHTML = data.reviews.map(r=>`
    <div style="padding:10px 0;border-bottom:1px solid var(--light)">
      <div style="display:flex;justify-content:space-between;margin-bottom:3px">
        <strong style="font-size:.84rem">${esc(r.reviewer)}</strong>
        <span style="color:var(--gold)">${'⭐'.repeat(r.rating)}</span>
      </div>
      ${r.comment?`<p style="font-size:.82rem;color:var(--muted)">${esc(r.comment)}</p>`:''}
      <span style="font-size:.72rem;color:var(--muted)">${r.date}</span>
    </div>`).join('');
}

document.addEventListener('click', async e => {
  const btn = e.target.closest('#submit-p-review');
  if (!btn) return;
  if (!RJ.user) { showToast('Please login to review','info'); return; }
  const pid = btn.dataset.pid;
  const rating = document.querySelector('input[name="pr"]:checked')?.value;
  const comment = document.getElementById('pr-comment')?.value.trim()||'';
  if (!rating) { showToast('Please select a rating','error'); return; }
  setBtn(btn, true);
  const {ok,data} = await api(`/api/places/${pid}/reviews`,{method:'POST',body:{rating:parseInt(rating),comment}});
  setBtn(btn, false);
  if (ok && data.success) { showToast(data.message,'success'); loadPlaceReviews(pid); }
  else showToast(data.message,'error');
});

/* ── Guides ─────────────────────────────────────── */
function initGuides() {
  if (!document.querySelector('.guides-grid')) return;
  loadGuides();
  document.getElementById('city-filter-guides')?.addEventListener('change', e => loadGuides(e.target.value));
}

async function loadGuides(city='') {
  const grid = document.querySelector('.guides-grid');
  if (!grid) return;
  grid.innerHTML = '<div class="skel" style="height:340px;border-radius:14px"></div>'.repeat(6);
  const url = city&&city!=='all' ? `/api/guides?city=${encodeURIComponent(city)}` : '/api/guides';
  const {ok,data} = await api(url);
  if (!ok||!data.success) { grid.innerHTML='<div class="empty" style="grid-column:1/-1"><div class="empty-ico">👤</div><h3>Could not load guides</h3></div>'; return; }
  if (!data.guides.length) { grid.innerHTML='<div class="empty" style="grid-column:1/-1"><div class="empty-ico">🔍</div><h3>No guides found</h3></div>'; return; }
  grid.innerHTML = data.guides.map(g => `
    <div class="gc fade-up">
      ${g.featured?'<div style="background:linear-gradient(135deg,var(--orange),var(--gold));color:white;font-size:.7rem;font-weight:700;padding:5px 14px;text-align:center;margin:-20px -20px 16px">⭐ FEATURED GUIDE</div>':''}
      <div class="gc-photo-w">
        <img class="gc-photo" src="${esc(g.photo)}" alt="${esc(g.name)}" onerror="this.src='https://ui-avatars.com/api/?name=${encodeURIComponent(g.name)}&background=E65A28&color=fff&size=150'">
        ${g.verified?'<div class="gc-badge">✓</div>':''}
      </div>
      <div class="gc-name">${esc(g.name)}</div>
      <div class="gc-city">📍 ${esc(g.city)}</div>
      <div class="gc-langs">${g.languages.map(l=>`<span class="lang-tag">${esc(l)}</span>`).join('')}</div>
      <div style="display:flex;align-items:center;gap:12px;color:var(--muted);font-size:.8rem;margin-bottom:10px">
        <span>⭐ ${g.rating||'New'} ${g.review_count?`(${g.review_count})`:''}
        </span><span>🗓️ ${g.experience}yr</span>
        <span class="badge ${g.verified?'b-gold':'b-gray'}">${g.verified?'✅ Verified':'Unverified'}</span>
      </div>
      <p style="font-size:.81rem;color:var(--muted);margin-bottom:13px;line-height:1.55">${esc((g.bio||'').slice(0,100))}...</p>
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:7px">
        <div><span class="gc-price">${fmt(g.price)}</span><span style="font-size:.71rem;color:var(--muted)">/day</span></div>
        <div style="display:flex;gap:6px">
          <button class="btn btn-ghost btn-sm" onclick="openGuideReviews(${g.id},'${esc(g.name)}')">⭐ Reviews</button>
          <button class="btn btn-primary btn-sm" onclick="openBookingModal(${JSON.stringify(g).replace(/"/g,'&quot;')})">Book Now</button>
        </div>
      </div>
    </div>`).join('');
  initAnim();
}

let _bkGuide = null;
function openBookingModal(g) {
  _bkGuide = g;
  const ov = document.getElementById('bk-mo');
  if (!ov) return;
  ov.querySelector('.bk-name').textContent = g.name;
  ov.querySelector('.bk-city').textContent = g.city;
  ov.querySelector('.bk-price').textContent = fmt(g.price)+'/day';
  const di = ov.querySelector('#bk-date');
  if (di) { const t=new Date(); t.setDate(t.getDate()+1); di.min=t.toISOString().split('T')[0]; }
  ov.classList.add('open'); document.body.style.overflow='hidden';
}

async function confirmBooking() {
  if (!RJ.user) { showToast('Please login to book','info'); setTimeout(()=>window.location.href='/auth',1500); return; }
  const date = document.getElementById('bk-date')?.value;
  const msg  = document.getElementById('bk-msg')?.value||'';
  if (!date) { showToast('Please select a date','error'); return; }
  const btn = document.getElementById('bk-confirm');
  setBtn(btn, true);
  const {ok,data} = await api('/api/guides/book',{method:'POST',body:{guide_id:_bkGuide.id,date,message:msg,payment_id:'PENDING'}});
  setBtn(btn, false);
  if (ok && data.success) {
    showToast(data.message,'success');
    document.getElementById('bk-mo')?.classList.remove('open');
    document.body.style.overflow='';
  } else showToast(data.message,'error');
}

async function openGuideReviews(gid, gname) {
  const ov = document.getElementById('rev-mo');
  if (!ov) return;
  ov.querySelector('.rev-guide-name').textContent = gname;
  ov.querySelector('#submit-g-review')?.setAttribute('data-gid', gid);
  ov.classList.add('open'); document.body.style.overflow='hidden';
  const list = ov.querySelector('#g-reviews-list');
  list.innerHTML = '<div style="text-align:center;padding:16px;color:var(--muted)">Loading...</div>';
  const {ok,data} = await api(`/api/guides/${gid}/reviews`);
  if (!ok) return;
  list.innerHTML = !data.reviews.length
    ? '<p style="color:var(--muted);font-size:.84rem;text-align:center;padding:12px">No reviews yet.</p>'
    : data.reviews.map(r=>`<div style="padding:10px 0;border-bottom:1px solid var(--light)"><div style="display:flex;justify-content:space-between;margin-bottom:3px"><strong style="font-size:.84rem">${esc(r.reviewer)}</strong><span style="color:var(--gold)">${'⭐'.repeat(r.rating)}</span></div>${r.comment?`<p style="font-size:.82rem;color:var(--muted)">${esc(r.comment)}</p>`:''}<span style="font-size:.72rem;color:var(--muted)">${r.date}</span></div>`).join('');
}

document.addEventListener('click', async e => {
  const btn = e.target.closest('#submit-g-review');
  if (!btn) return;
  if (!RJ.user) { showToast('Please login to review','info'); return; }
  const gid = btn.dataset.gid;
  const rating = document.querySelector('input[name="gr"]:checked')?.value;
  const comment = document.getElementById('gr-comment')?.value.trim()||'';
  if (!rating) { showToast('Please select a rating','error'); return; }
  setBtn(btn, true);
  const {ok,data} = await api(`/api/guides/${gid}/reviews`,{method:'POST',body:{rating:parseInt(rating),comment}});
  setBtn(btn, false);
  if (ok && data.success) { showToast(data.message,'success'); openGuideReviews(gid, document.querySelector('.rev-guide-name')?.textContent); }
  else showToast(data.message,'error');
});

/* ── AI Chat ─────────────────────────────────────── */
function initAI() {
  const inp = document.getElementById('chat-input');
  if (!inp) return;
  addBotMsg(`**Welcome to RajYatra AI! 🏰**

I'm your expert guide to Rajasthan, India's most colorful state.

**Ask me anything:**
- 🗺️ "Plan a 3-day trip to Jaipur"
- 🍽️ "Best food to eat in Jodhpur?"
- 🏰 "History of Mehrangarh Fort?"
- 💰 "Budget travel tips for Rajasthan?"
- 🎪 "When is the Pushkar Camel Fair?"

What would you like to explore today?`);

  const preset = new URLSearchParams(window.location.search).get('q');
  if (preset) setTimeout(()=>{inp.value=preset; sendMsg();}, 600);

  document.getElementById('send-btn')?.addEventListener('click', sendMsg);
  inp.addEventListener('keydown', e => { if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMsg();} });
  inp.addEventListener('input', () => { inp.style.height='auto'; inp.style.height=Math.min(inp.scrollHeight,100)+'px'; });
  document.querySelectorAll('.chip[data-prompt]').forEach(c => c.addEventListener('click', () => { inp.value=c.dataset.prompt; inp.focus(); }));
}

function addBotMsg(text) {
  const c = document.getElementById('chat-msgs');
  if (!c) return;
  const d = document.createElement('div');
  d.className = 'msg bot';
  d.innerHTML = `<div class="msg-ava">🤖</div><div class="msg-b">${formatMD(text)}</div>`;
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}

function addUserMsg(text) {
  const c = document.getElementById('chat-msgs');
  if (!c) return;
  const d = document.createElement('div');
  d.className = 'msg user';
  d.innerHTML = `<div class="msg-b">${esc(text)}</div><div class="msg-ava">👤</div>`;
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}

function showTyping() {
  const c = document.getElementById('chat-msgs');
  if (!c) return;
  const d = document.createElement('div'); d.id='typ'; d.className='msg bot';
  d.innerHTML = '<div class="msg-ava">🤖</div><div class="typing"><span></span><span></span><span></span></div>';
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}

async function sendMsg() {
  const inp = document.getElementById('chat-input');
  const txt = inp?.value.trim();
  if (!txt) return;
  addUserMsg(txt);
  RJ.chatHistory.push({role:'user',content:txt});
  inp.value=''; inp.style.height='auto';
  const btn = document.getElementById('send-btn');
  if (btn) btn.disabled = true;
  showTyping();
  const {ok,data} = await api('/api/ai/chat',{method:'POST',body:{message:txt,history:RJ.chatHistory.slice(-10)}});
  document.getElementById('typ')?.remove();
  if (btn) btn.disabled = false;
  if (ok && data.response) { RJ.chatHistory.push({role:'assistant',content:data.response}); addBotMsg(data.response); }
  else addBotMsg('Sorry, I encountered an error. Please try again.');
}

/* ── Upload ─────────────────────────────────────── */
function initUpload() {
  const dz = document.getElementById('dropzone');
  if (!dz) return;
  const fi = document.getElementById('img-input');
  const prev = document.getElementById('up-prev');
  const prvImg = document.getElementById('prev-img');
  const rm = document.getElementById('up-rm');
  const cs = document.getElementById('city-sel');
  if (cs) { cs.innerHTML='<option value="">Select a city...</option>'; RJ.CITIES.forEach(c=>{const o=document.createElement('option');o.value=c;o.textContent=c;cs.appendChild(o);}); }
  dz.addEventListener('click', () => fi?.click());
  fi?.addEventListener('change', e => e.target.files[0] && handleFile(e.target.files[0]));
  dz.addEventListener('dragover', e => {e.preventDefault();dz.classList.add('drag');});
  dz.addEventListener('dragleave', () => dz.classList.remove('drag'));
  dz.addEventListener('drop', e => {e.preventDefault();dz.classList.remove('drag');e.dataTransfer.files[0]&&handleFile(e.dataTransfer.files[0]);});
  function handleFile(f) {
    if (!f.type.startsWith('image/')) {showToast('Only image files are allowed','error');return;}
    if (f.size>5*1024*1024) {showToast('Image must be under 5MB','error');return;}
    const r=new FileReader();
    r.onload=e=>{prvImg.src=e.target.result;prev.style.display='block';dz.style.display='none';};
    r.readAsDataURL(f);
  }
  rm?.addEventListener('click',()=>{prev.style.display='none';dz.style.display='block';if(fi)fi.value='';});
  document.getElementById('detect-loc')?.addEventListener('click', function() {
    setBtn(this, true);
    getLoc(c=>{setBtn(this,false,'📍 Auto-Detect Location');document.getElementById('lat-i').value=c.lat.toFixed(6);document.getElementById('lng-i').value=c.lng.toFixed(6);showToast('Location detected!','success');},err=>{setBtn(this,false,'📍 Auto-Detect Location');showToast(err,'error');});
  });
  document.getElementById('upload-form')?.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]');
    const fd=new FormData(f);
    if (fi?.files[0]) fd.set('image',fi.files[0]);
    setBtn(btn,true);
    const {ok,data}=await api('/api/places/upload',{method:'POST',body:fd});
    setBtn(btn,false);
    if(ok&&data.success){showToast(data.message,'success');setTimeout(()=>window.location.href='/profile',2000);}
    else showToast(data.message,'error');
  });
}

/* ── Profile ─────────────────────────────────────── */
function initProfile() {
  if (!document.querySelector('.prof-head')) return;
  loadProfile();
  document.querySelectorAll('.prof-tab').forEach(t => {
    t.addEventListener('click', () => {
      document.querySelectorAll('.prof-tab').forEach(x=>x.classList.remove('active'));
      document.querySelectorAll('.prof-panel').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      document.getElementById('pp-'+t.dataset.p)?.classList.add('active');
    });
  });
}

async function loadProfile() {
  const {ok,data}=await api('/api/profile/data');
  if(!ok||!data.success) return;
  const p=data.profile;
  const s=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v;};
  s('pn',p.name);s('pe',p.email);s('pp',p.phone);s('pt',p.tier+' Plan');s('ps','Member since '+p.member_since);
  const pic=document.getElementById('pp-img');if(pic)pic.src=p.profile_pic;
  const rb=document.getElementById('p-role');if(rb){rb.textContent=p.role;rb.className='badge '+(p.role==='super_admin'?'b-red':p.role==='admin'?'b-orange':p.role==='guide'?'b-purple':'b-blue');}
  const bTb=document.querySelector('#pp-bookings tbody');
  if(bTb)bTb.innerHTML=!data.bookings.length?`<tr><td colspan="7" style="text-align:center;padding:32px;color:var(--muted)">No bookings yet</td></tr>`:
    data.bookings.map(b=>`<tr><td>#${b.id}</td><td>${esc(b.guide_name)}</td><td>${b.date}</td><td>${fmt(b.amount)}</td><td><span class="badge ${b.status==='confirmed'?'b-green':b.status==='rejected'?'b-red':'b-orange'}">${b.status}</span></td><td><span class="badge ${b.guide_response==='accepted'?'b-green':b.guide_response==='rejected'?'b-red':'b-gray'}">${b.guide_response}</span></td><td>${b.guide_response==='accepted'?`<a href="tel:${b.guide_phone}" class="btn btn-success btn-sm">📞 Call Guide</a>`:''}</td></tr>`).join('');
  const pTb=document.querySelector('#pp-places tbody');
  if(pTb)pTb.innerHTML=!data.places.length?`<tr><td colspan="4" style="text-align:center;padding:32px;color:var(--muted)">No uploads yet</td></tr>`:
    data.places.map(pl=>`<tr><td>${esc(pl.title)}</td><td>${esc(pl.city)}</td><td>${pl.date}</td><td><span class="badge ${pl.status==='approved'?'b-green':pl.status==='rejected'?'b-red':'b-orange'}">${pl.status}</span></td></tr>`).join('');
  const iDiv=document.getElementById('pp-itin-content');
  if(iDiv)iDiv.innerHTML=!data.itineraries.length?`<div class="empty"><div class="empty-ico">🗺️</div><h3>No saved itineraries</h3><p>Chat with AI to plan your trip!</p><a href="/ai-assistant" class="btn btn-primary mt-16">Open AI Guide</a></div>`:
    data.itineraries.map(i=>`<div class="admin-card mb-16"><div class="admin-card-body"><div style="display:flex;justify-content:space-between;margin-bottom:7px"><h4>${esc(i.title)}</h4><span class="muted">${i.date}</span></div><p style="font-size:.84rem;color:var(--muted)">${esc(i.content.slice(0,200))}...</p></div></div>`).join('');
  // Guide application status
  if (data.guide_app) {
    const gaDiv = document.getElementById('pp-guide-app');
    if (gaDiv) {
      const ga=data.guide_app;
      gaDiv.innerHTML=`<div style="background:${ga.status==='approved'?'var(--green-pale)':ga.status==='rejected'?'var(--red-pale)':'var(--gold-pale)'};border-radius:var(--r-sm);padding:14px 18px;border:1px solid ${ga.status==='approved'?'var(--green)':ga.status==='rejected'?'var(--red)':'var(--gold)'}">
        <div style="font-weight:700;margin-bottom:4px">Guide Application Status: <span class="badge ${ga.status==='approved'?'b-green':ga.status==='rejected'?'b-red':'b-gold'}">${ga.status}</span></div>
        <div class="muted">City: ${esc(ga.city)} • Submitted: ${ga.created}</div>
        ${ga.note?`<div style="margin-top:6px;font-size:.84rem">Admin note: ${esc(ga.note)}</div>`:''}
      </div>`;
    }
  }
}

/* ── Become Guide ────────────────────────────────── */
function initBecomeGuide() {
  const form = document.getElementById('guide-app-form');
  if (!form) return;
  const cs=document.getElementById('guide-city');
  if(cs){cs.innerHTML='<option value="">Select your expert city</option>';RJ.CITIES.forEach(c=>{const o=document.createElement('option');o.value=c;o.textContent=c;cs.appendChild(o);});}
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const f=e.target, btn=f.querySelector('[type=submit]');
    const langs=f.langs.value.split(',').map(s=>s.trim()).filter(Boolean);
    setBtn(btn,true);
    const {ok,data}=await api('/api/guide-application',{method:'POST',body:{name:f.gname.value,phone:f.phone.value,email:f.email.value,city:f.city.value,languages:langs,experience:f.exp.value,price:f.price.value,bio:f.bio.value}});
    setBtn(btn,false);
    if(ok&&data.success){showToast(data.message,'success');setTimeout(()=>window.location.href='/profile',2500);}
    else showToast(data.message,'error');
  });
}

/* ── Guide Portal ────────────────────────────────── */
function initGuidePortal() {
  if (!document.getElementById('gp-overview')) return;
  loadGuideProfile();
  loadGuideBookings('all');
  document.querySelectorAll('.portal-nav').forEach(n => {
    n.addEventListener('click',()=>{
      document.querySelectorAll('.portal-nav').forEach(x=>x.classList.remove('active'));
      document.querySelectorAll('.portal-panel').forEach(x=>x.classList.remove('active'));
      n.classList.add('active');
      document.getElementById('gp-'+n.dataset.p)?.classList.add('active');
    });
  });
  document.getElementById('bk-status-filter')?.addEventListener('change',e=>loadGuideBookings(e.target.value));
  document.getElementById('vr-form-guide')?.addEventListener('submit', submitVerifyRequest);
}

async function loadGuideProfile() {
  const {ok,data}=await api('/api/guide-portal/profile');
  if(!ok||!data.success) return;
  const g=data.guide;
  const s=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v;};
  s('gp-name',g.name);s('gp-city',g.city);s('gp-rating',g.rating?`⭐ ${g.rating} (${g.review_count} reviews)`:'No reviews yet');
  s('gp-price',fmt(g.price)+'/day');s('gp-revenue',fmt(g.total_revenue));
  s('gp-commission',g.commission_rate+'%');
  const vbadge=document.getElementById('gp-verify-badge');
  if(vbadge){vbadge.textContent=g.verified?'✅ Verified':'❌ Not Verified';vbadge.className='badge '+(g.verified?'b-gold':'b-red');}
  const vrSec=document.getElementById('vr-section');
  if(vrSec){
    if(g.verified){vrSec.innerHTML='<div class="badge b-gold" style="font-size:.9rem;padding:10px 18px">✅ You are a Verified Guide!</div>';}
    else if(g.has_pending_verify){vrSec.innerHTML='<div class="badge b-orange" style="font-size:.9rem;padding:10px 18px">⏳ Verification Request Pending — Admin is reviewing</div>';}
    else if(!g.fee_paid){vrSec.innerHTML=`<div style="background:var(--gold-pale);border:1px solid var(--gold);border-radius:var(--r-sm);padding:14px"><p style="font-size:.875rem;color:var(--dark);margin-bottom:10px"><strong>To get Verified Badge:</strong> You need to purchase a subscription plan first, then send a verification request.</p><a href="/pricing" class="btn btn-gold btn-sm">💎 Get Subscription Plan</a></div>`;}
    else{vrSec.innerHTML=`<div style="background:var(--green-pale);border:1px solid var(--green);border-radius:var(--r-sm);padding:14px"><p style="font-size:.875rem;color:var(--green);margin-bottom:10px">✅ Payment verified! You can now send a verification request to admin.</p><form id="vr-form-guide"><div class="fg"><label class="fl">Message to Admin (optional)</label><textarea name="vmsg" class="fc" rows="2" placeholder="Add any additional info for your verification..."></textarea></div><button type="submit" class="btn btn-primary">📤 Send Verification Request</button></form></div>`;
    document.getElementById('vr-form-guide')?.addEventListener('submit', submitVerifyRequest);}
  }
}

async function submitVerifyRequest(e) {
  e.preventDefault();
  const f=e.target, btn=f.querySelector('[type=submit]');
  const msg=f.vmsg?.value?.trim()||'';
  setBtn(btn,true);
  const {ok,data}=await api('/api/guide-portal/verification-request',{method:'POST',body:{payment_id:'SUBSCRIPTION_PAID',message:msg}});
  setBtn(btn,false);
  if(ok&&data.success){showToast(data.message,'success');loadGuideProfile();}
  else showToast(data.message,'error');
}

async function loadGuideBookings(status='all') {
  const container=document.getElementById('guide-bookings-list');
  if(!container)return;
  container.innerHTML='<div style="text-align:center;padding:24px;color:var(--muted)">Loading...</div>';
  const url=status&&status!=='all'?`/api/guide-portal/bookings?status=${status}`:'/api/guide-portal/bookings';
  const {ok,data}=await api(url);
  if(!ok||!data.success){container.innerHTML='<div class="empty"><p>Could not load bookings</p></div>';return;}
  if(!data.bookings.length){container.innerHTML='<div class="empty"><div class="empty-ico">📅</div><h3>No bookings yet</h3><p>Bookings will appear here when tourists request you!</p></div>';return;}
  container.innerHTML=data.bookings.map(b=>`
    <div class="bk-req ${b.guide_response==='pending'?'pending':b.guide_response==='accepted'?'confirmed':'rejected'}">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px;margin-bottom:12px">
        <div>
          <div style="font-weight:700;font-size:.95rem">${esc(b.tourist_name)}</div>
          <div class="muted">📅 ${b.date} • ${fmt(b.amount)} (net: ${fmt(b.net)})</div>
          ${b.message?`<div style="font-size:.84rem;color:var(--dark);margin-top:4px;font-style:italic">"${esc(b.message)}"</div>`:''}
        </div>
        <span class="badge ${b.guide_response==='accepted'?'b-green':b.guide_response==='rejected'?'b-red':'b-gold'}">${b.guide_response}</span>
      </div>
      ${b.guide_response==='pending'?`
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <div style="display:flex;gap:8px">
            <button class="btn btn-success btn-sm" onclick="respondBooking(${b.id},'accepted')">✅ Accept</button>
            <button class="btn btn-danger btn-sm" onclick="respondBooking(${b.id},'rejected')">❌ Decline</button>
          </div>
          <div style="display:flex;gap:8px;align-items:center">
            <a href="tel:${b.tourist_phone}" class="btn btn-outline btn-sm">📞 ${esc(b.tourist_phone)}</a>
            <a href="mailto:${b.tourist_email}" class="btn btn-ghost btn-sm">✉️ Email</a>
          </div>
        </div>`:
      b.guide_response==='accepted'?`<div style="display:flex;gap:8px;flex-wrap:wrap"><a href="tel:${b.tourist_phone}" class="btn btn-success btn-sm">📞 Call Tourist</a><a href="mailto:${b.tourist_email}" class="btn btn-outline btn-sm">✉️ Email Tourist</a></div>`:
      b.guide_note?`<div class="muted" style="font-size:.82rem">Note: ${esc(b.guide_note)}</div>`:'' }
    </div>`).join('');
}

async function respondBooking(id, response) {
  const note=prompt(response==='rejected'?'Reason for declining (optional):':null)||'';
  const {ok,data}=await api(`/api/guide-portal/bookings/${id}/respond`,{method:'POST',body:{response,note}});
  if(ok&&data.success){showToast(data.message,'success');loadGuideBookings(document.getElementById('bk-status-filter')?.value||'all');}
  else showToast(data.message,'error');
}

/* ── Payment ─────────────────────────────────────── */
async function initiatePurchase(plan) {
  if(!RJ.user){showToast('Please login first!','error');setTimeout(()=>window.location.href='/auth',1500);return;}
  const btn=document.querySelector(`[data-plan="${plan}"]`);
  setBtn(btn,true);
  const {ok,data}=await api('/api/payment/create-order',{method:'POST',body:{plan}});
  setBtn(btn,false);
  if(!ok||!data.success){showToast('Could not initiate payment','error');return;}
  if(typeof Razorpay==='undefined'){showToast('Payment gateway not loaded. Refresh page.','error');return;}
  new Razorpay({
    key:data.key,amount:data.amount,currency:data.currency,
    name:data.name,description:data.description,order_id:data.order_id,
    prefill:{name:RJ.user.name,email:RJ.user.email},
    theme:{color:'#E65A28'},
    handler:async r=>{
      const v=await api('/api/payment/verify',{method:'POST',body:{razorpay_payment_id:r.razorpay_payment_id,razorpay_order_id:r.razorpay_order_id,razorpay_signature:r.razorpay_signature,plan}});
      if(v.ok&&v.data.success){showToast(v.data.message,'success');setTimeout(()=>window.location.reload(),1800);}
      else showToast('Payment could not be verified. Contact support.','error');
    },
    modal:{ondismiss:()=>showToast('Payment cancelled.','info')}
  }).open();
}

/* ── Admin ───────────────────────────────────────── */
function initAdmin() {
  if (!document.querySelector('.admin-page')) return;
  loadAdminStats();
  loadAdminPlaces('pending');
  document.querySelectorAll('.admin-tab').forEach(t=>{
    t.addEventListener('click',()=>{
      document.querySelectorAll('.admin-tab').forEach(x=>x.classList.remove('active'));
      document.querySelectorAll('.admin-panel').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      document.getElementById('ap-'+t.dataset.p)?.classList.add('active');
      if(t.dataset.p==='users')loadAdminUsers();
      if(t.dataset.p==='guides')loadAdminGuides();
      if(t.dataset.p==='bookings')loadAdminBookings();
      if(t.dataset.p==='applications')loadApplications();
      if(t.dataset.p==='verify')loadVerifyRequests();
      if(t.dataset.p==='reviews')loadAdminReviews();
    });
  });
  document.getElementById('places-status-f')?.addEventListener('change',e=>loadAdminPlaces(e.target.value));
  document.getElementById('user-search')?.addEventListener('input',deb(()=>loadAdminUsers(document.getElementById('user-search').value),380));
  document.getElementById('add-guide-form')?.addEventListener('submit',adminAddGuide);
  document.getElementById('load-locs-btn')?.addEventListener('click',loadAdminLocations);
}

async function loadAdminStats() {
  const {ok,data}=await api('/api/admin/stats');if(!ok)return;
  const s=data.stats;
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v;};
  set('as-users',s.total_users);set('as-blocked',s.blocked_users);
  set('as-pending',s.pending_places);set('as-guides',s.total_guides);
  set('as-bookings',s.total_bookings);set('as-apps',s.pending_applications);
  set('as-verify',s.pending_verify_req);set('as-reviews',s.total_reviews);
}

async function loadAdminPlaces(status='pending') {
  const c=document.getElementById('admin-places-list');if(!c)return;
  c.innerHTML='<div style="text-align:center;padding:24px;color:var(--muted)">Loading...</div>';
  const {ok,data}=await api(`/api/admin/places?status=${status}`);
  if(!ok)return;
  if(!data.places.length){c.innerHTML=`<div class="empty"><div class="empty-ico">✅</div><h3>No ${status} places</h3></div>`;return;}
  c.innerHTML=data.places.map(p=>`
    <div class="admin-card" id="ap-${p.id}">
      <div class="admin-card-head">
        <div>
          <h4>${esc(p.title)}</h4>
          <div class="muted">📍 ${esc(p.city)} • By: <strong>${esc(p.uploader)}</strong> (${esc(p.uploader_email)}) • ${p.date}</div>
        </div>
        <div style="display:flex;gap:6px;align-items:center">
          ${p.is_featured?'<span class="badge b-gold">⭐ Featured</span>':''}
          <span class="badge ${p.status==='pending'?'b-orange':p.status==='approved'||p.status==='featured'?'b-green':'b-red'}">${p.status}</span>
        </div>
      </div>
      <div class="admin-card-body">
        ${p.image_url?`
          <div style="margin-bottom:12px">
            <img src="${esc(p.image_url)}" class="img-thumb" onclick="openLightbox('${esc(p.image_url)}')" title="Click to enlarge">
            <div class="muted" style="font-size:.73rem;margin-top:3px">Click image to enlarge</div>
          </div>`:'<div class="muted mb-8" style="font-size:.82rem">📷 No image uploaded</div>'}
        <p style="font-size:.84rem;color:var(--muted);margin-bottom:10px">${esc(p.description.slice(0,350))}</p>
        ${p.latitude&&p.longitude?`
          <a href="https://maps.google.com/?q=${p.latitude},${p.longitude}" target="_blank" class="btn btn-outline btn-sm mb-16" style="display:inline-flex">
            🗺️ Verify on Google Maps (${p.latitude.toFixed(4)}, ${p.longitude.toFixed(4)})
          </a>`:
          '<div class="badge b-red mb-16" style="font-size:.8rem">⚠️ No GPS coordinates — cannot verify on map</div>'}
        ${p.status==='pending'||p.status==='approved'?`
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <input type="text" id="note-${p.id}" class="fc" placeholder="Admin note (optional)" style="flex:1;min-width:200px;max-width:360px">
            ${p.status==='pending'?`<button class="btn btn-success btn-sm" onclick="placeAction(${p.id},'approve')">✅ Approve</button>`:''}
            <button class="btn btn-danger btn-sm" onclick="placeAction(${p.id},'reject')">❌ Reject</button>
            ${p.status==='approved'&&!p.is_featured?`<button class="btn btn-gold btn-sm" onclick="placeAction(${p.id},'feature')">⭐ Feature</button>`:''}
            ${p.is_featured?`<button class="btn btn-ghost btn-sm" onclick="placeAction(${p.id},'unfeature')">Remove Feature</button>`:''}
          </div>`:''}
      </div>
    </div>`).join('');
}

async function placeAction(id,action) {
  const note=document.getElementById(`note-${id}`)?.value||'';
  const {ok,data}=await api(`/api/admin/places/${id}/action`,{method:'POST',body:{action,note}});
  if(ok&&data.success){showToast(data.message,'success');document.getElementById(`ap-${id}`)?.remove();loadAdminStats();}
  else showToast(data.message,'error');
}

// Image lightbox
function openLightbox(url) {
  let lb=document.getElementById('lightbox');
  if(!lb){lb=document.createElement('div');lb.id='lightbox';lb.className='lightbox';lb.innerHTML='<img src="" alt="Full size image"><button class="lightbox-close" onclick="closeLightbox()">✕</button>';document.body.appendChild(lb);lb.addEventListener('click',e=>{if(e.target===lb)closeLightbox();});}
  lb.querySelector('img').src=url;lb.classList.add('open');document.body.style.overflow='hidden';
}
function closeLightbox(){document.getElementById('lightbox')?.classList.remove('open');document.body.style.overflow='';}

async function loadAdminUsers(search='') {
  const tb=document.querySelector('#admin-users-tbl tbody');if(!tb)return;
  tb.innerHTML=`<tr><td colspan="8" style="text-align:center;padding:24px;color:var(--muted)">Loading...</td></tr>`;
  const {ok,data}=await api(`/api/admin/users?search=${encodeURIComponent(search)}`);if(!ok)return;
  tb.innerHTML=!data.users.length?`<tr><td colspan="8" style="text-align:center;padding:24px;color:var(--muted)">No users found</td></tr>`:
    data.users.map(u=>`<tr>
      <td>#${u.id}</td>
      <td><div style="font-weight:600">${esc(u.name)}</div><div class="muted">${esc(u.email)}</div></td>
      <td>${esc(u.phone)}</td>
      <td><span class="badge ${u.tier==='Regular'?'b-gold':u.tier==='Student'?'b-blue':'b-gray'}">${u.tier}</span></td>
      <td><span class="badge ${u.is_blocked?'b-red':'b-green'}">${u.is_blocked?'Blocked':'Active'}</span></td>
      <td class="muted" style="font-size:.78rem">${u.last_seen}</td>
      <td>${u.joined}</td>
      <td>
        <div style="display:flex;gap:5px;flex-wrap:wrap">
          <button class="btn btn-${u.is_blocked?'success':'danger'} btn-sm" onclick="adminBlock(${u.id},'${u.is_blocked?'unblock':'block'}','${esc(u.name)}')">${u.is_blocked?'Unblock':'Block'}</button>
          <select class="fc btn-sm" style="padding:5px 8px;height:auto;width:auto" onchange="adminPlan(${u.id},this.value,this)">
            <option value="">Plan...</option>
            <option value="0" ${u.tier==='Free'?'selected':''}>Free</option>
            <option value="1" ${u.tier==='Student'?'selected':''}>Student</option>
            <option value="2" ${u.tier==='Regular'?'selected':''}>Regular</option>
          </select>
        </div>
      </td>
    </tr>`).join('');
}

async function adminBlock(id,action,name){
  if(!confirm(`${action==='block'?'Block':'Unblock'} "${name}"?`))return;
  const{ok,data}=await api(`/api/admin/users/${id}/block`,{method:'POST',body:{action}});
  if(ok&&data.success){showToast(data.message,'success');loadAdminUsers(document.getElementById('user-search')?.value||'');}
  else showToast(data.message,'error');
}
async function adminPlan(id,tier,sel){
  if(tier==='')return;
  const{ok,data}=await api(`/api/admin/users/${id}/plan`,{method:'POST',body:{tier:parseInt(tier)}});
  if(ok&&data.success)showToast(data.message,'success');
  else{showToast(data.message,'error');sel.value='';}
}

async function adminAddGuide(e){
  e.preventDefault();
  const f=e.target,btn=f.querySelector('[type=submit]');
  const langs=f.langs.value.split(',').map(s=>s.trim()).filter(Boolean);
  setBtn(btn,true);
  const{ok,data}=await api('/api/admin/guides',{method:'POST',body:{name:f.gname.value,phone:f.phone.value,email:f.email.value,city:f.city.value,experience:f.exp.value,price:f.price.value,languages:langs,bio:f.bio.value,tier:'basic'}});
  setBtn(btn,false);
  if(ok&&data.success){showToast(data.message,'success');f.reset();loadAdminGuides();}
  else showToast(data.message,'error');
}

async function loadAdminGuides(){
  const tb=document.querySelector('#admin-guides-tbl tbody');if(!tb)return;
  const{ok,data}=await api('/api/admin/guides');if(!ok)return;
  tb.innerHTML=!data.guides.length?`<tr><td colspan="8" style="text-align:center;padding:24px;color:var(--muted)">No guides yet</td></tr>`:
    data.guides.map(g=>`<tr>
      <td><div style="font-weight:600">${esc(g.name)}</div><div class="muted">${esc(g.phone)}</div></td>
      <td>${esc(g.city)}</td>
      <td>${fmt(g.price)}</td>
      <td>${fmt(g.revenue)}</td>
      <td><span class="badge ${g.verified?'b-gold':'b-gray'}">${g.verified?'✅ Verified':'Unverified'}</span></td>
      <td>⭐ ${g.rating||'N/A'} (${g.reviews})</td>
      <td><input type="number" class="fc btn-sm" value="${g.commission}" min="0" max="50" step="0.5" style="width:70px" onchange="setCommission(${g.id},this.value)">%</td>
      <td>
        <div style="display:flex;gap:5px;flex-wrap:wrap">
          ${!g.verified?`<button class="btn btn-gold btn-sm" onclick="verifyGuideAdmin(${g.id})">✅ Verify</button>`:''}
          <button class="btn btn-${g.featured?'ghost':'gold'} btn-sm" onclick="featureGuide(${g.id})">${g.featured?'Unfeature':'⭐ Feature'}</button>
          <button class="btn btn-${g.active?'danger':'success'} btn-sm" onclick="toggleGuide(${g.id})">${g.active?'Deactivate':'Activate'}</button>
        </div>
      </td>
    </tr>`).join('');
}

async function verifyGuideAdmin(id){const{ok,data}=await api(`/api/admin/guides/${id}/verify`,{method:'POST'});if(ok&&data.success){showToast(data.message,'success');loadAdminGuides();}else showToast(data.message,'error');}
async function featureGuide(id){const{ok,data}=await api(`/api/admin/guides/${id}/feature`,{method:'POST'});if(ok&&data.success){showToast(data.message,'success');loadAdminGuides();}else showToast(data.message,'error');}
async function toggleGuide(id){const{ok,data}=await api(`/api/admin/guides/${id}/toggle`,{method:'POST'});if(ok&&data.success){showToast(data.message,'success');loadAdminGuides();}else showToast(data.message,'error');}
async function setCommission(id,rate){const{ok,data}=await api(`/api/admin/guides/${id}/commission`,{method:'POST',body:{rate:parseFloat(rate)}});if(ok&&data.success)showToast(data.message,'success');else showToast(data.message,'error');}

async function loadAdminBookings(){
  const tb=document.querySelector('#admin-bk-tbl tbody');if(!tb)return;
  const{ok,data}=await api('/api/admin/bookings');if(!ok)return;
  tb.innerHTML=!data.bookings.length?`<tr><td colspan="6" style="text-align:center;padding:24px;color:var(--muted)">No bookings yet</td></tr>`:
    data.bookings.map(b=>`<tr><td>#${b.id}</td><td>${esc(b.user)}</td><td>${esc(b.guide)}</td><td>${b.date}</td><td>${fmt(b.amount)}</td><td><span class="badge ${b.status==='confirmed'?'b-green':b.status==='rejected'?'b-red':'b-orange'}">${b.status}</span></td></tr>`).join('');
}

async function loadApplications(){
  const c=document.getElementById('apps-list');if(!c)return;
  c.innerHTML='<div style="text-align:center;padding:24px;color:var(--muted)">Loading...</div>';
  const{ok,data}=await api('/api/admin/applications');if(!ok)return;
  if(!data.applications.length){c.innerHTML='<div class="empty"><div class="empty-ico">📋</div><h3>No applications yet</h3></div>';return;}
  c.innerHTML=data.applications.map(a=>`
    <div class="admin-card" id="app-${a.id}">
      <div class="admin-card-head">
        <div><h4>${esc(a.name)}</h4><div class="muted">📍 ${esc(a.city)} • ${esc(a.phone)} • ${esc(a.email)} • ${a.created}</div></div>
        <span class="badge ${a.status==='approved'?'b-green':a.status==='rejected'?'b-red':'b-orange'}">${a.status}</span>
      </div>
      <div class="admin-card-body">
        <div class="g-2 mb-16" style="gap:12px">
          <div><span class="muted">Experience:</span> ${a.experience} years</div>
          <div><span class="muted">Price/Day:</span> ${fmt(a.price_per_day)}</div>
          <div><span class="muted">Languages:</span> ${esc(a.languages)}</div>
          <div><span class="muted">Applicant:</span> ${esc(a.applicant_name)}</div>
        </div>
        <p style="font-size:.84rem;margin-bottom:12px"><strong>Bio:</strong> ${esc(a.bio)}</p>
        ${a.status==='pending'?`
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <input type="text" id="app-note-${a.id}" class="fc" placeholder="Note (optional)" style="flex:1;min-width:180px">
            <button class="btn btn-success btn-sm" onclick="appAction(${a.id},'approve')">✅ Approve & Create Guide</button>
            <button class="btn btn-danger btn-sm" onclick="appAction(${a.id},'reject')">❌ Reject</button>
          </div>`:''}
      </div>
    </div>`).join('');
}

async function appAction(id,action){
  const note=document.getElementById(`app-note-${id}`)?.value||'';
  const{ok,data}=await api(`/api/admin/applications/${id}/action`,{method:'POST',body:{action,note}});
  if(ok&&data.success){showToast(data.message,'success');document.getElementById(`app-${id}`)?.remove();loadAdminStats();}
  else showToast(data.message,'error');
}

async function loadVerifyRequests(){
  const c=document.getElementById('verify-list');if(!c)return;
  c.innerHTML='<div style="text-align:center;padding:24px;color:var(--muted)">Loading...</div>';
  const{ok,data}=await api('/api/admin/verify-requests');if(!ok)return;
  if(!data.requests.length){c.innerHTML='<div class="empty"><div class="empty-ico">✅</div><h3>No pending verify requests</h3></div>';return;}
  c.innerHTML=data.requests.map(r=>`
    <div class="admin-card" id="vr-${r.id}">
      <div class="admin-card-head">
        <div><h4>${esc(r.guide_name)}</h4><div class="muted">📍 ${esc(r.guide_city)} • ${esc(r.guide_phone)} • ${esc(r.guide_email)}</div></div>
        <span class="badge ${r.fee_paid?'b-green':'b-red'}">${r.fee_paid?'✅ Fee Paid':'❌ Fee Not Paid'}</span>
      </div>
      <div class="admin-card-body">
        <div class="mb-12"><span class="muted">Payment ID:</span> <code style="background:var(--light);padding:2px 6px;border-radius:4px;font-size:.82rem">${esc(r.payment_id)}</code></div>
        ${r.message?`<p style="font-size:.84rem;margin-bottom:12px"><strong>Guide's message:</strong> ${esc(r.message)}</p>`:''}
        <p class="muted mb-16" style="font-size:.82rem">Submitted: ${r.created}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input type="text" id="vr-note-${r.id}" class="fc" placeholder="Admin note (optional)" style="flex:1;min-width:180px">
          <button class="btn btn-success btn-sm" onclick="vrAction(${r.id},'approve')">✅ Grant Verified Badge</button>
          <button class="btn btn-danger btn-sm" onclick="vrAction(${r.id},'reject')">❌ Reject</button>
        </div>
      </div>
    </div>`).join('');
}

async function vrAction(id,action){
  const note=document.getElementById(`vr-note-${id}`)?.value||'';
  const{ok,data}=await api(`/api/admin/verify-requests/${id}/action`,{method:'POST',body:{action,note}});
  if(ok&&data.success){showToast(data.message,'success');document.getElementById(`vr-${id}`)?.remove();loadAdminStats();}
  else showToast(data.message,'error');
}

async function loadAdminReviews(){
  const gc=document.getElementById('guide-revs-list'),pc=document.getElementById('place-revs-list');if(!gc||!pc)return;
  const{ok,data}=await api('/api/admin/reviews');if(!ok)return;
  gc.innerHTML=!data.guide_reviews.length?'<p class="muted">No guide reviews</p>':
    data.guide_reviews.map(r=>`<div style="padding:10px;border:1px solid var(--light);border-radius:var(--r-sm);margin-bottom:8px;display:flex;justify-content:space-between;align-items:flex-start;gap:10px"><div><strong style="font-size:.84rem">${esc(r.reviewer)}</strong> → ${esc(r.guide)} <span style="color:var(--gold)">${'⭐'.repeat(r.rating)}</span><div class="muted" style="font-size:.78rem">${r.comment?esc(r.comment):''} • ${r.date}</div></div><button class="btn btn-danger btn-sm" onclick="deleteReview('guide',${r.id})">🗑️</button></div>`).join('');
  pc.innerHTML=!data.place_reviews.length?'<p class="muted">No place reviews</p>':
    data.place_reviews.map(r=>`<div style="padding:10px;border:1px solid var(--light);border-radius:var(--r-sm);margin-bottom:8px;display:flex;justify-content:space-between;align-items:flex-start;gap:10px"><div><strong style="font-size:.84rem">${esc(r.reviewer)}</strong> → ${esc(r.place)} <span style="color:var(--gold)">${'⭐'.repeat(r.rating)}</span><div class="muted" style="font-size:.78rem">${r.comment?esc(r.comment):''} • ${r.date}</div></div><button class="btn btn-danger btn-sm" onclick="deleteReview('place',${r.id})">🗑️</button></div>`).join('');
}

async function deleteReview(type,id){
  if(!confirm('Delete this review permanently?'))return;
  const{ok,data}=await api(`/api/admin/reviews/${type}/${id}`,{method:'DELETE'});
  if(ok&&data.success){showToast(data.message,'success');loadAdminReviews();}
  else showToast(data.message,'error');
}

async function loadAdminLocations(){
  const c=document.getElementById('locs-list');if(!c)return;
  c.innerHTML='<div style="text-align:center;padding:20px;color:var(--muted)">Loading user locations...</div>';
  const{ok,data}=await api('/api/admin/users/live-locations');if(!ok)return;
  if(!data.locations.length){c.innerHTML='<div class="empty"><div class="empty-ico">📍</div><h3>No users sharing location</h3><p>Users share location when they visit the site</p></div>';return;}
  c.innerHTML=data.locations.map(u=>`
    <div class="loc-card mb-8">
      <div class="loc-dot"></div>
      <img src="${esc(u.avatar)}" style="width:36px;height:36px;border-radius:50%;border:2px solid var(--gold)">
      <div style="flex:1">
        <div style="font-weight:600;font-size:.875rem">${esc(u.name)} <span class="badge b-${u.role==='super_admin'?'red':u.role==='admin'?'orange':'blue'}" style="font-size:.68rem">${u.role}</span></div>
        <div class="muted" style="font-size:.76rem">${esc(u.email)} • Last seen: ${u.last_seen}</div>
      </div>
      <a href="https://maps.google.com/maps?q=${u.lat},${u.lng}" target="_blank" class="btn btn-outline btn-sm">🗺️ View</a>
    </div>`).join('');
}

/* ── Super Admin ─────────────────────────────────── */
function initSuperAdmin(){
  if(!document.getElementById('sa-logs'))return;
  loadSALogs();loadSAAnalytics();
  document.querySelectorAll('.admin-tab').forEach(t=>{
    t.addEventListener('click',()=>{
      document.querySelectorAll('.admin-tab').forEach(x=>x.classList.remove('active'));
      document.querySelectorAll('.admin-panel').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      document.getElementById('sa-'+t.dataset.p)?.classList.add('active');
      if(t.dataset.p==='users')loadSAUsers();
      if(t.dataset.p==='locs')loadSALocations();
    });
  });
  document.getElementById('sa-search')?.addEventListener('input',deb(()=>loadSAUsers(document.getElementById('sa-search').value,document.getElementById('sa-role-f')?.value||'all'),380));
  document.getElementById('sa-role-f')?.addEventListener('change',e=>loadSAUsers(document.getElementById('sa-search')?.value||'',e.target.value));
  document.getElementById('create-admin-form')?.addEventListener('submit',saCreateAdmin);
  document.getElementById('announce-form')?.addEventListener('submit',saAnnounce);
}

async function loadSALogs(){
  const c=document.getElementById('sa-logs-list');if(!c)return;
  const{ok,data}=await api('/api/super-admin/logs');if(!ok)return;
  c.innerHTML=!data.logs.length?'<div class="empty"><p>No logs yet</p></div>':
    data.logs.map(l=>`<div style="padding:11px 16px;border-bottom:1px solid var(--light);display:flex;justify-content:space-between;align-items:flex-start;gap:12px"><div><span class="badge ${l.admin_role==='super_admin'?'b-red':l.admin_role==='admin'?'b-orange':'b-blue'}" style="margin-right:7px">${esc(l.admin)}</span><span style="font-size:.84rem;color:var(--dark)">${esc(l.action)}</span></div><span style="font-size:.73rem;color:var(--muted);white-space:nowrap;flex-shrink:0">${l.timestamp}</span></div>`).join('');
}

async function loadSAAnalytics(){
  const{ok,data}=await api('/api/super-admin/analytics');if(!ok)return;
  const s=data.stats;
  const set=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v;};
  set('sa-total',s.total_users);set('sa-tourists',s.tourists);set('sa-guides',s.guides);set('sa-admins',s.admins);
  set('sa-blocked',s.blocked);set('sa-free',s.free_users);set('sa-student',s.student_subs);set('sa-regular',s.regular_subs);
  set('sa-places',s.total_places);set('sa-guides2',s.total_guides);set('sa-bookings',s.total_bookings);set('sa-reviews',s.total_reviews);
  set('sa-apps',s.pending_applications);set('sa-verified',s.verified_guides);
  set('sa-mrr-s','₹'+s.mrr_student.toLocaleString('en-IN'));
  set('sa-mrr-r','₹'+s.mrr_regular.toLocaleString('en-IN'));
  set('sa-mrr-t','₹'+s.total_mrr.toLocaleString('en-IN'));
  set('sa-rev-g','₹'+s.total_guide_revenue.toLocaleString('en-IN'));
  set('sa-rev-p','₹'+s.platform_revenue.toLocaleString('en-IN'));
}

async function loadSAUsers(search='',role='all'){
  const tb=document.querySelector('#sa-users-tbl tbody');if(!tb)return;
  tb.innerHTML=`<tr><td colspan="9" style="text-align:center;padding:24px;color:var(--muted)">Loading...</td></tr>`;
  const p=new URLSearchParams();if(search)p.append('search',search);if(role!=='all')p.append('role',role);
  const{ok,data}=await api('/api/super-admin/all-users?'+p);if(!ok)return;
  const tier={0:'Free',1:'Student',2:'Regular'};
  tb.innerHTML=!data.users.length?`<tr><td colspan="9" style="text-align:center;padding:24px;color:var(--muted)">No users found</td></tr>`:
    data.users.map(u=>`<tr>
      <td>#${u.id}</td>
      <td><div style="font-weight:600">${esc(u.name)}</div><div class="muted">${esc(u.email)}</div>${u.phone&&u.phone!=='N/A'?`<div class="muted" style="font-size:.76rem">${esc(u.phone)}</div>`:''}</td>
      <td><span class="badge ${u.role==='super_admin'?'b-red':u.role==='admin'?'b-orange':u.role==='guide'?'b-purple':'b-blue'}">${u.role}</span></td>
      <td><span class="badge ${u.tier==='Regular'?'b-gold':u.tier==='Student'?'b-blue':'b-gray'}">${u.tier}</span></td>
      <td><span class="badge ${u.is_blocked?'b-red':'b-green'}">${u.is_blocked?'Blocked':'Active'}</span></td>
      <td style="font-size:.76rem;color:var(--muted)">${u.last_seen}</td>
      <td>${u.has_location?`<a href="https://maps.google.com/maps?q=${u.lat},${u.lng}" target="_blank" class="badge b-green" style="cursor:pointer;text-decoration:none">📍 View</a>`:'<span class="muted">—</span>'}</td>
      <td>${u.joined}</td>
      <td>
        <div style="display:flex;gap:4px;flex-wrap:wrap">
          <select class="fc btn-sm" style="padding:4px 7px;height:auto;width:auto" onchange="saRole(${u.id},this.value,this)">
            <option value="">Role...</option>
            <option value="tourist">Tourist</option>
            <option value="guide">Guide</option>
            <option value="admin">Admin</option>
            <option value="super_admin">Super Admin</option>
          </select>
          <select class="fc btn-sm" style="padding:4px 7px;height:auto;width:auto" onchange="saPlan(${u.id},this.value,this)">
            <option value="">Plan...</option>
            <option value="0">Free</option>
            <option value="1">Student</option>
            <option value="2">Regular</option>
          </select>
          <button class="btn btn-${u.is_blocked?'success':'danger'} btn-sm" onclick="saBlock(${u.id},'${u.is_blocked?'unblock':'block'}','${esc(u.name)}')">${u.is_blocked?'Unblock':'Block'}</button>
          <button class="btn btn-danger btn-sm" onclick="saDelete(${u.id},'${esc(u.name)}')">🗑️</button>
        </div>
      </td>
    </tr>`).join('');
}

async function saRole(id,role,sel){if(!role)return;if(!confirm(`Change role to "${role}"?`)){sel.value='';return;}const{ok,data}=await api(`/api/super-admin/users/${id}/role`,{method:'POST',body:{role}});if(ok&&data.success){showToast(data.message,'success');loadSAUsers();}else{showToast(data.message,'error');sel.value='';}}
async function saPlan(id,tier,sel){if(tier==='')return;const{ok,data}=await api(`/api/super-admin/users/${id}/plan`,{method:'POST',body:{tier:parseInt(tier)}});if(ok&&data.success)showToast(data.message,'success');else{showToast(data.message,'error');sel.value='';}}
async function saBlock(id,action,name){if(!confirm(`${action==='block'?'Block':'Unblock'} "${name}"?`))return;const{ok,data}=await api(`/api/super-admin/users/${id}/block`,{method:'POST',body:{action}});if(ok&&data.success){showToast(data.message,'success');loadSAUsers();}else showToast(data.message,'error');}
async function saDelete(id,name){if(!confirm(`Permanently delete "${name}"? This cannot be undone!`))return;if(!confirm(`Are you absolutely sure?`))return;const{ok,data}=await api(`/api/super-admin/users/${id}/delete`,{method:'DELETE'});if(ok&&data.success){showToast(data.message,'success');loadSAUsers();}else showToast(data.message,'error');}

async function saCreateAdmin(e){
  e.preventDefault();
  const f=e.target,btn=f.querySelector('[type=submit]');
  setBtn(btn,true);
  const{ok,data}=await api('/api/super-admin/create-admin',{method:'POST',body:{name:f.aname.value,email:f.aemail.value,password:f.apw.value}});
  setBtn(btn,false);
  if(ok&&data.success){showToast(data.message,'success');f.reset();loadSAUsers();}else showToast(data.message,'error');
}

async function saAnnounce(e){
  e.preventDefault();
  const f=e.target,btn=f.querySelector('[type=submit]');
  setBtn(btn,true);
  const{ok,data}=await api('/api/super-admin/announcement',{method:'POST',body:{title:f.atitle.value,message:f.amsg.value}});
  setBtn(btn,false);
  if(ok&&data.success){showToast(data.message,'success');f.reset();}else showToast(data.message,'error');
}

async function loadSALocations(){
  const c=document.getElementById('sa-locs-list');if(!c)return;
  c.innerHTML='<div style="text-align:center;padding:20px;color:var(--muted)">Loading all user locations...</div>';
  const{ok,data}=await api('/api/admin/live-locations');if(!ok)return;
  if(!data.locations.length){c.innerHTML='<div class="empty"><div class="empty-ico">📍</div><h3>No users sharing location</h3></div>';return;}
  c.innerHTML=`<div class="muted mb-16" style="font-size:.84rem">Showing ${data.locations.length} users with location data (all roles)</div>`+
    data.locations.map(u=>`
      <div class="loc-card mb-8">
        <div class="loc-dot"></div>
        <img src="${esc(u.avatar)}" style="width:36px;height:36px;border-radius:50%;border:2px solid var(--gold)">
        <div style="flex:1">
          <div style="font-weight:600;font-size:.875rem">${esc(u.name)} <span class="badge ${u.role==='super_admin'?'b-red':u.role==='admin'?'b-orange':u.role==='guide'?'b-purple':'b-blue'}" style="font-size:.68rem">${u.role}</span></div>
          <div class="muted" style="font-size:.76rem">${esc(u.email)} • Last seen: ${u.last_seen}</div>
        </div>
        <a href="https://maps.google.com/maps?q=${u.lat},${u.lng}" target="_blank" class="btn btn-outline btn-sm">🗺️ Open Map</a>
      </div>`).join('');
}

/* ── Init ────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  initNav(); initAnim(); initOnboarding(); initAuth();
  initExplore(); initGuides(); initAI(); initUpload();
  initProfile(); initBecomeGuide(); initGuidePortal();
  initAdmin(); initSuperAdmin();

  // Close modals
  document.querySelectorAll('.mo').forEach(ov => {
    ov.addEventListener('click', e => { if(e.target===ov){ov.classList.remove('open');document.body.style.overflow='';} });
  });
  document.addEventListener('keydown', e => {
    if(e.key==='Escape') { document.querySelectorAll('.mo.open').forEach(o=>{o.classList.remove('open');document.body.style.overflow='';}); closeLightbox(); }
  });
});
