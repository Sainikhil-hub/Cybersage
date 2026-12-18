/* CyberSage Interactive SaaS Behaviors & Light-Theme Chart.js Rendering */

document.addEventListener("DOMContentLoaded", () => {
    const shell = document.getElementById("csAppShell");
    const collapseBtn = document.getElementById("csCollapseBtn");
    const mobileMenuBtn = document.getElementById("csMobileMenuBtn");
    const mobileBackdrop = document.getElementById("csMobileBackdrop");

    if (shell && localStorage.getItem("cs_sidebar_collapsed") === "1" && window.innerWidth >= 992) {
        shell.classList.add("sidebar-collapsed");
    }

    if (collapseBtn && shell) {
        collapseBtn.addEventListener("click", () => {
            shell.classList.toggle("sidebar-collapsed");
            localStorage.setItem(
                "cs_sidebar_collapsed",
                shell.classList.contains("sidebar-collapsed") ? "1" : "0"
            );
        });
    }

    if (mobileMenuBtn && shell) {
        mobileMenuBtn.addEventListener("click", () => shell.classList.add("mobile-open"));
    }
    if (mobileBackdrop && shell) {
        mobileBackdrop.addEventListener("click", () => shell.classList.remove("mobile-open"));
    }

    // Animate numeric KPI counters smoothly
    document.querySelectorAll("[data-count-to]").forEach((el) => {
        const target = parseInt(el.getAttribute("data-count-to"), 10);
        if (isNaN(target) || target <= 0) return;
        const duration = 450;
        const startTime = performance.now();
        function step(now) {
            const progress = Math.min((now - startTime) / duration, 1);
            el.textContent = Math.round(progress * target);
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    });

    // Attach loading overlay to forms marked with data-cs-loading
    document.querySelectorAll("form[data-cs-loading]").forEach((form) => {
        form.addEventListener("submit", (e) => {
            if (!form.checkValidity()) return;
            const msg = form.getAttribute("data-cs-loading") || "Running CyberSage AI & Hindsight Memory...";
            showLoadingOverlay(msg);
        });
    });

    // Show toast container alerts cleanly if needed
    document.querySelectorAll("[data-copy-text]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const text = btn.getAttribute("data-copy-text") || "";
            const label = btn.getAttribute("data-copy-label") || "Copied to clipboard";
            copyToClipboard(text, label);
        });
    });
});

function showLoadingOverlay(message) {
    const overlay = document.getElementById("csLoadingOverlay");
    const label = document.getElementById("csLoadingMessage");
    if (label && message) label.textContent = message;
    if (overlay) overlay.classList.add("active");
}

function hideLoadingOverlay() {
    const overlay = document.getElementById("csLoadingOverlay");
    if (overlay) overlay.classList.remove("active");
}

function showToast(message, variant = "primary") {
    const container = document.getElementById("csToastContainer");
    if (!container || typeof bootstrap === "undefined") return;

    const iconMap = {
        success: "bi-check-circle-fill text-success",
        danger: "bi-exclamation-octagon-fill text-danger",
        warning: "bi-exclamation-triangle-fill text-warning",
        primary: "bi-info-circle-fill text-primary",
    };
    const iconCls = iconMap[variant] || iconMap.primary;

    const toastEl = document.createElement("div");
    toastEl.className = "toast align-items-center bg-white border shadow-sm";
    toastEl.setAttribute("role", "alert");
    toastEl.innerHTML = `
        <div class="d-flex align-items-center px-3 py-2">
            <i class="bi ${iconCls} me-2"></i>
            <div class="toast-body p-0 small text-dark flex-grow-1"></div>
            <button type="button" class="btn-close ms-2" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
    `;
    toastEl.querySelector(".toast-body").textContent = message;
    container.appendChild(toastEl);
    const instance = new bootstrap.Toast(toastEl, { delay: 3200 });
    toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    instance.show();
}

function copyToClipboard(text, label = "Copied to clipboard") {
    if (!navigator.clipboard) {
        showToast("Clipboard API unavailable in this browser.", "warning");
        return;
    }
    navigator.clipboard.writeText(text).then(
        () => showToast(`${label}: ${text}`, "success"),
        () => showToast("Unable to copy to clipboard.", "warning")
    );
}

