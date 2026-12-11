import { getAnalytics } from "../api.js";
import { $, escapeHtml as esc, formatInteger, formatWeight as kg, formatPrice as rp } from "./data-state.js";
import { lineChart, barChart, table, emptyChart, number, color } from "./analytics-charts.js";

const metric = (label, value, note = "") => `<div class="metric"><div class="metric-label">${label}</div>
    <div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;
const percent = value => `${number(value)}%`;
const change = (first, last) => first ? (last - first) * 100 / first : null;
const signed = value => value == null ? "—" : `${value > 0 ? "+" : ""}${percent(value)}`;
const sum = (rows, field) => rows.reduce((total, row) => total + row[field], 0);
const units = {weight: "kg", count: "rincian", units: "unit"};
const state = { page: "", granularity: "week", compositionMetric: "weight",
    period: null, category: null, compositionCategory: null, data: null };
let revision = 0;

function kpi(label, value, foot, icon) {
    return `<div class="card kpi"><div class="kpi-top"><span class="kpi-label">${label}</span>
        <svg class="i kpi-icon" aria-hidden="true"><use href="#i-${icon}"/></svg></div>
        <div class="kpi-value">${value}</div><div class="kpi-foot">${foot}</div></div>`;
}

function renderTarget(weeks) {
    const input = $("dashTarget");
    if (!weeks.length || !input.checkValidity() || !input.value) {
        $("dashboardTarget").textContent = weeks.length ? "Masukkan target mingguan yang valid." : "Belum ada minggu dengan setoran.";
        return;
    }
    const target = input.valueAsNumber;
    const hit = weeks.filter(p => p.total_berat_kg >= target).length;
    const rate = hit * 100 / weeks.length;
    $("dashboardTarget").innerHTML = `
        <div style="display:flex;align-items:center;gap:14px">
            <div style="font-size:30px;font-weight:800;color:var(--green);letter-spacing:-1px">${percent(rate)}</div>
            <div>
                <div style="font-size:12px;font-weight:700">${hit} dari ${weeks.length} minggu mencapai target</div>
                <div class="small muted">${weeks.length - hit} minggu belum mencapai target</div>
            </div>
        </div>
        <div class="comp-track" style="height:10px;margin-top:13px"><div class="comp-fill" style="width:${rate}%;background:var(--green)"></div></div>
        <div class="small muted" style="margin-top:8px">Target acuan: ${kg(target)} per minggu, Rata-rata mingguan: ${kg(sum(weeks, "total_berat_kg") / weeks.length)}.</div>`;
}

function renderDashboard(d) {
    const weeks = d.mingguan, series = state.granularity === "week" ? weeks : d.bulanan;
    $("dashboardKpis").innerHTML = [
        kpi("Total berat sampah", kg(d.total_berat_kg), `${d.jumlah_transaksi} transaksi`, "scale"),
        kpi("Nilai setoran", rp(d.estimasi_nilai_kotor), `${kg(d.berat_dengan_harga)} dengan harga tercatat`, "list"),
        kpi("Nasabah menyetor", number(d.nasabah_aktif), `${d.nasabah_terdaftar_aktif} nasabah terdaftar aktif`, "users"),
        kpi("Modal tersedia", rp(d.modal_tersedia), {
            habis: "Kas habis, setoran baru tidak bisa dicatat",
            menipis: "Sisa kas menipis, di bawah 20 persen",
            aman: "Sisa kas untuk membayar setoran",
        }[d.status_modal] || "Sisa kas untuk membayar setoran", "doc"),
    ].join("");
    const point = series.find(p => p.period_start === state.period) || series.at(-1);
    state.period = point?.period_start;
    $("dashboardTrend").innerHTML = lineChart(series, {selected: state.period});
    const dominant = point && d.kategori.reduce((best, c) =>
        (point.berat_kategori[c.kategori_id] || 0) > (point.berat_kategori[best?.kategori_id] || 0) ? c : best, null);
    $("dashboardPeriodDetail").innerHTML = point ? `
        <div class="period-strip">
            <div><span class="pill pill-green" style="margin-right:6px">Detail ${state.granularity === "month" ? "Bulan" : "Minggu"}</span><strong>${esc(point.label)}</strong></div>
            <div class="period-strip-metrics">
                <span>Berat: <strong>${kg(point.total_berat_kg)}</strong></span>
                <span>Transaksi: <strong>${formatInteger(point.jumlah_transaksi)}</strong></span>
                <span>Nasabah: <strong>${point.nasabah_aktif ? formatInteger(point.nasabah_aktif) : "-"}</strong></span>
                <span>Dominan: <strong>${dominant ? esc(dominant.nama) : "-"}</strong></span>
            </div>
        </div>` : "";
    renderTarget(weeks);

    const mode = $("dashCompMode").value;
    const categories = d.kategori.map(c => ({...c, value: mode === "weight" ? c.total_berat_kg : c.jumlah_detail}))
        .sort((a,b) => b.value-a.value);
    const c = categories.find(row => row.kategori_id === state.category) || categories[0];
    state.category = c?.kategori_id;
    $("dashboardCompChart").innerHTML = barChart(categories, state.category, false, units[mode]);
    $("dashboardDrilldown").innerHTML = c ? `
        <div>
            <div class="drilldown-head">
                <span class="pill pill-green">Rincian kategori</span>
                <span class="small muted">Klik batang lain untuk ganti</span>
            </div>
            <div class="drilldown-cat" style="color:${color(c.warna)}">${esc(c.nama)}</div>
            <div class="drilldown-sub">Kontribusi <strong>${percent(c.share_percent)}</strong> dari total berat seluruh sampah</div>
            <div class="drilldown-stats">
                <div class="dd-row"><span>Total berat terkumpul</span><strong>${kg(c.total_berat_kg)}</strong></div>
                <div class="dd-row"><span>Frekuensi setoran</span><strong>${formatInteger(c.jumlah_detail)} rincian (${formatInteger(c.jumlah_transaksi)} transaksi)</strong></div>
                <div class="dd-row"><span>Estimasi nilai ekonomi</span><strong style="color:var(--green)">${rp(c.estimasi_nilai_kotor)}</strong></div>
            </div>
        </div>
        <div class="dd-mini-wrap">
            <div class="dd-mini-title"><span>Tren mingguan ${esc(c.nama)}</span><span>kg / minggu</span></div>
            ${lineChart(weeks.map(p => ({...p, total_berat_kg: p.berat_kategori[c.kategori_id] || 0})), {compact: true, stroke: c.warna})}
        </div>` : '<div class="empty-state">Belum ada data kategori untuk ditampilkan.</div>';

    const insights = [];
    if (d.kategori_dominan && d.kategori[0]) {
        insights.push(`<strong>${esc(d.kategori_dominan)}</strong> menjadi kategori dengan kontribusi berat terbesar (${percent(d.kategori[0].share_percent)}).`);
    }
    if (weeks.length) {
        insights.push(`Rata-rata pengumpulan sebesar <strong>${kg(d.total_berat_kg / weeks.length)}</strong> per minggu pada periode terpilih.`);
        if (weeks.length > 1) {
            const delta = change(weeks[0].total_berat_kg, weeks.at(-1).total_berat_kg);
            insights.push(`Berat pada periode terakhir ${delta >= 0 ? "lebih tinggi" : "lebih rendah"} <strong>${percent(Math.abs(delta || 0))}</strong> dibanding periode pertama dalam rentang yang dipilih.`);
        }
    }
    if (d.estimasi_nilai_kotor != null) {
        insights.push(`Estimasi nilai kotor berdasarkan harga yang tercatat: <strong>${rp(d.estimasi_nilai_kotor)}</strong>. Ini bukan laba atau pendapatan aktual.`);
    }
    $("dashboardInsights").innerHTML = insights.map(i => `<div class="callout">${i}</div>`).join("") || '<div class="empty-state">Belum cukup data untuk membuat ringkasan.</div>';
    $("dashboardTop").innerHTML = d.penyetor_terbanyak.map((p,i) =>
        `<div class="rank"><span class="rank-no">${i+1}</span><div class="rank-body"><div class="rank-top">
        <span>${esc(p.nama)}</span><strong>${kg(p.berat_kg)}</strong></div><div class="comp-track">
        <div class="comp-fill" style="width:${p.berat_kg*100/d.penyetor_terbanyak[0].berat_kg}%;background:var(--green)"></div></div></div></div>`).join("") || '<div class="empty-state">Belum ada setoran pada periode ini.</div>';
}

function renderComposition(rows) {
    $("compositionMode").querySelector('[data-mode="units"]').hidden =
        state.compositionMetric !== "units" && !rows.some(c => c.jumlah_unit > 0);
    const unit = units[state.compositionMetric];
    const c = rows.find(row => row.kategori_id === state.compositionCategory) || rows[0];
    state.compositionCategory = c?.kategori_id;
    $("compositionBars").innerHTML = barChart(rows, state.compositionCategory, true, unit);
    $("compositionMetrics").innerHTML = metric("Total kategori", rows.length) +
        metric("Ukuran total", `${number(sum(rows,"value"))} ${unit}`);
    $("compositionInsight").innerHTML = c ? `<strong>${esc(c.nama)}</strong> menyumbang ${percent(c.share_percent)}
        dari total (${kg(c.total_berat_kg)}, ${c.jumlah_detail} rincian).` : "Belum ada data kategori.";
    const weight = sum(rows, "total_berat_kg"), count = sum(rows, "jumlah_detail");
    const byUnits = state.compositionMetric === "units";
    const headers = ["Kategori","Total berat","Jumlah rincian","Kontribusi berat","Kontribusi frekuensi"];
    if (byUnits) headers.push("Jumlah unit", "Kontribusi unit");
    $("compositionTable").innerHTML = table(headers, rows.map(c => {
        const cells = [c.nama, kg(c.total_berat_kg), c.jumlah_detail, percent(100*c.total_berat_kg/weight), percent(100*c.jumlah_detail/count)];
        if (byUnits) cells.push(c.jumlah_unit, percent(c.share_percent));
        return cells;
    }));
}

function renderTrends(points) {
    const weights = points.map(p => p.total_berat_kg);
    $("trendMetrics").innerHTML = metric("Jumlah periode", points.length, "Periode yang ditampilkan") +
        metric("Rata-rata", points.length ? kg(sum(points,"total_berat_kg") / points.length) : "—", "Berat per periode") +
        metric("Periode tertinggi", points.length ? kg(weights.reduce((a,b) => Math.max(a,b),0)) : "—", "Berat paling tinggi") +
        metric("Perubahan awal–akhir", points.length > 1 ? signed(change(weights[0], weights.at(-1))) : "—", "Periode pertama ke terakhir");
    $("trendChart").innerHTML = lineChart(points);
    $("trendTable").innerHTML = table(["Periode","Total berat","Jumlah transaksi","Nasabah aktif","Perubahan"],
        points.map((p,i) => [p.label, kg(weights[i]), p.jumlah_transaksi, p.nasabah_aktif, signed(change(weights[i-1],weights[i]))]));
}

const pages = {
    dashboard: {load: () => getAnalytics("dashboard", {weeks:$("globalPeriod").value}), render:renderDashboard},
    composition: {load: () => getAnalytics("composition", {weeks:$("compositionPeriod").value, metric:state.compositionMetric}), render:renderComposition},
    trends: {load: () => getAnalytics("trends", {weeks:$("globalPeriod").value, periods:$("trendPeriod").value, granularity:$("trendGranularity").value}), render:renderTrends},
};

async function refresh() {
    const id = ++revision, page = pages[state.page];
    state.data = null;
    if (!page) return;
    const section = $("page-" + state.page), status = section.querySelector(".analysis-status");
    section.classList.add("loading-analysis");
    status.textContent = "Memuat data…";
    try {
        const result = await page.load();
        if (id !== revision) return;
        state.data = result;
        page.render(result);
        section.classList.remove("loading-analysis");
        status.textContent = "";
    } catch (error) {
        if (id === revision) status.innerHTML = `<div class="alert alert-error">${esc(error.message)} <button class="btn btn-xs" data-retry>Coba lagi</button></div>`;
    }
}

export function initAnalytics() {
    Object.keys(pages).forEach(key => $("page-"+key).querySelector(".page-title-row").insertAdjacentHTML("afterend",
        '<div class="analysis-status" role="status"></div>'));
    window.addEventListener("sibasta:navigate", event => { state.page = event.detail; refresh(); });
    window.addEventListener("sibasta:data-changed", refresh);
    for (const id of ["globalPeriod","compositionPeriod","trendPeriod","trendGranularity"]) {
        $(id).addEventListener("change", () => {
            if (id === "globalPeriod") $("compositionPeriod").value = $(id).value;
            refresh();
        });
    }
    $("dashTarget").addEventListener("input", () => { if (state.data) renderTarget(state.data.mingguan); });
    $("dashCompMode").addEventListener("change", () => { if (state.data) renderDashboard(state.data); });
    $("dashDownloadReport").addEventListener("click", () => {
        window.dispatchEvent(new Event("sibasta:export-report"));
    });
    $("compositionDetailsToggle").addEventListener("click", event => {
        event.currentTarget.setAttribute("aria-expanded", $("compositionDetails").classList.toggle("open"));
    });
    document.querySelector(".content").addEventListener("click", event => {
        if (event.target.closest("[data-retry]")) return refresh();
        const tab = event.target.closest("#dashTrendGranularity button, #compositionMode button");
        if (tab) {
            tab.parentElement.querySelectorAll("button").forEach(b => {
                b.classList.toggle("active", b === tab);
                b.setAttribute("aria-pressed", b === tab);
            });
            if (tab.dataset.mode) { state.compositionMetric = tab.dataset.mode; return refresh(); }
            state.granularity = tab.dataset.gran;
            if (state.data) renderDashboard(state.data);
        }
        const item = event.target.closest("[data-pt-key], [data-bar-key]");
        if (!item || !state.data) return;
        const container = item.closest("#dashboardTrend, #dashboardCompChart, #compositionBars");
        if (!container) return;
        if (container.id === "dashboardTrend") state.period = item.dataset.ptKey;
        if (container.id === "dashboardCompChart") state.category = Number(item.dataset.barKey);
        if (container.id === "compositionBars") state.compositionCategory = Number(item.dataset.barKey);
        pages[state.page].render(state.data);
    });
}
