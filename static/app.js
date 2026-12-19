const $ = id => document.getElementById(id);
const KEY = "flower_history";
let blob = null, thumb = null, current = null;

// تنظيف النصوص قبل عرضها في الصفحة
const esc = s => { const d = document.createElement("div"); d.textContent = s ?? ""; return d.innerHTML; };

// تصغير الصورة قبل الإرسال
function resize(file, max, quality, asBlob) {
  return new Promise((res, rej) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const k = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k);
      c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      if (asBlob) c.toBlob(b => b ? res(b) : rej(), "image/jpeg", quality);
      else res(c.toDataURL("image/jpeg", quality));
    };
    img.onerror = () => rej();
    img.src = url;
  });
}

/* ---------- السجل ---------- */
const loadHistory = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; } };
const saveHistory = l => { try { localStorage.setItem(KEY, JSON.stringify(l.slice(0, 20))); } catch {} };

function renderHistory() {
  const list = loadHistory();
  const box = $("history");
  box.innerHTML = list.length ? "" : '<p class="small">لا توجد فحوصات بعد.</p>';
  list.forEach(item => {
    const row = document.createElement("div");
    row.className = "hist";
    row.innerHTML = `<img src="${item.thumb}" alt="">
      <div><b>${esc(item.data.name)}</b><br>
      <span class="small">${item.data.toxic ? "☠️ سامة" : "✅ غير سامة"} · ${esc(item.date)}</span></div>`;
    row.onclick = () => {
      current = item.data;
      render(item.data);
      if (window.showTab) window.showTab("scan");
      window.scrollTo({ top: 0, behavior: "smooth" });
    };
    box.appendChild(row);
  });
}

$("clear").onclick = () => {
  if (confirm("مسح كل السجل؟")) { localStorage.removeItem(KEY); renderHistory(); }
};

/* ---------- اختيار الصورة ---------- */
$("file").onchange = async e => {
  const f = e.target.files[0];
  if (!f) return;
  try {
    blob = await resize(f, 1024, 0.85, true);
    thumb = await resize(f, 160, 0.7, false);
    $("preview").src = URL.createObjectURL(blob);
    $("preview").style.display = "block";
    $("pickText").textContent = "تغيير الصورة";
    $("go").disabled = false;
    $("out").innerHTML = "";
  } catch {
    $("out").innerHTML = '<p class="err">تعذّر قراءة الصورة، جرّب صورة أخرى.</p>';
  }
};

/* ---------- التحليل ---------- */
$("go").onclick = async () => {
  if (!blob) return;
  $("go").disabled = true;
  $("go").textContent = "جارٍ التحليل…";
  try {
    const fd = new FormData();
    fd.append("image", blob, "plant.jpg");
    const r = await fetch("/api/analyze", { method: "POST", body: fd });
    if (!r.ok) throw new Error();
    const data = await r.json();
    current = data;
    render(data);
    if (data.status === "ok") {
      const list = loadHistory();
      list.unshift({ id: Date.now(), date: new Date().toLocaleDateString("ar"), thumb, data });
      saveHistory(list);
      renderHistory();
    }
  } catch {
    $("out").innerHTML = '<div class="card"><p class="err">حدث خطأ، تأكد أن الخادم يعمل وحاول مرة أخرى.</p></div>';
  }
  $("go").disabled = false;
  $("go").textContent = "حلّل النبتة";
};

