"""Build the Kemiao adoption page -> tools/kemiao_stamp.html (+ mock index.html).

Japanese-minimal layout: one big photo with a meme sticker pressing its
bottom-left corner, two quiet buttons (upload / cat sighting), one random
daily meme photobomb, meme seal + No.N on stamped photos. The wall lives
only in localStorage.

Meme stickers come from tools/make_memes.py (cropped from the user's own
meme screenshots); the seal comes from tools/make_seal_meme.py.
"""
import base64
import io
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

MEME_FILES = ['m1_hat', 'm3_crazy', 'm4_tietie', 'm5_tsu', 'm6_money']

PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#F7F5F0">
<title>克喵日记</title>
<style>
:root{--ink:#1A1815;--faint:#8D877C;--line:#E4DFD4;--paper:#F7F5F0;--card:#FFFFFF;--gold:#B8892E}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Noto Sans SC","Microsoft YaHei",sans-serif;letter-spacing:.06em;-webkit-tap-highlight-color:transparent}
.wrap{max-width:500px;margin:0 auto;padding:22px 22px 40px}

.bar{display:flex;align-items:center;justify-content:space-between;margin:0 2px 22px}
.brand{font-size:12px;font-weight:600;letter-spacing:.34em}
.meta{font-size:10px;color:var(--faint);letter-spacing:.08em}

.hero{margin:0}
.ph{position:relative;aspect-ratio:3/4;background:#ECE9E1;overflow:visible}
.ph img.p{width:100%;height:100%;object-fit:cover;display:block;border-radius:1px}
.ph .meme{position:absolute;left:-3.5%;bottom:2%;width:27%;transform:rotate(-7deg);pointer-events:none;-webkit-user-select:none;user-select:none}
.ph.empty{display:flex;align-items:center;justify-content:center}
.ph.empty span{color:var(--faint);font-size:12px;letter-spacing:.3em}

.acts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:26px 0 0}
.acts .full{grid-column:1/-1}
.btn{appearance:none;border:1px solid var(--ink);border-radius:1px;background:var(--ink);color:var(--paper);height:50px;display:flex;align-items:center;justify-content:center;font-size:13px;letter-spacing:.26em;font-family:inherit;cursor:pointer;text-align:center;padding:0 6px}
.btn.line{background:transparent;color:var(--ink);border-color:rgba(26,24,21,.28)}
.btn:active{opacity:.82}
.btn[disabled]{opacity:.45}
.note{margin:14px 0 0;min-height:18px;font-size:11px;color:var(--faint);letter-spacing:.1em;line-height:1.7}

.flow{margin-top:24px}
canvas{width:auto;height:auto;max-width:100%;max-height:56vh;display:block;margin:0 auto;border:1px solid var(--line)}

.modal{position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(20,18,15,.55);display:flex;align-items:center;justify-content:center;padding:22px;z-index:50}
.sheet{width:100%;max-width:400px;background:#fff;border-radius:2px;padding:12px 12px 14px;max-height:88vh;overflow:auto;box-shadow:0 24px 60px rgba(0,0,0,.25)}
.mList{display:grid;grid-template-columns:1fr 1fr;gap:10px 8px}
.mItem{margin:0}
.mItem .ph2{position:relative}
.mItem .ph2 img.p{width:100%;display:block;border-radius:1px}
.mItem .ph2 .meme{position:absolute;left:1%;bottom:2%;width:34%;transform:rotate(-7deg);pointer-events:none}
.mItem .cap2{display:flex;justify-content:space-between;margin:5px 1px 0;font-size:9.5px;letter-spacing:.06em;color:var(--faint)}
.mItem .cap2 .no{color:var(--gold)}
.mEmpty{margin:16px 4px;color:var(--faint);font-size:12px;letter-spacing:.14em;line-height:2;text-align:center}
.sheet .btn{width:100%;height:46px;margin-top:12px}
[hidden]{display:none!important}
</style>
</head>
<body>
<main class="wrap">

  <header class="bar">
    <span class="brand">克喵日记</span>
    <span id="chip" class="meta"></span>
  </header>

  <figure class="hero" id="hero">
    <div class="ph" id="heroPh">
      <img class="p" id="heroImg" alt="" hidden>
      <span id="heroEmpty" hidden>还没有照片</span>
      <img class="meme" id="heroMeme" alt="" hidden>
    </div>
  </figure>

  <div class="acts">
    <label for="file" class="btn">传一张照片</label>
    <button id="entryCat" class="btn line" type="button">克喵的留影</button>
  </div>

  <p id="status" class="note"></p>

  <section id="flow" class="flow" hidden>
    <canvas id="cv" hidden></canvas>
    <div id="stagePreview" class="acts" hidden>
      <button id="btnStamp" class="btn">盖章</button>
      <label for="file" class="btn line">换一张</label>
    </div>
    <div id="stageSave" class="acts" hidden>
      <button id="share" class="btn full">保存到相册</button>
      <button id="dl" class="btn line">下载图片</button>
      <label for="file" class="btn line">再传一张</label>
    </div>
  </section>
</main>

<div id="modal" class="modal" hidden>
  <div class="sheet">
    <div id="mList" class="mList"></div>
    <p id="mEmpty" class="mEmpty" hidden>还没有照片<br>先传一张吧</p>
    <button id="mClose" class="btn line">收好</button>
  </div>
</div>

<input id="file" type="file" accept="image/*" hidden>
<script>
(function () {
  var SEAL_SRC = 'data:image/png;base64,@@SEAL@@';
  var MEMES = [@@MEMES@@];
  var WALL_KEY = 'kemiao_wall_v2';
  var FRAC = 0.14, MARGIN = 0.035, GAP = 0.012, DEG = -8, ALPHA = 0.90, MAX_SIDE = 4096;
  var FONT = '-apple-system, "PingFang SC", "Noto Sans SC", sans-serif';

  var cv = document.getElementById('cv');
  var ctx = cv.getContext('2d');
  var fileEl = document.getElementById('file');
  var chipEl = document.getElementById('chip');
  var flowEl = document.getElementById('flow');
  var stagePreview = document.getElementById('stagePreview');
  var stageSave = document.getElementById('stageSave');
  var btnStamp = document.getElementById('btnStamp');
  var statusEl = document.getElementById('status');
  var heroImg = document.getElementById('heroImg');
  var heroPh = document.getElementById('heroPh');
  var heroEmpty = document.getElementById('heroEmpty');
  var heroMeme = document.getElementById('heroMeme');
  var modalEl = document.getElementById('modal');
  var mList = document.getElementById('mList');
  var mEmpty = document.getElementById('mEmpty');

  var seal = null, bitmap = null, board = null, total = null, outName = '';
  var wall = [];
  try { wall = JSON.parse(localStorage.getItem(WALL_KEY) || '[]'); } catch (e) { wall = []; }

  function p2(n) { return (n < 10 ? '0' : '') + n; }
  function todayStr() {
    var d = new Date();
    return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  }
  function longDate(s) { var a = s.split('-'); return (+a[1]) + '月' + (+a[2]) + '日'; }
  function hashPick(s, n) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = (h * 16777619) >>> 0; }
    return n ? h % n : 0;
  }
  function memeOf(dateStr) { return hashPick('m' + dateStr, MEMES.length); }

  function status(t) { statusEl.textContent = t; }
  function setChip(t) { chipEl.textContent = t; }

  function fetchJSON(url, opts, ms) {
    return new Promise(function (res, rej) {
      var ctl = new AbortController();
      var t = setTimeout(function () { ctl.abort(); }, ms);
      var o = Object.assign({ cache: 'no-store', signal: ctl.signal }, opts || {});
      fetch(url, o).then(function (r) {
        clearTimeout(t);
        if (!r.ok) throw new Error('http ' + r.status);
        return r.json();
      }).then(function (j) { clearTimeout(t); res(j); }, function (e) { clearTimeout(t); rej(e); });
    });
  }

  function loadSeal() {
    return new Promise(function (res, rej) {
      var im = new Image();
      im.onload = function () { res(im); };
      im.onerror = rej;
      im.src = SEAL_SRC;
    });
  }

  function loadBitmap(file) {
    if (window.createImageBitmap) {
      return createImageBitmap(file, { imageOrientation: 'from-image' }).catch(function () {
        return createImageBitmap(file);
      }).catch(function () { return loadViaImg(file); });
    }
    return loadViaImg(file);
  }

  function loadViaImg(file) {
    return new Promise(function (res, rej) {
      var im = new Image();
      im.onload = function () { res(im); };
      im.onerror = rej;
      im.src = URL.createObjectURL(file);
    });
  }

  function probe() {
    return fetchJSON('state', null, 2500).then(function (j) {
      board = j;
      var msg = '板子在线 · 累计 ' + j.total;
      if (j.known) msg += ' · 今日 ' + j.today + ' 张';
      setChip(msg);
      return true;
    }, function () {
      board = null;
      setChip('离线 · 照片照收');
      return false;
    });
  }

  function metrics(w, h) {
    var short = Math.min(w, h);
    return {
      m: Math.round(short * MARGIN),
      s: Math.round(short * FRAC),
      gap: Math.round(short * GAP),
      px: Math.round(short * 0.024)
    };
  }

  function renderBase() {
    var w = bitmap.width, h = bitmap.height;
    var scale = Math.min(1, MAX_SIDE / Math.max(w, h));
    w = Math.round(w * scale); h = Math.round(h * scale);
    cv.width = w; cv.height = h;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(bitmap, 0, 0, w, h);
    return { w: w, h: h };
  }

  function renderStamped(totalNo) {
    var d = renderBase();
    var mt = metrics(d.w, d.h);
    var cx = d.w - mt.m - mt.s / 2;
    var cy = d.h - mt.m - mt.s / 2;

    if (totalNo != null) {
      var label = 'No.' + totalNo;
      var ty = d.h - mt.m;
      ctx.save();
      ctx.globalAlpha = 0.95;
      ctx.font = '500 ' + mt.px + 'px ' + FONT;
      ctx.textAlign = 'right';
      ctx.textBaseline = 'alphabetic';
      ctx.lineJoin = 'round';
      ctx.strokeStyle = '#FAF7EF';
      ctx.lineWidth = Math.max(2, mt.px * 0.22);
      ctx.strokeText(label, d.w - mt.m, ty);
      ctx.fillStyle = '#1A1815';
      ctx.fillText(label, d.w - mt.m, ty);
      ctx.restore();
      cy = ty - mt.px * 0.9 - mt.gap - mt.s / 2;
    }

    ctx.save();
    ctx.globalAlpha = ALPHA;
    ctx.translate(cx, cy);
    ctx.rotate(DEG * Math.PI / 180);
    ctx.drawImage(seal, -mt.s / 2, -mt.s / 2, mt.s, mt.s);
    ctx.restore();
  }

  function stampName(no) {
    var d = new Date();
    var mid = no != null ? 'No' + String(no).padStart(4, '0') + '_' : '';
    return 'kemiao_' + mid + d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate()) +
      '_' + p2(d.getHours()) + p2(d.getMinutes()) + p2(d.getSeconds()) + '.jpg';
  }

  function showStage(stage) {
    flowEl.hidden = stage === 'none';
    cv.hidden = stage === 'pick';
    stagePreview.hidden = stage !== 'preview';
    stageSave.hidden = stage !== 'save';
  }

  function updateStampLabel() {
    btnStamp.textContent = board ? '盖章 · 第 ' + (board.total + 1) + ' 张' : '盖章';
  }

  // ---------- the wall (localStorage only) ----------
  function groups() {
    var byDate = {}, order = [];
    for (var i = 0; i < wall.length; i++) {
      var w = wall[i];
      if (!byDate[w.d]) { byDate[w.d] = []; order.push(w.d); }
      byDate[w.d].push(w);
    }
    return { byDate: byDate, order: order };
  }

  function pickOf(byDate, dateStr) {
    var arr = byDate[dateStr];
    if (!arr || !arr.length) return null;
    return arr[hashPick(dateStr, arr.length)];
  }

  function sighting() {
    var g = groups();
    if (!g.order.length) return null;
    var d = todayStr();
    if (!g.byDate[d]) d = g.order[0];
    var p = pickOf(g.byDate, d);
    return p ? { photo: p, date: d, today: d === todayStr() } : null;
  }

  function fitHeroAspect() {
    var r = heroImg.naturalWidth / heroImg.naturalHeight;
    if (!r || !isFinite(r)) return;
    heroPh.style.aspectRatio = Math.max(0.5, Math.min(1.2, r));
  }

  function renderHero() {
    var s = sighting();
    if (!s) {
      heroImg.hidden = true;
      heroMeme.hidden = true;
      heroEmpty.hidden = false;
      heroPh.style.aspectRatio = '';
      return;
    }
    heroEmpty.hidden = true;
    heroImg.hidden = false;
    heroImg.onload = fitHeroAspect;
    heroImg.src = s.photo.src;
    if (heroImg.complete) fitHeroAspect();
    heroMeme.hidden = false;
    heroMeme.src = MEMES[memeOf(s.date)];
  }

  function saveToWall(no) {
    var S = Math.min(640, cv.width);
    var r = S / cv.width;
    var tc = document.createElement('canvas');
    tc.width = S; tc.height = Math.round(cv.height * r);
    tc.getContext('2d').drawImage(cv, 0, 0, tc.width, tc.height);
    var src = tc.toDataURL('image/jpeg', 0.8);
    wall.unshift({ n: no, d: todayStr(), src: src });
    if (wall.length > 54) wall.length = 54;
    try {
      localStorage.setItem(WALL_KEY, JSON.stringify(wall));
    } catch (e) {
      wall.pop();
      try { localStorage.setItem(WALL_KEY, JSON.stringify(wall)); } catch (e2) {}
    }
    renderHero();
  }

  function openGallery() {
    var g = groups();
    var picks = {};
    for (var i = 0; i < g.order.length; i++) picks[g.order[i]] = pickOf(g.byDate, g.order[i]);
    var html = '';
    for (var j = 0; j < wall.length; j++) {
      var w = wall[j];
      var cat = picks[w.d] === w;
      html += '<figure class="mItem"><div class="ph2">' +
        '<img class="p" src="' + w.src + '" alt="">' +
        (cat ? '<img class="meme" src="' + MEMES[memeOf(w.d)] + '" alt="">' : '') +
        '</div><figcaption class="cap2"><span class="no">' +
        (w.n != null ? 'No.' + w.n : '收录') + '</span><span>' + longDate(w.d) + '</span></figcaption></figure>';
    }
    mList.innerHTML = html;
    mEmpty.hidden = !!wall.length;
    modalEl.hidden = false;
  }

  document.getElementById('hero').addEventListener('click', function () {
    openGallery();
  });

  document.getElementById('entryCat').addEventListener('click', function () {
    openGallery();
  });

  document.getElementById('mClose').addEventListener('click', function () { modalEl.hidden = true; });
  modalEl.addEventListener('click', function (ev) { if (ev.target === modalEl) modalEl.hidden = true; });

  // ---------- stamp flow ----------
  fileEl.addEventListener('change', function () {
    var f = fileEl.files && fileEl.files[0];
    if (!f) return;
    fileEl.value = '';
    flowEl.hidden = false;
    showStage('pick');
    status('正在处理…');
    loadBitmap(f).then(function (bm) {
      bitmap = bm;
      return seal ? seal : loadSeal();
    }).then(function (s) {
      seal = s;
      return probe();
    }).then(function () {
      total = null;
      renderBase();
      updateStampLabel();
      showStage('preview');
      status(board ? '看好了就盖章。' : '离线也可以收；照片不带编号。');
      stagePreview.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }).catch(function () {
      status('这张图读不出来，换一张试试。');
    });
  });

  btnStamp.addEventListener('click', function () {
    if (!bitmap) return;
    btnStamp.disabled = true;
    status('正在盖章…');
    var run = board ? fetchJSON('stamp', { method: 'POST' }, 4000)
                    : Promise.reject(new Error('offline'));
    run.then(function (j) {
      total = j.total;
      board = { total: j.total, today: j.today, streak: j.streak, known: j.known };
      renderStamped(j.total);
      saveToWall(j.total);
      status('第 ' + j.total + ' 张，收进留影了。');
      var cm = '板子在线 · 累计 ' + j.total;
      if (j.known) cm += ' · 今日 ' + j.today + ' 张';
      setChip(cm);
      showStage('save');
      stageSave.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, function () {
      total = null;
      renderStamped(null);
      saveToWall(null);
      status('收进留影了（没有编号）。');
      if (board) {
        board = null;
        setChip('离线 · 照片照收');
      }
      showStage('save');
      stageSave.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }).then(function () {
      btnStamp.disabled = false;
    });
  });

  function toBlob() {
    return new Promise(function (res) { cv.toBlob(res, 'image/jpeg', 0.92); });
  }

  function download(blob) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = outName;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 5000);
    status('已下载，去相册看看。');
  }

  document.getElementById('dl').addEventListener('click', function () {
    if (!bitmap) return;
    outName = stampName(total);
    toBlob().then(download);
  });

  document.getElementById('share').addEventListener('click', function () {
    if (!bitmap) return;
    outName = stampName(total);
    toBlob().then(function (blob) {
      var file = new File([blob], outName, { type: 'image/jpeg' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        navigator.share({ files: [file], title: '克喵手账' }).then(function () {
          status('存好了，可以再传一张。');
        }).catch(function (e) {
          if (e && e.name === 'AbortError') return;
          download(blob);
        });
      } else {
        download(blob);
      }
    });
  });

  renderHero();
  probe();
})();
</script>
</body>
</html>
"""


def png_b64(img_path, max_side, colors=112):
    im = Image.open(img_path).convert("RGBA")
    if max_side and max(im.size) > max_side:
        r = max_side / max(im.size)
        im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    q = im.quantize(colors=colors, method=Image.FASTOCTREE)
    buf = io.BytesIO()
    q.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii"), len(buf.getvalue())


def build():
    html = PAGE

    seal_b64, seal_sz = png_b64(ROOT / "assets/stamp/kemiao_seal_meme.png", 384)

    meme_uris, meme_sz = [], 0
    for name in MEME_FILES:
        data = (ROOT / "assets/stamp/memes" / f"{name}.webp").read_bytes()
        meme_sz += len(data)
        meme_uris.append("'data:image/webp;base64," + base64.b64encode(data).decode("ascii") + "'")

    html = html.replace("@@SEAL@@", seal_b64).replace("@@MEMES@@", ",".join(meme_uris))
    if ")KMHTML\"" in html:
        raise SystemExit("raw string delimiter clash")

    out = ROOT / "tools/kemiao_stamp.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    shutil_target = ROOT / "build_assets/webui/index.html"
    shutil_target.write_text(html, encoding="utf-8", newline="\n")

    hdr = (
        "#pragma once\n"
        "#include <Arduino.h>\n\n"
        'static const char KEMIAO_PAGE[] PROGMEM = R"KMHTML(' + html + ')KMHTML";\n'
    )
    (ROOT / "kemiao_journal/web_page.h").write_text(hdr, encoding="utf-8", newline="\n")

    print(f"seal {seal_sz//1024}KB · memes {meme_sz//1024}KB")
    print(f"html {len(html.encode('utf-8'))//1024}KB · web_page.h {len(hdr.encode('utf-8'))//1024}KB")


if __name__ == "__main__":
    build()
