"""Genera estadisticas.html a partir de turnos_adoracion.json + alias_nombres.json."""

import json

with open("alias_nombres.json", encoding="utf-8") as f:
    ALIAS = json.load(f)
with open("turnos_adoracion.json", encoding="utf-8") as f:
    DATOS = json.load(f)
with open("tarsicios.json", encoding="utf-8") as f:
    TARSICIOS = {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def canonico(nombre):
    """Devuelve el nombre canónico, o None si la entrada no es una persona."""
    valor = ALIAS.get(nombre)
    if valor is None:
        return nombre
    if valor.startswith("ELIMINAR"):
        return None
    if valor.startswith(("REVISAR", "RESUELTO")):
        return nombre  # aún sin apellido: se usa el nombre tal cual
    return valor


PROVISIONALES = sorted(
    n for n, v in ALIAS.items() if isinstance(v, str) and v.startswith("REVISAR")
)


def hhmm(t):
    """Normaliza '1:15' y '01:15' a '01:15'."""
    h, m = t.split(":")
    return f"{int(h):02d}:{int(m):02d}"


adoraciones = []
for entrada in DATOS:
    turnos = []
    for t in entrada["turnos"]:
        personas = [c for c in (canonico(p) for p in t["personas"]) if c]
        if personas:
            turnos.append({"i": hhmm(t["hora_inicio"]), "f": hhmm(t["hora_fin"]), "p": personas})
    personas_todas = sorted({p for t in turnos for p in t["p"]})
    adoraciones.append({"fecha": entrada["fecha"], "turnos": turnos, "personas": personas_todas})

# Vigilia en la que los asistentes adquirieron el compromiso de acudir en adelante.
COMPROMISO = "2018-11-08"

payload = json.dumps(
    {"adoraciones": adoraciones, "provisionales": PROVISIONALES, "compromiso": COMPROMISO,
     "tarsicios": TARSICIOS},
    ensure_ascii=False,
    separators=(",", ":"),
)

HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Adoración Nocturna · San Francisco Javier</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/jspdf@4.2.1/dist/jspdf.umd.min.js"></script>
<style>
  :root{
    --bg:#0f1117; --panel:#171a23; --panel2:#1e222d; --line:#2a2f3d;
    --tx:#e6e8ee; --tx2:#9aa3b8; --acc:#7c9cff; --acc2:#f0b86e; --ok:#6ee7a8;
  }
  *{box-sizing:border-box}
  /* barra de scroll siempre presente: evita que su aparición redimensione los gráficos */
  body{margin:0;background:var(--bg);color:var(--tx);overflow-y:scroll;
       font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
  .wrap{max-width:1240px;margin:0 auto;padding:32px 20px 80px}
  h1{font-size:28px;margin:0 0 4px}
  .sub{color:var(--tx2);margin:0 0 28px}
  h2{font-size:18px;margin:38px 0 14px;display:flex;align-items:center;gap:10px}
  h2::before{content:"";width:4px;height:18px;background:var(--acc);border-radius:2px}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
  .kpi{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
  .kpi .v{font-size:25px;font-weight:650;letter-spacing:-.5px;white-space:nowrap}
  .kpi .l{color:var(--tx2);font-size:12px;text-transform:uppercase;letter-spacing:.6px;margin-top:2px}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px}
  .grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  .grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}
  @media(max-width:860px){.grid2,.grid3{grid-template-columns:1fr}}
  canvas{max-height:300px}
  table{width:100%;border-collapse:collapse;font-size:14px}
  th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line)}
  th{color:var(--tx2);font-size:12px;text-transform:uppercase;letter-spacing:.5px;
     cursor:pointer;user-select:none;white-space:nowrap}
  th:hover{color:var(--tx)}
  th.num,td.num{text-align:right}
  tbody tr{cursor:pointer}
  tbody tr:hover{background:var(--panel2)}
  tbody tr.sel{background:#232a3d}
  .bar{height:6px;background:var(--acc);border-radius:3px;min-width:2px}
  input[type=search]{background:var(--panel2);border:1px solid var(--line);color:var(--tx);
    border-radius:8px;padding:8px 12px;width:260px;font-size:14px}
  .tag{display:inline-block;background:var(--panel2);border:1px solid var(--line);
    border-radius:999px;padding:2px 9px;font-size:12px;color:var(--tx2);margin:2px 3px 2px 0}
  .scroll{max-height:460px;overflow:auto}
  .hm{border-collapse:separate;border-spacing:3px;font-size:12px}
  .hm td,.hm th{border:0;padding:0;text-align:center}
  .hm th{color:var(--tx2);font-size:11px;padding:2px 4px}
  .hm .c{width:34px;height:26px;border-radius:5px;line-height:26px;color:#0b0d12;font-weight:600}
  .hm .c0{background:var(--panel2);color:var(--tx2);font-weight:400}
  .muted{color:var(--tx2);font-size:13px}
  .flex{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
  #detalle{display:none}
  .yr{margin-bottom:10px}
  .yr b{display:inline-block;width:46px;color:var(--acc2)}
  .clk{cursor:pointer}
  .tag.clk:hover,.yr b.clk:hover{color:var(--acc);border-color:var(--acc)}
  .panel{display:none;scroll-margin-top:16px}
  .close{margin-left:auto;background:none;border:1px solid var(--line);color:var(--tx2);
    border-radius:8px;padding:4px 11px;font-size:12px;cursor:pointer;font-weight:400}
  .close:hover{color:var(--tx);border-color:var(--tx2)}
  .tl{position:relative;height:10px;background:var(--panel2);border-radius:5px;min-width:110px}
  .tl i{position:absolute;top:0;height:10px;background:var(--acc);border-radius:5px}
  .hm .c:not(.c0){cursor:pointer;transition:transform .08s}
  .hm .c:not(.c0):hover{transform:scale(1.14)}
  .hm .c.hito{box-shadow:0 0 0 2px var(--acc2),0 0 14px rgba(240,184,110,.55)}
  .hm th[data-y]{cursor:pointer}
  .hm th[data-y]:hover{color:var(--acc)}
  .hint{color:var(--tx2);font-size:12.5px;margin:8px 0 0}
  .mx{border-collapse:separate;border-spacing:3px;font-size:12px}
  .mx td,.mx th{border:0;padding:0;text-align:center}
  .mx th{color:var(--tx2);font-size:11px;padding:2px 6px}
  .mx th[data-y]{cursor:pointer}
  .mx th[data-y]:hover{color:var(--acc)}
  .mx th.nm{text-align:left;color:var(--tx);font-size:13px;white-space:nowrap;
    text-transform:none;letter-spacing:0;padding-right:12px;cursor:pointer}
  .mx th.nm:hover{color:var(--acc)}
  .mx .p{width:48px;height:26px;border-radius:5px;line-height:26px;
    color:#0b0d12;font-weight:600}
  .mx .p0{background:var(--panel2);color:var(--tx2);font-weight:400}
  .tabs{display:flex;gap:4px;flex-wrap:wrap;border-bottom:1px solid var(--line);
    position:sticky;top:0;background:var(--bg);z-index:5;padding-top:4px}
  .tabs button{background:none;border:0;border-bottom:2px solid transparent;color:var(--tx2);
    padding:11px 18px;font-size:14px;font-weight:500;cursor:pointer;border-radius:8px 8px 0 0}
  .tabs button:hover{color:var(--tx);background:var(--panel)}
  .tabs button.on{color:var(--acc);border-bottom-color:var(--acc)}
  .pane{display:none}
  .pane.on{display:block}
  .chartbox{overflow-y:auto;height:460px}
  .chartbox canvas,#wrapTop canvas{max-height:none}

  /* ---- resumen del año ---- */
  .hero{margin-top:22px;border-radius:18px;padding:26px 28px;position:relative;overflow:hidden;
    border:1px solid #ffffff1a;
    background:radial-gradient(circle at 85% 15%,rgba(240,184,110,.38),transparent 45%),
               linear-gradient(135deg,#232a63 0%,#4b2f7a 52%,#7a3f5e 100%)}
  .hero::after{content:"";position:absolute;right:56px;top:-30px;width:150px;height:230px;opacity:.07;
    pointer-events:none;background:linear-gradient(#fff,#fff) center 35%/150px 26px no-repeat,
    linear-gradient(#fff,#fff) center/26px 100% no-repeat}
  .hero .k{font-size:12px;letter-spacing:1.6px;text-transform:uppercase;opacity:.8}
  .hero .big{font-size:66px;font-weight:800;letter-spacing:-2px;line-height:1.05}
  .hero .s{opacity:.9;font-size:14px}
  .hero-acts{display:flex;gap:10px;flex-wrap:wrap;align-items:center;position:relative;z-index:1}
  .hero select{background:#0006;color:#fff;border:1px solid #fff5;border-radius:10px;
    padding:9px 12px;font-size:14px}
  .btn{border:0;border-radius:10px;padding:10px 16px;font-weight:650;font-size:14px;
    cursor:pointer;background:var(--ok);color:#0b0d12}
  .btn:hover{filter:brightness(1.08)}
  .btn2{background:var(--panel2);border:1px solid var(--line);color:var(--tx);border-radius:8px;
    padding:6px 12px;font-size:12.5px;cursor:pointer;font-weight:500}
  .btn2:hover{border-color:var(--acc)}
  .btn2.xl{color:var(--ok)}
  #yaKpis{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
  #yaKpis .kpi{background:linear-gradient(160deg,#1e2436,#171a23)}
  .kpi .cmp{font-size:12px;margin-top:6px;color:var(--tx2)}
  .kpi .cmp.up{color:var(--ok)}
  .kpi .cmp.down{color:#ff9b8a}
  .chip{display:inline-flex;align-items:center;gap:6px;background:var(--panel2);
    border:1px solid var(--line);border-radius:999px;padding:4px 11px;font-size:13px;margin:3px 4px 3px 0}
  .chip:hover{border-color:var(--acc)}
  .chip small{color:var(--tx2);font-size:11px}
  .badge{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;font-weight:600;
    background:rgba(240,184,110,.15);color:var(--acc2);margin:4px 4px 0 0;white-space:nowrap}
  .badge.ok{background:rgba(110,231,168,.14);color:var(--ok)}
  .meses{display:grid;grid-template-columns:repeat(auto-fill,minmax(255px,1fr));gap:14px}
  .mcard{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;
    display:flex;flex-direction:column}
  .mcard .top{height:5px;background:linear-gradient(90deg,var(--acc),var(--ok))}
  .mcard .body{padding:14px 16px;flex:1}
  .mcard .mes{font-size:20px;font-weight:700}
  .mcard .cnt{font-size:32px;font-weight:800;line-height:1}
  .mcard .cnt small{font-size:11px;font-weight:500;color:var(--tx2);margin-left:4px}
  .mcard ul{list-style:none;padding:0;margin:10px 0 0;font-size:12.5px;color:var(--tx2)}
  .mcard li{padding:2px 0 2px 44px;text-indent:-44px}
  .mcard li b{display:inline-block;width:44px;text-indent:0;color:var(--acc2);font-weight:600}
  .mcard .acts{display:flex;gap:8px;padding:10px 16px;border-top:1px solid var(--line)}
  .mcard.vacio{opacity:.45}
  .mcard.vacio .top{background:var(--line)}
  .mbar{height:6px;background:var(--panel2);border-radius:3px;margin:10px 0 4px}
  .mbar i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,var(--acc),var(--ok))}
  .cons{display:grid;grid-template-columns:30px minmax(150px,240px) 1fr 92px;gap:10px;
    align-items:center;padding:7px 4px;border-bottom:1px solid var(--line)}
  .cons .rk{color:var(--tx2);font-size:12px;text-align:right}
  .cons .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cons .nm:hover{color:var(--acc)}
  .cons .pc{text-align:right;white-space:nowrap}
  .dots{display:flex;gap:4px;flex-wrap:wrap}
  .dot{width:15px;height:15px;border-radius:4px;background:var(--panel2);border:1px solid var(--line)}
  .dot.on{background:var(--ok);border-color:transparent}
  .dot:hover{outline:2px solid var(--acc)}
  .tp{border-collapse:separate;border-spacing:3px;font-size:12px}
  .tp th,.tp td{border:0;padding:0;text-align:center}
  .tp th{font-size:11px;padding:2px 6px}
  .tp th.nm{text-align:left;color:var(--tx);font-size:13px;text-transform:none;letter-spacing:0;
    padding-right:12px;white-space:nowrap}
  .tp th.nm:hover{color:var(--acc)}
  .tp .b{width:44px;height:24px;line-height:24px;border-radius:5px;color:#0b0d12;font-weight:600}
  .tp .b0{background:var(--panel2);color:var(--tx2);font-weight:400}
  .tp .fav{box-shadow:0 0 0 2px var(--acc2)}
  .tp td.txt{text-align:left;padding:0 0 0 12px;color:var(--tx2);white-space:nowrap}
  .curi{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
  .cu{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
  .cu[data-f]:hover{border-color:var(--acc)}
  .cu .ic{font-size:24px}
  .cu .t{color:var(--tx2);font-size:12px;text-transform:uppercase;letter-spacing:.5px;margin-top:4px}
  .cu .v{font-size:18px;font-weight:650;margin-top:2px}
  .cu .d{color:var(--tx2);font-size:12.5px;margin-top:2px}
  #tAnio [data-f],#tAnio [data-p],#tAnio [data-x]{cursor:pointer}
  .btn.pdf{background:var(--acc2)}
  .btn:disabled{opacity:.6;cursor:wait}
  body.pdf #tAnio .hero-acts,body.pdf #tAnio .mcard .acts,body.pdf #tAnio .nopdf{display:none}
  body.pdf #tAnio .scroll,body.pdf #tAnio .tpwrap{max-height:none!important;overflow:visible!important}
  body.pdf #tAnio .chip{display:inline-block}
  body.pdf #tAnio .chip small{margin-left:4px}
  @media(max-width:600px){
    .hero{padding:20px}
    .hero .big{font-size:46px}
    .cons{grid-template-columns:26px 1fr auto}
    .cons .dots{grid-column:2/4}
  }
  @media(max-width:600px){
    .wrap{padding:20px 12px 60px}
    h1{font-size:22px}
    .tabs button{padding:9px 12px;font-size:13px}
    .card{padding:14px}
    table{font-size:13px}
    th,td{padding:7px 6px}
  }
</style>
</head>
<body>
<div class="wrap">

  <div class="flex" style="align-items:flex-start">
    <h1>Adoración Nocturna · San Francisco Javier</h1>
    <a class="btn2" href="reparto.html" style="text-decoration:none;font-size:14px;padding:8px 14px">🗓️ Reparto de turnos</a>
  </div>
  <p class="sub" id="periodo"></p>

  <nav class="tabs" id="tabs">
    <button data-t="tAnio">Resumen año actual</button>
    <button data-t="tResumen">Resumen General</button>
    <button data-t="tCal">Calendario</button>
    <button data-t="tComp">Compromiso</button>
    <button data-t="tGente">Personas</button>
    <button data-t="tPend">Pendientes</button>
  </nav>

  <section class="pane" id="tAnio">
    <div class="sec"><div class="hero">
      <div class="flex">
        <div>
          <div class="k">Resumen del año</div>
          <div class="big" id="yaTit"></div>
          <div class="s" id="yaSub"></div>
        </div>
        <div class="hero-acts">
          <select id="yaSel" aria-label="Año"></select>
          <button class="btn" id="yaXls">⬇ Exportar año a Excel</button>
          <button class="btn pdf" id="yaPdf">📄 Exportar PDF</button>
        </div>
      </div>
    </div></div>
    <div class="sec"><div class="kpis" id="yaKpis" style="margin-top:16px"></div></div>

    <div class="sec">
      <h2>Vigilia a vigilia</h2>
      <div class="card"><canvas id="cYa"></canvas></div>
      <p class="hint nopdf">Clic en una barra o punto para ver los turnos de esa noche.</p>
    </div>

    <div class="sec">
      <h2>Mes a mes</h2>
      <div class="meses" id="yaMeses"></div>
    </div>

    <div class="sec">
      <h2>Constancia</h2>
      <div class="card">
        <div id="yaCons" class="scroll" style="max-height:540px"></div>
        <p class="hint">Cada cuadrado es una vigilia del año; en verde, las que asistió.
          <span class="nopdf">Clic en un nombre para su ficha o en un cuadrado para ver esa noche.</span></p>
      </div>
    </div>

    <div class="sec grid3">
      <div><h2>Nuevos adoradores</h2><div class="card" id="yaNuevos"></div></div>
      <div><h2>Regresos</h2><div class="card" id="yaRegresos"></div></div>
      <div><h2>Tarsicios</h2><div class="card" id="yaTars"></div></div>
    </div>

    <div class="sec">
      <h2>Turnos predilectos</h2>
      <div class="card">
        <div id="yaFieles"></div>
        <div class="tpwrap" style="overflow:auto;max-height:540px;margin-top:14px"><table class="tp" id="yaTurnos"></table></div>
        <p class="hint">Franja según la hora de inicio del turno (los que empiezan a las 23 h cuentan en 00 h).
          El recuadro dorado marca la franja favorita del año; «Histórico» es la favorita en todos sus años.</p>
      </div>
    </div>

    <div class="sec">
      <h2>Curiosidades del año</h2>
      <div class="curi" id="yaCuri"></div>
    </div>
  </section>

  <section class="pane" id="tResumen">
    <div class="kpis" id="kpis" style="margin-top:22px"></div>

    <h2>Actividad por año</h2>
    <div class="grid2">
      <div class="card"><canvas id="cAnio"></canvas></div>
      <div class="card"><canvas id="cMedia"></canvas></div>
    </div>
    <p class="hint">Haz clic en cualquier barra o punto para abrir el detalle de ese año.</p>

    <h2>Estacionalidad</h2>
    <div class="card"><canvas id="cMes"></canvas></div>
    <p class="hint">Haz clic en un mes para ver todas las ediciones de ese mes.</p>

    <h2>Evolución de la asistencia</h2>
    <div class="card"><canvas id="cEvol"></canvas></div>
    <p class="hint">Haz clic en un punto para ver los turnos de esa noche.</p>
  </section>

  <section class="pane" id="tCal">
    <h2>Calendario año · mes</h2>
    <div class="card scroll"><table class="hm" id="heat"></table>
      <p class="muted" style="margin:14px 0 0">Número de asistentes de cada adoración. Gris = no hubo.
        Clic en una celda para ver sus turnos, o en el año para ver el año entero.<br>
        El recuadro <span style="color:var(--acc2)">dorado</span> marca la vigilia del compromiso.</p>
    </div>

    <div class="panel" id="panelAnio">
      <h2><span id="aTit"></span><button class="close" data-p="panelAnio">ocultar</button></h2>
      <div class="card">
        <div class="kpis" id="aKpis" style="margin-bottom:18px"></div>
        <canvas id="cAnioDet" style="max-height:300px"></canvas>
        <div class="chartbox" style="margin-top:24px">
          <div id="wrapAnioTop"><canvas id="cAnioTop"></canvas></div>
        </div>
        <table id="aTabla" style="margin-top:20px"><thead><tr>
          <th>Fecha</th><th class="num">Turnos</th><th class="num">Asistentes</th><th>Quiénes</th>
        </tr></thead><tbody></tbody></table>
        <p class="hint">Clic en una fila para ver los turnos de esa noche.</p>
      </div>
    </div>

    <div class="panel" id="panelMes">
      <h2><span id="mTit"></span><button class="close" data-p="panelMes">ocultar</button></h2>
      <div class="card">
        <div class="kpis" id="mKpis" style="margin-bottom:18px"></div>
        <table id="mTabla"><thead><tr>
          <th>Fecha</th><th class="num">Turnos</th><th class="num">Asistentes</th><th>Quiénes</th>
        </tr></thead><tbody></tbody></table>
        <p class="hint">Clic en una fila para ver los turnos de esa noche.</p>
      </div>
    </div>

    <div class="panel" id="panelNoche">
      <h2><span id="nTit"></span><button class="btn2 xl" id="nXls" style="margin-left:auto">⬇ Excel</button><button class="close" data-p="panelNoche" style="margin-left:8px">ocultar</button></h2>
      <div class="card">
        <div class="kpis" id="nKpis" style="margin-bottom:18px"></div>
        <table id="nTabla"><thead><tr>
          <th>Turno</th><th class="num">Duración</th><th style="width:24%">Franja</th><th>Personas</th>
        </tr></thead><tbody></tbody></table>
      </div>
    </div>
  </section>

  <section class="pane" id="tComp">
    <h2>El compromiso de 2018</h2>
    <div class="card">
      <p class="muted" id="compTexto" style="margin:0 0 16px"></p>
      <div class="kpis" id="compKpis" style="margin-bottom:20px"></div>
      <canvas id="cComp" style="max-height:260px"></canvas>
      <div style="margin-top:22px;overflow-x:auto"><table class="mx" id="compTabla"></table></div>
      <p class="hint">Cada celda es el % de adoraciones de ese año a las que asistió.
        En 2018 solo cuentan las posteriores a la vigilia.
        Clic en un nombre para su ficha, o en un año para el detalle del año.</p>
    </div>
  </section>

  <section class="pane" id="tGente">
    <h2>Ranking de asistencia</h2>
    <div class="card"><div id="wrapTop"><canvas id="cTop"></canvas></div></div>

    <h2>Todas las personas</h2>
    <div class="card">
      <div class="flex" style="margin-bottom:12px">
        <input type="search" id="buscar" placeholder="Buscar persona…">
        <span class="muted" id="cuenta"></span>
      </div>
      <div class="scroll">
        <table id="tabla">
          <thead><tr>
            <th data-k="nombre">Persona</th>
            <th data-k="n" class="num">Noches</th>
            <th data-k="pg" class="num">% total</th>
            <th data-k="pa" class="num">% etapa</th>
            <th data-k="horas" class="num">Horas</th>
            <th data-k="primera">Primera</th>
            <th data-k="ultima">Última</th>
            <th data-k="anios_n" class="num">Años</th>
            <th>Reparto</th>
          </tr></thead>
          <tbody></tbody>
        </table>
      </div>
      <p class="hint"><b>% total</b>: sobre todas las adoraciones registradas.
        <b>% etapa</b>: sobre las celebradas entre su primera y su última noche.
        Clic en una fila para ver el detalle.</p>
    </div>

    <div class="panel" id="detalle">
      <h2><span id="dNombre"></span><button class="close" data-p="detalle">ocultar</button></h2>
      <div class="card">
        <div class="kpis" id="dKpis" style="margin-bottom:18px"></div>
        <canvas id="cPersona" style="max-height:200px"></canvas>
        <div id="dFechas" style="margin-top:20px"></div>
        <p class="hint">Clic en una fecha para ver sus turnos, o en el año para abrir el año.</p>
      </div>
    </div>
  </section>

  <section class="pane" id="tPend">
    <h2>Nombres pendientes de identificar</h2>
    <div class="card">
      <p class="muted" style="margin:0 0 10px">
        Aparecen en las estadísticas con el nombre de pila, a falta de confirmar el apellido.</p>
      <div id="prov"></div>
    </div>
  </section>

</div>

<script>
(function(){
const D = __DATA__;
const MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];
const MESES_L = ["Enero","Febrero","Marzo","Abril","Mayo","Junio",
                 "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"];
const porFecha = {};
D.adoraciones.forEach(a => porFecha[a.fecha] = a);
const fechaLarga = f => {
  const s = new Date(f+"T12:00:00").toLocaleDateString("es-ES",
    {weekday:"long",day:"numeric",month:"long",year:"numeric"});
  return s.charAt(0).toUpperCase()+s.slice(1);
};
const puntero = (e,els) => { e.native.target.style.cursor = els.length ? "pointer" : "default"; };

/* los gráficos se crean con todas las pestañas visibles para que midan bien */
document.querySelectorAll(".pane").forEach(p => p.classList.add("on"));

function activar(id){
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("on", p.id===id));
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.t===id));
  document.querySelectorAll("#"+id+" canvas").forEach(c => Chart.getChart(c)?.resize());
}
const abrir = el => {
  const pane = el.closest(".pane");
  if(pane && !pane.classList.contains("on")) activar(pane.id);
  el.style.display="block";
  el.querySelectorAll("canvas").forEach(c => Chart.getChart(c)?.resize());
  el.scrollIntoView({behavior:"smooth",block:"start"});
};

/* dibuja el % al final de cada barra horizontal */
const pctLabel = {
  id:"pctLabel",
  afterDatasetsDraw(chart,_a,opts){
    const total = opts && opts.total;
    if(!total) return;
    const ctx=chart.ctx, datos=chart.data.datasets[0].data;
    ctx.save();
    ctx.font="600 11px "+Chart.defaults.font.family;
    ctx.fillStyle="#c9d0e0";
    ctx.textBaseline="middle";
    chart.getDatasetMeta(0).data.forEach((barra,i)=>
      ctx.fillText(Math.round(datos[i]/total*100)+"%", barra.x+7, barra.y));
    ctx.restore();
  }
};

/* dibuja el valor encima de cada barra vertical */
const numLabel = {
  id:"numLabel",
  afterDatasetsDraw(chart){
    const ctx=chart.ctx, datos=chart.data.datasets[0].data;
    ctx.save();
    ctx.font="600 11px "+Chart.defaults.font.family;
    ctx.fillStyle="#c9d0e0";
    ctx.textAlign="center";
    ctx.textBaseline="bottom";
    chart.getDatasetMeta(0).data.forEach((barra,i)=>{
      if(datos[i]==null) return;
      ctx.fillText(datos[i], barra.x, barra.y-4);
    });
    ctx.restore();
  }
};

function dur(i,f){
  const [h1,m1]=i.split(":").map(Number), [h2,m2]=f.split(":").map(Number);
  let d=(h2*60+m2)-(h1*60+m1); if(d<=0) d+=1440; return d/60;
}
/* franja por hora de inicio; 23 h cuenta como 00 h y 06 h como 05 h */
const BANDAS = ["00h","01h","02h","03h","04h","05h"];
const banda = t => { let h=+t.slice(0,2); if(h>=20) h=0; return Math.min(h,5); };
const enc = encodeURIComponent;
const fmt = n => n.toLocaleString("es-ES",{maximumFractionDigits:1});
/* 5.3 -> "5 h 18 min" */
const dur2 = h => {
  const total = Math.round(h*60), hh = Math.floor(total/60), mm = total%60;
  if(!hh) return `${mm} min`;
  return mm ? `${hh.toLocaleString("es-ES")} h ${mm} min` : `${hh.toLocaleString("es-ES")} h`;
};
const pct = (a,b) => b ? a/b*100 : 0;
const pctTxt = (a,b) => fmt(pct(a,b))+"%";
/* minúsculas y sin tildes, para que "Angel" encuentre "Ángel" */
const norm = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();

/* ---------- agregados ---------- */
const personas = {}, anios = {}, meses = {};
let asistencias = 0, horasTotal = 0;

for(const a of D.adoraciones){
  const [y,m] = a.fecha.split("-").map(Number);
  anios[y] = anios[y] || {n:0, asist:0, gente:new Set()};
  anios[y].n++; anios[y].asist += a.personas.length;
  a.personas.forEach(p => anios[y].gente.add(p));

  meses[m] = meses[m] || {n:0, asist:0};
  meses[m].n++; meses[m].asist += a.personas.length;

  asistencias += a.personas.length;

  for(const t of a.turnos){
    const h = dur(t.i,t.f), b = banda(t.i);
    for(const p of t.p){
      personas[p] = personas[p] || {nombre:p, n:0, horas:0, fechas:[], anios:{}, bandas:[0,0,0,0,0,0]};
      personas[p].horas += h; horasTotal += h;
      personas[p].bandas[b]++;
    }
  }
  for(const p of a.personas){
    personas[p] = personas[p] || {nombre:p, n:0, horas:0, fechas:[], anios:{}, bandas:[0,0,0,0,0,0]};
    personas[p].n++; personas[p].fechas.push(a.fecha);
    personas[p].anios[y] = (personas[p].anios[y]||0)+1;
  }
}
const lista = Object.values(personas);
const totalAds = D.adoraciones.length;
const adsAnio = {};
D.adoraciones.forEach(a => { const y=+a.fecha.slice(0,4); adsAnio[y]=(adsAnio[y]||0)+1; });
lista.forEach(p => {
  p.primera=p.fechas[0]; p.ultima=p.fechas[p.fechas.length-1];
  p.anios_n=Object.keys(p.anios).length;
  p.ventana=D.adoraciones.filter(a=>a.fecha>=p.primera&&a.fecha<=p.ultima).length;
  p.pg=pct(p.n,totalAds);
  p.pa=pct(p.n,p.ventana);
  p.norm=norm(p.nombre);
});
const maxN = Math.max(...lista.map(p=>p.n));
const yrs = Object.keys(anios).map(Number).sort((a,b)=>a-b);

/* ---------- KPIs ---------- */
const f0=D.adoraciones[0].fecha, f1=D.adoraciones[D.adoraciones.length-1].fecha;
document.getElementById("periodo").textContent =
  `${D.adoraciones.length} adoraciones registradas · de ${f0} a ${f1}`;

const kpi=(v,l)=>`<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`;
document.getElementById("kpis").innerHTML =
  kpi(D.adoraciones.length,"Noches")
+ kpi(lista.length,"Personas distintas")
+ kpi(asistencias,"Asistencias")
+ kpi(fmt(asistencias/D.adoraciones.length),"Media por noche")
+ kpi(dur2(horasTotal),"Horas de adoración")
+ kpi(yrs.length,"Años");

/* ---------- Chart.js defaults ---------- */
Chart.defaults.color="#9aa3b8";
Chart.defaults.borderColor="#2a2f3d";
Chart.defaults.font.family="-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif";
const AC="#7c9cff", AC2="#f0b86e", OK="#6ee7a8";

new Chart(cAnio,{type:"bar",data:{labels:yrs,
  datasets:[
    {label:"Adoraciones",data:yrs.map(y=>anios[y].n),backgroundColor:AC,borderRadius:4},
    {label:"Personas distintas",data:yrs.map(y=>anios[y].gente.size),backgroundColor:"#3d4661",borderRadius:4}
  ]},
  options:{plugins:{title:{display:true,text:"Adoraciones y personas por año",color:"#e6e8ee"}},
           scales:{y:{beginAtZero:true}},
           onClick:(e,els)=>els.length&&verAnio(yrs[els[0].index]), onHover:puntero}});

new Chart(cMedia,{type:"line",data:{labels:yrs,
  datasets:[{label:"Media de asistentes",
    data:yrs.map(y=>+(anios[y].asist/anios[y].n).toFixed(1)),
    borderColor:AC2,backgroundColor:"rgba(240,184,110,.15)",fill:true,tension:.35,pointRadius:3}]},
  options:{plugins:{title:{display:true,text:"Asistentes medios por noche",color:"#e6e8ee"}},
           scales:{y:{beginAtZero:true}},
           onClick:(e,els)=>els.length&&verAnio(yrs[els[0].index]), onHover:puntero}});

const mk=[...Array(12).keys()].map(i=>i+1);
new Chart(cMes,{type:"bar",data:{labels:MESES,
  datasets:[{label:"Media de asistentes",
    data:mk.map(m=>meses[m]? +(meses[m].asist/meses[m].n).toFixed(1):0),
    backgroundColor:mk.map(m=>m===8||m===7?OK:AC),borderRadius:4}]},
  options:{plugins:{title:{display:true,text:"Asistencia media por mes del año",color:"#e6e8ee"},
    tooltip:{callbacks:{afterLabel:c=>`${meses[c.dataIndex+1]?.n||0} adoraciones`}}},
    scales:{y:{beginAtZero:true}},
    onClick:(e,els)=>els.length&&verMes(els[0].index+1), onHover:puntero}});

new Chart(cEvol,{type:"line",data:{labels:D.adoraciones.map(a=>a.fecha),
  datasets:[{label:"Asistentes",data:D.adoraciones.map(a=>a.personas.length),
    borderColor:AC,backgroundColor:"rgba(124,156,255,.12)",fill:true,tension:.25,
    pointRadius:2,pointHoverRadius:5}]},
  options:{plugins:{legend:{display:false}},
    scales:{x:{ticks:{maxTicksLimit:18}},y:{beginAtZero:true}},
    onClick:(e,els)=>els.length&&verNoche(D.adoraciones[els[0].index].fecha), onHover:puntero}});

const mejores=[...lista].sort((a,b)=>b.n-a.n).slice(0,25);
// altura fija por barra: si no, en móvil la relación de aspecto la comprime y las etiquetas se solapan
wrapTop.style.height = (mejores.length*30+64)+"px";
new Chart(cTop,{type:"bar",plugins:[pctLabel],data:{labels:mejores.map(p=>p.nombre),
  datasets:[{label:"Noches",data:mejores.map(p=>p.n),backgroundColor:AC,borderRadius:4}]},
  options:{indexAxis:"y",maintainAspectRatio:false,layout:{padding:{right:42}},
    plugins:{legend:{display:false},pctLabel:{total:totalAds},
    title:{display:true,text:"Top 25 por número de noches",color:"#e6e8ee"},
    tooltip:{callbacks:{afterLabel:c=>`de ${totalAds} (${pctTxt(c.parsed.x,totalAds)})`}}},
    scales:{x:{beginAtZero:true},y:{ticks:{autoSkip:false}}},
    onClick:(e,els)=>els.length&&verPersona(mejores[els[0].index].nombre), onHover:puntero}});

/* ---------- heatmap ---------- */
(function(){
  const byYM={}, maxA=Math.max(...D.adoraciones.map(a=>a.personas.length));
  const hito = (+D.compromiso.slice(0,4))+"-"+(+D.compromiso.slice(5,7));
  D.adoraciones.forEach(a=>{const[y,m]=a.fecha.split("-").map(Number);
    byYM[y+"-"+m]=(byYM[y+"-"+m]||0)+a.personas.length;});
  let h="<tr><th></th>"+MESES.map(m=>`<th>${m}</th>`).join("")+"<th>Total</th></tr>";
  for(const y of yrs){
    h+=`<tr><th data-y="${y}">${y}</th>`;
    for(const m of mk){
      const ym=y+"-"+m, v=byYM[ym];
      if(!v){h+=`<td><div class="c c0">·</div></td>`;}
      else{const a=.25+.75*(v/maxA), esHito=ym===hito;
        h+=`<td><div class="c${esHito?" hito":""}" data-ym="${ym}"
              style="background:rgba(124,156,255,${a.toFixed(2)})"
              title="${y}-${String(m).padStart(2,"0")} · ${v} asistentes${esHito?" · vigilia del compromiso":""}"
              >${v}</div></td>`;}
    }
    h+=`<th>${anios[y].asist}</th></tr>`;
  }
  heat.innerHTML=h;
})();
heat.onclick = e => {
  const c=e.target.closest("[data-ym]");
  if(c){const[y,m]=c.dataset.ym.split("-").map(Number); return verAnioMes(y,m);}
  const th=e.target.closest("[data-y]");
  if(th) verAnio(+th.dataset.y);
};

/* ---------- detalle: año / mes / noche ---------- */
function statsDe(ads){
  let asist=0,horas=0; const gente={};
  ads.forEach(a=>{
    asist+=a.personas.length;
    a.turnos.forEach(t=>horas+=dur(t.i,t.f)*t.p.length);
    a.personas.forEach(p=>gente[p]=(gente[p]||0)+1);
  });
  return {n:ads.length,asist,horas,gente};
}
const filasAdor = ads => ads.map(a=>`<tr data-f="${a.fecha}">
  <td>${a.fecha}</td><td class="num">${a.turnos.length}</td>
  <td class="num">${a.personas.length}</td>
  <td class="muted">${a.personas.join(", ")}</td></tr>`).join("");

let chAnioDet=null, chAnioTop=null;
function verAnio(y){
  const ads=D.adoraciones.filter(a=>a.fecha.startsWith(y+"-"));
  if(!ads.length) return;
  const s=statsDe(ads);
  aTit.textContent="Año "+y;
  aKpis.innerHTML = kpi(s.n,"Adoraciones")+kpi(s.asist,"Asistencias")
    + kpi(fmt(s.asist/s.n),"Media por noche")
    + kpi(Object.keys(s.gente).length,"Personas distintas")+kpi(dur2(s.horas),"Horas");
  aTabla.querySelector("tbody").innerHTML=filasAdor(ads);

  const tp=Object.entries(s.gente).sort((a,b)=>b[1]-a[1]);
  wrapAnioTop.style.height = Math.max(tp.length*28+58, 340)+"px";
  abrir(panelAnio);   // visible antes de crear los gráficos, para que midan bien

  if(chAnioDet) chAnioDet.destroy();
  chAnioDet=new Chart(cAnioDet,{type:"bar",plugins:[numLabel],
    data:{labels:ads.map(a=>a.fecha.slice(5)),
    datasets:[{label:"Asistentes",data:ads.map(a=>a.personas.length),backgroundColor:AC,borderRadius:4}]},
    options:{layout:{padding:{top:16}},
      plugins:{legend:{display:false},
      title:{display:true,text:"Asistentes por noche",color:"#e6e8ee"}},
      scales:{y:{beginAtZero:true,ticks:{precision:0}}},
      onClick:(e,els)=>els.length&&verNoche(ads[els[0].index].fecha), onHover:puntero}});

  if(chAnioTop) chAnioTop.destroy();
  chAnioTop=new Chart(cAnioTop,{type:"bar",plugins:[pctLabel],data:{labels:tp.map(x=>x[0]),
    datasets:[{label:"Noches",data:tp.map(x=>x[1]),backgroundColor:AC2,borderRadius:4}]},
    options:{indexAxis:"y",maintainAspectRatio:false,layout:{padding:{right:42}},
      plugins:{legend:{display:false},pctLabel:{total:s.n},
      title:{display:true,text:`Adoradores del año (${tp.length}) · % sobre ${s.n} vigilias`,
             color:"#e6e8ee"},
      tooltip:{callbacks:{afterLabel:c=>`de ${s.n} (${pctTxt(c.parsed.x,s.n)})`}}},
      scales:{x:{beginAtZero:true,ticks:{precision:0}},y:{ticks:{autoSkip:false}}},
      onClick:(e,els)=>els.length&&verPersona(tp[els[0].index][0]), onHover:puntero}});
}

function verLista(titulo, ads){
  if(!ads.length) return;
  const s=statsDe(ads);
  mTit.textContent=titulo;
  mKpis.innerHTML = kpi(s.n,"Adoraciones")+kpi(s.asist,"Asistencias")
    + kpi(fmt(s.asist/s.n),"Media por noche")
    + kpi(Object.keys(s.gente).length,"Personas distintas")+kpi(dur2(s.horas),"Horas");
  mTabla.querySelector("tbody").innerHTML=filasAdor(ads);
  abrir(panelMes);
}
const verMes = m => verLista(MESES_L[m-1]+" · todas las ediciones",
  D.adoraciones.filter(a=>+a.fecha.slice(5,7)===m));

function verAnioMes(y,m){
  const ads=D.adoraciones.filter(a=>a.fecha.startsWith(`${y}-${String(m).padStart(2,"0")}`));
  if(ads.length===1) return verNoche(ads[0].fecha);
  verLista(`${MESES_L[m-1]} de ${y}`, ads);
}

/* minutos desde las 20:00, para colocar turnos que cruzan medianoche */
const minNoche = t => { const[h,m]=t.split(":").map(Number); return h<20 ? h*60+m+1440 : h*60+m; };
let nocheActual=null;

function verNoche(f){
  const a=porFecha[f]; if(!a) return;
  nocheActual=f;
  const ini=Math.min(...a.turnos.map(t=>minNoche(t.i)));
  const fin=Math.max(...a.turnos.map(t=>minNoche(t.i)+dur(t.i,t.f)*60));
  const span=(fin-ini)||1;
  let hp=0; a.turnos.forEach(t=>hp+=dur(t.i,t.f)*t.p.length);

  nTit.textContent=fechaLarga(f);
  nKpis.innerHTML = kpi(a.personas.length,"Asistentes")+kpi(a.turnos.length,"Turnos")
    + kpi(dur2(span/60),"De vela")+kpi(dur2(hp),"Horas-persona");
  nTabla.querySelector("tbody").innerHTML = a.turnos.map(t=>{
    const d=dur(t.i,t.f);
    const x=(minNoche(t.i)-ini)/span*100, w=Math.max(d*60/span*100,2);
    return `<tr><td style="white-space:nowrap">${t.i} – ${t.f}</td>
      <td class="num" style="white-space:nowrap">${dur2(d)}</td>
      <td><div class="tl"><i style="left:${x.toFixed(1)}%;width:${w.toFixed(1)}%"></i></div></td>
      <td>${t.p.join(", ")}</td></tr>`;
  }).join("");
  abrir(panelNoche);
}

[aTabla,mTabla].forEach(t => t.querySelector("tbody").onclick = e => {
  const tr=e.target.closest("tr[data-f]"); if(tr) verNoche(tr.dataset.f);
});
document.querySelectorAll(".close").forEach(b =>
  b.onclick = () => document.getElementById(b.dataset.p).style.display="none");

/* ---------- tabla ---------- */
let orden={k:"n",asc:false}, filtro="";
const DESC = ["n","horas","anios_n","pg","pa"];
function pintar(){
  const f=norm(filtro);
  const rows=lista.filter(p=>p.norm.includes(f))
    .sort((a,b)=>{
      const k=orden.k;
      let r = typeof a[k]==="number" ? a[k]-b[k] : String(a[k]).localeCompare(String(b[k]),"es");
      return orden.asc?r:-r;
    });
  document.querySelector("#tabla tbody").innerHTML = rows.map(p=>`
    <tr data-n="${encodeURIComponent(p.nombre)}">
      <td>${p.nombre}</td>
      <td class="num">${p.n}</td>
      <td class="num">${fmt(p.pg)}%</td>
      <td class="num">${fmt(p.pa)}%</td>
      <td class="num" style="white-space:nowrap">${dur2(p.horas)}</td>
      <td>${p.primera}</td>
      <td>${p.ultima}</td>
      <td class="num">${p.anios_n}</td>
      <td><div class="bar" style="width:${(p.n/maxN*100).toFixed(1)}%"></div></td>
    </tr>`).join("");
  cuenta.textContent = `${rows.length} de ${lista.length} personas`;
}
document.querySelectorAll("#tabla th[data-k]").forEach(th=>{
  th.onclick=()=>{const k=th.dataset.k;
    orden = orden.k===k ? {k,asc:!orden.asc} : {k,asc:!DESC.includes(k)};
    pintar();};
});
buscar.oninput = e => { filtro=e.target.value; pintar(); };
pintar();

/* ---------- detalle de persona ---------- */
let chartP=null;
function verPersona(nombre){
  const p=personas[nombre]; if(!p) return;
  document.querySelectorAll("#tabla tbody tr").forEach(r =>
    r.classList.toggle("sel", decodeURIComponent(r.dataset.n)===nombre));

  dNombre.textContent=p.nombre;
  dKpis.innerHTML = kpi(p.n,"Noches")+kpi(fmt(p.pg)+"%","Del total")
    + kpi(fmt(p.pa)+"%","En su etapa") + kpi(dur2(p.horas),"Horas")
    + kpi(p.anios_n,"Años activo") + kpi(p.primera,"Primera") + kpi(p.ultima,"Última");

  const ys=Object.keys(p.anios).map(Number).sort((a,b)=>a-b);
  const rango=[]; for(let y=ys[0]; y<=ys[ys.length-1]; y++) rango.push(y);
  if(chartP) chartP.destroy();
  chartP=new Chart(cPersona,{type:"bar",data:{labels:rango,
    datasets:[{label:"Noches",data:rango.map(y=>p.anios[y]||0),backgroundColor:AC2,borderRadius:4}]},
    options:{plugins:{legend:{display:false},
      tooltip:{callbacks:{afterLabel:c=>{const t=adsAnio[rango[c.dataIndex]]||0;
        return `de ${t} celebradas (${pctTxt(c.parsed.y,t)})`;}}}},
      scales:{y:{beginAtZero:true,ticks:{precision:0}}},
      onClick:(e,els)=>els.length&&verAnio(rango[els[0].index]), onHover:puntero}});

  const porAnio={};
  p.fechas.forEach(f=>{const y=f.slice(0,4);(porAnio[y]=porAnio[y]||[]).push(f);});
  dFechas.innerHTML = Object.entries(porAnio).map(([y,fs])=>
    `<div class="yr"><b class="clk" data-y="${y}">${y}</b>` +
    fs.map(f=>`<span class="tag clk" data-f="${f}">${f.slice(5)}</span>`).join("") +
    `</div>`).join("");

  abrir(detalle);
}
document.querySelector("#tabla tbody").onclick = e => {
  const tr=e.target.closest("tr"); if(tr) verPersona(decodeURIComponent(tr.dataset.n));
};
dFechas.onclick = e => {
  const t=e.target.closest("[data-f]"); if(t) return verNoche(t.dataset.f);
  const b=e.target.closest("[data-y]"); if(b) verAnio(+b.dataset.y);
};

prov.innerHTML = D.provisionales.map(n=>`<span class="tag">${n}</span>`).join("")
  || '<span class="muted">Ninguno 🎉</span>';

/* ---------- el compromiso de 2018 ---------- */
(function(){
  const FC=D.compromiso, vigilia=porFecha[FC];
  if(!vigilia) return;
  const firmantes=vigilia.personas;
  const desde=D.adoraciones.filter(a=>a.fecha>=FC);
  const yrsC=[...new Set(desde.map(a=>+a.fecha.slice(0,4)))].sort((a,b)=>a-b);
  const celebradas={};
  yrsC.forEach(y=>celebradas[y]=desde.filter(a=>+a.fecha.slice(0,4)===y).length);

  const filas=firmantes.map(n=>{
    const p=personas[n], porAnio={};
    yrsC.forEach(y=>porAnio[y]=p.fechas.filter(f=>f>=FC&&+f.slice(0,4)===y).length);
    const tot=yrsC.reduce((s,y)=>s+porAnio[y],0);
    return {nombre:n,porAnio,tot,p:pct(tot,desde.length)};
  }).sort((a,b)=>b.tot-a.tot);

  const medio=filas.reduce((s,f)=>s+f.p,0)/filas.length;
  const fieles=filas.filter(f=>f.p>=50).length;

  compTexto.innerHTML=`En la vigilia del <b>${fechaLarga(FC).toLowerCase()}</b> `
    +`los ${firmantes.length} asistentes adquirieron el compromiso de acudir en adelante. `
    +`Desde entonces se han celebrado <b>${desde.length}</b> adoraciones.`;
  compKpis.innerHTML = kpi(firmantes.length,"Se comprometieron")
    + kpi(desde.length,"Adoraciones desde entonces")
    + kpi(fmt(medio)+"%","Asistencia media del grupo")
    + kpi(fieles,"Por encima del 50%")
    + kpi(fmt(filas[0].p)+"%","Mejor marca");

  const colores=yrsC.map(()=>OK);
  new Chart(cComp,{data:{labels:yrsC,datasets:[
    {type:"bar",label:"Adoraciones celebradas",data:yrsC.map(y=>celebradas[y]),
     backgroundColor:"#3d4661",borderRadius:4,yAxisID:"y"},
    {type:"line",label:"% medio de asistencia del grupo",
     data:yrsC.map(y=>+(filas.reduce((s,f)=>s+pct(f.porAnio[y],celebradas[y]),0)/filas.length).toFixed(1)),
     borderColor:OK,backgroundColor:"rgba(110,231,168,.15)",fill:true,tension:.3,
     pointRadius:4,yAxisID:"y1"}]},
    options:{plugins:{title:{display:true,
      text:"Cumplimiento del compromiso, año a año",color:"#e6e8ee"}},
      scales:{y:{beginAtZero:true,position:"left",title:{display:true,text:"adoraciones"}},
        y1:{beginAtZero:true,max:100,position:"right",grid:{drawOnChartArea:false},
            title:{display:true,text:"%"}}},
      onClick:(e,els)=>els.length&&verAnio(yrsC[els[0].index]), onHover:puntero}});

  let h=`<tr><th class="nm"></th>`
    + yrsC.map(y=>`<th data-y="${y}">${y}</th>`).join("")
    + `<th>Total</th></tr>`;
  for(const f of filas){
    h+=`<tr><th class="nm" data-p="${encodeURIComponent(f.nombre)}">${f.nombre}</th>`;
    for(const y of yrsC){
      const v=f.porAnio[y], c=celebradas[y], q=pct(v,c);
      h += v
        ? `<td><div class="p" style="background:rgba(110,231,168,${(.22+.78*q/100).toFixed(2)})"
             title="${v} de ${c} en ${y}">${Math.round(q)}%</div></td>`
        : `<td><div class="p p0" title="0 de ${c} en ${y}">·</div></td>`;
    }
    h+=`<td><div class="p" style="background:rgba(124,156,255,${(.22+.78*f.p/100).toFixed(2)})"
         title="${f.tot} de ${desde.length}">${Math.round(f.p)}%</div></td></tr>`;
  }
  h+=`<tr><th class="nm" style="color:var(--tx2)">Adoraciones</th>`
    + yrsC.map(y=>`<th>${celebradas[y]}</th>`).join("")
    + `<th>${desde.length}</th></tr>`;
  compTabla.innerHTML=h;

  compTabla.onclick = e => {
    const n=e.target.closest("[data-p]"); if(n) return verPersona(decodeURIComponent(n.dataset.p));
    const y=e.target.closest("[data-y]"); if(y) verAnio(+y.dataset.y);
  };
})();

/* ---------- resumen del año ---------- */
const fechaCorta = f => `${+f.slice(8,10)}-${MESES[+f.slice(5,7)-1].toLowerCase()}`;
const fechaES = f => f.split("-").reverse().join("/");
function spanNoche(a){
  const ini=Math.min(...a.turnos.map(t=>minNoche(t.i)));
  const fin=Math.max(...a.turnos.map(t=>minNoche(t.i)+dur(t.i,t.f)*60));
  return (fin-ini)/60;
}

function datosAnio(y){
  const ads=D.adoraciones.filter(a=>+a.fecha.slice(0,4)===y);
  if(!ads.length) return null;
  const g={}; let horas=0, asist=0;
  ads.forEach(a=>{
    asist+=a.personas.length;
    a.turnos.forEach(t=>{
      const h=dur(t.i,t.f), b=banda(t.i);
      t.p.forEach(p=>{
        const x=g[p]=g[p]||{nombre:p,fechas:new Set(),horas:0,bandas:[0,0,0,0,0,0]};
        x.fechas.add(a.fecha); x.horas+=h; x.bandas[b]++; horas+=h;
      });
    });
  });
  const lista=Object.values(g).map(x=>{
    const fechas=[...x.fechas].sort(), favTot=x.bandas.reduce((s,v)=>s+v,0);
    const fav=x.bandas.indexOf(Math.max(...x.bandas));
    return {...x, fechas, n:fechas.length, fav, favN:x.bandas[fav], favTot,
            nuevo:personas[x.nombre].primera.startsWith(y+"-")};
  }).sort((a,b)=>b.n-a.n || b.horas-a.horas || a.nombre.localeCompare(b.nombre,"es"));
  let rank=0;
  lista.forEach((p,i)=>{ if(i===0 || p.n!==lista[i-1].n) rank=i+1; p.rank=rank; });
  return {y, ads, lista, horas, asist, N:ads.length};
}

let chYa=null;
function renderAnio(y){
  const R=datosAnio(y), P=datosAnio(y-1);
  if(!R) return;
  const ult=R.ads[R.ads.length-1].fecha;
  yaTit.textContent=y;
  yaSub.textContent=`${R.N} vigilias · ${R.lista.length} adoradores · última: ${fechaLarga(ult)}`;

  /* KPIs con comparativa */
  const cmp=(cur,prev,f)=>{
    if(prev==null) return `<div class="cmp">sin datos de ${y-1}</div>`;
    const d=cur-prev;
    if(Math.abs(d)<0.05) return `<div class="cmp">= igual que en ${y-1}</div>`;
    const pc = prev ? ` (${d>0?"+":"−"}${Math.round(Math.abs(d)/prev*100)}%)` : "";
    return `<div class="cmp ${d>0?"up":"down"}">${d>0?"▲":"▼"} ${f(Math.abs(d))}${pc} vs ${y-1}</div>`;
  };
  const kc=(v,l,c)=>`<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div>${c}</div>`;
  const nuevos=R.lista.filter(p=>p.nuevo);
  yaKpis.innerHTML =
      kc(R.N,"Vigilias",cmp(R.N,P?.N,fmt))
    + kc(R.lista.length,"Adoradores distintos",cmp(R.lista.length,P?.lista.length,fmt))
    + kc(R.asist,"Asistencias",cmp(R.asist,P?.asist,fmt))
    + kc(fmt(R.asist/R.N),"Media por noche",cmp(R.asist/R.N,P?P.asist/P.N:null,fmt))
    + kc(dur2(R.horas),"Horas de adoración",cmp(R.horas,P?.horas,dur2))
    + kc(nuevos.length,"Debutantes",cmp(nuevos.length,P?P.lista.filter(p=>p.nuevo).length:null,fmt));

  /* gráfico mes a mes frente al año anterior */
  const delMes=(X,m)=>X?X.ads.filter(a=>+a.fecha.slice(5,7)===m):[];
  const suma=x=>x.length?x.reduce((s,a)=>s+a.personas.length,0):null;
  if(chYa) chYa.destroy();
  chYa=new Chart(cYa,{plugins:[numLabel],data:{labels:MESES,datasets:[
    {type:"bar",label:String(y),data:mk.map(m=>suma(delMes(R,m))),borderRadius:6,
     backgroundColor:c=>{
       const {ctx,chartArea}=c.chart; if(!chartArea) return AC;
       const gr=ctx.createLinearGradient(0,chartArea.bottom,0,chartArea.top);
       gr.addColorStop(0,"#5b6fd6"); gr.addColorStop(1,"#6ee7a8"); return gr;}},
    {type:"line",label:String(y-1),data:mk.map(m=>suma(delMes(P,m))),borderColor:"#9aa3b8",
     borderDash:[5,4],pointRadius:3,spanGaps:true,tension:.3}]},
    options:{layout:{padding:{top:18}},
      plugins:{title:{display:true,text:`Asistentes por vigilia · ${y} frente a ${y-1}`,color:"#e6e8ee"}},
      scales:{y:{beginAtZero:true,ticks:{precision:0}}},
      onClick:(e,els)=>{
        if(!els.length) return;
        const x=delMes(els[0].datasetIndex===0?R:P, els[0].index+1);
        if(x.length) verNoche(x[0].fecha);
      }, onHover:puntero}});

  /* tarjetas mes a mes */
  const maxA=Math.max(...R.ads.map(a=>a.personas.length));
  const ultMes=+ult.slice(5,7), esUltimoAnio = y===yrs[yrs.length-1];
  yaMeses.innerHTML = mk.map(m=>{
    const x=delMes(R,m);
    if(!x.length){
      const txt = esUltimoAnio && m>ultMes ? "Pendiente" : "Sin vigilia";
      return `<div class="mcard vacio"><div class="top"></div><div class="body">
        <div class="mes">${MESES_L[m-1]}</div><div class="muted">${txt}</div></div></div>`;
    }
    return x.map(a=>{
      const deb=a.personas.filter(p=>personas[p].primera===a.fecha);
      const badges = (a.personas.length===maxA ? '<span class="badge">🏆 Más concurrida</span>' : '')
        + (deb.length ? `<span class="badge ok" title="${deb.join(", ")}">🌱 ${deb.length} debutante${deb.length>1?"s":""}</span>` : '');
      return `<div class="mcard"><div class="top"></div><div class="body">
          <div class="flex"><div class="mes">${MESES_L[m-1]}</div>
            <div class="cnt">${a.personas.length}<small>asist.</small></div></div>
          <div class="muted">${fechaLarga(a.fecha)}</div>
          <div class="mbar"><i style="width:${(a.personas.length/maxA*100).toFixed(1)}%"></i></div>
          <div>${badges}</div>
          <ul>${a.turnos.map(t=>`<li><b>${t.i}</b>${t.p.join(", ")}</li>`).join("")}</ul>
        </div>
        <div class="acts"><button class="btn2" data-f="${a.fecha}">Ver turnos</button>
          <button class="btn2 xl" data-x="${a.fecha}">⬇ Excel</button></div></div>`;
    }).join("");
  }).join("");

  /* constancia */
  yaCons.innerHTML = R.lista.map(p=>`<div class="cons">
      <div class="rk">${p.rank}</div>
      <div class="nm" data-p="${enc(p.nombre)}">${p.nombre}${p.nuevo?' <span class="badge ok">nuevo</span>':''}</div>
      <div class="dots">${R.ads.map(a=>`<i class="dot${p.fechas.includes(a.fecha)?" on":""}"
        data-f="${a.fecha}" title="${fechaCorta(a.fecha)}"></i>`).join("")}</div>
      <div class="pc"><b>${p.n}/${R.N}</b> <span class="muted">${Math.round(p.n/R.N*100)}%</span></div>
    </div>`).join("");

  /* nuevos y regresos */
  yaNuevos.innerHTML = nuevos.length
    ? nuevos.slice().sort((a,b)=>a.fechas[0].localeCompare(b.fechas[0]))
        .map(p=>`<span class="chip" data-p="${enc(p.nombre)}">${p.nombre} <small>${fechaCorta(p.fechas[0])}</small></span>`).join("")
    : `<span class="muted">Nadie se estrenó en ${y}.</span>`;
  const enPrev = new Set(P ? P.lista.map(p=>p.nombre) : []);
  const regresos = R.lista.filter(p=>!p.nuevo && !enPrev.has(p.nombre));
  yaRegresos.innerHTML = regresos.length
    ? `<div class="muted" style="margin-bottom:8px">Vinieron en ${y} sin haber venido en ${y-1}:</div>`
      + regresos.map(p=>{
          const antes=personas[p.nombre].fechas.filter(f=>f<y+"-").pop();
          return `<span class="chip" data-p="${enc(p.nombre)}">${p.nombre} <small>no venía desde ${antes.slice(0,4)}</small></span>`;
        }).join("")
    : `<span class="muted">Todos los de ${y} ya vinieron en ${y-1} o se estrenaron este año.</span>`;

  /* tarsicios: hijos de adoradores */
  const TS=D.tarsicios;
  const apellido=n=>n.split(" ")[1]||"";
  const tars=R.lista.filter(p=>TS[p.nombre]).sort((a,b)=>
    apellido(a.nombre).localeCompare(apellido(b.nombre),"es") || a.nombre.localeCompare(b.nombre,"es"));
  const deQuien=p=>{ const t=TS[p.nombre]; return t.padre ? `${t.parentesco||"hijo"} de ${t.padre} · ` : ""; };
  yaTars.innerHTML = tars.length
    ? `<div class="muted" style="margin-bottom:8px">Hijos de adoradores que velaron en ${y}:</div>`
      + tars.map(p=>`<span class="chip" data-p="${enc(p.nombre)}">${p.nombre}
          <small>${deQuien(p)}${p.n} ${p.n>1?"vigilias":"vigilia"}</small></span>`).join("")
    : `<span class="muted">Ningún Tarsicio veló en ${y}.</span>`;

  /* turnos predilectos */
  const cuota=p=>p.favN/p.favTot;
  const cand=R.lista.filter(p=>p.n>=2).sort((a,b)=>cuota(b)-cuota(a) || b.n-a.n);
  const fieles=cand.filter(p=>p.n>=3 && cuota(p)>=.75);
  yaFieles.innerHTML = fieles.length
    ? `<div class="muted" style="margin-bottom:8px">Fieles a su franja (≥ 75% de sus turnos del año en la misma hora):</div>`
      + fieles.map(p=>`<span class="chip" data-p="${enc(p.nombre)}">${p.nombre} · <b>${BANDAS[p.fav]}</b>
          <small>${p.favN} de ${p.favTot}</small></span>`).join("")
    : `<span class="muted">Aún no hay vigilias suficientes en ${y} para ver patrones claros.</span>`;
  let h=`<tr><th class="nm"></th>${BANDAS.map(b=>`<th>${b}</th>`).join("")}<th>Predilecto</th><th>Histórico</th></tr>`;
  for(const p of cand){
    const mx=Math.max(...p.bandas), hb=personas[p.nombre].bandas, hTot=hb.reduce((s,v)=>s+v,0);
    const hf=hb.indexOf(Math.max(...hb));
    h+=`<tr><th class="nm" data-p="${enc(p.nombre)}">${p.nombre}</th>`
      + p.bandas.map((v,i)=> v
          ? `<td><div class="b${i===p.fav?" fav":""}" style="background:rgba(240,184,110,${(.2+.8*v/mx).toFixed(2)})"
               title="${v} turno${v>1?"s":""} a las ${BANDAS[i]}">${v}</div></td>`
          : `<td><div class="b b0">·</div></td>`).join("")
      + `<td class="txt"><b style="color:var(--tx)">${BANDAS[p.fav]}</b> · ${Math.round(cuota(p)*100)}%</td>`
      + `<td class="txt">${BANDAS[hf]} · ${Math.round(hb[hf]/hTot*100)}%</td></tr>`;
  }
  yaTurnos.innerHTML = cand.length ? h : "";

  /* curiosidades */
  const masN=R.ads.reduce((m,a)=>a.personas.length>m.personas.length?a:m);
  const menN=R.ads.reduce((m,a)=>a.personas.length<m.personas.length?a:m);
  const larga=R.ads.reduce((m,a)=>spanNoche(a)>spanNoche(m)?a:m);
  let tMax=null;
  R.ads.forEach(a=>a.turnos.forEach(t=>{ if(!tMax || t.p.length>tMax.t.p.length) tMax={a,t}; }));
  const parejas={};
  R.ads.forEach(a=>a.turnos.forEach(t=>{
    const ps=[...new Set(t.p)].sort((x,z)=>x.localeCompare(z,"es"));
    for(let i=0;i<ps.length;i++) for(let j=i+1;j<ps.length;j++){
      const k=ps[i]+"|"+ps[j]; parejas[k]=(parejas[k]||0)+1; }
  }));
  const par=Object.entries(parejas).sort((a,b)=>b[1]-a[1])[0];
  const tAsis=tars.reduce((s,p)=>s+p.n,0);
  const tJuntos=tars.reduce((s,p)=>{ const pa=TS[p.nombre].padre;
    return s+(pa ? p.fechas.filter(f=>porFecha[f].personas.includes(pa)).length : 0); },0);
  const tFam=new Set(tars.map(p=>TS[p.nombre].padre||p.nombre)).size;
  const cu=(ic,t,v,d,f)=>`<div class="cu"${f?` data-f="${f}"`:""}><div class="ic">${ic}</div>
    <div class="t">${t}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
  yaCuri.innerHTML =
      cu("🏆","Noche más concurrida",`${masN.personas.length} asistentes`,fechaLarga(masN.fecha),masN.fecha)
    + cu("👥","Turno más concurrido",`${tMax.t.p.length} personas · ${tMax.t.i}–${tMax.t.f}`,
         `${fechaCorta(tMax.a.fecha)}: ${tMax.t.p.join(", ")}`,tMax.a.fecha)
    + cu("🕯️","Vigilia más larga",dur2(spanNoche(larga)),fechaLarga(larga.fecha),larga.fecha)
    + (par && par[1]>1 ? cu("🤝","Pareja de turno más repetida",par[0].split("|").join(" y "),
         `compartieron turno ${par[1]} veces`) : "")
    + (tars.length ? cu("🕊️","Tarsicios",
         `${tars.length} ${tars.length>1?"hijos":TS[tars[0].nombre].parentesco||"hijo"} de adoradores`,
         `${tAsis} asistencias de ${tFam} ${tFam>1?"familias":"familia"}`
           + (tJuntos===tAsis ? ", todas junto a su padre"
              : tJuntos ? `; ${tJuntos} en la misma noche que su padre` : "")) : "")
    + cu("⏳","Horas ante el Santísimo",dur2(R.horas),`equivalen a ${fmt(R.horas/24)} días seguidos`)
    + cu("🌙","Vigilia más recogida",`${menN.personas.length} asistentes`,fechaLarga(menN.fecha),menN.fecha);
}

/* ---------- exportación a Excel ---------- */
function libXLSX(){
  if(window.XLSX) return window.XLSX;
  alert("No se pudo cargar la librería de Excel. Comprueba la conexión a internet y recarga la página.");
  return null;
}
function hoja(X,aoa,anchos){
  const ws=X.utils.aoa_to_sheet(aoa);
  ws["!cols"]=anchos.map(w=>({wch:w}));
  return ws;
}
const formatoPct=(X,ws,fila0,col,n)=>{
  for(let r=fila0;r<fila0+n;r++){ const c=ws[X.utils.encode_cell({r,c:col})]; if(c) c.z="0%"; }
};

function exportAnio(y){
  const X=libXLSX(); if(!X) return;
  const R=datosAnio(y); if(!R) return;

  const filas=R.lista.map(p=>[p.rank, p.nombre, p.n, R.N, p.n/R.N, dur2(p.horas),
    Math.round(p.horas*100)/100, fechaES(p.fechas[0]), fechaES(p.fechas[p.fechas.length-1]),
    p.nuevo?"Sí":"", `${BANDAS[p.fav]} (${p.favN} de ${p.favTot})`]);
  const ws1=hoja(X,[
    [`Adoración Nocturna · San Francisco Javier — Año ${y}`],
    [`${R.N} vigilias · ${R.lista.length} adoradores · ${R.asist} asistencias · ${dur2(R.horas)} de adoración`],
    [],
    ["Puesto","Persona","Vigilias asistidas","Vigilias celebradas","% asistencia","Horas",
     "Horas (decimal)","Primera del año","Última del año","Nuevo este año","Turno predilecto"],
    ...filas],[7,30,10,10,11,14,10,12,12,10,18]);
  formatoPct(X,ws1,4,4,filas.length);

  const cab=["Persona",...R.ads.map(a=>fechaCorta(a.fecha)),"Total","%"];
  const cuad=R.lista.map(p=>[p.nombre,...R.ads.map(a=>p.fechas.includes(a.fecha)?"X":""),p.n,p.n/R.N]);
  const ws2=hoja(X,[cab,...cuad,[],
    ["Asistentes",...R.ads.map(a=>a.personas.length),R.asist,""]],
    [30,...R.ads.map(()=>8),7,7]);
  formatoPct(X,ws2,1,cab.length-1,cuad.length);

  const wb=X.utils.book_new();
  X.utils.book_append_sheet(wb,ws1,"Resumen");
  X.utils.book_append_sheet(wb,ws2,"Cuadrante");
  X.writeFile(wb,`adoradores_${y}.xlsx`);
}

function exportNoche(f){
  const X=libXLSX(); if(!X) return;
  const a=porFecha[f]; if(!a) return;
  let hp=0; a.turnos.forEach(t=>hp+=dur(t.i,t.f)*t.p.length);

  const filas=[];
  a.turnos.forEach(t=>t.p.forEach(p=>filas.push([t.i,t.f,dur2(dur(t.i,t.f)),p])));
  const ws1=hoja(X,[
    ["Adoración Nocturna · San Francisco Javier"],
    [fechaLarga(f)],
    [`${a.personas.length} asistentes · ${a.turnos.length} turnos · ${dur2(spanNoche(a))} de vela · ${dur2(hp)} horas-persona`],
    [],
    ["Inicio","Fin","Duración","Persona"],
    ...filas],[9,9,12,32]);

  const porP={};
  a.turnos.forEach(t=>t.p.forEach(p=>{
    const x=porP[p]=porP[p]||{t:[],h:0}; x.t.push(`${t.i} – ${t.f}`); x.h+=dur(t.i,t.f); }));
  const lst=Object.keys(porP).sort((x,z)=>x.localeCompare(z,"es"))
    .map(p=>[p, porP[p].t.join(" · "), dur2(porP[p].h), personas[p].primera===f?"Sí":""]);
  const ws2=hoja(X,[["Persona","Turno(s)","Tiempo","Primera vez"],...lst],[32,30,12,12]);

  const wb=X.utils.book_new();
  X.utils.book_append_sheet(wb,ws1,"Turnos");
  X.utils.book_append_sheet(wb,ws2,"Asistentes");
  X.writeFile(wb,`adoracion_${f}.xlsx`);
}

/* ---------- exportación a PDF ---------- */
/* elementos que nunca se parten entre dos páginas */
const ATOMOS=".hero,.kpi,h2,canvas,.mcard,.cons,.cu,.chip,tr,p,.muted";
/* ancho fijo de maquetación: el PDF sale igual desde el móvil que desde el ordenador */
const PDF_ANCHO=1000;
async function exportPDF(y){
  if(!window.jspdf || !window.html2canvas){
    alert("No se pudo cargar el generador de PDF. Comprueba la conexión a internet y recarga la página.");
    return;
  }
  const txt=yaPdf.textContent, scroll=window.scrollY;
  yaPdf.disabled=true; yaPdf.textContent="Generando PDF…";
  window.scrollTo(0,0);
  try{
    const bg=getComputedStyle(document.documentElement).getPropertyValue("--bg").trim() || "#0f1117";
    const pdf=new window.jspdf.jsPDF({unit:"mm",format:"a4"});
    const PW=210, PH=297, M=10, PIE=9, GAP=5, LIM=PH-PIE, k=(PW-2*M)/PDF_ANCHO;
    const fondo=()=>{ pdf.setFillColor(bg); pdf.rect(0,0,PW,PH,"F"); };
    let yy=M;
    const nueva=()=>{ pdf.addPage(); fondo(); yy=M; };
    fondo();
    for(const s of tAnio.querySelectorAll(":scope > .sec")){
      let H=0, at=[];
      const cv=await window.html2canvas(s,{scale:2,backgroundColor:bg,logging:false,windowWidth:PDF_ANCHO+80,
        onclone:(d,el)=>{
          d.body.classList.add("pdf");
          el.style.width=PDF_ANCHO+"px";
          el.querySelectorAll("canvas").forEach(c=>Object.assign(c.style,{width:"100%",height:"auto",maxHeight:"none"}));
          const r=el.getBoundingClientRect(); H=r.height;
          at=[...el.querySelectorAll(ATOMOS)].map(e=>{ const b=e.getBoundingClientRect();
            return [b.top-r.top, b.bottom-r.top]; }).filter(([t,b])=>b>t);
        }});
      const sx=cv.width/PDF_ANCHO;
      const cortes=[...new Set(at.map(([t])=>t))]
        .filter(c=>c>0 && !at.some(([t,b])=>t<c-0.5 && b>c+0.5)).sort((a,b)=>a-b);
      const poner=(o,h)=>{
        const c=document.createElement("canvas");
        c.width=cv.width; c.height=Math.max(1,Math.round(h*sx));
        c.getContext("2d").drawImage(cv,0,Math.round(o*sx),c.width,c.height,0,0,c.width,c.height);
        pdf.addImage(c.toDataURL("image/jpeg",0.92),"JPEG",M,yy,PDF_ANCHO*k,h*k);
      };
      let off=0;
      while(H-off>0.5){
        const libre=(LIM-yy)/k, resto=H-off;
        if(resto<=libre){ poner(off,resto); yy+=resto*k+GAP; break; }
        if(!off && H*k<(LIM-M)*.45){ nueva(); continue; }
        /* el título de sección no se queda solo al pie de la página */
        const c=cortes.filter(v=>v>off+(off?40:140) && v-off<=libre).pop();
        if(c!==undefined){ poner(off,c-off); off=c; }
        else if(yy<=M){ poner(off,libre); off+=libre; }
        nueva();
      }
    }
    const n=pdf.getNumberOfPages();
    for(let i=1;i<=n;i++){
      pdf.setPage(i); pdf.setFontSize(8); pdf.setTextColor(150,155,170);
      pdf.text(`Adoración Nocturna · San Francisco Javier · Resumen ${y}`,M,PH-4);
      pdf.text(`${i} / ${n}`,PW-M,PH-4,{align:"right"});
    }
    pdf.save(`Adoracion_Nocturna_${y}.pdf`);
  }catch(err){
    console.error(err);
    alert("No se pudo generar el PDF: "+err.message);
  }finally{
    window.scrollTo(0,scroll);
    yaPdf.disabled=false; yaPdf.textContent=txt;
  }
}

yaSel.innerHTML=[...yrs].reverse()
  .map(y=>`<option value="${y}">${y} · ${adsAnio[y]} vigilias</option>`).join("");
yaSel.onchange=()=>renderAnio(+yaSel.value);
yaXls.onclick=()=>exportAnio(+yaSel.value);
yaPdf.onclick=()=>exportPDF(+yaSel.value);
nXls.onclick=()=>{ if(nocheActual) exportNoche(nocheActual); };
tAnio.addEventListener("click",e=>{
  const x=e.target.closest("[data-x]"); if(x) return exportNoche(x.dataset.x);
  const f=e.target.closest("[data-f]"); if(f) return verNoche(f.dataset.f);
  const p=e.target.closest("[data-p]"); if(p) verPersona(decodeURIComponent(p.dataset.p));
});
renderAnio(yrs[yrs.length-1]);

/* ---------- pestañas ---------- */
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => activar(b.dataset.t));
activar("tAnio");
})();
</script>
</body>
</html>
"""

with open("estadisticas.html", "w", encoding="utf-8") as f:
    f.write(HTML.replace("__DATA__", payload))

# turnos_verificacion.txt: copia legible del JSON (nombres tal cual, sin alias)
with open("turnos_verificacion.txt", "w", encoding="utf-8") as f:
    for r in DATOS:
        f.write(f"{'=' * 60}\n")
        f.write(f"FECHA ADORACIÓN: {r['fecha']}\n")
        f.write(f"Asistentes ({len(r['todas_personas'])}): {', '.join(r['todas_personas'])}\n")
        f.write("Turnos:\n")
        for t in r["turnos"]:
            f.write(f"  {t['hora_inicio']} - {t['hora_fin']}: {', '.join(t['personas'])}\n")
        f.write("\n")

# ---------- reparto.html: catálogo de adoradores para autocompletar ----------
veces, ultima = {}, {}
for a in adoraciones:
    for p in a["personas"]:
        veces[p] = veces.get(p, 0) + 1
        ultima[p] = a["fecha"]
for hijo in TARSICIOS:
    veces.setdefault(hijo, 0)
    ultima.setdefault(hijo, "")
ALIAS_VALIDOS = {
    k: v for k, v in ALIAS.items()
    if isinstance(v, str) and v in veces and k != v and k[:1].isupper()
}
payload_reparto = json.dumps(
    {"personas": [{"n": p, "v": veces[p], "u": ultima[p]} for p in sorted(veces)],
     "alias": ALIAS_VALIDOS, "tarsicios": TARSICIOS},
    ensure_ascii=False,
    separators=(",", ":"),
)
with open("reparto_plantilla.html", encoding="utf-8") as f:
    plantilla = f.read()
with open("reparto.html", "w", encoding="utf-8") as f:
    f.write(plantilla.replace("__DATA__", payload_reparto))

print(f"estadisticas.html y reparto.html generados")
print(f"  {len(adoraciones)} adoraciones")
print(f"  {len({p for a in adoraciones for p in a['personas']})} personas distintas")
print(f"  {len(PROVISIONALES)} nombres provisionales (REVISAR)")
todos = {p for a in adoraciones for p in a["personas"]}
print(f"  {len(TARSICIOS)} Tarsicios")
for hijo, t in TARSICIOS.items():
    if hijo not in todos:
        print(f"  (Tarsicio aún sin vigilias: {hijo})")
    if t.get("padre") and t["padre"] not in todos:
        print(f"  AVISO tarsicios.json: el padre '{t['padre']}' no aparece en los turnos")
# "Juan Pollicino" es el tío sacerdote; desde 2022 con Javier esa noche podría ser su hijo
for a in adoraciones:
    if a["fecha"] >= "2022" and {"Juan Pollicino", "Javier Pollicino"} <= set(a["personas"]):
        print(f"  AVISO {a['fecha']}: 'Juan Pollicino' con Javier esa noche: ¿es Juan Pollicino Cabrerizo?")