/* Confirmation Modal Helper */
function openConfirmModal({ title, body, confirmText = "Confirm", onConfirm }) {
    const modalEl = document.getElementById("csConfirmModal");
    if (!modalEl || typeof bootstrap === "undefined") {
        if (onConfirm) onConfirm();
        return;
    }
    modalEl.querySelector("#csConfirmTitle").textContent = title || "Confirm Action";
    modalEl.querySelector("#csConfirmBody").textContent = body || "Are you sure you want to proceed?";
    const okBtn = modalEl.querySelector("#csConfirmOkBtn");
    okBtn.textContent = confirmText;

    const newBtn = okBtn.cloneNode(true);
    okBtn.parentNode.replaceChild(newBtn, okBtn);
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    newBtn.addEventListener("click", () => {
        modal.hide();
        if (onConfirm) onConfirm();
    });
    modal.show();
}

/* Light-Theme Chart.js Helpers */
function renderCsDoughnutChart(canvasId, labels, values, colors) {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    const total = values.reduce((acc, v) => acc + v, 0);
    if (total === 0) {
        el.parentElement.innerHTML =
            '<div class="text-secondary small text-center py-5">No incident records yet in this workspace.</div>';
        return;
    }
    new Chart(el, {
        type: "doughnut",
        data: {
            labels: labels,
            datasets: [
                {
                    data: values,
                    backgroundColor: colors,
                    borderColor: "#FFFFFF",
                    borderWidth: 2,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "64%",
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { color: "#475569", boxWidth: 11, padding: 14, font: { family: "Inter" } },
                },
            },
        },
    });
}

function renderCsBarChart(canvasId, labels, values, barColor) {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    if (!labels.length || values.every((v) => v === 0)) {
        el.parentElement.innerHTML =
            '<div class="text-secondary small text-center py-5">No category data recorded yet.</div>';
        return;
    }
    new Chart(el, {
        type: "bar",
        data: {
            labels: labels,
            datasets: [
                {
                    label: "Incidents",
                    data: values,
                    backgroundColor: barColor || "#2563EB",
                    borderRadius: 6,
                    maxBarThickness: 38,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    ticks: { color: "#64748B", font: { size: 11, family: "Inter" } },
                    grid: { display: false },
                },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#64748B", precision: 0, font: { family: "Inter" } },
                    grid: { color: "#F1F5F9" },
                },
            },
            plugins: { legend: { display: false } },
        },
    });
}

function renderCsLineChart(canvasId, labels, values) {
    const el = document.getElementById(canvasId);
    if (!el || typeof Chart === "undefined") return;
    if (!labels.length) {
        el.parentElement.innerHTML =
            '<div class="text-secondary small text-center py-5">No timeline data recorded yet.</div>';
        return;
    }
    new Chart(el, {
        type: "line",
        data: {
            labels: labels,
            datasets: [
                {
                    label: "Incidents Logged",
                    data: values,
                    borderColor: "#2563EB",
                    backgroundColor: "rgba(37, 99, 235, 0.1)",
                    fill: true,
                    tension: 0.3,
                    pointRadius: 4,
                    pointBackgroundColor: "#2563EB",
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    ticks: { color: "#64748B", font: { size: 11, family: "Inter" } },
                    grid: { display: false },
                },
                y: {
                    beginAtZero: true,
                    ticks: { color: "#64748B", precision: 0, font: { family: "Inter" } },
                    grid: { color: "#F1F5F9" },
                },
            },
            plugins: { legend: { display: false } },
        },
    });
}

function fillSimulatedOutcome(outcomeData) {
    if (!outcomeData) return;
    const findingsEl = document.getElementById("investigation_findings");
    const rootCauseEl = document.getElementById("confirmed_root_cause");
    const stepsEl = document.getElementById("resolution_steps");
    const statusEl = document.getElementById("outcome_status");
    const notesEl = document.getElementById("analyst_notes");

    if (findingsEl && outcomeData.findings) findingsEl.value = outcomeData.findings;
    if (rootCauseEl && outcomeData.root_cause) rootCauseEl.value = outcomeData.root_cause;
    if (stepsEl && Array.isArray(outcomeData.resolution_steps)) {
        stepsEl.value = outcomeData.resolution_steps.join("\n");
    }
    if (statusEl && outcomeData.outcome_status) statusEl.value = outcomeData.outcome_status;
    if (notesEl && !notesEl.value) {
        notesEl.value = "Verified within simulated CyberSage incident response walkthrough.";
    }
    showToast("Simulated findings and resolution populated.", "primary");
}
