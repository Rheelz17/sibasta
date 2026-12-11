import { svgBarChart } from "./analytics-charts.js";
import { getDescriptiveStats } from "../api.js";

const $ = (id) => document.getElementById(id);
const num = (value, digits = 2) =>
    value === null || value === undefined
        ? "—"
        : Number(value).toLocaleString("id-ID", { maximumFractionDigits: digits });
const kg = (value) =>
    value === null || value === undefined ? "—" : `${num(value, 2)} kg`;

function renderHistogramSvg(bins, unit) {
    const axes = {
        weekly: ["Berat mingguan (kg)", "Jumlah minggu"],
        transaction: ["Berat per kunjungan (kg)", "Jumlah kunjungan"],
        item: ["Berat per rincian (kg)", "Jumlah rincian"],
    };
    const [xTitle, yTitle] = axes[unit] || ["Berat (kg)", "Jumlah observasi"];
    return svgBarChart((bins || []).map(bin => ({
        label: bin.label, short: bin.short, value: bin.count, color: "#68a982"
    })), {
        unit: "observasi",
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
    if ($("statsInsight")) $("statsInsight").textContent = message;
}

function renderError(error) {
    console.error("Gagal memuat statistik deskriptif:", error);
    if ($("statsMetrics")) $("statsMetrics").innerHTML = "";
    if ($("statsHistogram")) {
        $("statsHistogram").innerHTML = '<div class="empty-chart">Data statistik gagal dimuat.</div>';
    }
    if ($("statsTable")) $("statsTable").innerHTML = "";
    if ($("statsInsight")) {
        $("statsInsight").textContent = error?.message || "Terjadi kesalahan saat memuat statistik.";
    }
}

export async function refreshStatistik() {
    const unit = $("statsUnit")?.value || "weekly";
    const labels = {
        weekly: "Sebaran total berat mingguan (Senin–Minggu)",
        transaction: "Sebaran total berat per transaksi unik",
        item: "Sebaran berat per rincian setoran",
    };

    if ($("statsChartSub")) $("statsChartSub").textContent = labels[unit] || "";
    if ($("statsInsight")) $("statsInsight").textContent = "Memuat ringkasan statistik...";

    const data = await getDescriptiveStats({ unit, weeks: $("globalPeriod").value });
    if (!data || data.n === 0) {
        renderEmptyState(data?.note || "Belum ada data.");
        return;
    }

    const metricCard = (label, value, note) =>
        `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;

    $("statsMetrics").innerHTML = [
        metricCard("Jumlah observasi (n)", num(data.n, 0), `Unit: ${unit}`),
        metricCard("Rata-rata (Mean)", kg(data.mean), "Ukuran pemusatan"),
        metricCard("Median", kg(data.median), "Nilai tengah"),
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
        ["Mean", kg(data.mean)],
        ["Median", kg(data.median)],
        ["Modus", modeDisplay],
        ["Minimum", kg(data.min)],
        ["Maksimum", kg(data.max)],
        ["Range", kg(data.range)],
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
    // mode_info dan note dihasilkan server dari nilai numerik/teks tetap, bukan input HTML pengguna.
    $("statsInsight").textContent = `${data.mode_info} ${data.note}`;
}

export function initStatistik() {
    $("statsUnit")?.addEventListener("change", () => {
        refreshStatistik().catch(renderError);
    });

    // Refresh setiap kali pengguna membuka kembali halaman statistik.
    window.addEventListener("sibasta:navigate", (event) => {
        if (event.detail === "descriptive") {
            refreshStatistik().catch(renderError);
        }
    });

    // Menangani kondisi ketika modul diinisialisasi saat halaman statistik aktif.
    if ($("page-descriptive")?.classList.contains("active")) {
        refreshStatistik().catch(renderError);
    }
}
