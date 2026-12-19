"""
SmartEco-Laundry Salatiga - Aplikasi Web Kasir Laundry
Mata Kuliah : Pemrograman Dasar (UTS)
Penyusun    : Muh. Audia Febrianto | NIM 73010260081 | Kelas 1C

Cara menjalankan (lokal):
    pip install flask
    python app.py
    buka http://127.0.0.1:5000
"""
import os
import sqlite3
from datetime import datetime
from flask import Flask, request, redirect, url_for, render_template_string, jsonify, abort

app = Flask(__name__)
# Di Vercel, hanya folder /tmp yang bisa ditulis (data bersifat sementara)
if os.environ.get("VERCEL"):
    DB = "/tmp/laundry.db"
else:
    DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "laundry.db")

HARGA = {"Regular": 7000, "Express": 12000}


# ------------------------------------------------------------------
# LOGIKA UTAMA (sesuai Peta Logika Percabangan pada laporan)
# ------------------------------------------------------------------
def hitung(berat_cucian_kg: float, is_member: bool, jenis_layanan: str):
    harga_per_kg = HARGA.get(jenis_layanan, HARGA["Regular"])

    if berat_cucian_kg >= 10 and is_member:          # if
        persen_diskon, gratis_ongkir = 20.0, True
        aturan = "Berat ≥ 10 kg & Member → Diskon 20% + Gratis Ongkir"
    elif berat_cucian_kg >= 10 and not is_member:    # elif 1
        persen_diskon, gratis_ongkir = 10.0, True
        aturan = "Berat ≥ 10 kg & Non-Member → Diskon 10% + Gratis Ongkir"
    elif 5 <= berat_cucian_kg < 10 and is_member:    # elif 2
        persen_diskon, gratis_ongkir = 10.0, False
        aturan = "Berat 5 – <10 kg & Member → Diskon 10%"
    elif 5 <= berat_cucian_kg < 10 and not is_member:  # elif 3
        persen_diskon, gratis_ongkir = 5.0, False
        aturan = "Berat 5 – <10 kg & Non-Member → Diskon 5%"
    else:                                            # else
        persen_diskon, gratis_ongkir = 0.0, False
        aturan = "Berat < 5 kg → Tanpa diskon"

    subtotal = round(berat_cucian_kg * harga_per_kg)
    potongan = round(subtotal * persen_diskon / 100)
    total = subtotal - potongan
    return {
        "harga_per_kg": harga_per_kg, "persen_diskon": persen_diskon,
        "gratis_ongkir": gratis_ongkir, "subtotal": subtotal,
        "potongan": potongan, "total": total, "aturan": aturan,
    }


def rupiah(n):
    return "Rp " + f"{int(n):,}".replace(",", ".")


app.jinja_env.filters["rupiah"] = rupiah


# ------------------------------------------------------------------
# DATABASE
# ------------------------------------------------------------------
# Jika DATABASE_URL diisi (misal dari Neon/Supabase), data disimpan permanen
# di PostgreSQL. Jika tidak, otomatis memakai SQLite (cocok untuk di laptop).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
PG = bool(DATABASE_URL)


def _conn():
    if PG:
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def execute(sql, args=(), fetch=None, returning_id=False):
    """Jalankan SQL. fetch: None | 'one' | 'all'. returning_id: kembalikan id baris baru."""
    if PG:
        sql = sql.replace("?", "%s")
        if returning_id:
            sql += " RETURNING id"
    con = _conn()
    try:
        cur = con.cursor()
        cur.execute(sql, args)
        if returning_id:
            result = cur.fetchone()["id"] if PG else cur.lastrowid
        elif fetch == "one":
            result = cur.fetchone()
        elif fetch == "all":
            result = cur.fetchall()
        else:
            result = None
        con.commit()
        return result
    finally:
        con.close()


