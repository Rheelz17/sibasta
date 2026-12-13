import { getReportSummary } from "../api.js";
import {escapeHtml} from "./data-state.js";
import {renderHistogramSvg} from "./statistik.js";
import {chance, jointProbabilityText, periodStatus, percent as achievementPercent,
    probabilityNote, probabilityTable, targetKg, targetStatus} from "./weekly-targets.js";

const $ = (id) => document.getElementById(id);
const state = { requestId: 0, notify: (message) => console.log(message) };

const number = (value, digits = 2) =>
    value === null || value === undefined || !Number.isFinite(Number(value))
        ? "—"
        : Number(value).toLocaleString("id-ID", { maximumFractionDigits: digits });

const kg = (value) =>
    value === null || value === undefined ? "—" : `${number(value, 2)} kg`;

const percent = (value) =>
    value === null || value === undefined
        ? "—"
        : `${(Number(value) * 100).toLocaleString("id-ID", { maximumFractionDigits: 2 })}%`;

const currency = (value) =>
    value === null || value === undefined
        ? "Tidak tersedia"
        : `Rp ${number(value, 0)}`;

function formatDate(value) {
    if (!value) return "—";
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) return "—";
    return new Intl.DateTimeFormat("id-ID", {
        day: "2-digit",
        month: "long",
        year: "numeric",
    }).format(date);
}

function formatDateRange(metadata) {
    const start = metadata?.data_start_date;
    const end = metadata?.data_end_date;
    if (!start && !end) return "—";
    if (start === end) return formatDate(start);
    return `${formatDate(start)} – ${formatDate(end)}`;
}

function todayLabel() {
    return new Intl.DateTimeFormat("id-ID", {
        day: "2-digit",
        month: "long",
        year: "numeric",
    }).format(new Date());
}

function reportParameters() {
    return {
        period: $("globalPeriod").value,
        n: $("binomN")?.value || "8",
        k: $("binomK")?.value || "6",
    };
}

function renderTable(headers, rows, emptyMessage = "Belum ada data.") {
    if (!rows.length) {
        return `<div class="empty-state">${escapeHtml(emptyMessage)}</div>`;
    }
    return `<div class="table-wrap report-table-wrap"><table class="report-table">
        <thead><tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join("")}</tr></thead>
        <tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div>`;
}

function metricCard(label, value, note = "") {
    return `<div class="metric report-metric">
        <div class="metric-label">${escapeHtml(label)}</div>
        <div class="metric-value">${value}</div>
        <div class="metric-note">${escapeHtml(note)}</div>
    </div>`;
}

