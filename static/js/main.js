/* Global utilities: Toast notifications, Cart badge sync, Reduced Motion toggle */

window.DailyBrew = window.DailyBrew || {};

window.DailyBrew.showToast = function (message, duration = 2800) {
  const stack = document.getElementById("toast-stack");
  if (!stack) return;
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.textContent = message;
  stack.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(8px)";
    toast.style.transition = "all 220ms ease";
    setTimeout(() => toast.remove(), 240);
  }, duration);
};

window.DailyBrew.updateCartBadge = function (count) {
  const badge = document.getElementById("nav-cart-count");
  if (badge) {
    const n = Number(count ?? 0);
    badge.textContent = String(n);
    badge.classList.toggle("is-empty", n <= 0);
  }
};

document.addEventListener("DOMContentLoaded", () => {
  const toggleBtn = document.getElementById("reduced-motion-toggle");
  const saved = localStorage.getItem("db_reduced_motion") === "true";

  const applyMotionPref = (reduced) => {
    document.body.classList.toggle("reduced-motion", reduced);
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-pressed", String(reduced));
      const label = toggleBtn.querySelector(".motion-label");
      if (label) label.textContent = reduced ? "Reduced" : "Motion";
    }
  };

  applyMotionPref(saved);

  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      const next = !document.body.classList.contains("reduced-motion");
      localStorage.setItem("db_reduced_motion", String(next));
      applyMotionPref(next);
      window.DailyBrew.showToast(next ? "Reduced motion enabled" : "3D motion enabled");
    });
  }
});
