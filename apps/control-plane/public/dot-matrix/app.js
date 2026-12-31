"use strict";
(function () {
    const cv = document.getElementById("matrix-cv"), ctx = cv.getContext("2d");
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let mode = "ripple", mx = cv.width / 2, my = cv.height / 2, pulseT = 0, pulseX = cv.width / 2, pulseY = cv.height / 2;
    const cols = 32, rows = 14;
    cv.onpointermove = (e) => {
        const r = cv.getBoundingClientRect();
        mx = ((e.clientX - r.left) / r.width) * cv.width;
        my = ((e.clientY - r.top) / r.height) * cv.height;
    };
    const emit = (label, tx, ty) => {
        pulseT = 1;
        pulseX = tx ?? Math.random() * cv.width;
        pulseY = ty ?? Math.random() * cv.height;
        document.getElementById("ticker-msg").textContent = label;
        document.getElementById("kpi-lat").textContent =
            9 + Math.floor(Math.random() * 11) + "ms";
        document.getElementById("kpi-rps").textContent = String(440 + Math.floor(Math.random() * 90));
    };
    document.querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => {
        mode = b.dataset.mode;
        document
            .querySelectorAll("[data-mode]")
            .forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        emit("Mode switched -> " + mode.toUpperCase());
    }));
    document.getElementById("ping-btn").onclick = () => emit("Simulated MCP Streamable HTTP ping -> 200 OK");
    const nodes = [
        ["edge.worker", "OAuth 2.1 CIMD"],
        ["py.rag", "pgvector search"],
        ["ts.gateway", "SSE heartbeat"],
        ["kv.cache", "TTL 60s HIT"],
        ["media.queue", "ffmpeg idle"],
    ];
    const rEl = document.getElementById("routes");
    nodes.forEach(([id, sub], i) => {
        const b = document.createElement("button");
        b.className = "route";
        b.innerHTML = `<span><i class="dot"></i>${id}</span><span style="color:#8b949e">${sub}</span>`;
        b.onclick = () => emit(`PING ${id} (${sub}) -> ${10 + i * 3}ms OK`, ((i + 1) / (nodes.length + 1)) * cv.width, cv.height / 2);
        rEl.appendChild(b);
    });
    function draw(now) {
        const t = now / 1000;
        if (pulseT > 0)
            pulseT = Math.max(0, pulseT - 0.018);
        ctx.clearRect(0, 0, cv.width, cv.height);
        for (let r = 0; r < rows; r++) {
            for (let c = 0; c < cols; c++) {
                const x = ((c + 0.5) / cols) * cv.width, y = ((r + 0.5) / rows) * cv.height;
                const d = Math.hypot(x - mx, y - my), dp = Math.hypot(x - pulseX, y - pulseY);
                let e = 0;
                if (mode === "ripple")
                    e =
                        Math.max(0, 1 - d / 220) * 0.9 + Math.sin(d * 0.04 - t * 4) * 0.18;
                else if (mode === "wave")
                    e = 0.45 + 0.45 * Math.sin(c * 0.35 - t * 3.2 + r * 0.2);
                else
                    e = Math.max(0, 1 - d / 260);
                e += pulseT * Math.max(0, 1 - Math.abs(dp - (1 - pulseT) * 460) / 55);
                e = Math.max(0.06, Math.min(1, reduced ? 0.45 : e));
                const rad = 1.8 + e * 6.2;
                const hot = e > 0.68;
                ctx.fillStyle = hot
                    ? `rgba(255,176,0,${0.35 + e * 0.65})`
                    : `rgba(96,165,250,${0.12 + e * 0.58})`;
                ctx.beginPath();
                ctx.arc(x, y, rad, 0, Math.PI * 2);
                ctx.fill();
            }
        }
        requestAnimationFrame(draw);
    }
    requestAnimationFrame(draw);
})();