function renderReport(data) {
    const summary = data.dataset_summary || {};
    const categories = data.categories || [];
    const dominant = data.dominant_category;
    const stats = data.descriptive_weekly || {};
    const target = data.target_achievement || {};
    const conditional = data.conditional_probability || {};
    const binomial = data.binomial_probability || {};
    const dateRange = formatDateRange(data.metadata);
    const filterDates = formatDateRange({data_start_date: data.filters.start_date, data_end_date: data.filters.end_date});
    const hasData = Number(summary.detail_count || 0) > 0;
    const priceCoverage = `${number(summary.priced_detail_count || 0, 0)} dari ${number(summary.detail_count || 0, 0)} rincian memiliki harga`;

    const categoryRows = categories.map((item) => [
        `<strong>${escapeHtml(item.name)}</strong>`,
        kg(item.total_weight_kg),
        `${number(item.detail_count, 0)} rincian`,
        `${number(item.share_percent, 2)}%`,
        currency(item.estimated_gross_value),
    ]);
    categoryRows.push([
        "<strong>Total keseluruhan</strong>",
        `<strong>${kg(summary.total_weight_kg)}</strong>`,
        `<strong>${number(summary.detail_count, 0)} rincian</strong>`,
        "<strong>100%</strong>",
        `<strong>${currency(summary.estimated_gross_value)}</strong>`,
    ]);

    function achievementCells(row) {
        return [targetKg(row.weight_kg), targetKg(row.target_kg), achievementPercent(row.percent),
            row.difference_kg == null ? "—" : `${row.difference_kg > 0 ? "+" : ""}${targetKg(row.difference_kg)}`,
            targetStatus(row)];
    }
    const renderRows = (rows) => rows.map(row => row.map(escapeHtml));
    const weeklyRows = renderRows(data.weekly_recap.map(week => {
        const sameStatus = targetStatus(week) === periodStatus(week);
        const context = week.period_status === "complete" || sameStatus ? "" : ` · ${periodStatus(week)}`;
        const joint = week.all_categories_met == null ? "Belum dapat dinilai" :
            week.all_categories_met ? "Tercapai" : "Belum tercapai";
        const cells = achievementCells(week);
        return [week.label, ...cells.slice(0, -1), cells.at(-1) + context, joint];
    }));
    const weeklyCategories = renderRows(data.weekly_recap.flatMap(week => week.categories.map(row => [
        week.label, row.name, ...achievementCells(row),
    ])));
    const configuredRows = renderRows(target.settings.categories.map(row => [
        row.name, row.target_kg == null ? "Belum diatur" : targetKg(row.target_kg),
    ]));
    configuredRows.push(["Total target kategori aktif", targetKg(target.target_kg)]);

    const statsRows = [
        ["Jumlah minggu diamati (n)", number(stats.n, 0)],
        ["Rata-rata (mean)", kg(stats.mean)],
        ["Nilai tengah (median)", kg(stats.median)],
        ["Modus", Array.isArray(stats.mode) ? stats.mode.map(kg).join(", ") : "Tidak ada modus unik"],
        ["Rentang", kg(stats.range)],
        ["Minimum – maksimum", stats.min == null ? "—" : `${kg(stats.min)} – ${kg(stats.max)}`],
        ["Varians sampel (s²)", stats.sample_variance == null ? "Tidak dapat dihitung" : `${number(stats.sample_variance, 4)} kg²`],
        ["Standar deviasi sampel (s)", kg(stats.sample_std_dev)],
    ];

    const distributionRows = binomial.p === null || binomial.p === undefined
        ? []
        : (binomial.distribution || []).map((item) => [
            number(item.x, 0),
            percent(item.probability),
        ]);

    const categoryFinding = dominant
        ? `Kategori <strong>${escapeHtml(dominant.name)}</strong> memiliki kontribusi terbesar, yaitu <strong>${kg(dominant.total_weight_kg)}</strong> (${number(dominant.share_percent, 2)}% dari total berat).`
        : "Belum tersedia data kategori untuk menentukan kategori dominan.";
    const statsFinding = escapeHtml(stats.interpretation);
    const targetFinding = target.weeks_observed
        ? `Target <strong>${kg(target.target_kg)} per minggu</strong> tercapai pada <strong>${number(target.weeks_met, 0)} dari ${number(target.weeks_observed, 0)} minggu</strong> (${chance(target.empirical_probability)}).`
        : "Belum ada minggu pengamatan untuk menghitung peluang empiris pencapaian target.";
    const economyFinding = summary.estimated_gross_value == null
        ? "Estimasi nilai ekonomi belum tersedia karena tidak ada harga per kg yang tercatat."
        : `Estimasi nilai ekonomi kotor sebesar <strong>${currency(summary.estimated_gross_value)}</strong> (${escapeHtml(priceCoverage)}).`;

    const conditionalFinding = conditional.computable
        ? `Pada minggu dengan nasabah aktif minimal ${number(conditional.median_active_customers, 2)} orang, target tercapai pada ${number(conditional.qualifying_weeks_met, 0)} dari ${number(conditional.qualifying_weeks, 0)} minggu (${percent(conditional.conditional_probability)}).`
        : (conditional.reason || "Probabilitas bersyarat belum dapat dihitung.");
    const correlationFinding = conditional.pearson_r == null
        ? "Korelasi Pearson belum dapat dihitung dari variasi data yang tersedia."
        : `Korelasi Pearson antara jumlah nasabah aktif dan berat setoran mingguan adalah ${number(conditional.pearson_r, 4)}.`;

    const targetSummary = target.weeks_observed
        ? `${number(target.weeks_met, 0)} minggu tercapai · ${number(target.weeks_not_met, 0)} minggu belum tercapai`
        : "Belum ada minggu pengamatan";

    $("reportContent").innerHTML = `
        <div class="report-banner">
            <div>
                <div class="report-brand">LAPORAN SIBASTA</div>
                <h2>Laporan Ringkasan Analisis Bank Sampah</h2>
                <p class="report-subtitle">Ringkasan kinerja pengumpulan, komposisi sampah, statistik deskriptif, dan evaluasi peluang pencapaian target.</p>
            </div>
            <span class="pill pill-green">Siap diekspor PDF</span>
        </div>

        <div class="report-meta-bar">
            <div><span>Cakupan filter</span><strong>${escapeHtml(data.filters.period_label) + (filterDates === "—" ? "" : ` (${escapeHtml(filterDates)})`)}</strong></div>
            <div><span>Rentang tanggal data</span><strong>${escapeHtml(dateRange)}</strong></div>
            <div><span>Volume rekaman</span><strong>${number(summary.detail_count, 0)} rincian · ${number(summary.transaction_count, 0)} transaksi</strong></div>
            <div><span>Tanggal laporan</span><strong>${escapeHtml(todayLabel())}</strong></div>
        </div>

        <h3>1. Ringkasan indikator utama</h3>
        <div class="metric-grid report-kpi-grid">
            ${metricCard("Total berat terkumpul", kg(summary.total_weight_kg), "Akumulasi berat setoran")}
            ${metricCard("Transaksi unik", number(summary.transaction_count, 0), "Jumlah ID transaksi")}
            ${metricCard("Nasabah aktif", number(summary.active_customers, 0), "Nasabah dengan setoran pada periode ini")}
            ${metricCard("Kategori dominan", dominant ? escapeHtml(dominant.name) : "—", "Berdasarkan total berat")}
        </div>

        <h3>2. Kesimpulan dan temuan utama</h3>
        <div class="insight report-insight">
            <p>${categoryFinding}</p>
            <p>${statsFinding}</p>
            <p>${targetFinding}</p>
            <p>${economyFinding}</p>
        </div>

        <h3>3. Rincian komposisi sampah</h3>
        ${renderTable(
            ["Kategori sampah", "Total berat", "Frekuensi", "Kontribusi", "Estimasi nilai kotor"],
            hasData ? categoryRows : [],
            "Belum ada data komposisi sampah pada cakupan periode ini."
        )}

        <h3>4. Target dan pencapaian mingguan</h3>
        <p class="report-note">${escapeHtml(target.settings.reference_note)}
            Target terisi pada ${target.settings.configured_count} dari ${target.settings.category_count} kategori aktif.
            Selisih positif menunjukkan kelebihan. Persentase untuk target nol tidak terdefinisi.</p>
        ${renderTable(["Kategori aktif", "Target mingguan"], configuredRows)}
        ${renderTable(["Minggu", "Berat", "Target total", "%", "Selisih", "Status total", "Seluruh kategori"],
            weeklyRows, "Data pencapaian mingguan belum tersedia.")}
        <div class="report-subheading">Rincian per kategori aktif</div>
        ${renderTable(["Minggu", "Kategori", "Berat", "Target", "%", "Selisih", "Status"],
            weeklyCategories, "Data pencapaian kategori belum tersedia.")}

        <h3>5. Statistik deskriptif mingguan</h3>
        ${renderTable(["Ukuran statistik", "Nilai"], statsRows.map(([label, value]) => [escapeHtml(label), `<strong>${escapeHtml(value)}</strong>`]))}
        ${stats.n ? `<div class="report-chart">${renderHistogramSvg(stats.histogram, "weekly")}</div>` : ""}
        <p class="report-note">Statistik menggunakan berat pada minggu kalender yang memiliki setoran dalam filter. ${escapeHtml(stats.note)}</p>

        <h3>6. Analisis peluang pencapaian target</h3>
        <div class="metric-grid report-probability-grid">
            ${metricCard("Peluang empiris target", chance(target.empirical_probability), targetSummary)}
            ${metricCard("Peluang target tidak tercapai", chance(target.complement_probability), "Komplemen peluang empiris")}
            ${metricCard("Target per minggu", kg(target.target_kg), "Jumlah target kategori aktif yang terisi")}
            ${metricCard("Jumlah minggu diamati", number(target.weeks_observed, 0), "Minggu lengkap untuk target total")}
        </div>
        <p>${escapeHtml(jointProbabilityText(target))}</p>
        ${probabilityTable(target)}
        <p class="report-note">${escapeHtml(probabilityNote(target))}</p>

        <h3>7. Probabilitas bersyarat, korelasi, dan simulasi binomial</h3>
        <div class="insight report-insight">
            <p><strong>Probabilitas bersyarat:</strong> ${escapeHtml(conditionalFinding)}</p>
            <p><strong>Korelasi Pearson:</strong> ${escapeHtml(correlationFinding)}</p>
            <p><strong>Simulasi binomial:</strong> ${binomial.p === null || binomial.p === undefined
                ? "Belum dapat dihitung karena belum ada data historis untuk menentukan peluang sukses (p)."
                : `Dengan n = ${number(binomial.n, 0)}, k = ${number(binomial.k, 0)}, dan p historis = ${percent(binomial.p)}, peluang tepat k keberhasilan adalah <strong>${percent(binomial.probability_exact_k)}</strong>, sedangkan peluang minimal k keberhasilan adalah <strong>${percent(binomial.probability_at_least_k)}</strong>.`}</p>
        </div>
        <div class="report-subheading">Distribusi peluang binomial</div>
        ${renderTable(["Jumlah keberhasilan (x)", "P(X = x)"], distributionRows, "Distribusi binomial belum tersedia.")}
        <p class="report-note">Simulasi binomial merupakan ilustrasi berdasarkan proporsi historis dan asumsi hasil tiap minggu independen serta peluang sukses p yang tetap.</p>

        <h3>8. Catatan metodologi</h3>
        <div class="report-note report-method-note">
            <p>Laporan dibuat secara otomatis dari data transaksi yang tersimpan pada database SIBASTA sesuai cakupan filter yang dipilih. Nasabah aktif dihitung dari kode nasabah unik yang memiliki setoran pada periode laporan.</p>
            <p>Frekuensi kategori menunjukkan jumlah rincian setoran, bukan jumlah unit barang. Estimasi nilai ekonomi dihitung dari berat dikalikan harga per kg pada rincian transaksi yang memiliki harga tercatat. Nilai tersebut merupakan estimasi nilai kotor, bukan laba bersih.</p>
            <p>Analisis menggunakan minggu kalender Senin–Minggu. Rekap dapat menampilkan minggu berjalan, sedangkan penyebut peluang hanya mencakup minggu lengkap yang diketahui.</p>
        </div>

        <div class="report-signatures">
            <div><span>Disusun oleh,</span><strong>Pengelola Data Bank Sampah</strong></div>
            <div><span>Mengetahui,</span><strong>Ketua Pengurus Bank Sampah</strong></div>
        </div>
    `;
}

