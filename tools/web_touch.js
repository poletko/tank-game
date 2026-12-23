// Touch controls: a stick at the lower left and fire at the lower right, which aims when dragged. Both stay in place (the user asked
// for this); a finger may land a little beside them. tanks.py says what
// is needed at the moment (tankTouchMode) and collects the state every frame (tankTouchTake). Nothing shows until a finger is used.
(() => {
    let used = false, mode = '', drive = null, fire = null, latch = '', events = [];
    const box = document.createElement('div');
    box.id = 'touch';
    box.innerHTML = `<style>
        #touch, #touch * { box-sizing: border-box; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
            -webkit-tap-highlight-color: transparent; }
        #touch { position: fixed; inset: 0; z-index: 900000; pointer-events: none; display: none; font: 700 15px -apple-system, sans-serif; color: #fff; }
        #touch > div { position: absolute; }
        #touch .zone { top: 0; bottom: 0; width: 50%; pointer-events: auto; }
        #touch .ring, #touch .knob, #touch .round { border-radius: 50%; display: flex; align-items: center; justify-content: center; position: absolute; }
        #touch .ring { border: 2px solid rgba(255,255,255,.4); background: rgba(255,255,255,.07); pointer-events: none; }
        #touch .knob { background: rgba(255,255,255,.38); pointer-events: none; }
        #touch .fire { background: rgba(220,60,45,.42); }
        #touch .round { pointer-events: auto; background: rgba(30,34,44,.6); border: 2px solid rgba(255,255,255,.45); text-align: center; }
        #touch .special { border-color: #f0dc78; background: rgba(120,95,20,.55); font-size: 12px; }
        #touch .special.off { opacity: .4; }
        #touch .on { filter: brightness(1.6); }
        #touch .pad { display: grid; grid-template-columns: repeat(3, 1fr); pointer-events: auto; }
        #touch .pad b { display: flex; align-items: center; justify-content: center; background: #262c3a; border: 2px solid #5a6070; border-radius: 12px; }
        #touch .pad b.ok { background: #2f7d43; } #touch .pad b.on { background: #56607a; }
        #touch .turn { left: 0; right: 0; bottom: 12%; text-align: center; font-size: 20px; }
      </style>
      <div class="play"><div class="zone" data-z="drive" style="position:absolute;left:0"></div><div class="zone" data-z="fire" style="position:absolute;right:0"></div>
        <div class="ring" data-r="drive"></div><div class="knob" data-k="drive"></div>
        <div class="ring" data-r="fire"></div><div class="knob fire" data-k="fire"></div>
        <div class="round special" data-b="special"></div><div class="round" data-b="start">&#10074;&#10074;</div></div>
      <div class="pad">${['1', '2', '3', '4', '5', '6', '7', '8', '9', 'del', '0', 'ok'].map(k =>
        `<b data-d="${k}" class="${k}">${{del: '&#9003;', ok: 'OK'}[k] || k}</b>`).join('')}</div>
      <div class="turn">Obrni telefon ležeče</div>`;
    document.body.append(box);
    const $ = q => box.querySelector(q);
    const play = $('.play'), pad = $('.pad'), turn = $('.turn'), special = $('[data-b=special]'), pause = $('[data-b=start]');
    play.style.inset = '0';
    let R = 60, rest = {};
    const circle = (el, x, y, r) => Object.assign(el.style, {left: x - r + 'px', top: y - r + 'px', width: 2 * r + 'px', height: 2 * r + 'px'});

    function show(name, s) {        // s: the finger's {x0, y0, x, y}, or null at rest
        const {x, y} = rest[name], dx = s ? s.x - s.x0 : 0, dy = s ? s.y - s.y0 : 0;
        const size = R * (name === 'fire' ? .62 : .45), k = (R - size) / Math.max(R, Math.hypot(dx, dy));   // the knob stays inside
        circle($(`[data-r=${name}]`), x, y, R);
        circle($(`[data-k=${name}]`), x + dx * k, y + dy * k, size);
        $(`[data-k=${name}]`).classList.toggle('on', !!s);
        $(`[data-r=${name}]`).style.opacity = $(`[data-k=${name}]`).style.opacity = s ? 1 : .6;
    }
    function layout() {
        const w = box.offsetWidth, h = box.offsetHeight;
        if (!w) return;
        R = Math.max(42, Math.min(80, Math.min(w, h) * .14));
        rest = {drive: {x: R * 1.5, y: h - R * 1.6}, fire: {x: w - R * 1.5, y: h - R * 1.6}};
        if (drive) Object.assign(drive, {x0: rest.drive.x, y0: rest.drive.y});
        show('drive', drive);
        show('fire', fire);
        circle(special, w - R * 1.2, h - R * 3.7, R * .66);
        circle(pause, w - R * .75, R * 1.35, R * .42);
        const pic = document.getElementById('canvas').getBoundingClientRect();      // the game leaves 230 of 1280 free for the keys
        const room = w - pic.right + pic.width * 230 / 1280 - 12;
        const b = Math.max(34, Math.min(86, (room - 12) / 3, (h - 40) / 4.4)), gap = Math.round(b * .1);
        Object.assign(pad.style, {gap: gap + 'px', width: 3 * b + 'px', height: 4 * b + 'px', right: Math.max(6, (room - 3 * b) / 2) + 'px',
            top: (h - 4 * b) / 2 + 'px', fontSize: b * .42 + 'px'});
        turn.style.display = h > w && w < 600 ? '' : 'none';
    }
    function reset() {
        drive = fire = null;
        held.clear();
        for (const el of box.querySelectorAll('.on')) el.classList.remove('on');
        layout();
    }
    const held = new Map();         // the finger on the special button
    function refresh() {
        const [what, label] = mode.split('|');
        box.style.display = used ? 'block' : 'none';
        play.style.display = what === 'play' ? '' : 'none';
        pad.style.display = what === 'quiz' ? 'grid' : 'none';
        special.style.display = label ? 'flex' : 'none';
        special.classList.toggle('off', !!label && label[0] === '~');
        special.textContent = (label || '').replace('~', '');
    }

    const ours = e => e.target.closest && e.target.closest('#touch');
    window.addEventListener('pointerdown', e => {
        if (e.pointerType === 'touch' && !used) { used = true; refresh(); layout(); }
    }, true);
    box.addEventListener('pointerdown', e => {
        const at = {id: e.pointerId, x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY};
        const zone = e.target.dataset.z, button = e.target.dataset.b, digit = e.target.dataset.d;
        const near = zone && Math.hypot(at.x - rest[zone].x, at.y - rest[zone].y) < R * 2;
        if (zone === 'drive' && !drive && near) {       // the direction is seen from the middle of the stick
            drive = {...at, x0: rest.drive.x, y0: rest.drive.y};
            show('drive', drive);
        }
        else if (zone === 'fire' && !fire && near) {    // aiming starts where the finger landed, so a tap off the middle doesn't aim
            fire = at;
            latch += 'f';
            show('fire', fire);
        }
        else if (button === 'special') { held.set(e.pointerId, 1); latch += 's'; special.classList.add('on'); }
        else if (button) events.push(button);
        else if (digit) {
            if (events.length < 20) events.push(digit);
            e.target.classList.add('on');
            setTimeout(() => e.target.classList.remove('on'), 120);
        }
        else return;
        try { e.target.setPointerCapture(e.pointerId); } catch (_) { }
    });
    window.addEventListener('pointermove', e => {
        const s = drive && drive.id === e.pointerId ? drive : fire && fire.id === e.pointerId ? fire : null;
        if (!s) return;
        s.x = e.clientX;
        s.y = e.clientY;
        show(s === drive ? 'drive' : 'fire', s);
    }, true);
    for (const name of ['pointerup', 'pointercancel'])
        window.addEventListener(name, e => {
            if (drive && drive.id === e.pointerId) { drive = null; show('drive', null); }
            if (fire && fire.id === e.pointerId) { fire = null; show('fire', null); }
            if (held.delete(e.pointerId) && !held.size) special.classList.remove('on');
        }, true);
    // no scrolling, magnifier or swipe back to the last page from the edge of the screen
    for (const name of ['touchstart', 'touchmove'])
        window.addEventListener(name, e => { if (ours(e) && e.cancelable) e.preventDefault(); }, {passive: false, capture: true});
    window.addEventListener('blur', reset);
    window.addEventListener('pagehide', reset);
    document.addEventListener('visibilitychange', reset);
    window.addEventListener('resize', layout);
    window.addEventListener('orientationchange', () => [50, 300, 700].forEach(ms => setTimeout(layout, ms)));

    window.tankTouchMode = m => {
        const other = m.split('|')[0] !== mode.split('|')[0];
        mode = m;
        if (other) { latch = ''; events = []; }
        refresh();
        if (other) reset();
    };
    // "drive x,y,aim x,y,buttons,events", or nothing as long as no finger was used
    window.tankTouchTake = () => {
        if (!used) return '';
        const v = s => {
            if (!s) return [0, 0];
            const dx = (s.x - s.x0) / R, dy = (s.y - s.y0) / R, d = Math.max(1, Math.hypot(dx, dy));
            return [dx / d, dy / d];
        };
        const all = [...v(drive), ...v(fire)].map(n => n.toFixed(3)).join(',')
            + `,${latch}${fire ? 'f' : ''}${held.size ? 's' : ''},${events.join(' ')}`;
        latch = '';
        events = [];
        return all;
    };
})();
