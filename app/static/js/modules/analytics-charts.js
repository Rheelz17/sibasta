import { escapeHtml as esc, formatWeight } from "./data-state.js";

export const emptyChart = '<div class="empty-chart">Belum ada setoran pada periode ini.</div>';
export const number = value => Number(value).toLocaleString("id-ID", { maximumFractionDigits: 2 });
export const color = value => /^#[0-9a-f]{6}$/i.test(value) ? value : "#17684a";

function grid(width, height, max, left, bottom, steps) {
    return Array.from({ length: steps + 1 }, (_, i) => {
        const value = max * i / steps;
        const y = height - bottom - (height - bottom - 18) * i / steps;
        return `<line x1="${left}" x2="${width - 22}" y1="${y}" y2="${y}" stroke="#e3e8e2"/>
            <text x="${left - 8}" y="${y + 4}" text-anchor="end">${number(value)}</text>`;
    }).join("");
}

function control(key, selected, label) {
    return `data-select="${esc(key)}" role="button" tabindex="0" aria-pressed="${String(key) === String(selected)}" aria-label="${esc(label)}"`;
}

export function lineChart(points, { selected, compact = false, stroke = "#19734d" } = {}) {
    if (!points.length) return emptyChart;
    const width = compact ? 360 : 680, height = compact ? 120 : 230;
    const left = 48, bottom = 32, base = height - bottom;
    const max = Math.ceil(points.reduce((m, p) => Math.max(m, p.total_berat_kg), 1) * 1.1);
    const step = Math.ceil(points.length / (compact ? 4 : 7));
    const coords = points.map((p, i) => ({
        x: left + (width - left - 26) * (points.length === 1 ? 0.5 : i / (points.length - 1)),
        y: base - (base - 18) * p.total_berat_kg / max
    }));
    const path = coords.map(({x, y}, i) => `${i ? "L" : "M"} ${x} ${y}`).join(" ");
    const marks = points.map((p, i) => {
        const {x, y} = coords[i];
        const label = `${p.label}, ${formatWeight(p.total_berat_kg)}`;
        const attr = selected === undefined ? "" : control(p.period_start, selected, label);
        const shortLabel = p.label.split(" ").length === 3 ? p.label.slice(0, -5) : p.label;
        const tick = i % step === 0 ? `<text x="${x}" y="${height - 8}" text-anchor="middle">${esc(shortLabel)}</text>` : "";
        return `${tick}<g ${attr}><title>${esc(label)}</title><circle cx="${x}" cy="${y}" r="10" fill="transparent"/>
            <circle cx="${x}" cy="${y}" r="${p.period_start === selected ? 6 : 4}" fill="${color(stroke)}" stroke="white" stroke-width="2"/></g>`;
    }).join("");
    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="${selected === undefined ? "img" : "group"}" aria-label="Berat setoran per periode dalam kilogram">
        ${grid(width,height,max,left,bottom,compact ? 2 : 4)}
        <path d="${path} L ${coords.at(-1).x} ${base} L ${coords[0].x} ${base} Z" fill="${color(stroke)}" opacity=".09"/>
        <path d="${path}" fill="none" stroke="${color(stroke)}" stroke-width="3" stroke-linejoin="round"/>${marks}</svg>`;
}

export function barChart(rows, selected, horizontal, unit) {
    if (!rows.length) return emptyChart;
    const max = Math.max(1, rows[0].value);
    if (horizontal) {
        return rows.map(c => `<button class="category-bar" type="button" ${control(c.kategori_id, selected, c.nama)}>
            <span>${esc(c.nama)}</span><span class="comp-track"><span class="comp-fill" style="width:${100*c.value/max}%;background:${color(c.warna)}"></span></span>
            <strong>${number(c.value)} ${unit}</strong></button>`).join("");
    }
    const width = Math.max(600, rows.length * 80 + 70), height = 220, bottom = 38, left = 52;
    const scale = Math.ceil(max * 1.15), step = (width - left - 22) / rows.length;
    const bars = rows.map((c,i) => {
        const h = (height - bottom - 18) * c.value / scale;
        const x = left + step * (i + 0.5), y = height - bottom - h;
        const title = `${c.nama}, ${number(c.value)} ${unit}`;
        return `<g ${control(c.kategori_id, selected, title)}><title>${esc(title)}</title>
            <rect x="${x - 22}" y="${y}" width="44" height="${h}" rx="5" fill="${color(c.warna)}" opacity="${selected === c.kategori_id ? 1 : 0.65}"/>
            <text x="${x}" y="${y - 5}" text-anchor="middle">${number(c.value)}</text>
            <text x="${x}" y="${height - 12}" text-anchor="middle">${esc(c.nama)}</text></g>`;
    }).join("");
    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="group" aria-label="Komposisi sampah dalam ${unit}">${grid(width,height,scale,left,bottom,4)}${bars}</svg>`;
}

export function table(headers, rows) {
    if (!rows.length) return emptyChart;
    return `<div class="table-wrap"><table><thead><tr>${headers.map(h => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map(row => `<tr>${row.map(v => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