function printStyles() {
    return `
        @page { size: A4 portrait; margin: 13mm 14mm; }
        * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
        html, body { margin: 0; background: #fff; color: #1b2622; font-family: Arial, "Segoe UI", sans-serif; font-size: 9pt; line-height: 1.48; }
        .report-preview { max-width: none; border: 0; padding: 0; }
        .report-banner { border-top: 4px solid #17684a; border-bottom: 1px solid #dce3dc; padding: 10px 0 12px; display: flex; justify-content: space-between; gap: 12px; }
        .report-brand { color: #17684a; font-size: 8pt; font-weight: 800; letter-spacing: 1.2px; }
        h2 { margin: 4px 0; font-size: 16pt; color: #1b2622; }
        .report-subtitle { margin: 0; color: #55625b; font-size: 8.5pt; }
        .pill { display: inline-block; background: #dcefe4; color: #14573d; padding: 4px 8px; border-radius: 5px; font-weight: 700; font-size: 8pt; white-space: nowrap; }
        .report-meta-bar { display: grid; grid-template-columns: repeat(4,1fr); gap: 7px; padding: 8px 9px; margin: 10px 0 12px; background: #f7f8f5; border: 1px solid #dcdfd8; border-radius: 6px; }
        .report-meta-bar div span { display: block; color: #55625b; font-size: 7pt; }
        .report-meta-bar div strong { display: block; font-size: 8pt; overflow-wrap: anywhere; }
        h3 { margin: 14px 0 7px; padding-bottom: 4px; border-bottom: 1px solid #e2e8e2; color: #0f5239; font-size: 10pt; text-transform: uppercase; letter-spacing: .35px; break-after: avoid; }
        .metric-grid { display: grid; grid-template-columns: repeat(4,1fr); gap: 7px; }
        .metric { background: #fff; border: 1px solid #dce3dc; border-radius: 6px; padding: 8px; break-inside: avoid; }
        .metric-label { color: #55625b; font-size: 7pt; }
        .metric-value { color: #1b2622; font-size: 12pt; font-weight: 800; margin-top: 3px; overflow-wrap: anywhere; }
        .metric-note { color: #6c776f; font-size: 6.7pt; margin-top: 2px; }
        .report-insight, .callout { background: #f3f8f4; border-left: 3px solid #17684a; padding: 8px 10px; border-radius: 0 5px 5px 0; break-inside: avoid; }
        .report-insight p { margin: 0 0 5px; }
        .report-insight p:last-child { margin-bottom: 0; }
        .report-callout { margin-top: 7px; font-size: 8pt; }
        .table-wrap { overflow: visible; }
        .report-chart { max-width: 165mm; margin: 0 auto; break-inside: avoid; }
        .report-chart svg { display: block; width: 100%; height: auto; }
        thead { display: table-header-group; }
        table { border-collapse: collapse; width: 100%; margin: 0 0 9px; font-size: 7.7pt; }
        th { background: #eef1ec; color: #33413a; text-align: left; font-weight: 700; padding: 6px 7px; border-bottom: 1px solid #cdd6cd; }
        th, td { overflow-wrap: anywhere; }
        .report-table th:nth-child(5), .report-table td:nth-child(5) { white-space: nowrap; }
        td { padding: 5px 7px; border-bottom: 1px solid #e8ebe5; vertical-align: top; }
        tbody tr:nth-child(even) { background: #fafbf8; }
        .report-note { color: #55625b; font-size: 7.5pt; margin: 6px 0 10px; }
        .report-method-note { background: #f7f8f5; border: 1px solid #e1e5de; border-radius: 5px; padding: 8px 10px; }
        .report-method-note p { margin: 0 0 5px; }
        .report-method-note p:last-child { margin-bottom: 0; }
        .report-subheading { margin: 8px 0 5px; font-weight: 700; color: #33413a; font-size: 8pt; }
        .report-signatures { display: grid; grid-template-columns: 1fr 1fr; gap: 35px; margin-top: 22px; break-inside: avoid; }
        .report-signatures div { display: flex; min-height: 68px; flex-direction: column; align-items: center; justify-content: space-between; text-align: center; font-size: 8pt; }
        .report-signatures strong { border-top: 1px solid #8d9a90; display: block; width: 85%; padding-top: 4px; }
        .empty-state { padding: 10px; color: #55625b; border: 1px dashed #cbd4cb; font-size: 8pt; }
        @media print { .report-insight, .metric, .report-signatures, table tr { break-inside: avoid; } }
    `;
}

