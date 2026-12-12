/* Storefront Catalog Filtering & Add-to-Cart Interactions */

document.addEventListener("DOMContentLoaded", () => {
  // Category filter pills
  const filterContainer = document.getElementById("category-filters");
  if (filterContainer) {
    filterContainer.addEventListener("click", (e) => {
      const btn = e.target.closest(".filter-pill");
      if (!btn) return;
      filterContainer.querySelectorAll(".filter-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const category = btn.dataset.category;
      document.querySelectorAll("#catalog-grid .product-card").forEach((card) => {
        const match = category === "all" || card.dataset.category === category;
        card.style.display = match ? "flex" : "none";
      });
    });
  }

  // Add to cart buttons
  document.querySelectorAll(".add-to-cart-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const productId = btn.dataset.productId;
      let quantity = 1;
      if (btn.dataset.qtySource) {
        const qtyInput = document.getElementById(btn.dataset.qtySource);
        quantity = Math.max(1, parseInt(qtyInput?.value || "1", 10) || 1);
      }

      const originalText = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Adding...";

      try {
        const res = await fetch("/api/cart/add", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ product_id: productId, quantity }),
        });
        const data = await res.json();
        if (!res.ok) {
          window.DailyBrew.showToast(data.error || "Could not add item.");
        } else {
          window.DailyBrew.updateCartBadge(data.item_count);
          btn.textContent = "Added ✓";
          window.DailyBrew.showToast("Added to your Daily Brew cart");
          setTimeout(() => {
            btn.textContent = originalText;
            btn.disabled = false;
          }, 900);
          return;
        }
      } catch {
        window.DailyBrew.showToast("Network error while adding to cart.");
      }
      btn.textContent = originalText;
      btn.disabled = false;
    });
  });
});
