// V4.1: which controller button does what. Only buttons given to something reach the game, all others are ignored; not
// everything needs a button. One plain script, so Tank Arena can use the same file: window.padKeys.
//   padKeys.setup({ store, actions: [[id, label, [buttons]]], beside, dpad: [label, on], source: () => gamepads })
//     beside: ids that may share a button with `play` ids, as they matter only outside a game (join, the routes)
//   read(gamepad) -> Set of ids held; name(id) -> 'R2 ali R1', '' without a button; html(), click(event) -> true when it
//   was for the list: the settings rows. Buttons are numbered as in the W3C "standard gamepad".
(() => {
    const PS = {0: '✕', 1: '○', 2: '□', 3: '△', 4: 'L1', 5: 'R1', 6: 'L2', 7: 'R2', 8: 'Share', 9: 'Options', 10: 'L3', 11: 'R3',
                12: 'križ ↑', 13: 'križ ↓', 14: 'križ ←', 15: 'križ →', 17: 'sledilna ploščica'};
    const XBOX = {...PS, 0: 'A', 1: 'B', 2: 'X', 3: 'Y', 4: 'LB', 5: 'RB', 6: 'LT', 7: 'RT', 8: 'Back', 9: 'Start', 17: 'gumb 17'};
    const HOME = 16;                    // the PS button belongs to the Mac or iPad: a page can't stop what it does
    let source = () => (navigator.getGamepads ? navigator.getGamepads() : []);
    const pads = () => [...source()].filter(g => g && g.connected);
    const down = (g, i) => !!g.buttons[i] && (g.buttons[i].pressed || g.buttons[i].value > 0.35);
    let actions = [], beside = [], play = [], store = '', map = {}, dpad = null, dpadOn = true, names = PS, named = 0;
    let waiting = null, before = null, mute = false, note = '', changed = () => {};

    // after the controllers that are here: PlayStation names unless every one of them is another make
    function table() {
        if (performance.now() - named > 1000 || !named) {
            named = performance.now();
            const ids = pads().map(g => g.id);
            const other = ids.length && ids.every(i => /xbox|xinput|045e|nintendo|pro controller|8bitdo/i.test(i));
            names = other ? XBOX : ids.some(i => /dualsense|0ce6|0df2/i.test(i)) && !ids.some(i => /dualshock|05c4|09cc/i.test(i)) ? {...PS, 8: 'Create'} : PS;
        }
        return names;
    }
    const label = i => table()[i] || 'gumb ' + i;
    const list = a => a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' ali ' + a[a.length - 1];

    function save() {
        try { localStorage.setItem(store, JSON.stringify({map, dpad: dpadOn})); } catch (e) { /* blocked: for this visit */ }
        changed();
    }
    function defaults() {
        map = Object.fromEntries(actions.map(([id, , b]) => [id, [...b]]));
        dpadOn = dpad ? dpad[1] : false;
    }
    const together = (a, b) => (beside.includes(a) && play.includes(b)) || (beside.includes(b) && play.includes(a));

    function give(id, i) {
        const taken = [];
        for (const [other, text] of actions) {
            if (other === id || !map[other].includes(i) || together(id, other)) continue;
            map[other] = map[other].filter(b => b !== i);
            taken.push(text);
        }
        map[id] = [i];
        note = taken.length ? `${label(i)} je bil prej: ${taken.join(', ')}.` : '';
        save();
    }

    // waiting for a new button; the game gets nothing from the controllers until that button is up again
    function watch() {
        if (!waiting) return;
        for (const g of pads()) {
            const old = before.get(g.index) || new Set();
            for (let i = 0; i < g.buttons.length; i++) {
                if (!down(g, i)) { old.delete(i); continue; }
                if (old.has(i)) continue;
                old.add(i);
                before.set(g.index, old);
                const id = waiting;
                if (i === HOME) { note = 'Gumba PS ni mogoče nastaviti: pripada Macu ali iPadu.'; changed(); continue; }
                if (dpadOn && i >= 12 && i <= 15) { note = 'D-križ zdaj vozi tank. Najprej izklopi vožnjo z D-križem.'; changed(); continue; }
                waiting = null;
                mute = true;
                give(id, i);
                return;
            }
            before.set(g.index, old);
        }
        requestAnimationFrame(watch);
    }
    function wait(id) {
        waiting = id;
        note = pads().length ? '' : 'Najprej pritisni katerikoli gumb, da se kontroler oglasi.';
        before = new Map(pads().map(g => [g.index, new Set(g.buttons.map((b, i) => i).filter(i => down(g, i)))]));
        requestAnimationFrame(watch);
        changed();
    }

    window.padKeys = {
        setup(o) {
            ({store, actions, beside = [], play = [], dpad = null, source: source = source} = o);
            changed = o.changed || changed;
            defaults();
            try {
                const s = JSON.parse(localStorage.getItem(store) || 'null');
                if (s && s.map) for (const [id] of actions) if (Array.isArray(s.map[id])) map[id] = s.map[id].filter(b => Number.isInteger(b) && b !== HOME);
                if (s && typeof s.dpad === 'boolean') dpadOn = s.dpad;
            } catch (e) { /* blocked or unreadable: the defaults */ }
        },
        // nothing gets through while a button is being chosen, and until it is let go
        get quiet() {
            if (waiting) return true;
            if (mute && !pads().some(g => g.buttons.some((b, i) => i !== HOME && down(g, i)))) mute = false;
            return mute;
        },
        get waiting() { return waiting; },
        get dpad() { return dpadOn; },
        get buttons() { return map; },
        onchange(f) { changed = f; },
        cancel() { waiting = null; note = ''; },
        read(g) {
            const held = new Set();
            if (this.quiet) return held;
            for (const id in map) if (map[id].some(i => down(g, i))) held.add(id);
            return held;
        },
        down,
        name(id) { return list((map[id] || []).map(label)); },
        first(id) { return map[id] && map[id].length ? label(map[id][0]) : ''; },
        html() {
            return '<div class="padlist">' + actions.map(([id, text]) => `<div class="keyline"><span>${text}</span><span class="padpair">` +
                    `<button data-pad="${id}"${waiting === id ? ' class="wait"' : map[id].length ? '' : ' class="none"'}>${waiting === id ? 'pritisni gumb …' : this.name(id) || 'brez'}</button>` +
                    `<button class="off" data-padoff="${id}" aria-label="${text}: brez gumba"${map[id].length ? '' : ' disabled'}>✕</button></span></div>`).join('') +
                (dpad ? `<div class="line"><span>${dpad[0]}</span><button data-paddpad="1" class="switch${dpadOn ? ' on' : ''}">${dpadOn ? 'DA' : 'NE'}</button></div>` : '') + '</div>' +
                `<small class="padnote">${note || 'Klikni gumb v seznamu in pritisni gumb na kontrolerju. ✕ ga odstrani. Gumbi, ki jih ni v seznamu, v igri ne delajo nič.'}</small>` +
                '<div class="padall"><button data-padreset="1">Privzeti gumbi</button><button data-padclear="1">Odstrani vse</button></div>';
        },
        click(e) {
            const b = e.target.closest('button'), d = b && b.dataset;
            if (!d) return false;
            if (d.pad) { if (waiting === d.pad) { this.cancel(); changed(); } else wait(d.pad); return true; }
            const any = d.padoff || d.paddpad || d.padreset || d.padclear;
            if (!any) return false;
            this.cancel();
            if (d.padoff) map[d.padoff] = [];
            else if (d.paddpad) dpadOn = !dpadOn;
            else if (d.padreset) defaults();
            else for (const id in map) map[id] = [];
            save();
            return true;
        },
    };
})();
