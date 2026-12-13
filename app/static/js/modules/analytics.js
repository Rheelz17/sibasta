import { getAnalytics } from "../api.js";
import { $, escapeHtml as esc, formatInteger, formatWeight as kg, formatPrice as rp } from "./data-state.js";
import {analysisLoader, bindPeriodFilter, periodSelection} from "./period-filter.js";
import {initWeeklyTargets} from "./weekly-targets.js";
import { lineChart, barChart, table, number, color } from "./analytics-charts.js";

const metric = (label, value, note = "") => `<div class="metric"><div class="metric-label">${label}</div>
    <div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;
const percent = value => `${number(value)}%`;
const change = (first, last) => first ? (last - first) * 100 / first : null;
const signed = value => value == null ? "—" : `${value > 0 ? "+" : ""}${percent(value)}`;
const sum = (rows, field) => rows.reduce((total, row) => total + row[field], 0);
const units = {weight: "kg", count: "rincian"};
const state = {
    summary: null, dashboardTrend: null, trendPoint: null,
    composition: null, compositionMetric: "weight", category: null, compositionCategory: null,
};

function kpi(label, value, foot, icon) {
    return `<div class="card kpi"><div class="kpi-top"><span class="kpi-label">${label}</span>
        <svg class="i kpi-icon" aria-hidden="true"><use href="#i-${icon}"/></svg></div>
        <div class="kpi-value">${value}</div><div class="kpi-foot">${foot}</div></div>`;
}

function renderDashboardSummary(data) {
    const {summary: previous} = state;
    state.summary = data;
    const priceNote = !data.jumlah_rincian ? "Belum ada setoran" :
        !data.rincian_berharga ? "Harga belum tercatat" :
        data.rincian_berharga < data.jumlah_rincian ? `${formatInteger(data.rincian_berharga)}/${formatInteger(data.jumlah_rincian)} rincian berharga` :
        data.estimasi_nilai_kotor === 0 ? "Harga tercatat Rp0" : "";
    $("dashboardSummaryMetrics").innerHTML = [
        kpi("Total berat sampah", kg(data.total_berat_kg), `${formatInteger(data.jumlah_transaksi)} transaksi`, "scale"),
        kpi("Nilai setoran", rp(data.estimasi_nilai_kotor).replace("Rp ", "Rp"), priceNote, "list"),
        kpi("Nasabah menyetor", formatInteger(data.nasabah_aktif), "", "users"),
    ].join("");
    if (previous?.modal_tersedia !== data.modal_tersedia || previous?.status_modal !== data.status_modal) {
        $("dashboardCapital").innerHTML = kpi("Modal tersedia", rp(data.modal_tersedia).replace("Rp ", "Rp"), {
            habis: "Modal habis", menipis: "Modal menipis", aman: "Saldo saat ini",
        }[data.status_modal], "doc");
    }
    renderDashboardComposition(data);
    $("dashboardTop").innerHTML = data.penyetor_terbanyak.map((p,i) =>
        `<div class="rank"><span class="rank-no">${i+1}</span><div class="rank-body"><div class="rank-top">
        <span>${esc(p.nama)}</span><strong>${kg(p.berat_kg)}</strong></div><div class="comp-track">
        <div class="comp-fill" style="width:${p.berat_kg*100/data.penyetor_terbanyak[0].berat_kg}%;background:var(--green)"></div></div></div></div>`).join("") || '<div class="empty-state">Belum ada setoran pada periode ini.</div>';
}

function renderDashboardTrend(series, {granularity}) {
    state.dashboardTrend = {series, granularity};
    const point = series.find(p => p.period_start === state.trendPoint) || series.at(-1);
    state.trendPoint = point?.period_start;
    $("dashboardTrend").innerHTML = lineChart(series, {selected: state.trendPoint, granularity: granularity});
    $("dashboardPeriodDetail").innerHTML = point ? `
        <div class="period-strip">
            <div><span class="pill pill-green" style="margin-right:6px">Detail ${granularity === "month" ? "Bulan" : "Minggu"}</span><strong>${esc(point.label)}</strong></div>
            <div class="period-strip-metrics">
                <span>Berat: <strong>${kg(point.total_berat_kg)}</strong></span>
                <span>Transaksi: <strong>${formatInteger(point.jumlah_transaksi)}</strong></span>
                <span>Nasabah: <strong>${point.nasabah_aktif ? formatInteger(point.nasabah_aktif) : "-"}</strong></span>
                <span>Dominan: <strong>${esc(point.kategori_dominan || "-")}</strong></span>
            </div>
        </div>` : "";
}

function renderDashboardComposition(data) {
    const weeks = data.mingguan;
    const mode = $("dashCompMode").value;
    const categories = data.kategori.map(c => ({...c, value: mode === "weight" ? c.total_berat_kg : c.jumlah_detail}))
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

}

function renderComposition(rows, {metric: selectedMetric}) {
    state.composition = {rows, metric: selectedMetric};
    const unit = units[selectedMetric];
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

function renderTrends(points, {granularity}) {
    const weights = points.map(p => p.total_berat_kg);
    $("trendMetrics").innerHTML = metric("Jumlah periode", points.length, "Periode yang ditampilkan") +
        metric("Rata-rata", points.length ? kg(sum(points,"total_berat_kg") / points.length) : "—", "Berat per periode") +
        metric("Periode tertinggi", points.length ? kg(weights.reduce((a,b) => Math.max(a,b),0)) : "—", "Berat paling tinggi") +
        metric("Perubahan awal–akhir", points.length > 1 ? signed(change(weights[0], weights.at(-1))) : "—", "Periode pertama ke terakhir");
    $("trendChart").innerHTML = lineChart(points, {granularity});
    $("trendTable").innerHTML = table(["Periode","Total berat","Jumlah transaksi","Nasabah aktif","Perubahan"],
        points.map((p,i) => [p.label, kg(weights[i]), p.jumlah_transaksi, p.nasabah_aktif, signed(change(weights[i-1],weights[i]))]));
}

export function initAnalytics() {
    const summary = analysisLoader("dashboardSummaryFilter",
        (signal, {period}) => getAnalytics("dashboard", {period, include_targets: "0", include_monthly: "0"}, signal),
        renderDashboardSummary);
    const dashboardTrend = analysisLoader("dashboardTrendFilter",
        (signal, selection) => getAnalytics("trends", {...selection, breakdown: "1"}, signal),
        renderDashboardTrend);
    const composition = analysisLoader("compositionFilter",
        (signal, selection) => getAnalytics("composition", selection, signal),
        renderComposition);
    const trends = analysisLoader("trendsFilter",
        (signal, selection) => getAnalytics("trends", selection, signal),
        renderTrends);

    const refreshSummary = () => summary(periodSelection("dashboardSummaryFilter"));
    const refreshDashboardTrend = () => dashboardTrend(periodSelection("dashboardTrendFilter"));
    const refreshComposition = () => composition({period: periodSelection("compositionFilter").period, metric: state.compositionMetric});
    const refreshTrends = () => trends(periodSelection("trendsFilter"));
    bindPeriodFilter("dashboardSummaryFilter", refreshSummary);
    bindPeriodFilter("dashboardTrendFilter", refreshDashboardTrend, {grouping: true});
    bindPeriodFilter("compositionFilter", refreshComposition);
    bindPeriodFilter("trendsFilter", refreshTrends, {grouping: true});
    initWeeklyTargets();

    function refreshPage(page) {
        if (page === "dashboard") {
            refreshSummary();
            refreshDashboardTrend();
        } else if (page === "composition") {
            refreshComposition();
        } else if (page === "trends") {
            refreshTrends();
        }
    }

    window.addEventListener("sibasta:navigate", event => refreshPage(event.detail));
    window.addEventListener("sibasta:data-changed", () => {
        refreshPage(document.querySelector(".page.active")?.id.slice(5));
    });
    $("dashCompMode").addEventListener("change", () => {
        if (state.summary) renderDashboardComposition(state.summary);
    });
    $("dashDownloadReport").addEventListener("click", () => {
        window.dispatchEvent(new Event("sibasta:export-report"));
    });
    $("compositionDetailsToggle").addEventListener("click", event => {
        event.currentTarget.setAttribute("aria-expanded", $("compositionDetails").classList.toggle("open"));
    });

    $("compositionMode").addEventListener("click", event => {
        const tab = event.target.closest("[data-mode]");
        if (!tab || tab.dataset.mode === state.compositionMetric) return;
        tab.parentElement.querySelectorAll("button").forEach(button => {
            button.classList.toggle("active", button === tab);
            button.setAttribute("aria-pressed", button === tab);
        });
        state.compositionMetric = tab.dataset.mode;
        refreshComposition();
    });
    $("dashboardTrend").addEventListener("click", event => {
        const point = event.target.closest("[data-pt-key]");
        if (!point || !state.dashboardTrend) return;
        state.trendPoint = point.dataset.ptKey;
        renderDashboardTrend(state.dashboardTrend.series, state.dashboardTrend);
    });
    $("dashboardCompChart").addEventListener("click", event => {
        const bar = event.target.closest("[data-bar-key]");
        if (!bar || !state.summary) return;
        state.category = Number(bar.dataset.barKey);
        renderDashboardComposition(state.summary);
    });
    $("compositionBars").addEventListener("click", event => {
        const bar = event.target.closest("[data-bar-key]");
        if (!bar || !state.composition) return;
        state.compositionCategory = Number(bar.dataset.barKey);
        renderComposition(state.composition.rows, state.composition);
    });
}
