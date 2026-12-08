import { getDescriptiveStats } from "../api.js";

const $ = (id) => document.getElementById(id);
const num = (v, d = 2) =>
    v === null || v === undefined ? "—" : Number(v).toLocaleString("id-ID", { maximumFractionDigits: d });
const kg = (v) => (v === null || v === undefined ? "—" : `${num(v, 2)} kg`);

function renderHistogramSvg(bins) {
    if (!bins || !bins.length) return '<div class="empty-chart">Belum ada data untuk ditampilkan.</div>';
    const W = 680, H = 230, L = 42, R = 16, T = 20, B = 44;
    const iw = W - L - R, ih = H - T - B;
    const maxVal = Math.max(1, ...bins.map((b) => b.count));
    const step = iw / bins.length;
    const bw = Math.min(54, step * 0.6);

    let out = "";
    [0, Math.ceil(maxVal / 2), maxVal].forEach((tick) => {
        const y = T + ih - (tick / maxVal) * ih;
        out += `<line x1="${L}" y1="${y}" x2="${W - R}" y2="${y}" stroke="#edf1ee"/>
                <text x="${L - 8}" y="${y + 3}" text-anchor="end" font-size="10" fill="#8a978f">${tick}</text>`;
    });

    bins.forEach((b, i) => {
        const bh = (b.count / maxVal) * ih;
        const x = L + i * step + (step - bw) / 2;
        const y = T + ih - bh;
        const cx = x + bw / 2;
        out += `<g>
            <title>${b.label}: ${b.count} observasi</title>
            <rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="6" fill="#34a27a"/>
            <text x="${cx}" y="${Math.max(12, y - 5)}" text-anchor="middle" font-size="10" font-weight="700" fill="#34443a">${b.count}</text>
            <text x="${cx}" y="${H - 14}" text-anchor="middle" font-size="9.5" fill="#68776e">${b.short}</text>
        </g>`;
    });

    return `<svg class="chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Histogram distribusi berat">${out}</svg>`;
}

export async function refreshStatistik() {
    const unit = $("statsUnit")?.value || "weekly";
    const labels = {
        weekly: "Sebaran total berat mingguan (Senin–Minggu)",
        transaction: "Sebaran total berat per transaksi unik",
        item: "Sebaran berat per rincian setoran",
    };
    if ($("statsChartSub")) $("statsChartSub").textContent = labels[unit] || "";

    const data = await getDescriptiveStats({ unit });
    if (!data || data.n === 0) {
        if ($("statsMetrics")) $("statsMetrics").innerHTML = "";
        if ($("statsHistogram")) $("statsHistogram").innerHTML = '<div class="empty-chart">Belum ada data untuk dianalisis.</div>';
        if ($("statsTable")) $("statsTable").innerHTML = "";
        if ($("statsInsight")) $("statsInsight").textContent = data?.note || "Belum ada data.";
        return;
    }

    const card = (label, value, note) =>
        `<div class="metric"><div class="metric-label">${label}</div><div class="metric-value">${value}</div><div class="metric-note">${note}</div></div>`;

    $("statsMetrics").innerHTML = [
        card("Jumlah observasi (n)", num(data.n, 0), `Unit: ${unit}`),
        card("Rata-rata (Mean)", kg(data.mean), "Ukuran pemusatan"),
        card("Median", kg(data.median), "Nilai tengah"),
        card("Standar deviasi", data.sample_std_dev === null ? "—" : kg(data.sample_std_dev), "Simpangan baku sampel"),
    ].join("");

    const modeDisplay = Array.isArray(data.mode) ? data.mode.map((m) => kg(m)).join(", ") : "Tidak ada modus unik";
    const rows = [
        ["Mean", kg(data.mean)],
        ["Median", kg(data.median)],
        ["Modus", modeDisplay],
        ["Minimum", kg(data.min)],
        ["Maksimum", kg(data.max)],
        ["Range", kg(data.range)],
        ["Varians sampel (s²)", data.sample_variance === null ? "Tidak dapat dihitung (n < 2)" : `${num(data.sample_variance, 4)} kg²`],
        ["Standar deviasi sampel (s)", data.sample_std_dev === null ? "Tidak dapat dihitung (n < 2)" : kg(data.sample_std_dev)],
        ["Kuartil 1 (Q1)", kg(data.q1)],
        ["Kuartil 3 (Q3)", kg(data.q3)],
        ["IQR (Q3 − Q1)", kg(data.iqr)],
    ];

    $("statsTable").innerHTML = `<div class="table-wrap"><table>
        <thead><tr><th>Ukuran Statistik</th><th>Hasil</th></tr></thead>
        <tbody>${rows.map(([k, v]) => `<tr><td>${k}</td><td><strong>${v}</strong></td></tr>`).join("")}</tbody>
    </table></div>`;

    $("statsHistogram").innerHTML = renderHistogramSvg(data.histogram);
    $("statsInsight").innerHTML = `${data.mode_info} ${data.note}`;
}

export function initStatistik() {
    $("statsUnit")?.addEventListener("change", () => refreshStatistik().catch(console.error));
    refreshStatistik().catch(console.error);
}