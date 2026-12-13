import { escapeHtml as esc } from "./data-state.js";

export const emptyChart = '<div class="empty-chart">Belum ada setoran pada periode ini.</div>';
export const number = value => Number(value).toLocaleString("id-ID", { maximumFractionDigits: 2 });
export const color = value => /^#[0-9a-f]{6}$/i.test(value) ? value : "#17684a";

const safeColor = color;
const num = (value, digits) => Number(value).toLocaleString("id-ID", {maximumFractionDigits: digits});

function pointKey(key) {
    return `data-pt-key="${esc(key)}"`;
}

function barKey(key) {
    return `class="bar-clickable" data-bar-key="${esc(key)}"`;
}

function axisLabels(xTitle, yTitle) {
    return xTitle && yTitle ? `<div class="chart-axis-labels">
        <span>Sumbu X · ${esc(xTitle)}</span><span>Sumbu Y · ${esc(yTitle)}</span>
        </div>` : "";
}

function svgLineChart(data,{xTitle="Minggu",W=680,H=230,color='#19734d',target=null,clickable=false,selectedKey=null,compact=false}={}){
  if(!data.length)return '<div class="empty-chart">Belum ada data untuk ditampilkan.</div>';
  const L=compact?40:64,R=compact?19:26,T=compact?13:17,B=compact?30:51,iw=W-L-R,ih=H-T-B;
  const max=Math.max(1,data.reduce((m, d) => Math.max(m, d.value), 0),target||0)*1.12;
  const x=i=>L+(data.length===1?iw/2:i*iw/(data.length-1));
  const y=v=>T+ih-(v/max)*ih;
  let grid='';
  const steps = compact ? 2 : 4;
  for(let i=0;i<=steps;i++){
    const val=max*i/steps,yy=y(val);
    grid+=`<line x1="${L}" y1="${yy}" x2="${W-R}" y2="${yy}" stroke="#edf1ee"/><text x="${L-7}" y="${yy+3}" text-anchor="end" font-size="${compact?9:10}" fill="#8a978f">${num(val,0)}</text>`;
  }
  let path=data.map((d,i)=>`${i?'L':'M'} ${x(i)} ${y(d.value)}`).join(' ');
  let area=`${path} L ${x(data.length-1)} ${T+ih} L ${x(0)} ${T+ih} Z`;
  let pts=data.map((d,i)=>{
    const k = d.key || d.label;
    const isSel = clickable && selectedKey && k === selectedKey;
    const r = isSel ? 6 : (compact ? 3.2 : 4.2);
    const fill = isSel ? '#102c21' : color;
    const cls = clickable ? 'pt-clickable' : '';
    const attr = clickable ? pointKey(k) : '';
    return `<circle class="${cls}" ${attr} cx="${x(i)}" cy="${y(d.value)}" r="${r}" fill="${fill}" stroke="white" stroke-width="2"><title>${esc(d.label)}: ${num(d.value,1)} kg${clickable?' (klik untuk rincian)':''}</title></circle>`;
  }).join('');
  const stride = Math.max(1, Math.ceil(data.length / (compact ? 4 : 7)));
  let labels=data.map((d,i)=>i % stride === 0 ?`<text x="${x(i)}" y="${H-(compact?16:28)}" text-anchor="middle" font-size="${compact?8.5:10}" fill="#77847c">${esc(d.short||d.label)}</text>` : "").join("");
  let tgt=target!==null?`<line x1="${L}" y1="${y(target)}" x2="${W-R}" y2="${y(target)}" stroke="#d69b35" stroke-width="1.6" stroke-dasharray="5 4"/><text x="${W-R}" y="${y(target)-6}" text-anchor="end" font-size="10" fill="#a8781f">Target ${num(target,0)} kg</text>`:'';
  return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Grafik garis berat setoran per ${esc(xTitle.toLowerCase())}">
      <text class="chart-axis-title" x="${L + iw / 2}" y="${H-5}" text-anchor="middle" font-size="${compact?8:11}">${esc(xTitle)}</text>
      <text class="chart-axis-title" transform="translate(${compact?8:14} ${T+ih/2}) rotate(-90)" text-anchor="middle" font-size="${compact?8:11}">${compact?"Berat (kg)":"Berat setoran (kg)"}</text>${grid}${tgt}<path d="${area}" fill="${color}" opacity=".09"/><path d="${path}" fill="none" stroke="${color}" stroke-width="${compact?2.2:3}" stroke-linecap="round" stroke-linejoin="round"/>${pts}${labels}</svg>${axisLabels(xTitle, "Berat setoran (kg)")}`;
}

export function svgBarChart(data,{color='#348bca',horizontal=false,target=null,clickable=false,selectedKey=null,unit='',integerTicks=false,description='Grafik batang',xTitle='',yTitle=''}={}){
  if(!data.length)return '<div class="empty-chart">Belum ada data untuk ditampilkan.</div>';
  const hasX = !horizontal && !!xTitle;
  const hasY = !horizontal && !!yTitle;
  const W=680,H=horizontal?Math.max(140, data.length * 26 + 48):230+(hasX?18:0),L=horizontal?158:(hasY?64:45),R=18,T=14,B=horizontal?31:(hasX?58:40),iw=W-L-R,ih=H-T-B;
  const peak = Math.max(1, data.reduce((m, d) => Math.max(m, d.value), 0), target || 0);
  const steps = integerTicks ? Math.min(peak, 4) : 4;
  const max = integerTicks ? Math.ceil(peak / steps) * steps : peak * 1.16;
  let out='';
  if(horizontal){
    const rowH=ih/data.length;
    out+=`<text class="chart-axis-title" x="${L-10}" y="11" text-anchor="end" font-size="11">Kategori</text>
      <text class="chart-axis-title" x="${L+iw/2}" y="${H-6}" text-anchor="middle" font-size="11">${esc(xTitle || unit)}</text>`;
    data.forEach((d,i)=>{
      const k = d.key || d.label;
      const isSel = clickable && selectedKey && k === selectedKey;
      const op = clickable && selectedKey && !isSel ? '0.62' : '1';
      const yy=T+i*rowH+rowH*.2,bh=rowH*.55,bw=d.value/max*iw;
      const gAttr = clickable ? barKey(k) : '';
      const stroke = isSel ? 'stroke="#102c21" stroke-width="1.8"' : '';
      out+=`<g ${gAttr} opacity="${op}"><title>${esc(d.label)} · ${num(d.value,2)} ${esc(unit)}</title><text x="${L-10}" y="${yy+bh*.72}" text-anchor="end" font-size="11" font-weight="${isSel?'700':'500'}" fill="${isSel?'#102c21':'#65736a'}">${esc(d.label.length > 22 ? d.label.slice(0, 21) + "…" : d.label)}</text><rect x="${L}" y="${yy}" width="${iw}" height="${bh}" rx="5" fill="#f0f4f1"/><rect x="${L}" y="${yy}" width="${bw}" height="${bh}" rx="5" fill="${safeColor(d.color || color)}" ${stroke}/><text x="${Math.min(L+bw+7,W-R)}" y="${yy+bh*.72}" font-size="10" font-weight="700" fill="#46564b">${num(d.value,d.value%1?1:0)}</text></g>`;
    });
  }else{
    const n=data.length,step=iw/n,bw=Math.min(48,step*.56),stride=Math.max(1,Math.ceil(n/8));
    for(let i=0;i<=steps;i++){
      const v=max*i/steps,yy=T+ih-v/max*ih;
      out+=`<line x1="${L}" y1="${yy}" x2="${W-R}" y2="${yy}" stroke="#edf1ee"/><text x="${L-8}" y="${yy+3}" text-anchor="end" font-size="10" fill="#8a978f">${num(v, max < 5 ? 1 : 0)}</text>`;
    }
    if(target!==null){
      const ty=T+ih-(target/max)*ih;
      out+=`<line x1="${L}" y1="${ty}" x2="${W-R}" y2="${ty}" stroke="#d69b35" stroke-width="1.6" stroke-dasharray="5 4"/>`;
    }
    data.forEach((d,i)=>{
      const k = d.key || d.label;
      const isSel = clickable && selectedKey && k === selectedKey;
      const op = clickable && selectedKey && !isSel ? '0.62' : '1';
      const bh=d.value/max*ih,xx=L+i*step+(step-bw)/2,yy=T+ih-bh;
      const gAttr = clickable ? barKey(k) : '';
      const stroke = isSel ? 'stroke="#102c21" stroke-width="2"' : '';
      const colorFill = safeColor(d.color || color);
      out += `<g ${gAttr} opacity="${op}"><title>${esc(d.label)} · ${num(d.value,2)} ${esc(unit)}</title>
        <rect x="${xx}" y="${yy}" width="${bw}" height="${bh}" rx="6" fill="${colorFill}" ${stroke}/>
        ${n <= 10 ? `<text x="${xx+bw/2}" y="${Math.max(T+10,yy-6)}" text-anchor="middle" font-size="10" fill="#34443a">${num(d.value,2)}</text>` : ""}
        ${i % stride === 0 ? `<text x="${xx+bw/2}" y="${hasX ? H-30 : H-13}" text-anchor="middle" font-size="10" fill="#77847c">${esc(d.short||d.label)}</text>` : ""}
        </g>`;
    });
    if(hasY){
      out+=`<text class="chart-axis-title" transform="translate(16 ${T + ih / 2}) rotate(-90)" text-anchor="middle" font-size="11" font-weight="650" fill="#5c6b63">${esc(yTitle)}</text>`;
    }
    if(hasX){
      out+=`<text class="chart-axis-title" x="${L + iw / 2}" y="${H - 10}" text-anchor="middle" font-size="11" font-weight="650" fill="#5c6b63">${esc(xTitle)}</text>`;
    }
  }
  return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(description)}">${out}</svg>${axisLabels(xTitle, horizontal ? "Kategori" : yTitle)}`;
}

