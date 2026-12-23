// Background music: the player's own files, or three original tunes when there are none.
//
// Files: every mp3, m4a, aac, wav or flac in the folder `music` beside the game's folder (/music/ for /v3/), found through the
// web server's directory listing. Names starting with lobby, battle or race play there; all others play everywhere.
// Tunes: written below as chords and patterns, rendered once by the browser off the game's thread, looping without a seam.
// tanks.py calls tankMusic(name, level) when the tune or its level should change, and tankMusicVolume(0..1).
// Needs web_sound.js, which owns the audio context (window.tankAudio).
(() => {
    if (!window.tankAudio || !window.OfflineAudioContext) return;
    const RATE = 44100, LOUD = 0.34, FADE = 0.8;    // LOUD keeps music under the effects at the same slider setting
    const A = 57;       // midi note the chord roots below count from

    // chords: [root above A, minor?]; every chord lasts one bar of 4 beats. lead: 8 half-beats a bar, null is a rest
    const m = r => [r, true], M = r => [r, false];
    const TUNES = {
        lobby: {
            bpm: 84, chords: [m(0), M(-4), M(3), M(-2), m(0), M(-4), m(-7), M(-5)],
            pad: 0.10, pluck: 0.10, bass: 0.16, kick: 0, snare: 0, hat: 0.015,
            lead: [[12, null, null, 15, null, null, 14, null], [12, null, null, null, 8, null, null, null],
                [10, null, null, 15, null, null, 19, null], [17, null, null, null, 14, null, null, null],
                [12, null, null, 15, null, null, 19, null], [20, null, null, null, 15, null, null, null],
                [17, null, 15, null, 12, null, 8, null], [11, null, null, null, null, null, null, null]],
            leadGain: 0.055,
        },
        battle: {
            bpm: 128, chords: [m(0), m(0), M(-4), M(-2), m(0), m(0), M(-2), M(-5), M(-4), M(-2), m(0), M(3), M(-4), m(-7), M(-5), M(-5)],
            pad: 0.035, pluck: 0.055, bass: 0.20, kick: 0.5, snare: 0.20, hat: 0.05,
            lead: [null, null, null, null, null, null, null, null,
                [12, null, 12, 15, null, 12, null, 8], [10, null, 10, 14, null, 10, null, 5],
                [12, null, null, 15, null, 19, null, 17], [15, null, 14, null, 10, null, null, null],
                [12, null, 12, 15, null, 20, null, 19], [17, null, null, 15, null, 12, null, null],
                [11, null, null, 14, null, null, 19, null], [19, null, 17, null, 14, null, 11, null]],
            leadGain: 0.07,
        },
        race: {
            bpm: 150, chords: [M(-5), M(-5), M(0), M(0), M(-7), M(0), M(-5), M(2), M(-5), M(2), M(0), M(2), m(4), M(0), M(2), M(2)],
            pad: 0.03, pluck: 0.06, bass: 0.20, kick: 0.5, snare: 0.22, hat: 0.06,
            lead: [[7, null, 11, null, 14, null, 11, null], [16, null, 14, null, 11, null, null, null],
                [12, null, 16, null, 19, null, 16, null], [14, null, 12, null, 7, null, null, null],
                null, null, null, null,
                [19, null, null, 16, null, null, 14, null], [18, null, null, 14, null, null, 11, null],
                [16, null, null, 12, null, null, 7, null], [14, null, 16, null, 18, null, null, null],
                [19, null, 19, 16, null, 19, null, null], [16, null, 16, 12, null, 16, null, null],
                [14, null, 18, null, 21, null, 18, null], [14, null, null, null, null, null, null, null]],
            leadGain: 0.06,
        },
    };

    const hz = midi => 440 * 2 ** ((midi - 69) / 12);

    function render(tune) {
        const beat = 60 / tune.bpm, bar = 4 * beat, length = Math.round(tune.chords.length * bar * RATE);
        const tail = RATE;      // notes ringing past the end are mixed into the start, so it loops without a gap
        const ctx = new OfflineAudioContext(2, length + tail, RATE);
        const noise = ctx.createBuffer(1, RATE, RATE), n = noise.getChannelData(0);
        for (let i = 0, x = 1234567; i < RATE; i++) {
            x = (x * 1103515245 + 12345) % 2147483648;
            n[i] = x / 1073741824 - 1;
        }
        const mix = ctx.createGain();
        mix.connect(ctx.destination);
        const side = [-0.35, 0.35].map(p => {
            const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : ctx.createGain();
            if (pan.pan) pan.pan.value = p;
            pan.connect(mix);
            return pan;
        });

        function tone(at, midi, len, type, gain, cutoff, attack, out, detune = 0) {
            const osc = ctx.createOscillator(), env = ctx.createGain(), low = ctx.createBiquadFilter();
            osc.type = type;
            osc.frequency.value = hz(midi);
            osc.detune.value = detune;
            low.type = 'lowpass';
            low.frequency.setValueAtTime(cutoff, at);
            low.frequency.exponentialRampToValueAtTime(Math.max(120, cutoff * 0.4), at + len);
            env.gain.setValueAtTime(0, at);
            env.gain.linearRampToValueAtTime(gain, at + attack);
            env.gain.setValueAtTime(gain, at + Math.max(attack, len * 0.5));
            env.gain.linearRampToValueAtTime(0, at + len);
            osc.connect(low).connect(env).connect(out);
            osc.start(at);
            osc.stop(at + len + 0.02);
        }
        function hiss(at, len, gain, type, freq, out) {
            const src = ctx.createBufferSource(), env = ctx.createGain(), f = ctx.createBiquadFilter();
            src.buffer = noise;
            src.loop = true;
            f.type = type;
            f.frequency.value = freq;
            env.gain.setValueAtTime(gain, at);
            env.gain.exponentialRampToValueAtTime(0.0008, at + len);
            src.connect(f).connect(env).connect(out);
            src.start(at, (at * 7.3) % 0.5);
            src.stop(at + len);
        }
        function kick(at) {
            const osc = ctx.createOscillator(), env = ctx.createGain();
            osc.frequency.setValueAtTime(130, at);
            osc.frequency.exponentialRampToValueAtTime(42, at + 0.12);
            env.gain.setValueAtTime(tune.kick, at);
            env.gain.exponentialRampToValueAtTime(0.001, at + 0.24);
            osc.connect(env).connect(mix);
            osc.start(at);
            osc.stop(at + 0.25);
        }

        tune.chords.forEach(([root, minor], b) => {
            const t0 = b * bar, base = A + root, triad = [0, minor ? 3 : 4, 7, 12];
            triad.slice(0, 3).forEach((k, i) => {
                tone(t0, base + k, bar * 1.05, 'sawtooth', tune.pad, 900, bar * 0.2, side[i % 2], -6);
                tone(t0, base + k, bar * 1.05, 'sawtooth', tune.pad, 900, bar * 0.2, side[(i + 1) % 2], 6);
            });
            const calm = !tune.kick;
            for (let i = 0; i < 8; i++) {
                const at = t0 + i * beat / 2;
                if (!calm || i === 0 || i === 5)
                    tone(at, base - 24 + (!calm && i % 4 === 3 ? 12 : 0), calm ? beat * 1.4 : beat * 0.42, 'triangle', tune.bass, 700, 0.008, mix);
                if (!calm) tone(at, base - 12, beat * 0.3, 'sawtooth', tune.bass * 0.22, 500, 0.006, mix);
                if (tune.hat) hiss(at, 0.05, tune.hat * (i % 2 ? 1 : 0.55), 'highpass', 7500, side[i % 2]);
            }
            for (let i = 0; i < (calm ? 8 : 16); i++) {
                const step = calm ? beat / 2 : beat / 4, k = triad[[0, 2, 1, 3, 2, 1, 3, 2][i % 8]];
                tone(t0 + i * step, base + 12 + k, step * (calm ? 1.8 : 0.9), calm ? 'triangle' : 'square', tune.pluck * (i % 4 ? 0.7 : 1),
                    calm ? 2200 : 1500, 0.006, side[i % 2]);
            }
            for (let i = 0; i < 4; i++) {
                if (tune.kick && (i % 2 === 0 || b % 4 === 3)) kick(t0 + i * beat);
                if (tune.snare && i % 2) hiss(t0 + i * beat, 0.16, tune.snare, 'bandpass', 1900, mix);
            }
            (tune.lead[b] || []).forEach((k, i) => {
                if (k === null) return;
                tone(t0 + i * beat / 2, A + k, beat * 0.95, calm ? 'sine' : 'square', tune.leadGain * (calm ? 1.6 : 1), 2600, 0.012, mix);
            });
        });
        return new Promise((resolve, reject) => {       // the callback form also works in older Safari versions
            ctx.oncomplete = e => {
                const loop = window.tankAudio().createBuffer(2, length, RATE);
                let peak = 0.001;
                const parts = [0, 1].map(c => {
                    const all = e.renderedBuffer.getChannelData(c), part = all.slice(0, length);
                    for (let i = 0; i < tail; i++) part[i] += all[length + i];
                    return part;
                });
                for (const part of parts) for (let i = 0; i < length; i++) peak = Math.max(peak, Math.abs(part[i]));
                parts.forEach((part, c) => {
                    for (let i = 0; i < length; i++) part[i] *= 0.95 / peak;
                    loop.copyToChannel(part, c);
                });
                resolve(loop);
            };
            const p = ctx.startRendering();
            if (p && p.catch) p.catch(reject);
        });
    }

    // ---- the player's files

    const files = {lobby: [], battle: [], race: [], any: []};
    const FOLDER = new URL('../music/', location.href);
    let listed = false;

    fetch(FOLDER).then(r => r.ok ? r.text() : '').then(html => {
        const page = new DOMParser().parseFromString(html, 'text/html');
        for (const a of page.querySelectorAll('a[href]')) {
            const url = new URL(a.getAttribute('href'), FOLDER);
            if (!url.href.startsWith(FOLDER.href) || !/\.(mp3|m4a|aac|wav|flac)$/i.test(url.pathname)) continue;
            const name = decodeURIComponent(url.pathname.split('/').pop());
            if (name.startsWith('.')) continue;         // macOS leaves ._ files behind when copying
            const group = /^(lobby|battle|race)/i.exec(name);
            files[group ? group[1].toLowerCase() : 'any'].push({url: url.href, name});
        }
        for (const list of Object.values(files)) list.sort(() => Math.random() - 0.5);
    }).catch(() => {}).finally(() => { listed = true; update(); });

    // One audio element for all files: an iPad lets it play only after it was once started by a touch or key press. Files are
    // fetched whole, because Safari streams only from servers that can send parts of a file, and Python's can't.
    const SILENCE = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';
    const player = new Audio();
    player.preload = 'auto';
    let playerGain = null, unlocked = false, tried = -1e9, blobUrl = '', fetching = 0;

    function unlock() {
        if (!playerGain) return;
        if (!unlocked && !blobUrl) {
            player.src = SILENCE;
            player.play().then(() => { unlocked = true; }, () => {});
        } else if (playing && playing.file && player.paused && !document.hidden) player.play().catch(() => {});
    }
    for (const name of ['pointerup', 'touchend', 'click', 'keydown'])
        window.addEventListener(name, e => {
            const now = performance.now();
            // a held fire key repeats 30 times a second, and each try is slow in Safari; touches must all count on an iPad
            if (name === 'keydown' && (e.repeat || now - tried < 1000)) return;
            if (unlocked && !(playing && playing.file && player.paused)) return;
            tried = now;
            connectPlayer();
            unlock();
        }, true);

    function connectPlayer() {
        if (playerGain) return;
        const ctx = window.tankAudio();
        playerGain = ctx.createGain();
        playerGain.gain.value = 0;
        ctx.createMediaElementSource(player).connect(playerGain).connect(master());
    }

    async function playFile(now) {
        const ticket = ++fetching, list = now.list;
        for (let tries = 0; tries < list.length; tries++) {     // skip files that don't load
            const file = list[now.index++ % list.length];
            try {
                const answer = await fetch(file.url);
                if (!answer.ok) continue;
                const blob = await answer.blob();
                if (ticket !== fetching || playing !== now) return;
                const old = blobUrl;
                blobUrl = URL.createObjectURL(blob);
                player.src = blobUrl;
                if (old) URL.revokeObjectURL(old);
                now.title = file.name;
                if (!document.hidden) player.play().catch(() => {});    // refused before the first touch: unlock() tries again
                fade(playerGain.gain, level, FADE);
                return;
            } catch (e) { /* the next one */ }
        }
        if (ticket === fetching && playing === now) giveUp(now);
    }
    function giveUp(now) {      // none of these files plays: use the others, or the built-in tune
        now.list.length = 0;
        stop();
        update();
    }
    let broken = 0;
    player.addEventListener('ended', () => { broken = 0; if (playing && playing.file && blobUrl) playFile(playing); });
    player.addEventListener('error', () => {
        if (!playing || !playing.file || player.src !== blobUrl) return;
        if (++broken < playing.list.length) playFile(playing); else giveUp(playing);
    });

    // ---- what plays now

    const loops = {};
    let volume = 0, rendering = false, wanted = '', level = 1, playing = null, out = null;

    function master() {
        if (!out) {
            const ctx = window.tankAudio();
            out = ctx.createGain();
            out.gain.value = LOUD * volume;
            out.connect(ctx.destination);
        }
        return out;
    }
    function fade(gain, to, seconds) {
        const now = window.tankAudio().currentTime;
        gain.cancelScheduledValues(now);
        gain.setValueAtTime(gain.value, now);
        gain.linearRampToValueAtTime(to, now + seconds);
    }
    function stop() {
        if (!playing) return;
        if (playing.file) {
            fetching++;
            fade(playerGain.gain, 0, FADE / 2);
            player.pause();
        } else {
            fade(playing.gain.gain, 0, FADE);
            playing.source.stop(window.tankAudio().currentTime + FADE + 0.05);
        }
        playing = null;
    }
    function prepare(first) {      // one tune at a time, then those that will be needed next
        if (rendering) return;
        const tune = [first, 'battle', 'race', 'lobby'].find(n => !loops[n] && !files[n].length);
        if (!tune) return;
        rendering = true;
        render(TUNES[tune]).then(buffer => { loops[tune] = buffer; }, () => { loops[tune] = null; }).then(() => {
            rendering = false;
            if (loops[tune]) update();
            if (loops[tune] && !files.any.length) prepare(wanted);
        });
    }
    function update() {
        if (!wanted || !listed) return;
        if (volume <= 0) { stop(); return; }                    // nobody listens
        const own = files[wanted].length > 0, list = own ? files[wanted] : files.any;
        const key = list.length ? 'file ' + (own ? wanted : 'any') : 'tune ' + wanted;
        if (playing && playing.key === key) {                   // the same music in the next state goes on playing
            fade(playing.file ? playerGain.gain : playing.gain.gain, level, 0.3);
            return;
        }
        if (list.length) {
            stop();
            connectPlayer();
            playing = {key, file: true, list, index: 0, title: '...'};
            playFile(playing);
            return;
        }
        const tune = wanted;
        prepare(tune);
        if (!loops[tune]) return;                               // the old tune plays until the new one is ready
        stop();
        const ctx = window.tankAudio(), gain = ctx.createGain(), source = ctx.createBufferSource();
        gain.gain.value = 0;
        source.buffer = loops[tune];
        source.loop = true;
        source.connect(gain).connect(master());
        source.start();
        fade(gain.gain, level, FADE);
        playing = {key, gain, source, title: 'built-in ' + tune};
    }

    document.addEventListener('visibilitychange', () => {       // web_sound.js suspends everything else
        if (document.hidden) player.pause(); else unlock();
    });
    window.tankMusic = (name, lvl) => { wanted = name; level = lvl; update(); };
    window.tankMusicVolume = v => {
        const was = volume;
        volume = v;
        if (out) out.gain.value = LOUD * v;
        if (!was !== !v) update();
    };
    window.tankMusicInfo = () => playing ? playing.title : 'off';
})();