def _init_db():
    pk = "SERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    execute(f"""CREATE TABLE IF NOT EXISTS transaksi(
        id {pk},
        waktu TEXT, nama_pelanggan TEXT, berat DOUBLE PRECISION, is_member INTEGER,
        layanan TEXT, harga_per_kg INTEGER, persen_diskon DOUBLE PRECISION,
        gratis_ongkir INTEGER, subtotal INTEGER, potongan INTEGER,
        total INTEGER, aturan TEXT)""")


def init_db():
    try:
        _init_db()
    except Exception as e:
        print("DB init gagal:", e)


init_db()

# ------------------------------------------------------------------
# TEMPLATE
# ------------------------------------------------------------------
BASE = """<!doctype html>
<html lang="id"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} • SmartEco-Laundry Salatiga</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:wght@600;800&family=Plus+Jakarta+Sans:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{--bg:#f3faf6;--card:#fff;--ink:#0f2a22;--mut:#5d7a70;--g1:#0f9d6b;--g2:#0a6b66;--acc:#ffb703;--line:#dcece4;--bad:#d64545}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Plus Jakarta Sans',sans-serif;background:var(--bg);color:var(--ink);line-height:1.55}
h1,h2,h3{font-family:'Fraunces',serif;line-height:1.15}
a{color:inherit;text-decoration:none}
nav{position:sticky;top:0;z-index:20;background:rgba(243,250,246,.9);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.nav{max-width:1100px;margin:auto;display:flex;align-items:center;justify-content:space-between;padding:14px 20px;gap:12px;flex-wrap:wrap}
.logo{font-family:'Fraunces',serif;font-weight:800;font-size:1.25rem;display:flex;align-items:center;gap:8px}
.logo span{color:var(--g1)}
.links{display:flex;gap:6px;flex-wrap:wrap}
.links a{padding:8px 14px;border-radius:99px;font-weight:500;font-size:.92rem;color:var(--mut)}
.links a:hover,.links a.on{background:var(--g1);color:#fff}
.wrap{max-width:1100px;margin:auto;padding:28px 20px 60px}
.hero{background:linear-gradient(135deg,var(--g1),var(--g2));color:#fff;border-radius:28px;padding:48px 36px;position:relative;overflow:hidden}
.hero:before,.hero:after{content:"";position:absolute;border-radius:50%;background:rgba(255,255,255,.08)}
.hero:before{width:320px;height:320px;right:-80px;top:-100px}
.hero:after{width:200px;height:200px;right:120px;bottom:-110px}
.hero h1{font-size:clamp(2rem,5vw,3.3rem);max-width:640px}
.hero p{max-width:560px;margin:14px 0 24px;opacity:.92}
.btn{display:inline-block;border:0;cursor:pointer;font:inherit;font-weight:700;padding:13px 24px;border-radius:14px;background:var(--acc);color:#3a2a00;transition:.2s}
.btn:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(0,0,0,.18)}
.btn.g{background:var(--g1);color:#fff}
.btn.o{background:transparent;border:2px solid #fff;color:#fff;margin-left:8px}
.grid{display:grid;gap:18px}
.g3{grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}
.g2{grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:22px;padding:24px;box-shadow:0 6px 24px rgba(15,157,107,.06)}
.card h3{margin-bottom:8px;font-size:1.2rem}
.card p,.mut{color:var(--mut);font-size:.95rem}
.ico{font-size:1.9rem;margin-bottom:8px}
.sec{margin-top:40px}
.sec>h2{font-size:1.7rem;margin-bottom:16px}
label{display:block;font-weight:700;font-size:.88rem;margin:14px 0 6px}
input[type=text],input[type=number],select{width:100%;padding:13px 14px;border-radius:12px;border:1.5px solid var(--line);font:inherit;background:#fbfffd}
input:focus,select:focus{outline:none;border-color:var(--g1);box-shadow:0 0 0 4px rgba(15,157,107,.12)}
.seg{display:flex;gap:10px}
.seg label{flex:1;margin:0;cursor:pointer}
.seg input{display:none}
.seg span{display:block;text-align:center;padding:12px;border-radius:12px;border:1.5px solid var(--line);font-weight:700;color:var(--mut)}
.seg input:checked+span{background:var(--g1);border-color:var(--g1);color:#fff}
.sum{background:linear-gradient(160deg,#0f2a22,#14463a);color:#fff;border-radius:22px;padding:26px;position:sticky;top:84px}
.sum h3{color:#9ff0cd;margin-bottom:12px}
.row{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px dashed rgba(255,255,255,.18);font-size:.95rem}
.row b{font-weight:700}
.total{font-family:'Fraunces',serif;font-size:2.3rem;color:var(--acc);margin:14px 0 4px}
.pill{display:inline-block;padding:5px 12px;border-radius:99px;font-size:.8rem;font-weight:700}
.ok{background:#d9f7e8;color:#0a6b3f}.no{background:#eef2f0;color:#5d7a70}.star{background:#fff1cc;color:#8a5a00}
table{width:100%;border-collapse:collapse;font-size:.92rem}
th,td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line)}
th{font-size:.78rem;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}
.tbl{overflow-x:auto}
.stat{font-family:'Fraunces',serif;font-size:2rem;color:var(--g2)}
.nota{max-width:460px;margin:auto;background:#fff;border-radius:18px;padding:30px;border:1px solid var(--line);box-shadow:0 10px 40px rgba(0,0,0,.08);font-family:'Plus Jakarta Sans',monospace}
.nota h2{text-align:center}
.nota hr{border:0;border-top:2px dashed var(--line);margin:14px 0}
.nota .row{border-color:var(--line);color:var(--ink)}
.flow{display:flex;flex-direction:column;align-items:center;gap:6px}
.fb{padding:12px 22px;border-radius:14px;font-weight:700;text-align:center;max-width:340px}
.f-t{background:var(--g2);color:#fff;border-radius:99px}
.f-p{background:#e4f6ee;border:2px solid var(--g1)}
.f-d{background:#fff1cc;border:2px solid var(--acc)}
.arr{color:var(--g1);font-size:1.3rem;line-height:1}
.err{background:#fde8e8;color:var(--bad);padding:12px 16px;border-radius:12px;margin-bottom:14px;font-weight:500}
footer{text-align:center;color:var(--mut);font-size:.85rem;padding:30px 20px;border-top:1px solid var(--line)}
@media(max-width:700px){.hero{padding:32px 22px}.sum{position:static}.btn.o{margin:10px 0 0}}
@media print{nav,footer,.noprint{display:none!important}body{background:#fff}.nota{box-shadow:none;border:0}}
</style></head><body>
<nav><div class="nav">
 <a class="logo" href="/">🫧 SmartEco<span>-Laundry</span></a>
 <div class="links">
  <a href="/" class="{{ 'on' if active=='home' }}">Beranda</a>
  <a href="/kasir" class="{{ 'on' if active=='kasir' }}">Kasir</a>
  <a href="/riwayat" class="{{ 'on' if active=='riwayat' }}">Riwayat</a>
  <a href="/aturan" class="{{ 'on' if active=='aturan' }}">Aturan & Flowchart</a>
 </div></div></nav>
<div class="wrap">{{ body|safe }}</div>
<footer>© 2026 SmartEco-Laundry Salatiga • Dirancang oleh Muh. Audia Febrianto (NIM 73010260081) • Prodi Teknologi Informasi, UIN Salatiga</footer>
</body></html>"""


def page(title, active, body_tpl, **ctx):
    body = render_template_string(body_tpl, **ctx)
    return render_template_string(BASE, title=title, active=active, body=body)


HOME = """
<div class="hero">
  <h1>Cuci bersih, hemat pintar, ramah lingkungan.</h1>
  <p>Sistem kasir mandiri yang otomatis menghitung total biaya, diskon, dan gratis ongkir berdasarkan berat cucian dan status member pelanggan.</p>
  <a class="btn" href="/kasir">Mulai Transaksi →</a><a class="btn o" href="/aturan">Lihat Aturan Diskon</a>
</div>
<div class="sec grid g3">
  <div class="card"><div class="ico">🧮</div><h3>Hitung Otomatis</h3><p>Subtotal, potongan, dan total bayar dihitung seketika dengan logika if – elif – else.</p></div>
  <div class="card"><div class="ico">🏷️</div><h3>Diskon hingga 20%</h3><p>Member dengan cucian ≥ 10 kg mendapat diskon 20% plus gratis ongkir.</p></div>
  <div class="card"><div class="ico">🚚</div><h3>Gratis Ongkir</h3><p>Setiap cucian ≥ 10 kg, member maupun non-member, bebas ongkos kirim.</p></div>
</div>
<div class="sec"><h2>Tarif Layanan</h2>
<div class="grid g2">
  <div class="card"><h3>🌿 Regular</h3><div class="stat">Rp 7.000<small class="mut"> /kg</small></div><p>Hemat dan ramah kantong untuk cucian harian.</p></div>
  <div class="card"><h3>⚡ Express</h3><div class="stat">Rp 12.000<small class="mut"> /kg</small></div><p>Layanan kilat saat Anda butuh cepat.</p></div>
</div></div>
<div class="sec"><h2>Statistik Hari Ini</h2>
<div class="grid g3">
  <div class="card"><p>Transaksi</p><div class="stat">{{ s.n }}</div></div>
  <div class="card"><p>Total Cucian</p><div class="stat">{{ '%.1f'|format(s.kg) }} kg</div></div>
  <div class="card"><p>Pendapatan</p><div class="stat">{{ s.omzet|rupiah }}</div></div>
</div></div>
"""

KASIR = """
{% if error %}<div class="err">{{ error }}</div>{% endif %}
<h2 style="font-size:2rem;margin-bottom:18px">Kasir Laundry</h2>
<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(320px,1fr));align-items:start">
<form class="card" method="post" action="/kasir">
  <label>Nama Pelanggan</label>
  <input type="text" name="nama_pelanggan" id="nama" required maxlength="60" placeholder="Contoh: Budi Santoso" value="{{ f.nama }}">
  <label>Berat Cucian (kg)</label>
  <input type="number" name="berat_cucian_kg" id="berat" required min="0.1" max="500" step="0.1" placeholder="Contoh: 6.5" value="{{ f.berat }}">
  <label>Status Keanggotaan</label>
  <div class="seg">
    <label><input type="radio" name="is_member" value="1" {{ 'checked' if f.member=='1' }}><span>⭐ Member</span></label>
    <label><input type="radio" name="is_member" value="0" {{ 'checked' if f.member!='1' }}><span>Non-Member</span></label>
  </div>
  <label>Jenis Layanan</label>
  <div class="seg">
    <label><input type="radio" name="jenis_layanan" value="Regular" {{ 'checked' if f.layanan!='Express' }}><span>🌿 Regular</span></label>
    <label><input type="radio" name="jenis_layanan" value="Express" {{ 'checked' if f.layanan=='Express' }}><span>⚡ Express</span></label>
  </div>
  <br><button class="btn g" style="width:100%">Simpan & Cetak Nota</button>
</form>
<div class="sum">
  <h3>Ringkasan Pembayaran</h3>
  <div class="row"><span>Tarif / kg</span><b id="r_tarif">-</b></div>
  <div class="row"><span>Subtotal</span><b id="r_sub">-</b></div>
  <div class="row"><span>Diskon (<span id="r_pct">0</span>%)</span><b id="r_pot">-</b></div>
  <div class="row"><span>Gratis Ongkir</span><b id="r_ong">-</b></div>
  <div class="total" id="r_tot">Rp 0</div>
  <div style="font-size:.85rem;opacity:.8" id="r_rule">Isi data untuk melihat perhitungan.</div>
</div></div>
<script>
const H={Regular:7000,Express:12000};
const rp=n=>'Rp '+Math.round(n).toString().replace(/\\B(?=(\\d{3})+(?!\\d))/g,'.');
function calc(){
  const b=parseFloat(document.getElementById('berat').value)||0;
  const m=document.querySelector('[name=is_member]:checked').value==='1';
  const l=document.querySelector('[name=jenis_layanan]:checked').value;
  let d=0,o=false,r='Berat < 5 kg → Tanpa diskon';
  if(b>=10&&m){d=20;o=true;r='Berat ≥ 10 kg & Member → Diskon 20% + Gratis Ongkir'}
  else if(b>=10&&!m){d=10;o=true;r='Berat ≥ 10 kg & Non-Member → Diskon 10% + Gratis Ongkir'}
  else if(b>=5&&m){d=10;r='Berat 5 – <10 kg & Member → Diskon 10%'}
  else if(b>=5&&!m){d=5;r='Berat 5 – <10 kg & Non-Member → Diskon 5%'}
  const sub=Math.round(b*H[l]),pot=Math.round(sub*d/100);
  r_tarif.textContent=rp(H[l]);r_sub.textContent=rp(sub);r_pct.textContent=d;
  r_pot.textContent='- '+rp(pot);r_ong.textContent=o?'Ya ✅':'Tidak';
  r_tot.textContent=rp(sub-pot);r_rule.textContent=b>0?r:'Isi data untuk melihat perhitungan.';
}
document.querySelectorAll('input').forEach(e=>e.addEventListener('input',calc));calc();
</script>
"""

NOTA = """
<div class="nota">
  <h2>🫧 SmartEco-Laundry</h2>
  <p class="mut" style="text-align:center">Salatiga • Nota {% if t.id %}#{{ '%05d'|format(t.id) }}{% endif %}<br>{{ t.waktu }}</p>
  <hr>
  <div class="row"><span>Pelanggan</span><b>{{ t.nama_pelanggan }}</b></div>
  <div class="row"><span>Status</span><b>{{ 'Member ⭐' if t.is_member else 'Non-Member' }}</b></div>
  <div class="row"><span>Layanan</span><b>{{ t.layanan }}</b></div>
  <div class="row"><span>Berat</span><b>{{ t.berat }} kg</b></div>
  <div class="row"><span>Tarif / kg</span><b>{{ t.harga_per_kg|rupiah }}</b></div>
  <hr>
  <div class="row"><span>Subtotal</span><b>{{ t.subtotal|rupiah }}</b></div>
  <div class="row"><span>Diskon {{ t.persen_diskon|int }}%</span><b>- {{ t.potongan|rupiah }}</b></div>
  <div class="row"><span>Gratis Ongkir</span><b>{{ 'Ya' if t.gratis_ongkir else 'Tidak' }}</b></div>
  <hr>
  <div class="row" style="font-size:1.2rem"><span>TOTAL BAYAR</span><b>{{ t.total|rupiah }}</b></div>
  <p class="mut" style="margin-top:12px;font-size:.8rem">{{ t.aturan }}</p>
  <p style="text-align:center;margin-top:16px">Terima kasih sudah mencuci bersama kami 💚</p>
</div>
<p class="noprint" style="text-align:center;margin-top:22px">
  <button class="btn g" onclick="window.print()">🖨️ Cetak Nota</button>
  <a class="btn" href="/kasir">Transaksi Baru</a></p>
"""

RIWAYAT = """
<h2 style="font-size:2rem;margin-bottom:18px">Riwayat Transaksi</h2>
<div class="grid g3" style="margin-bottom:18px">
  <div class="card"><p>Total Transaksi</p><div class="stat">{{ s.n }}</div></div>
  <div class="card"><p>Total Cucian</p><div class="stat">{{ '%.1f'|format(s.kg) }} kg</div></div>
  <div class="card"><p>Total Pendapatan</p><div class="stat">{{ s.omzet|rupiah }}</div></div>
</div>
<div class="card tbl">
{% if rows %}
<table><tr><th>Nota</th><th>Waktu</th><th>Pelanggan</th><th>Berat</th><th>Layanan</th><th>Diskon</th><th>Ongkir</th><th>Total</th></tr>
{% for t in rows %}
<tr><td><a href="/nota/{{ t.id }}" style="color:var(--g1);font-weight:700">#{{ '%05d'|format(t.id) }}</a></td>
<td>{{ t.waktu }}</td><td>{{ t.nama_pelanggan }} {% if t.is_member %}<span class="pill star">Member</span>{% endif %}</td>
<td>{{ t.berat }} kg</td><td>{{ t.layanan }}</td><td>{{ t.persen_diskon|int }}%</td>
<td>{% if t.gratis_ongkir %}<span class="pill ok">Gratis</span>{% else %}<span class="pill no">-</span>{% endif %}</td>
<td><b>{{ t.total|rupiah }}</b></td></tr>
{% endfor %}</table>
{% else %}<p class="mut">Belum ada transaksi. <a href="/kasir" style="color:var(--g1);font-weight:700">Buat transaksi pertama →</a></p>{% endif %}
</div>
"""

ATURAN = """
<h2 style="font-size:2rem;margin-bottom:18px">Aturan Diskon & Flowchart</h2>
<div class="grid g2" style="align-items:start">
<div class="card tbl"><h3>Peta Logika Percabangan</h3>
<table><tr><th>Kondisi</th><th>Syarat</th><th>Hasil</th></tr>
<tr><td><b>if</b></td><td>≥ 10 kg & Member</td><td>Diskon 20% + Gratis Ongkir</td></tr>
<tr><td><b>elif 1</b></td><td>≥ 10 kg & Non-Member</td><td>Diskon 10% + Gratis Ongkir</td></tr>
<tr><td><b>elif 2</b></td><td>5 – &lt;10 kg & Member</td><td>Diskon 10%</td></tr>
<tr><td><b>elif 3</b></td><td>5 – &lt;10 kg & Non-Member</td><td>Diskon 5%</td></tr>
<tr><td><b>else</b></td><td>&lt; 5 kg</td><td>Tanpa diskon</td></tr></table>
<p class="mut" style="margin-top:14px">Tarif dasar: Regular Rp 7.000/kg, Express Rp 12.000/kg.</p></div>
<div class="card"><h3 style="text-align:center;margin-bottom:14px">Flowchart</h3>
<div class="flow">
 <div class="fb f-t">MULAI</div><div class="arr">↓</div>
 <div class="fb f-p">INPUT DATA<br><small>nama, berat, member, layanan</small></div><div class="arr">↓</div>
 <div class="fb f-d">Berat ≥ 10 kg & Member?</div><div class="arr">Ya → Diskon 20% + Free Ongkir</div>
 <div class="arr">↓ Tidak</div>
 <div class="fb f-d">Berat ≥ 10 kg & Non-Member?</div><div class="arr">Ya → Diskon 10% + Free Ongkir</div>
 <div class="arr">↓ Tidak</div>
 <div class="fb f-d">5 – &lt;10 kg & Member?</div><div class="arr">Ya → Diskon 10%</div>
 <div class="arr">↓ Tidak</div>
 <div class="fb f-d">5 – &lt;10 kg & Non-Member?</div><div class="arr">Ya → Diskon 5%</div>
 <div class="arr">↓ Tidak (else: Diskon 0%)</div>
 <div class="fb f-p">Hitung Total & Cetak Nota</div><div class="arr">↓</div>
 <div class="fb f-t">SELESAI</div>
</div></div></div>
<div class="sec"><h2>Contoh Skenario</h2><div class="grid g2">
 <div class="card"><h3>A • Member Cucian Besar</h3><p>12 kg, Member, Regular → 12 × 7.000 = Rp 84.000, diskon 20% (Rp 16.800). <b>Total Rp 67.200</b>, Gratis Ongkir: Ya.</p></div>
 <div class="card"><h3>B • Non-Member Cucian Standar</h3><p>4 kg, Non-Member, Express → 4 × 12.000 = Rp 48.000, diskon 0%. <b>Total Rp 48.000</b>, Gratis Ongkir: Tidak.</p></div>
</div></div>
"""


def stats(today_only=False):
    q = "SELECT COUNT(*) AS n, COALESCE(SUM(berat),0) AS kg, COALESCE(SUM(total),0) AS omzet FROM transaksi"
    args = ()
    if today_only:
        q += " WHERE waktu LIKE ?"
        args = (datetime.now().strftime("%Y-%m-%d") + "%",)
    try:
        r = execute(q, args, fetch="one")
        return {"n": r["n"], "kg": float(r["kg"]), "omzet": int(r["omzet"])}
    except Exception as e:
        print("stats gagal:", e)
        return {"n": 0, "kg": 0.0, "omzet": 0}


# ------------------------------------------------------------------
# ROUTES
# ------------------------------------------------------------------
@app.route("/")
def home():
    return page("Beranda", "home", HOME, s=stats(True))


@app.route("/kasir", methods=["GET", "POST"])
def kasir():
    f = {"nama": "", "berat": "", "member": "0", "layanan": "Regular"}
    if request.method == "POST":
        nama = request.form.get("nama_pelanggan", "").strip()
        layanan = request.form.get("jenis_layanan", "Regular")
        member = request.form.get("is_member", "0")
        f = {"nama": nama, "berat": request.form.get("berat_cucian_kg", ""),
             "member": member, "layanan": layanan}
        try:
            berat = float(f["berat"])
            if not nama or berat <= 0 or berat > 500 or layanan not in HARGA:
                raise ValueError
        except ValueError:
            return page("Kasir", "kasir", KASIR, f=f,
                        error="Data tidak valid. Pastikan nama terisi dan berat 0,1 – 500 kg.")
        is_member = member == "1"
        h = hitung(berat, is_member, layanan)
        waktu = datetime.now().strftime("%Y-%m-%d %H:%M")
        tid = 0
        try:
            _init_db()
            tid = execute(
                """INSERT INTO transaksi(waktu,nama_pelanggan,berat,is_member,layanan,harga_per_kg,
                persen_diskon,gratis_ongkir,subtotal,potongan,total,aturan) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (waktu, nama, berat, int(is_member), layanan,
                 h["harga_per_kg"], h["persen_diskon"], int(h["gratis_ongkir"]), h["subtotal"],
                 h["potongan"], h["total"], h["aturan"]), returning_id=True)
        except Exception as e:
            print("Gagal simpan transaksi:", e)
        t = {"id": tid, "waktu": waktu, "nama_pelanggan": nama, "berat": berat,
             "is_member": int(is_member), "layanan": layanan, "harga_per_kg": h["harga_per_kg"],
             "persen_diskon": h["persen_diskon"], "gratis_ongkir": int(h["gratis_ongkir"]),
             "subtotal": h["subtotal"], "potongan": h["potongan"], "total": h["total"], "aturan": h["aturan"]}
        return page("Nota", "riwayat", NOTA, t=t)
    return page("Kasir", "kasir", KASIR, f=f, error=None)


@app.route("/nota/<int:tid>")
def nota(tid):
    try:
        t = execute("SELECT * FROM transaksi WHERE id=?", (tid,), fetch="one")
    except Exception:
        t = None
    if not t:
        abort(404)
    return page("Nota", "riwayat", NOTA, t=t)


@app.route("/riwayat")
def riwayat():
    try:
        rows = execute("SELECT * FROM transaksi ORDER BY id DESC LIMIT 200", fetch="all")
    except Exception:
        rows = []
    return page("Riwayat", "riwayat", RIWAYAT, rows=rows, s=stats())


@app.route("/aturan")
def aturan():
    return page("Aturan", "aturan", ATURAN)


@app.route("/api/hitung")
def api_hitung():
    try:
        b = float(request.args.get("berat", 0))
    except ValueError:
        return jsonify(error="berat tidak valid"), 400
    return jsonify(hitung(b, request.args.get("member") == "1", request.args.get("layanan", "Regular")))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
