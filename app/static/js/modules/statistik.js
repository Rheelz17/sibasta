import { svgBarChart, table } from "./analytics-charts.js";
import { getDescriptiveStats } from "../api.js";

const $ = (id) => document.getElementById(id);
const num = (value, digits = 2) =>
    value === null || value === undefined
        ? "—"
        : Number(value).toLocaleString("id-ID", { maximumFractionDigits: digits });
const kg = (value) =>
    value === null || value === undefined ? "—" : `${num(value, 2)} kg`;

function histogramInterval(bin) {
    const lower = num(bin.lower, 3);
    return lower === num(bin.upper, 3) ? `${lower} kg` : `${lower}–${num(bin.upper, 3)} kg`;
}

export function renderHistogramSvg(bins, unit) {
    const axes = {
        weekly: ["Interval berat setoran mingguan (kg)", "Frekuensi minggu"],
        transaction: ["Interval berat per transaksi (kg)", "Frekuensi transaksi"],
        item: ["Interval berat per rincian setoran (kg)", "Frekuensi rincian setoran"],
    };
    const [xTitle, yTitle] = axes[unit] || ["Berat (kg)", "Jumlah observasi"];
    return svgBarChart((bins || []).map(bin => ({
        label: histogramInterval(bin), short: num(bin.lower, 3), value: bin.count, color: "#68a982"
    })), {
        unit: "observasi", integerTicks: true,
        description: `Histogram distribusi berat. Sumbu datar ${xTitle}. Sumbu tegak ${yTitle}.`,
        xTitle,
        yTitle,
    });
}

function renderEmptyState(message) {
    if ($("statsMetrics")) $("statsMetrics").innerHTML = "";
    if ($("statsHistogram")) {
        $("statsHistogram").innerHTML = '<div class="empty-chart">Belum ada data untuk dianalisis.</div>';
    }
    if ($("statsTable")) $("statsTable").innerHTML = "";
    $("statsFrequencyTable").innerHTML = "";
    if ($("statsInsight")) $("statsInsight").textContent = message;
}

function renderError(error) {
    console.error("Gagal memuat statistik deskriptif:", error);
    if ($("statsMetrics")) $("statsMetrics").innerHTML = "";
    if ($("statsHistogram")) {
        $("statsHistogram").innerHTML = '<div class="empty-chart">Data statistik gagal dimuat.</div>';
    }
    if ($("statsTable")) $("statsTable").innerHTML = "";
    $("statsFrequencyTable").innerHTML = "";
    if ($("statsInsight")) {
        $("statsInsight").textContent = error?.message || "Terjadi kesalahan saat memuat statistik.";
    }
}

let revision = 0;

async function refreshStatistik() {
    const id = ++revision;
    const unit = $("statsUnit")?.value || "weekly";
    const labels = {
        weekly: "Sebaran total berat mingguan (Senin–Minggu)",
        transaction: "Sebaran total berat per transaksi unik",
        item: "Sebaran berat per rincian setoran",
    };

    if ($("statsChartSub")) $("statsChartSub").textContent = labels[unit] || "";
    if ($("statsInsight")) $("statsInsight").textContent = "Memuat ringkasan statistik...";

    let data;
    try {
        data = await getDescriptiveStats({unit, period: $("globalPeriod").value});
    } catch (error) {
        if (id === revision) renderError(error);
        return;
    }
    if (id !== revision) return;
    if (!data || data.n === 0) {
        renderEmptyState(data?.note || "Belum ada data.");
        return;
    }

    const metricCard = (label, value, note) =>
        `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;

    $("statsMetrics").innerHTML = [
        metricCard("Jumlah observasi (n)", num(data.n, 0), `Unit per ${data.unit_label}`),
        metricCard("Rata-rata (Mean)", kg(data.mean), `Rata-rata berat per ${data.unit_label}`),
        metricCard("Median", kg(data.median), `Nilai tengah berat per ${data.unit_label} setelah diurutkan`),
        metricCard(
            "Standar deviasi",
            data.sample_std_dev === null ? "—" : kg(data.sample_std_dev),
            "Simpangan baku sampel"
        ),
    ].join("");

    const modeDisplay = Array.isArray(data.mode)
        ? data.mode.map((value) => kg(value)).join(", ")
        : "Tidak ada modus unik";
    const rows = [
        ["Mean (rata-rata)", kg(data.mean)],
        ["Median", kg(data.median)],
        [`Modus (berat per ${data.unit_label} yang paling sering muncul)`, modeDisplay],
        [`Minimum (berat terendah per ${data.unit_label})`, kg(data.min)],
        [`Maksimum (berat tertinggi per ${data.unit_label})`, kg(data.max)],
        ["Rentang (maksimum dikurangi minimum)", kg(data.range)],
        ["Varians sampel (s²)", data.sample_variance === null
            ? "Tidak dapat dihitung (n < 2)"
            : `${num(data.sample_variance, 4)} kg²`],
        ["Standar deviasi sampel (s)", data.sample_std_dev === null
            ? "Tidak dapat dihitung (n < 2)"
            : kg(data.sample_std_dev)],
        ["Kuartil 1 (Q1)", kg(data.q1)],
        ["Kuartil 3 (Q3)", kg(data.q3)],
        ["IQR (Q3 − Q1)", kg(data.iqr)],
    ];

    $("statsTable").innerHTML = `<div class="table-wrap"><table>
        <thead><tr><th>Ukuran Statistik</th><th>Hasil</th></tr></thead>
        <tbody>${rows.map(([label, value]) => `<tr><td>${label}</td><td><strong>${value}</strong></td></tr>`).join("")}</tbody>
    </table></div>`;

    $("statsHistogram").innerHTML = renderHistogramSvg(data.histogram, unit);
    $("statsFrequencyTable").innerHTML = table(["Interval berat (kg)", `Frekuensi per ${data.unit_label}`],
        data.histogram.map(bin => [histogramInterval(bin), bin.count]));
    const scope = unit === "weekly" ? " Observasi mingguan mencakup minggu dengan setoran di dalam filter." : "";
    $("statsInsight").textContent = `${data.interpretation}${scope}`;
}

export function initStatistik() {
    const refreshActive = () => {
        if ($("page-descriptive").classList.contains("active")) refreshStatistik();
    };
    for (const id of ["statsUnit", "globalPeriod"]) $(id).addEventListener("change", refreshActive);
    window.addEventListener("sibasta:navigate", refreshActive);
    window.addEventListener("sibasta:data-changed", refreshActive);
}
