/* Internal Order Support Dashboard Client */

document.addEventListener("DOMContentLoaded", () => {
  const searchForm = document.getElementById("order-search-form");
  const qInput = document.getElementById("order-q");
  const searchBySelect = document.getElementById("order-search-by");
  const statusSelect = document.getElementById("order-status-filter");
  const resetBtn = document.getElementById("reset-filters-btn");
  const tbody = document.getElementById("orders-tbody");
  const pageInfo = document.getElementById("pagination-info");
  const prevBtn = document.getElementById("prev-page-btn");
  const nextBtn = document.getElementById("next-page-btn");

  const replyModal = document.getElementById("reply-modal");
  const replyModalOid = document.getElementById("reply-modal-oid");
  const replyTemplateSelect = document.getElementById("reply-template-select");
  const replyTextarea = document.getElementById("reply-textarea");
  const copyReplyBtn = document.getElementById("copy-reply-btn");
  const closeReplyModal = document.getElementById("close-reply-modal");

  const csvModal = document.getElementById("csv-modal");
  const openCsvBtn = document.getElementById("open-csv-modal-btn");
  const closeCsvBtn = document.getElementById("close-csv-modal");
  const csvForm = document.getElementById("csv-upload-form");
  const csvFileInput = document.getElementById("csv-file-input");
  const csvResult = document.getElementById("csv-result");

  let currentPage = 1;
  let totalPages = 1;
  let activeFlag = "";
  let activeOrderIdForReply = "";

  // Animated Stat Counters
  document.querySelectorAll("[data-count-target]").forEach((el) => {
    const target = parseInt(el.dataset.countTarget || "0", 10);
    if (document.body.classList.contains("reduced-motion") || target === 0) {
      el.textContent = String(target);
      return;
    }
    const duration = 550;
    const start = performance.now();
    function tick(now) {
      const progress = Math.min(1, (now - start) / duration);
      el.textContent = String(Math.round(target * progress));
      if (progress < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });

  async function loadOrders(page = 1) {
    if (!tbody) return;
    const params = new URLSearchParams({
      q: qInput?.value.trim() || "",
      search_by: searchBySelect?.value || "all",
      status: statusSelect?.value || "",
      flag: activeFlag,
      page: String(page),
      per_page: "15",
    });

    const res = await fetch(`/api/orders?${params.toString()}`);
    const data = await res.json();
    currentPage = data.page;
    totalPages = data.total_pages;

    if (pageInfo) {
      pageInfo.textContent = `Page ${data.page} of ${data.total_pages} (${data.total} orders)`;
    }

    if (!data.orders || data.orders.length === 0) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; color:var(--text-muted); padding:2rem;">No matching orders found.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.orders
      .map((o) => {
        const syn = o.is_synthetic ? `<span style="font-size:0.7rem; color:var(--text-muted);">(SYN)</span>` : "";
        const delayFlag = o.flag_delayed_7d
          ? `<span class="status-badge" style="background:rgba(251,191,36,0.2); color:#fde68a;">&gt;7d</span>`
          : "";
        const ticketFlag = o.flag_multi_ticket
          ? `<span class="status-badge" style="background:rgba(248,113,113,0.2); color:#fca5a5;">Tickets</span>`
          : "";
        return `
        <tr>
          <td><strong>${o.order_id}</strong> ${syn}</td>
          <td>${o.customer_name}</td>
          <td>${o.customer_phone}</td>
          <td>${o.product}</td>
          <td>₹${Number(o.order_amount).toFixed(2)}</td>
          <td>${String(o.order_date).slice(0, 10)}</td>
          <td><span class="status-badge status-${o.order_status}">${o.order_status}</span></td>
          <td>${o.payment_status}</td>
          <td>${o.awb_number || "—"} ${delayFlag} ${ticketFlag}</td>
          <td><button type="button" class="btn btn-secondary btn-sm open-reply-btn" data-order-id="${o.order_id}">Reply</button></td>
        </tr>`;
      })
      .join("");
  }

  searchForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    loadOrders(1);
  });

  resetBtn?.addEventListener("click", () => {
    if (qInput) qInput.value = "";
    if (searchBySelect) searchBySelect.value = "all";
    if (statusSelect) statusSelect.value = "";
    activeFlag = "";
    loadOrders(1);
  });

  document.querySelectorAll(".filter-flag-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeFlag = btn.dataset.flag || "";
      loadOrders(1);
      window.DailyBrew.showToast(`Filtered by ${activeFlag === "delayed_7d" ? "Delayed > 7 Days" : "Multiple Open Tickets"}`);
    });
  });

  prevBtn?.addEventListener("click", () => {
    if (currentPage > 1) loadOrders(currentPage - 1);
  });

  nextBtn?.addEventListener("click", () => {
    if (currentPage < totalPages) loadOrders(currentPage + 1);
  });

  async function fetchSuggestedReply(orderId, template = "auto") {
    const res = await fetch(`/api/orders/${encodeURIComponent(orderId)}/suggested-reply?template=${encodeURIComponent(template)}`);
    const data = await res.json();
    if (res.ok && replyTextarea) {
      replyTextarea.value = data.reply_text;
      if (replyTemplateSelect && template === "auto") {
        replyTemplateSelect.value = data.template_type;
      }
    }
  }

  tbody?.addEventListener("click", async (e) => {
    const btn = e.target.closest(".open-reply-btn");
    if (!btn) return;
    activeOrderIdForReply = btn.dataset.orderId;
    if (replyModalOid) replyModalOid.textContent = activeOrderIdForReply;
    if (replyTemplateSelect) replyTemplateSelect.value = "auto";
    await fetchSuggestedReply(activeOrderIdForReply, "auto");
    replyModal?.classList.add("open");
  });

  replyTemplateSelect?.addEventListener("change", () => {
    if (activeOrderIdForReply) {
      fetchSuggestedReply(activeOrderIdForReply, replyTemplateSelect.value);
    }
  });

  copyReplyBtn?.addEventListener("click", async () => {
    if (!replyTextarea) return;
    await navigator.clipboard.writeText(replyTextarea.value);
    window.DailyBrew.showToast("Suggested reply copied to clipboard");
  });

  closeReplyModal?.addEventListener("click", () => replyModal?.classList.remove("open"));
  openCsvBtn?.addEventListener("click", () => csvModal?.classList.add("open"));
  closeCsvBtn?.addEventListener("click", () => csvModal?.classList.remove("open"));

  csvForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const file = csvFileInput?.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    if (csvResult) csvResult.textContent = "Uploading and validating CSV...";

    const res = await fetch("/api/orders/import-csv", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) {
      if (csvResult) csvResult.innerHTML = `<span style="color:var(--danger);">${data.error}</span>`;
      return;
    }
    if (csvResult) {
      csvResult.innerHTML = `
        <span style="color:var(--success);">Import complete:</span>
        Inserted: <strong>${data.inserted}</strong> |
        Duplicates skipped: <strong>${data.duplicates_skipped}</strong> |
        Invalid rows: <strong>${data.invalid_rows}</strong>
      `;
    }
    loadOrders(1);
  });
});