function axisShortLabel(label) {
    const match = String(label).match(/^(\d{1,2})\s+([A-Za-z]+)/);
    if (match) return `${Number(match[1])} ${match[2]}`;
    return String(label);
}

export function lineChart(points, { selected, compact = false, stroke = "#19734d", granularity = "week" } = {}) {
    const series = points.map(p => ({
        key: p.period_start, label: p.label, short: axisShortLabel(p.label), value: p.total_berat_kg
    }));
    return svgLineChart(series, {
        xTitle: granularity === "month" ? "Bulan" : "Minggu", W: compact ? 340 : 680, H: compact ? 115 : 230, compact, color: color(stroke),
        clickable: selected != null, selectedKey: selected
    });
}

export function barChart(rows, selected, horizontal, unit) {
    return svgBarChart(rows.map(row => ({
        key: row.kategori_id, label: row.nama, value: row.value, color: row.warna
    })), {horizontal, clickable: true, selectedKey: selected, unit, description: "Komposisi sampah dalam " + unit,
        xTitle: horizontal ? `Jumlah (${unit})` : "Kategori",
        yTitle: `Jumlah (${unit})`});
}

export function table(headers, rows) {
    if (!rows.length) return emptyChart;
    return `<div class="table-wrap"><table><thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(row => `<tr>${row.map(v => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
