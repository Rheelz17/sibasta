import {$} from "./data-state.js";

export function periodSelection(id) {
    const group = $(id);
    return {
        period: group.querySelector("[data-period-range]").value,
        granularity: group.querySelector("[data-period-kind]").value,
    };
}

export function bindPeriodFilter(id, onChange, {grouping = false} = {}) {
    const group = $(id);
    const kind = group.querySelector("[data-period-kind]");
    const range = group.querySelector("[data-period-range]");
    const options = Array.from(range.options);
    const remembered = {week: range.value, month: range.dataset.monthlyDefault};
    let currentKind = kind.value;

    function updateOptions(preferred) {
        const allowed = options.filter(option => option.dataset.kind === currentKind || option.dataset.kind === "all");
        range.replaceChildren(...allowed);
        range.value = allowed.some(option => option.value === preferred) ? preferred : remembered[currentKind];
    }

    updateOptions(range.value);
    kind.addEventListener("change", () => {
        const previous = range.value;
        remembered[currentKind] = previous;
        currentKind = kind.value;
        updateOptions(previous);
        if (grouping || previous !== range.value) onChange();
    });
    range.addEventListener("change", () => onChange());
}

export function analysisLoader(id, load, render, {onError} = {}) {
    const status = $(id).querySelector("[data-period-status]");
    let pending;

    async function refresh(...args) {
        pending?.abort();
        const request = new AbortController();
        pending = request;
        status.textContent = "Memuat data…";

        try {
            const data = await load(request.signal, ...args);
            if (request.signal.aborted) return;
            render(data, ...args);
            status.textContent = "";
        } catch (error) {
            if (request.signal.aborted) return;
            const message = error.message || "Data gagal dimuat.";
            const retry = document.createElement("button");
            retry.type = "button";
            retry.className = "btn btn-xs";
            retry.textContent = "Coba lagi";
            retry.addEventListener("click", () => refresh(...args));
            status.replaceChildren(message, " ", retry);
            onError?.(message, ...args);
        } finally {
            if (pending === request) pending = null;
        }
    }

    return refresh;
}
