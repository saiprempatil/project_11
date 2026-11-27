/* ========================================================
   ANTIGRAVITY-STYLE CURSOR — Canvas Particle Field
   Inspired by antigravity.google
   - Full-screen canvas overlay (pointer-events: none)
   - ~1200 tiny elongated dashes arranged in a grid
   - Each dash ORIENTS toward the mouse with fluid easing
   - Rainbow radial gradient palette + glow (like iron filings)
   - Custom glowing orb replaces the system cursor
======================================================== */
(function () {

  /* ── Cursor Styles (Restored System Cursor) ────────── */
  const hideStyle = document.createElement("style");
  hideStyle.textContent = `
    * { cursor: auto !important; }
  `;
  document.head.appendChild(hideStyle);

  /* ── Canvas overlay ────────────────────────────────── */
  const canvas = document.createElement("canvas");
  canvas.style.cssText = [
    "position:fixed", "top:0", "left:0",
    "width:100vw", "height:100vh",
    "pointer-events:none",
    "z-index:1",
    "mix-blend-mode:difference",
  ].join(";");
  document.body.appendChild(canvas);

  const ctx = canvas.getContext("2d");

  /* ── Particle grid ─────────────────────────────────── */
  const COLS = 60;   // High density grid
  const ROWS = 35;   // High density grid
  const DASH_LEN = 6;    // Smaller dashes
  const EASE = 0.055;
  const EASE_ORBIT = 0.018;

  let W = 0, H = 0;
  let particles = [];

  function resize() {
    W = canvas.width = window.innerWidth;
    H = canvas.height = window.innerHeight;
    buildParticles();
  }

  function buildParticles() {
    particles = [];
    const colStep = W / COLS;
    const rowStep = H / ROWS;
    for (let r = 0; r <= ROWS; r++) {
      for (let c = 0; c <= COLS; c++) {
        /* Add jitter so the grid feels less rigid */
        const jitterX = (Math.random() - 0.5) * colStep * 0.4;
        const jitterY = (Math.random() - 0.5) * rowStep * 0.4;
        const x = colStep * c + (colStep * 0.5) + jitterX;
        const y = rowStep * r + (rowStep * 0.5) + jitterY;

        /* rainbow colour based on position */
        const hue = (c / COLS) * 260 + (r / ROWS) * 60;
        particles.push({
          x, y,
          angle: Math.random() * Math.PI * 2,
          target: 0,
          orbit: Math.random() * Math.PI * 2,
          hue,
          dist: 0,
        });
      }
    }
  }

  window.addEventListener("resize", resize);
  resize();

  /* ── Mouse ─────────────────────────────────────────── */
  let mx = W * 0.5, my = H * 0.5;

  document.addEventListener("mousemove", e => { mx = e.clientX; my = e.clientY; });

  /* ── Mouse Velocity tracking ───────────────────────── */
  let lastMx = mx, lastMy = my;
  let mouseVel = 0;

  /* ── Colour & Opacity helper ──────────────────────── */
  function getParticleAlpha(dist) {
    /* Radius expands slightly with speed for a "wake" effect */
    const baseRadius = 220;
    const radius = baseRadius + mouseVel * 3;

    if (dist > radius) return 0;
    /* Sharper quartic falloff for a cleaner round edge */
    return Math.pow(1 - dist / radius, 4.0);
  }

  function particleColor(p, alpha) {
    /* HSLA for best vibrance in "difference" mode */
    const sat = 100; // Max saturation for rich colors
    const light = 50 + alpha * 15; // 50-65% lightness is ideal for difference contrast
    return `hsla(${p.hue % 360}, ${sat}%, ${light}%, ${0.5 + alpha * 0.5})`;
  }

  /* ── Draw ──────────────────────────────────────────── */
  function draw() {
    ctx.clearRect(0, 0, W, H);

    /* Track velocity for dynamic reveal radius */
    const dx = mx - lastMx;
    const dy = my - lastMy;
    const instantVel = Math.hypot(dx, dy);
    mouseVel += (instantVel - mouseVel) * 0.1; // smoothed
    lastMx = mx; lastMy = my;

    particles.forEach(p => {
      /* Update distance and visibility */
      p.dist = Math.hypot(mx - p.x, my - p.y);
      const alpha = getParticleAlpha(p.dist);

      if (alpha <= 0.01) {
        /* Angle still tracks so they are ready when revealed */
        p.target = Math.atan2(my - p.y, mx - p.x);
        return;
      }

      /* angle toward cursor */
      p.target = Math.atan2(my - p.y, mx - p.x);

      /* smooth rotate toward target */
      let diff = p.target - p.angle;
      diff = ((diff + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
      p.angle += diff * EASE;
      p.orbit += (p.target - p.orbit) * EASE_ORBIT;

      /* wobble amplitude scales with proximity */
      const proximity = alpha;
      const wobble = Math.sin(p.orbit * 1.7) * proximity * 0.25;
      const finalAngle = p.angle + wobble;

      const cos = Math.cos(finalAngle);
      const sin = Math.sin(finalAngle);

      /* dash length grows as cursor gets closer */
      const scale = 0.4 + proximity * 0.8;
      const dl = DASH_LEN * scale;

      ctx.save();
      ctx.strokeStyle = particleColor(p, alpha);
      ctx.lineWidth = 1.5 + proximity * 2.0;
      ctx.lineCap = "round";

      /* Glow only when very close */
      if (proximity > 0.5) {
        ctx.shadowColor = `hsl(${p.hue % 360}, 90%, 75%)`;
        ctx.shadowBlur = 2 + proximity * 6;
      }

      ctx.beginPath();
      ctx.moveTo(p.x - cos * dl, p.y - sin * dl);
      ctx.lineTo(p.x + cos * dl, p.y + sin * dl);
      ctx.stroke();
      ctx.restore();
    });

    requestAnimationFrame(draw);
  }

  draw();

})();

/* ======================================================== */

const menuBtn = document.getElementById("menu-btn");
const navLinks = document.getElementById("nav-links");

// Only run menu code if elements exist
if (menuBtn && navLinks) {
  const menuBtnIcon = menuBtn.querySelector("i");

  menuBtn.addEventListener("click", () => {
    navLinks.classList.toggle("open");

    const isOpen = navLinks.classList.contains("open");
    menuBtnIcon.setAttribute(
      "class",
      isOpen ? "ri-close-line" : "ri-menu-4-line"
    );
  });

  navLinks.addEventListener("click", () => {
    navLinks.classList.remove("open");
    menuBtnIcon.setAttribute("class", "ri-menu-4-line");
  });
}


const scrollRevealOption = {
  distance: "50px",
  origin: "bottom",
  duration: 1000,
};

ScrollReveal().reveal(".header__image img", {
  ...scrollRevealOption,
  origin: "right",
});
ScrollReveal().reveal(".header__content h2", {
  ...scrollRevealOption,
  delay: 500,
});
ScrollReveal().reveal(".header__content h1", {
  ...scrollRevealOption,
  delay: 1000,
});
ScrollReveal().reveal(".header__content p", {
  ...scrollRevealOption,
  delay: 1500,
});
ScrollReveal().reveal(".header__btn", {
  ...scrollRevealOption,
  delay: 2000,
});
ScrollReveal().reveal(".header__socials li", {
  ...scrollRevealOption,
  delay: 2500,
  interval: 500,
});