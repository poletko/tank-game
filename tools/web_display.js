// Fits the game picture to the browser window without ever stretching or zooming it, and explains a failed start.
//
// Pygbag's own sizing reads the canvas shape while the canvas may still be its 1x1 placeholder, so the game can load
// squashed into a square. tools/web_build.py switches that sizing off (user_canvas_managed) and uses this instead:
// it waits for a real canvas size and measures again whenever the canvas, window or orientation changes.
// Open the page with ?info=1 to see the measured sizes and frame rate.
(() => {
    const BUILD = '@BUILD@';
    const canvas = document.getElementById('canvas');
    const problems = [];
    let shown = 'no picture yet', started = false, clicked = 0;

    // window.innerWidth shrinks when an iPad page is zoomed; a fixed full-size element keeps the unzoomed size
    const probe = document.createElement('div');
    probe.style.cssText = 'position:fixed;inset:0;visibility:hidden;pointer-events:none';
    document.body.append(probe);

    function fit() {
        const cw = canvas.width, ch = canvas.height;
        if (cw < 2 || ch < 2) return;       // still the placeholder
        started = true;
        const vw = probe.offsetWidth, vh = probe.offsetHeight;
        const k = Math.min(vw / cw, vh / ch);
        const w = Math.round(cw * k), h = Math.round(ch * k);
        Object.assign(canvas.style, {
            position: 'fixed', margin: '0', right: 'auto', bottom: 'auto',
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

    // pinching must not zoom the page during a game (Safari ignores user-scalable=no)
    for (const name of ['gesturestart', 'gesturechange'])
        document.addEventListener(name, e => e.preventDefault(), {passive: false});

    // The runtime knows a key only by event.code. Some iPad and keyboard combinations send arrow keys without it, under
    // other names, or only their release; such events are replaced with complete ones before the runtime sees them.
    const ARROWS = {Up: 38, Down: 40, Left: 37, Right: 39};
    const repaired = new WeakSet(), pressed = new Set();
    let lastKey = '';
    const send = (type, name, like) => {
        const e = new KeyboardEvent(type, {
            key: 'Arrow' + name, code: 'Arrow' + name, keyCode: ARROWS[name], which: ARROWS[name], bubbles: true, cancelable: true,
            repeat: like.repeat, shiftKey: like.shiftKey, ctrlKey: like.ctrlKey, altKey: like.altKey, metaKey: like.metaKey,
        });
        repaired.add(e);
        (like.target || document.body).dispatchEvent(e);
    };
    const checkKey = e => {
        if (repaired.has(e)) return;
        const down = e.type === 'keydown';
        lastKey = `${down ? 'down' : 'up'} ${e.key || '-'}/${e.code || '-'}/${e.keyCode}`;
        const found = /^(?:Arrow|UIKeyInput)?(Up|Down|Left|Right)(?:Arrow)?$/.exec(e.key || '') || /^Arrow(Up|Down|Left|Right)$/.exec(e.code || '');
        if (!found) return;
        const name = found[1], missed = !down && !pressed.has(name);
        if (down) pressed.add(name); else pressed.delete(name);
        if (e.code === 'Arrow' + name && !missed) return;       // a complete event
        e.stopImmediatePropagation();
        e.preventDefault();
        if (missed) {                                           // released without ever being pressed: a short press
            send('keydown', name, e);
            setTimeout(() => send('keyup', name, e), 80);
        } else send(e.type, name, e);
    };
    window.addEventListener('keydown', checkKey, true);
    window.addEventListener('keyup', checkKey, true);
    window.addEventListener('blur', () => pressed.clear());

    // Safari on an iPad can keep the up and down arrows for scrolling the page. It leaves them alone while a text field has
    // the focus, so with ?keys=field an invisible one holds it (inputmode none: no on-screen keyboard).
    if (new URLSearchParams(location.search).get('keys') === 'field') {
        const field = document.createElement('textarea');
        field.id = 'keyfield';
        for (const [name, value] of Object.entries({inputmode: 'none', autocomplete: 'off', autocorrect: 'off',
            autocapitalize: 'off', spellcheck: 'false', 'aria-hidden': 'true'})) field.setAttribute(name, value);
        field.style.cssText = 'position:fixed;left:50%;top:50%;width:2px;height:2px;padding:0;border:0;opacity:0;font-size:16px;'
            + 'resize:none;pointer-events:none;z-index:-1';
        document.body.append(field);
        const hold = () => {
            if (document.activeElement !== field) field.focus({preventScroll: true});
            field.value = '';
        };
        for (const name of ['pointerup', 'touchend', 'click', 'keyup']) window.addEventListener(name, hold);
        window.addEventListener('focus', hold);
        hold();
    }

    // Clicks and touches for the game's own buttons, in fractions of the picture; tanks.py collects them every frame
    let taps = [], down = null;
    const tap = (kind, e) => {
        const r = canvas.getBoundingClientRect();
        const at = `${kind},${((e.clientX - r.left) / r.width).toFixed(5)},${((e.clientY - r.top) / r.height).toFixed(5)}`;
        if (kind === 'move' && taps.length && taps[taps.length - 1].startsWith('move')) taps.pop();
        if (taps.length < 50) taps.push(at);
    };
    window.addEventListener('pointerdown', e => {
        if (!started || down !== null || e.button !== 0) return;
        down = e.pointerId;
        tap('down', e);
    }, true);
    window.addEventListener('pointermove', e => { if (e.pointerId === down) tap('move', e); }, true);
    for (const name of ['pointerup', 'pointercancel'])
        window.addEventListener(name, e => {
            if (e.pointerId !== down) return;
            down = null;
            tap('up', e);
        }, true);
    window.tankPointerTake = () => {
        const all = taps.join(' ');
        taps = [];
        return all;
    };

    // ---- when the game does not start, say why instead of leaving a black page

    const note = text => { if (problems.length < 6) problems.push(String(text).slice(0, 300)); };
    window.addEventListener('error', e => note(e.message || `could not load ${e.target && (e.target.src || e.target.href)}`), true);
    window.addEventListener('unhandledrejection', e => note(e.reason));

    // Pygbag waits for a "click" before starting, but Safari on an iPad sends none for a tap on a plain label, and
    // ignores one made while still loading. Any touch, click or key counts here, and is passed on once pygbag is ready.
    const touched = () => { clicked = clicked || performance.now(); };
    for (const name of ['pointerdown', 'touchend', 'click', 'keydown']) window.addEventListener(name, touched, true);
    const starter = setInterval(() => {
        if (started) clearInterval(starter);
        else if (clicked && window.MM && !window.MM.UME) window.MM.UME = 1;
    }, 100);

    const report = document.createElement('pre');
    report.id = 'startreport';
    report.style.cssText = 'display:none;position:fixed;left:5%;top:5%;width:90%;max-height:85%;overflow:auto;z-index:1000001;'
        + 'margin:0;padding:16px;box-sizing:border-box;white-space:pre-wrap;font:14px monospace;color:#fff;background:#402020;'
        + 'user-select:text;-webkit-user-select:text';
    document.body.append(report);
    setInterval(() => {
        if (started) { report.style.display = 'none'; return; }
        if (!clicked || performance.now() - clicked < 15000) return;
        const rows = document.querySelectorAll('#terminal .xterm-rows > div');
        const lines = [...rows].map(r => r.textContent.trimEnd()).filter(Boolean).slice(-30);
        report.textContent = ['The game has not started. Please send a screenshot of this page.', '',
            `build ${BUILD}`, navigator.userAgent,
            `window ${probe.offsetWidth} x ${probe.offsetHeight}   canvas ${canvas.width} x ${canvas.height}   density ${window.devicePixelRatio}`,
            '', 'Errors:', ...(problems.length ? problems : ['none reported']), '', 'Game log:', ...lines].join('\n');
        report.style.display = 'block';
    }, 1000);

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
                box.textContent = `${BUILD}   ${shown}   ${Math.round(frames * 1000 / (now - since))} fps   ${window.tankSoundInfo ? window.tankSoundInfo() : 'mixer sound'}   key ${lastKey || 'none yet'}${document.activeElement && document.activeElement.id === 'keyfield' ? ' (field)' : ''}`;
                frames = 0;
                since = now;
            }
            requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
    }
})();
