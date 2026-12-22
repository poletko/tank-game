// Fits the game picture to the browser window without ever stretching it.
//
// Pygbag's own sizing reads the canvas shape while the canvas may still be its 1x1 placeholder, so the game can load
// squashed into a square. tools/web_build.py switches that sizing off (user_canvas_managed) and uses this instead:
// it waits for a real canvas size and measures again whenever the canvas, window or orientation changes.
// Open the page with ?info=1 to see the measured sizes and frame rate.
(() => {
    const canvas = document.getElementById('canvas');
    let shown = '';

    function fit() {
        const cw = canvas.width, ch = canvas.height;
        if (cw < 2 || ch < 2) return;       // still the placeholder
        const vw = window.innerWidth, vh = window.innerHeight;
        const k = Math.min(vw / cw, vh / ch);
        const w = Math.round(cw * k), h = Math.round(ch * k);
        Object.assign(canvas.style, {
            position: 'absolute', margin: '0', right: 'auto', bottom: 'auto',
            left: Math.floor((vw - w) / 2) + 'px', top: Math.floor((vh - h) / 2) + 'px',
            width: w + 'px', height: h + 'px',
        });
        shown = `window ${vw} x ${vh}   picture ${w} x ${h}   game ${cw} x ${ch}   density ${window.devicePixelRatio}`;
    }

    new MutationObserver(fit).observe(canvas, {attributes: true, attributeFilter: ['width', 'height']});
    window.addEventListener('resize', fit);
    // Safari can report the old size right after a rotation, so look again shortly after
    window.addEventListener('orientationchange', () => [0, 150, 500].forEach(ms => setTimeout(fit, ms)));
    window.addEventListener('pageshow', fit);
    fit();

    if (new URLSearchParams(location.search).get('info') === '1') {
        const box = document.createElement('div');
        box.id = 'displayinfo';
        box.style.cssText = 'position:fixed;left:0;bottom:0;z-index:1000000;padding:4px 8px;pointer-events:none;'
            + 'font:13px monospace;color:#fff;background:rgba(0,0,0,.75)';
        document.body.append(box);
        let frames = 0, since = performance.now();
        const tick = now => {
            frames++;
            if (now - since >= 1000) {
                box.textContent = `${shown}   ${Math.round(frames * 1000 / (now - since))} fps`;
                frames = 0;
                since = now;
            }
            requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
    }
})();
