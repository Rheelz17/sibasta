import { getDescriptiveStats } from "../api.js";

const $ = (id) => document.getElementById(id);
const num = (value, digits = 2) =>
    value === null || value === undefined
        ? "—"
        : Number(value).toLocaleString("id-ID", { maximumFractionDigits: digits });
const kg = (value) =>
    value === null || value === undefined ? "—" : `${num(value, 2)} kg`;

function renderHistogramSvg(bins) {
    if (!bins || !bins.length) {
        return '<div class="empty-chart">Belum ada data untuk ditampilkan.</div>';
    }

    const width = 680;
    const height = 230;
    const left = 42;
    const right = 16;
    const top = 20;
    const bottom = 44;
    const innerWidth = width - left - right;
    const innerHeight = height - top - bottom;
    const maxValue = Math.max(1, ...bins.map((bin) => bin.count));
    const step = innerWidth / bins.length;
    const barWidth = Math.min(54, step * 0.6);

    let output = "";
    [0, Math.ceil(maxValue / 2), maxValue].forEach((tick) => {
        const y = top + innerHeight - (tick / maxValue) * innerHeight;
        output += `<line x1="${left}" y1="${y}" x2="${width - right}" y2="${y}" stroke="#edf1ee" />
            <text x="${left - 8}" y="${y + 3}" text-anchor="end" font-size="10" fill="#8a978f">${tick}</text>`;
    });

    bins.forEach((bin, index) => {
        const barHeight = (bin.count / maxValue) * innerHeight;
        const x = left + index * step + (step - barWidth) / 2;
        const y = top + innerHeight - barHeight;
        const centerX = x + barWidth / 2;
        output += `<g>
            <title>${bin.label}: ${bin.count} observasi</title>
            <rect x="${x}" y="${y}" width="${barWidth}" height="${barHeight}" rx="6" fill="#34a27a" />
            <text x="${centerX}" y="${Math.max(12, y - 5)}" text-anchor="middle" font-size="10" font-weight="700" fill="#34443a">${bin.count}</text>
            <text x="${centerX}" y="${height - 14}" text-anchor="middle" font-size="9.5" fill="#68776e">${bin.short}</text>
        </g>`;
    });

    return `<svg class="chart-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Histogram distribusi berat">${output}</svg>`;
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

    const data = await getDescriptiveStats({ unit });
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

    $("statsHistogram").innerHTML = renderHistogramSvg(data.histogram);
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
