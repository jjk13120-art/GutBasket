/* Global 3D Parallax, Universal Interactive Tilt Cards, Specular Sheen, & Offscreen Optimization */

document.addEventListener("DOMContentLoaded", () => {
  const prefersReduced = () =>
    document.body.classList.contains("reduced-motion") ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 1. Global Ambient 3D World Mouse & Scroll Parallax
  const ambientWorld = document.getElementById("ambient-3d-world");
  if (ambientWorld) {
    let mouseRaf = null;
    window.addEventListener(
      "pointermove",
      (e) => {
        if (prefersReduced() || e.pointerType === "touch") return;
        if (mouseRaf) cancelAnimationFrame(mouseRaf);
        mouseRaf = requestAnimationFrame(() => {
          const nx = e.clientX / window.innerWidth - 0.5;
          const ny = e.clientY / window.innerHeight - 0.5;
          ambientWorld.style.setProperty("--mx", nx.toFixed(3));
          ambientWorld.style.setProperty("--my", ny.toFixed(3));
        });
      },
      { passive: true }
    );

    let scrollRaf = null;
    window.addEventListener(
      "scroll",
      () => {
        if (prefersReduced()) return;
        if (scrollRaf) cancelAnimationFrame(scrollRaf);
        scrollRaf = requestAnimationFrame(() => {
          ambientWorld.style.setProperty("--sy", `${window.scrollY.toFixed(1)}px`);
        });
      },
      { passive: true }
    );
  }

  // 2. 3D Hero Parallax
  const heroStage = document.getElementById("hero-3d-stage");
  const heroRig = document.getElementById("hero-3d-rig");
  if (heroStage && heroRig) {
    let rafId = null;
    heroStage.addEventListener("pointermove", (e) => {
      if (prefersReduced() || e.pointerType === "touch") return;
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(() => {
        const rect = heroStage.getBoundingClientRect();
        const nx = (e.clientX - rect.left) / rect.width - 0.5;
        const ny = (e.clientY - rect.top) / rect.height - 0.5;
        heroRig.style.setProperty("--hero-ry", `${(nx * 22).toFixed(2)}deg`);
        heroRig.style.setProperty("--hero-rx", `${(-ny * 18).toFixed(2)}deg`);
      });
    });

    heroStage.addEventListener("pointerleave", () => {
      heroRig.style.setProperty("--hero-ry", "-10deg");
      heroRig.style.setProperty("--hero-rx", "6deg");
    });
  }

  // 3. Universal Interactive 3D Tilt Cards + Dynamic Specular Spotlight
  function bindTiltCard(card) {
    let rafId = null;
    const maxTilt = parseFloat(card.dataset.tiltMax || "10");

    card.addEventListener("pointermove", (e) => {
      if (prefersReduced() || e.pointerType === "touch") return;
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(() => {
        const rect = card.getBoundingClientRect();
        const px = (e.clientX - rect.left) / rect.width;
        const py = (e.clientY - rect.top) / rect.height;
        const nx = px - 0.5;
        const ny = py - 0.5;
        card.style.setProperty("--ry", `${(nx * maxTilt).toFixed(2)}deg`);
        card.style.setProperty("--rx", `${(-ny * maxTilt).toFixed(2)}deg`);
        card.style.setProperty("--ty", "-6px");
        card.style.setProperty("--spot-x", `${(px * 100).toFixed(1)}%`);
        card.style.setProperty("--spot-y", `${(py * 100).toFixed(1)}%`);
      });
    });

    card.addEventListener("pointerleave", () => {
      card.style.setProperty("--ry", "0deg");
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ty", "0px");
    });

    card.addEventListener(
      "touchstart",
      () => {
        if (!prefersReduced()) card.style.setProperty("--ty", "-4px");
      },
      { passive: true }
    );
    card.addEventListener(
      "touchend",
      () => {
        card.style.setProperty("--ty", "0px");
      },
      { passive: true }
    );
  }

  document.querySelectorAll("[data-tilt-card]").forEach(bindTiltCard);

  // 4. Staggered 3D Reveal & Offscreen Animation Pausing
  const revealItems = document.querySelectorAll(".reveal-up");
  if ("IntersectionObserver" in window) {
    const revealObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    revealItems.forEach((el, idx) => {
      el.style.transitionDelay = `${Math.min(idx * 55, 280)}ms`;
      revealObs.observe(el);
    });

    if (heroStage) {
      const heroObs = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          heroStage.classList.toggle("is-offscreen", !entry.isIntersecting);
        });
      });
      heroObs.observe(heroStage);
    }
  } else {
    revealItems.forEach((el) => el.classList.add("is-visible"));
  }
});
