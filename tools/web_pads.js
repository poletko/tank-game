// Controllers: the game sees only the buttons given to something (pads.js, the same file as in Tromostovje), so a wrong press
// does nothing. navigator.getGamepads, which the runtime reads, answers with pads whose buttons are the game's own numbers
// (WEB_LAYOUT in tanks.py). The list to choose from is a panel over the picture, opened from the game's settings (tankPads).
(() => {
    if (!navigator.getGamepads) return;
    const real = navigator.getGamepads.bind(navigator);
    padKeys.setup({
        source: real, store: 'tankarena.pad',          // one choice for V2, V3 and V4
        actions: [['fire', 'Strel', [7, 5, 0]], ['fire2', 'Posebno orožje', [6, 4, 2]], ['a', 'Pridruži se, potrdi', [0]], ['start', 'Začni, pavza', [9]],
                  ['b', 'Izstop', [1]], ['y', 'Drug način igre', [3]], ['back', 'Nastavitve, v pavzi izstop', [8]]],
        play: ['fire', 'fire2'], beside: ['a', 'y'], dpad: ['D-križ vozi tank', true],
    });
    const PLACE = {fire: 7, fire2: 6, a: 0, b: 1, y: 3, start: 9, back: 8}, MENU = [4, 5, 10, 11];     // MENU: up, down, left, right
    const box = document.createElement('div');
    box.id = 'padset';
    box.hidden = true;
    const open = () => !box.hidden;

    const seen = g => {
        if (!g) return g;
        const on = new Set(), still = open() || padKeys.quiet;
        if (!still) {
            for (const id of padKeys.read(g)) on.add(PLACE[id]);
            if (on.has(PLACE.fire) && !padKeys.buttons.a.length) on.add(PLACE.a);      // no button to join and confirm with: fire does
            for (let k = 0; k < 4; k++) if (padKeys.down(g, 12 + k)) { on.add(MENU[k]); if (padKeys.dpad) on.add(12 + k); }
        }
        return {id: g.id, index: g.index, connected: g.connected, mapping: g.mapping, timestamp: performance.now(),
                axes: still ? g.axes.map(() => 0) : g.axes, vibrationActuator: g.vibrationActuator, hapticActuators: g.hapticActuators,
                buttons: Array.from(g.buttons, (b, i) => ({pressed: on.has(i), touched: on.has(i), value: on.has(i) ? 1 : 0}))};
    };
    navigator.getGamepads = () => Array.from(real(), seen);

    const css = `
        #padset { position: fixed; inset: 0; z-index: 950000; display: grid; place-items: center; background: rgba(0,0,0,.72); touch-action: pan-y;
            font: 600 16px -apple-system, system-ui, sans-serif; color: #eceef2; }
        #padset[hidden] { display: none; }
        #padset .panel { box-sizing: border-box; width: min(640px, 96vw); max-height: 96vh; overflow: auto; padding: 20px 26px; border-radius: 16px; background: #14161b; border: 1px solid #4e525c; }
        #padset h1 { margin: 0 0 12px; font-size: 24px; color: #f0dc78; }
        #padset .keyline, #padset .line { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 4px 0; }
        #padset .padpair { display: flex; gap: 6px; }
        #padset button { min-height: 40px; padding: 6px 14px; border: 1px solid #4e525c; border-radius: 10px; background: #21242b; color: #96d2ff; font: inherit; cursor: pointer; }
        #padset .padpair button:first-child { min-width: 170px; }
        #padset button.wait { border-color: #f0dc78; background: #463a18; color: #f0dc78; } #padset button.none { color: #8a8e98; }
        #padset button:disabled { opacity: .25; } #padset button.on { background: #46a050; color: #fff; }
        #padset .padnote { display: block; min-height: 2.8em; margin: 10px 0; font-weight: 400; color: #f0dc78; }
        #padset .padall { display: flex; gap: 8px; } #padset .close { width: 100%; margin-top: 12px; background: #2f7d43; color: #fff; }`;
    const draw = () => {
        if (!open()) return;
        const old = box.querySelector('.panel'), top = old ? old.scrollTop : 0;
        box.innerHTML = `<style>${css}</style><div class="panel"><h1>GUMBI KONTROLERJA</h1>${padKeys.html()}<button class="close">Nazaj</button></div>`;
        box.querySelector('.panel').scrollTop = top;
    };
    padKeys.onchange(draw);
    document.body.append(box);
    window.tankPads = show => {
        padKeys.cancel();
        box.hidden = !show;
        draw();
    };
    window.tankPadsOpen = open;
    // for the texts drawn by the game, whose fonts have no signs for the PlayStation buttons
    const WORDS = {'✕': 'X', '○': 'krog', '□': 'kvadrat', '△': 'trikotnik'};
    const words = t => t.replace(/[✕○□△]/g, c => WORDS[c]);
    window.tankPadName = (id, all) => words(all ? padKeys.name(id).replace(/, | ali /g, ' / ') : padKeys.first(id) || (id === 'a' ? padKeys.first('fire') : ''));

    box.addEventListener('click', e => {
        e.stopPropagation();
        if (e.target === box || e.target.closest('.close')) return window.tankPads(false);
        padKeys.click(e);
    });
    window.addEventListener('keydown', e => {      // the game doesn't hear the keyboard meanwhile
        if (!open()) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        if (e.code !== 'Escape' && e.code !== 'KeyN') return;
        if (padKeys.waiting) { padKeys.cancel(); draw(); } else window.tankPads(false);
    }, true);
})();
