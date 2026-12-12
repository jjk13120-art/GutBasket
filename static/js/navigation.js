/* Coordinated Page Transitions & Animated Navigation Indicator */

document.addEventListener("DOMContentLoaded", () => {
  const navLinksContainer = document.getElementById("nav-links");
  const indicator = document.getElementById("nav-indicator");
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const pageStage = document.getElementById("page-stage");

  function positionIndicator(targetLink) {
    if (!indicator || !navLinksContainer || !targetLink) return;
    if (window.innerWidth <= 768) return;
    const containerRect = navLinksContainer.getBoundingClientRect();
    const linkRect = targetLink.getBoundingClientRect();
    const left = linkRect.left - containerRect.left;
    indicator.style.width = `${linkRect.width}px`;
    indicator.style.transform = `translateX(${left - 4}px)`;
  }

  const activeLink = navLinksContainer?.querySelector(".nav-link.active");
  if (activeLink) {
    positionIndicator(activeLink);
    window.addEventListener("resize", () => positionIndicator(activeLink));
  } else if (indicator) {
    indicator.style.opacity = "0";
  }

  if (mobileMenuBtn && navLinksContainer) {
    mobileMenuBtn.addEventListener("click", () => {
      navLinksContainer.classList.toggle("mobile-open");
    });
  }

  // Ensure browser Back/Forward (bfcache) never leaves page-stage hidden
  window.addEventListener("pageshow", () => {
    if (pageStage) {
      pageStage.classList.remove("is-leaving");
      pageStage.classList.add("is-entering");
    }
  });

  // Smooth perspective exit transition before normal Flask navigation
  document.querySelectorAll("a[data-nav-link]").forEach((anchor) => {
    anchor.addEventListener("click", (e) => {
      if (
        e.metaKey ||
        e.ctrlKey ||
        e.shiftKey ||
        e.altKey ||
        anchor.target === "_blank"
      ) {
        return;
      }
      const href = anchor.getAttribute("href");
      if (!href || href.startsWith("#")) return;
      if (document.body.classList.contains("reduced-motion")) return;

      e.preventDefault();
      if (pageStage) {
        pageStage.classList.remove("is-entering");
        pageStage.classList.add("is-leaving");
      }
      setTimeout(() => {
        window.location.href = href;
      }, 175);
    });
  });
});
