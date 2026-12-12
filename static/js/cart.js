/* Cart Page Interactions: Quantity Update, Remove, Promo Code, Clear */

document.addEventListener("DOMContentLoaded", () => {
  const cartRoot = document.getElementById("cart-root");
  if (!cartRoot) return;

  function renderCart(cart) {
    window.DailyBrew.updateCartBadge(cart.item_count);
    if (!cart.items || cart.items.length === 0) {
      cartRoot.innerHTML = `
        <div class="glass-card" style="padding:3rem; text-align:center;">
          <h2>Your cart is currently empty</h2>
          <p style="color:var(--text-muted); margin-bottom:1.5rem;">Explore our small-batch roasts and precision brewing gear.</p>
          <a href="/products" class="btn btn-primary" data-nav-link>Browse Products</a>
        </div>`;
      return;
    }

    const itemsHtml = cart.items
      .map(
        (item) => `
      <div class="cart-item" data-product-id="${item.id}">
        <img src="${item.image}" alt="${item.name}" style="width:72px; height:72px; object-fit:contain;" />
        <div>
          <h3 style="margin:0 0 0.25rem; font-size:1rem;">${item.name}</h3>
          <span style="color:var(--text-muted); font-size:0.84rem;">₹${item.unit_price.toFixed(0)} each</span>
        </div>
        <div class="qty-control">
          <button type="button" class="qty-btn" data-qty-delta="-1" data-product-id="${item.id}" aria-label="Decrease quantity">−</button>
          <span>${item.quantity}</span>
          <button type="button" class="qty-btn" data-qty-delta="1" data-product-id="${item.id}" aria-label="Increase quantity">+</button>
        </div>
        <div style="text-align:right;">
          <div style="font-weight:700; color:var(--accent-gold-bright);">₹${item.line_total.toFixed(2)}</div>
          <button type="button" class="btn btn-secondary btn-sm remove-item-btn" data-product-id="${item.id}" style="margin-top:0.35rem;">Remove</button>
        </div>
      </div>`
      )
      .join("");

    const shippingText = cart.shipping_fee === 0 ? "FREE" : `₹${cart.shipping_fee.toFixed(2)}`;
    cartRoot.innerHTML = `
      <div class="cart-layout">
        <div class="glass-card" id="cart-items-list">${itemsHtml}</div>
        <aside class="glass-card" style="padding:1.5rem;">
          <h2 style="margin-top:0;">Order Summary</h2>
          <div style="display:flex; flex-direction:column; gap:0.65rem; font-size:0.92rem;">
            <div style="display:flex; justify-content:space-between;"><span>Subtotal</span><strong>₹${cart.subtotal.toFixed(2)}</strong></div>
            <div style="display:flex; justify-content:space-between; color:var(--success);"><span>Product Savings</span><span>−₹${cart.product_savings.toFixed(2)}</span></div>
            <div style="display:flex; justify-content:space-between; color:var(--accent-gold-bright);"><span>Promo Discount</span><span>−₹${cart.promo_discount.toFixed(2)}</span></div>
            <div style="display:flex; justify-content:space-between;"><span>Shipping</span><span>${shippingText}</span></div>
            <hr style="border:none; border-top:1px solid var(--border-subtle); width:100%;" />
            <div style="display:flex; justify-content:space-between; font-size:1.15rem;">
              <strong>Total</strong>
              <strong style="color:var(--accent-gold-bright);">₹${cart.total.toFixed(2)}</strong>
            </div>
          </div>
          <form id="promo-form" style="display:flex; gap:0.5rem; margin-top:1.25rem;">
            <input type="text" id="promo-input" class="input-field" placeholder="Promo code (e.g. BREW15)" value="${cart.applied_promo || ""}" />
            <button type="submit" class="btn btn-secondary btn-sm">Apply</button>
          </form>
          <button type="button" id="clear-cart-btn" class="btn btn-secondary" style="width:100%; margin-top:1rem;">Clear Cart</button>
        </aside>
      </div>`;
  }

  async function postJson(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    return res.json();
  }

  cartRoot.addEventListener("click", async (e) => {
    const qtyBtn = e.target.closest(".qty-btn");
    if (qtyBtn) {
      const pid = qtyBtn.dataset.productId;
      const delta = parseInt(qtyBtn.dataset.qtyDelta, 10);
      const currentSpan = qtyBtn.parentElement.querySelector("span");
      const currentQty = parseInt(currentSpan?.textContent || "1", 10);
      const nextQty = currentQty + delta;
      const updated = await postJson("/api/cart/update", { product_id: pid, quantity: nextQty });
      renderCart(updated);
      return;
    }

    const remBtn = e.target.closest(".remove-item-btn");
    if (remBtn) {
      const updated = await postJson("/api/cart/remove", { product_id: remBtn.dataset.productId });
      renderCart(updated);
      window.DailyBrew.showToast("Item removed from cart");
      return;
    }

    if (e.target.id === "clear-cart-btn") {
      const updated = await postJson("/api/cart/clear");
      renderCart(updated);
      window.DailyBrew.showToast("Cart cleared");
    }
  });

  cartRoot.addEventListener("submit", async (e) => {
    if (e.target.id === "promo-form") {
      e.preventDefault();
      const code = document.getElementById("promo-input")?.value || "";
      const updated = await postJson("/api/cart/promo", { code });
      renderCart(updated);
      window.DailyBrew.showToast(
        updated.applied_promo ? `Promo ${updated.applied_promo} applied!` : "Promo code not applicable (BREW15 requires ₹999+)"
      );
    }
  });
});
