"use strict";
(() => {
    const STEPS = [
        {
            n: "0/8",
            title: "AI Slop (Before)",
            sub: "Generic purple gradient, emojis, 3 clashing pills, rainbow card borders.",
            heading: "🚀 Say it. Your AI invokes the tool. ✨",
            cta: "Start your first server →",
        },
        {
            n: "1/8",
            title: "Visual hierarchy",
            sub: "One big line, one button — zero clutter.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "2/8",
            title: "12-column grid",
            sub: "Lines every headline, button, and nav mark up cleanly.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "3/8",
            title: "Type scale",
            sub: "Cuts nine random font sizes down to three (76 / 17 / 15).",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "4/8",
            title: "One accent color",
            sub: "Deep calm dark mode — everything else goes quiet.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "5/8",
            title: "WebGL / 3D hero",
            sub: "Real translucent glass tool cards fanned in 3D perspective.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "6/8",
            title: "Staggered reveal",
            sub: "Light-beam wipe brings every character in letter by letter.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "7/8",
            title: "Scroll-linked motion",
            sub: "Scrub the slider below to transition night into day.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
        {
            n: "8/8",
            title: "Micro-interactions",
            sub: "Hover or click the button — illuminated border answers back.",
            heading: "Route it. Your AI invokes the tool.",
            cta: "Start your first server",
        },
    ];
    const CARDS = [
        {
            tag: "MCP Tool",
            name: "SQL Sandbox",
            meta: "12 ms · RO",
            bg: "linear-gradient(155deg,#1d4ed8,#0ea5e9)",
        },
        {
            tag: "Verifier",
            name: "Git Diff",
            meta: "4 checks",
            bg: "linear-gradient(155deg,#0f766e,#14b8a6)",
        },
        {
            tag: "Browser",
            name: "Playwright",
            meta: "Chromium",
            bg: "linear-gradient(155deg,#4338ca,#818cf8)",
        },
        {
            tag: "Security",
            name: "Vault Proxy",
            meta: "0 leaks",
            bg: "linear-gradient(155deg,#7e22ce,#c084fc)",
        },
        {
            tag: "Runtime",
            name: "Py Worker",
            meta: "Isolated",
            bg: "linear-gradient(155deg,#be185d,#fb7185)",
        },
        {
            tag: "Docs",
            name: "Vector RAG",
            meta: "Local",
            bg: "linear-gradient(155deg,#1e293b,#64748b)",
        },
        {
            tag: "Deploy",
            name: "Edge Gate",
            meta: "Draft PR",
            bg: "linear-gradient(155deg,#065f46,#34d399)",
        },
    ];
    const dashBar = document.getElementById("dashBar");
    const stepCount = document.getElementById("stepCount");
    const stepTitle = document.getElementById("stepTitle");
    const stepSub = document.getElementById("stepSub");
    const heroHeading = document.getElementById("heroHeading");
    const ctaLabel = document.querySelector(".cta-label");
    const beam = document.getElementById("beam");
    const cardFan = document.getElementById("cardFan");
    const scrub = document.getElementById("scrollScrub");
    const dayBand = document.getElementById("dayBand");
    const modal = document.getElementById("skillModal");
    const checkGrid = document.getElementById("checkGrid");
    let cur = 8;
    // Build dashes 1..8
    for (let i = 1; i <= 8; i++) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "dash";
        b.setAttribute("role", "tab");
        b.setAttribute("aria-label", `Step ${i}: ${STEPS[i].title}`);
        b.addEventListener("click", () => setStep(i));
        dashBar.appendChild(b);
    }
    // Build 3D card fan
    const cardEls = CARDS.map((c, idx) => {
        const el = document.createElement("div");
        el.className = "glass-card";
        el.style.background = c.bg;
        el.innerHTML = `<div class="gc-tag">${c.tag}</div><div class="gc-name">${c.name}</div><div class="gc-meta">${c.meta}</div>`;
        cardFan.appendChild(el);
        return el;
    });
    function fanLayout(mx = 0, my = 0) {
        const mid = (cardEls.length - 1) / 2;
        cardEls.forEach((el, i) => {
            const off = i - mid;
            const rx = off * 9.5 + mx * 6;
            const tx = off * 40 + mx * 12;
            const ty = Math.abs(off) * 14 + my * 8;
            const tz = -Math.abs(off) * 28;
            el.style.zIndex = String(10 - Math.round(Math.abs(off)));
            el.style.transform = `translate3d(${tx}px, ${ty}px, ${tz}px) rotateZ(${rx}deg) rotateY(${mx * 10 - off * 4}deg)`;
        });
    }
    fanLayout();
    cardFan.addEventListener("pointermove", (e) => {
        const r = cardFan.getBoundingClientRect();
        const mx = ((e.clientX - r.left) / r.width - 0.5) * 2;
        const my = ((e.clientY - r.top) / r.height - 0.5) * 2;
        fanLayout(mx, my);
    });
    cardFan.addEventListener("pointerleave", () => fanLayout());
    function renderHeading(text, stagger) {
        if (!stagger) {
            heroHeading.classList.remove("stagger");
            heroHeading.textContent = text;
            return;
        }
        heroHeading.innerHTML = "";
        heroHeading.classList.add("stagger");
        [...text].forEach((ch, idx) => {
            const s = document.createElement("span");
            s.className = "char";
            s.textContent = ch === " " ? " " : ch;
            s.style.transitionDelay = `${Math.min(idx * 18, 480)}ms`;
            heroHeading.appendChild(s);
        });
        requestAnimationFrame(() => requestAnimationFrame(() => heroHeading.classList.remove("stagger")));
    }
    function applyDay(val) {
        const f = val / 100;
        dayBand.style.setProperty("--day", f.toFixed(2));
        const ink = f > 0.45 ? "#101018" : "#d4d0e6";
        dayBand.style.setProperty("--band-ink", ink);
    }
    scrub.addEventListener("input", () => applyDay(Number(scrub.value)));
    applyDay(0);
    function setStep(n) {
        cur = Math.max(0, Math.min(8, n));
        document.body.dataset.step = String(cur);
        const meta = STEPS[cur];
        stepCount.textContent = meta.n;
        stepTitle.textContent = meta.title;
        stepSub.textContent = meta.sub;
        ctaLabel.textContent = meta.cta;
        [...dashBar.children].forEach((d, idx) => {
            const sn = idx + 1;
            d.classList.toggle("on", cur >= sn);
            d.classList.toggle("cur", cur === sn);
            d.setAttribute("aria-selected", String(cur === sn));
        });
        if (cur === 6) {
            beam.classList.remove("sweep");
            void beam.offsetWidth;
            beam.classList.add("sweep");
            renderHeading(meta.heading, true);
        }
        else {
            renderHeading(meta.heading, false);
        }
        if (cur === 7) {
            scrub.value = "78";
            applyDay(78);
        }
        else if (cur === 8) {
            scrub.value = "12";
            applyDay(12);
        }
    }
    // Modal checklist
    checkGrid.innerHTML = STEPS.slice(1)
        .map((s) => `<li>✓ ${s.title}</li>`)
        .join("");
    document.getElementById("primaryCta").addEventListener("click", () => {
        if (cur >= 8)
            modal.hidden = false;
        else
            setStep(cur + 1);
    });
    document.getElementById("closeModal").addEventListener("click", () => {
        modal.hidden = true;
    });
    modal.addEventListener("click", (e) => {
        if (e.target === modal)
            modal.hidden = true;
    });
    document.getElementById("prevBtn").addEventListener("click", () => setStep(cur - 1));
    document.getElementById("nextBtn").addEventListener("click", () => setStep(cur + 1));
    document.getElementById("slopBtn").addEventListener("click", () => setStep(cur === 0 ? 8 : 0));
    window.addEventListener("keydown", (e) => {
        if (e.key === "ArrowRight")
            setStep(cur + 1);
        else if (e.key === "ArrowLeft")
            setStep(cur - 1);
        else if (e.key === "Escape")
            modal.hidden = true;
    });
    setStep(8);
})();