/* ---------- أيقونات الأعراض ---------- */
const ICONS = [
  ["قيء","🤮"],["غثيان","🤢"],["سهال","🚽"],["ألم","😣"],["نبض","💓"],["قلب","❤️"],
  ["دوار","😵‍💫"],["إغماء","😵"],["تورم","😮"],["حرقان","🔥"],["جلد","🖐️"],["تهيج","🖐️"],
  ["لعاب","💧"],["جفاف","🏜️"],["رؤية","👁️"],["حساسية","🤧"],["فشل","⚠️"],["وفاة","⚠️"],
  ["هبوط","📉"],["كلام","🗣️"],["بلع","😖"],["خمول","😴"]
];
const iconFor = t => { for (const [k, e] of ICONS) if (t.includes(k)) return e; return "•"; };
const list = items => items && items.length ? "<ul>" + items.map(x => `<li>${esc(x)}</li>`).join("") + "</ul>" : "";
const symList = items => '<ul class="sym">' + items.map(x =>
  `<li><span class="ic">${iconFor(x)}</span><span>${esc(x)}</span></li>`).join("") + "</ul>";

/* ---------- عرض النتيجة ---------- */
function render(d) {
  const alts = (d.alternatives || []).map(a => `${esc(a.name)} (${a.confidence}%)`).join(" · ");

  if (d.status === "unsure") {
    $("out").innerHTML = `<div class="card">
      <div class="verdict v-warn">❓ لا أستطيع الجزم</div>
      <p>الصورة غير واضحة، أو النبتة غير موجودة في قاعدة بياناتي، أو قد تكون سامة. <b>لا تفترض أنها آمنة.</b></p>
      <p>جرّب صورة أوضح للزهرة أو الأوراق من قرب وبإضاءة جيدة.</p>
      <p class="small">أقرب الاحتمالات: ${alts}</p></div>`;
    return;
  }

  const cls = d.toxic ? "v-bad" : "v-good";
  const txt = d.toxic ? "☠️ سامة" : "✅ غير سامة";
  const level = d.toxic && d.toxicity_level ? ` (${esc(d.toxicity_level)})` : "";

  let html = `<div class="card">
    <div class="name"><b>${esc(d.name)}</b><span>${esc(d.scientific_name)}</span></div>
    <div class="verdict ${cls}">${txt}${level}</div>
    <p class="small center">نسبة الثقة: ${d.confidence}%</p>
    <h3>📖 تعريف</h3><p>${esc(d.definition)}</p>
    <h3>🚨 سبب الخطر</h3><p>${esc(d.danger)}</p>`;

  if (d.toxic_parts && d.toxic_parts.length) html += `<h3>🌿 الأجزاء السامة</h3>${list(d.toxic_parts)}`;
  if (d.symptoms && d.symptoms.length) html += `<h3>🤒 الأعراض</h3>${symList(d.symptoms)}`;
  if (d.pets_risk) html += `<h3>🐾 الحيوانات الأليفة</h3><p>${esc(d.pets_risk)}</p>`;
  if (d.images && d.images.length) {
    html += `<h3>🖼️ كيف تبدو؟</h3><div class="gallery">` +
      d.images.map(f => `<img src="/static/img/plants/${encodeURIComponent(f)}" alt="${esc(d.name)}">`).join("") + `</div>`;
  }
  html += `<h3>💐 ماذا ترمز؟</h3><p>${esc(d.symbolism)}</p>`;
  if (d.first_aid) html += `<div class="help"><b>🩹 الإسعاف الأولي:</b> ${esc(d.first_aid)}</div>`;
  html += `<p class="small" style="margin-top:12px">احتمالات أخرى: ${alts}</p>
    <button id="share">مشاركة النتيجة</button></div>`;

  $("out").innerHTML = html;
  $("share").onclick = share;
  $("out").scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---------- المشاركة ---------- */
async function share() {
  const d = current;
  const text = `🌸 ${d.name} (${d.scientific_name})\n${d.toxic ? "☠️ سامة" : "✅ غير سامة"}\n\nسبب الخطر: ${d.danger}\n\nالرمزية: ${d.symbolism}`;
  if (navigator.share) {
    try { await navigator.share({ title: d.name, text }); } catch {}
  } else {
    try { await navigator.clipboard.writeText(text); alert("تم نسخ النتيجة، يمكنك لصقها في أي تطبيق."); }
    catch { prompt("انسخ النص:", text); }
  }
}

renderHistory();