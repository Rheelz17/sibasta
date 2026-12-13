import { getAnalytics } from "../api.js";
import { $, escapeHtml as esc, formatInteger, formatWeight as kg, formatPrice as rp } from "./data-state.js";
import {initWeeklyTargets} from "./weekly-targets.js";
import { lineChart, barChart, table, number, color } from "./analytics-charts.js";

const metric = (label, value, note = "") => `<div class="metric"><div class="metric-label">${label}</div>
    <div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;
const percent = value => `${number(value)}%`;
const change = (first, last) => first ? (last - first) * 100 / first : null;
const signed = value => value == null ? "—" : `${value > 0 ? "+" : ""}${percent(value)}`;
const sum = (rows, field) => rows.reduce((total, row) => total + row[field], 0);
const units = {weight: "kg", count: "rincian"};
const state = { page: "", granularity: "week", compositionMetric: "weight",
    period: null, category: null, compositionCategory: null, data: null };
let revision = 0;

function kpi(label, value, foot, icon) {
    return `<div class="card kpi"><div class="kpi-top"><span class="kpi-label">${label}</span>
        <svg class="i kpi-icon" aria-hidden="true"><use href="#i-${icon}"/></svg></div>
        <div class="kpi-value">${value}</div><div class="kpi-foot">${foot}</div></div>`;
}

function renderDashboard(d) {
    const weeks = d.mingguan, series = state.granularity === "week" ? weeks : d.bulanan;
    const priceNote = !d.jumlah_rincian ? "Belum ada setoran" :
        !d.rincian_berharga ? "Harga belum tercatat" :
        d.rincian_berharga < d.jumlah_rincian ? `${formatInteger(d.rincian_berharga)}/${formatInteger(d.jumlah_rincian)} rincian berharga` :
        d.estimasi_nilai_kotor === 0 ? "Harga tercatat Rp0" : "";
    $("dashboardKpis").innerHTML = [
        kpi("Total berat sampah", kg(d.total_berat_kg), `${formatInteger(d.jumlah_transaksi)} transaksi`, "scale"),
        kpi("Nilai setoran", rp(d.estimasi_nilai_kotor).replace("Rp ", "Rp"), priceNote, "list"),
        kpi("Nasabah menyetor", formatInteger(d.nasabah_aktif), "", "users"),
        kpi("Modal tersedia", rp(d.modal_tersedia).replace("Rp ", "Rp"), {
            habis: "Modal habis", menipis: "Modal menipis", aman: "Saldo saat ini",
        }[d.status_modal], "doc"),
    ].join("");
    const point = series.find(p => p.period_start === state.period) || series.at(-1);
    state.period = point?.period_start;
    $("dashboardTrend").innerHTML = lineChart(series, {selected: state.period, granularity: state.granularity});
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

    $("dashboardTop").innerHTML = d.penyetor_terbanyak.map((p,i) =>
        `<div class="rank"><span class="rank-no">${i+1}</span><div class="rank-body"><div class="rank-top">
        <span>${esc(p.nama)}</span><strong>${kg(p.berat_kg)}</strong></div><div class="comp-track">
        <div class="comp-fill" style="width:${p.berat_kg*100/d.penyetor_terbanyak[0].berat_kg}%;background:var(--green)"></div></div></div></div>`).join("") || '<div class="empty-state">Belum ada setoran pada periode ini.</div>';
}

function renderComposition(rows) {
    const unit = units[state.compositionMetric];
    const c = rows.find(row => row.kategori_id === state.compositionCategory) || rows[0];
    state.compositionCategory = c?.kategori_id;
    $("compositionBars").innerHTML = barChart(rows, state.compositionCategory, true, unit);
    $("compositionMetrics").innerHTML = metric("Total kategori", rows.length) +
        metric("Ukuran total", `${number(sum(rows,"value"))} ${unit}`);
    $("compositionInsight").innerHTML = c ? `<strong>${esc(c.nama)}</strong> menyumbang ${percent(c.share_percent)}
        dari total (${kg(c.total_berat_kg)}, ${c.jumlah_detail} rincian).` : "Belum ada data kategori.";
    const weight = sum(rows, "total_berat_kg"), count = sum(rows, "jumlah_detail");
    const headers = ["Kategori","Total berat","Jumlah rincian","Kontribusi berat","Kontribusi frekuensi"];
    $("compositionTable").innerHTML = table(headers, rows.map(c => {
        const cells = [c.nama, kg(c.total_berat_kg), c.jumlah_detail, percent(100*c.total_berat_kg/weight), percent(100*c.jumlah_detail/count)];
        return cells;
    }));
}

function renderTrends(points) {
    const weights = points.map(p => p.total_berat_kg);
    $("trendMetrics").innerHTML = metric("Jumlah periode", points.length, "Periode yang ditampilkan") +
        metric("Rata-rata", points.length ? kg(sum(points,"total_berat_kg") / points.length) : "—", "Berat per periode") +
        metric("Periode tertinggi", points.length ? kg(weights.reduce((a,b) => Math.max(a,b),0)) : "—", "Berat paling tinggi") +
        metric("Perubahan awal–akhir", points.length > 1 ? signed(change(weights[0], weights.at(-1))) : "—", "Periode pertama ke terakhir");
    $("trendChart").innerHTML = lineChart(points, {granularity: $("trendGranularity").value});
    $("trendTable").innerHTML = table(["Periode","Total berat","Jumlah transaksi","Nasabah aktif","Perubahan"],
        points.map((p,i) => [p.label, kg(weights[i]), p.jumlah_transaksi, p.nasabah_aktif, signed(change(weights[i-1],weights[i]))]));
}

const pages = {
    dashboard: {load: () => getAnalytics("dashboard", {period:$("globalPeriod").value, include_targets: "0"}), render:renderDashboard},
    composition: {load: () => getAnalytics("composition", {period:$("globalPeriod").value, metric:state.compositionMetric}), render:renderComposition},
    trends: {load: () => getAnalytics("trends", {period:$("globalPeriod").value, periods:$("trendPeriod").value, granularity:$("trendGranularity").value}), render:renderTrends},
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
    const filter = $("globalPeriod");
    const mode = $("dashTrendGranularity");
    const options = Array.from(filter.options);
    const selectedByMode = {week: "12w", month: "3m"};
    function showPeriodOptions() {
        const previous = filter.value;
        const allowed = options.filter(option => ["all", state.granularity].includes(option.dataset.gran));
        filter.replaceChildren(...allowed);
        filter.value = allowed.some(option => option.value === previous)
            ? previous : selectedByMode[state.granularity];
    }
    showPeriodOptions();
    mode.addEventListener("click", event => {
        const tab = event.target.closest("[data-gran]");
        if (!tab || tab.dataset.gran === state.granularity) return;
        selectedByMode[state.granularity] = filter.value;
        state.granularity = tab.dataset.gran;
        mode.querySelectorAll("button").forEach(button => {
            button.classList.toggle("active", button === tab);
            button.setAttribute("aria-pressed", String(button === tab));
        });
        showPeriodOptions();
        refresh();
    });
    initWeeklyTargets();
    window.addEventListener("sibasta:navigate", event => {
        state.page = event.detail;
        mode.hidden = state.page !== "dashboard";
        $("analysisPeriodBar").hidden = !["dashboard", "composition", "trends", "descriptive", "probability", "reports"].includes(state.page);
        refresh();
    });
    window.addEventListener("sibasta:data-changed", refresh);
    for (const id of ["globalPeriod", "trendPeriod", "trendGranularity"]) {
        $(id).addEventListener("change", refresh);
    }
    $("dashCompMode").addEventListener("change", () => { if (state.data) renderDashboard(state.data); });
    $("dashDownloadReport").addEventListener("click", () => {
        window.dispatchEvent(new Event("sibasta:export-report"));
    });
    $("compositionDetailsToggle").addEventListener("click", event => {
        event.currentTarget.setAttribute("aria-expanded", $("compositionDetails").classList.toggle("open"));
    });
    document.querySelector(".content").addEventListener("click", event => {
        if (event.target.closest(".analysis-status [data-retry]")) return refresh();
        const tab = event.target.closest("#compositionMode button");
        if (tab) {
            tab.parentElement.querySelectorAll("button").forEach(b => {
                b.classList.toggle("active", b === tab);
                b.setAttribute("aria-pressed", b === tab);
            });
            state.compositionMetric = tab.dataset.mode;
            return refresh();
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