function printReport() {
    const frame = $("pdfPrintFrame");
    if (!frame || !frame.contentWindow) {
        state.notify("Fitur pratinjau PDF tidak tersedia pada halaman ini.");
        return;
    }

    const now = new Date();
    const documentCode = `RPT-${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, "0")}${String(now.getDate()).padStart(2, "0")}`;
    const title = `Laporan_Analisis_SIBASTA_${documentCode}`;
    const documentHtml = `<!DOCTYPE html>
        <html lang="id"><head><meta charset="UTF-8"><title>${title}</title>
        <style>${printStyles()}</style></head>
        <body><main class="report-preview">${$("reportContent").innerHTML}</main></body></html>`;

    const printDocument = frame.contentWindow.document;
    printDocument.open();
    printDocument.write(documentHtml);
    printDocument.close();
    state.notify('Laporan siap dicetak. Pilih "Simpan sebagai PDF" pada dialog cetak.');

    window.setTimeout(() => {
        try {
            frame.contentWindow.focus();
            frame.contentWindow.print();
        } catch (error) {
            console.error("Gagal membuka dialog cetak laporan:", error);
            state.notify("Dialog cetak tidak dapat dibuka. Coba gunakan browser desktop.");
        }
    }, 250);
}

async function refreshReport({ exportAfterLoad = false } = {}) {
    const content = $("reportContent");
    const status = $("reportStatus");
    const requestId = ++state.requestId;
    if (status) status.textContent = "Memuat data laporan…";
    if (content) content.innerHTML = '<div class="empty-state">Sedang menyusun laporan dari database…</div>';

    try {
        const data = await getReportSummary(reportParameters());
        if (requestId !== state.requestId) return;
        renderReport(data);
        if (status) status.textContent = "Laporan diperbarui berdasarkan data terbaru.";
        if (exportAfterLoad) printReport();
    } catch (error) {
        if (requestId !== state.requestId) return;
        console.error("Gagal menyusun laporan:", error);
        if (content) {
            content.innerHTML = `<div class="alert alert-error">${escapeHtml(error.message || "Laporan gagal dimuat.")}</div>`;
        }
        if (status) status.textContent = "Laporan gagal diperbarui.";
        state.notify(error.message || "Laporan gagal dimuat.");
    }
}

export function initReports({ notify } = {}) {
    if (typeof notify === "function") state.notify = notify;

    $("downloadReport")?.addEventListener("click", () => {
        refreshReport({ exportAfterLoad: true });
    });

    window.addEventListener("sibasta:export-report", () => {
        refreshReport({ exportAfterLoad: true });
    });

    window.addEventListener("sibasta:navigate", (event) => {
        if (event.detail === "reports") refreshReport();
    });

    window.addEventListener("sibasta:data-changed", () => {
        if ($("page-reports")?.classList.contains("active")) refreshReport();
    });

    ["globalPeriod", "binomN", "binomK"].forEach((id) => {
        $(id)?.addEventListener("change", () => {
            if ($("page-reports")?.classList.contains("active")) refreshReport();
        });
    });
}
