// Background music: the player's own files, or three original tunes when there are none.
//
// Files: every mp3, m4a, aac, wav or flac in the folder `music` beside the game's folder (/music/ for /v3/), found through the
// web server's directory listing. Names starting with lobby, battle or race play there; all others play everywhere.
// Tunes: tools/tunes/*.mp3, copied into the game's folder. (They were once rendered in the browser; that halved the frame rate.)
// tanks.py calls tankMusic(name, level) when the tune or its level should change, and tankMusicVolume(0..1).
// Needs web_sound.js, which owns the audio context (window.tankAudio). ?music=off leaves music out, to compare.
(() => {
    if (!window.tankAudio || new URLSearchParams(location.search).get('music') === 'off') return;
    const LOUD = 0.34, FADE = 0.8;      // LOUD keeps music under the effects at the same slider setting
    const FOLDER = new URL('../music/', location.href), TUNES = new URL('tunes/', location.href);

    let volume = 0, wanted = '', level = 1;
    let playing = null;                 // {key, list, index, title, own}: what should sound now
    let trouble = '';                   // why the player's own files don't play, for ?info=1

    // ---- finding the player's files

    let files = {lobby: [], battle: [], race: [], any: []}, count = 0, listed = false, listing = false, listedAt = -1e9;

    async function look() {
        if (listing) return;
        listing = true;
        try {
            const answer = await fetch(FOLDER, {cache: 'no-store'});
            if (!answer.ok) throw new Error('folder: ' + answer.status);
            const page = new DOMParser().parseFromString(await answer.text(), 'text/html');
            const found = {lobby: [], battle: [], race: [], any: []};
            count = 0;
            for (const a of page.querySelectorAll('a[href]')) {
                const url = new URL(a.getAttribute('href'), FOLDER);
                if (!url.href.startsWith(FOLDER.href) || !/\.(mp3|m4a|aac|wav|flac)$/i.test(url.pathname)) continue;
                const name = decodeURIComponent(url.pathname.split('/').pop());
                if (name.startsWith('.')) continue;     // macOS leaves ._ files behind when copying
                const group = /^(lobby|battle|race)/i.exec(name);
                found[group ? group[1].toLowerCase() : 'any'].push({url: url.href, name, bad: 0});
                count++;
            }
            for (const list of Object.values(found)) list.sort(() => Math.random() - 0.5);
            files = found;
            trouble = count ? '' : 'no songs in folder';
        } catch (e) { trouble = String(e.message || e).slice(0, 60); }
        listing = false;
        listed = true;
        listedAt = performance.now();
        update();
    }

    // ---- one audio element plays everything: an iPad lets it play only after a touch or key press started it once.
    // Files are fetched whole, because Safari streams only from servers that can send parts of a file, and Python's can't.

    const player = new Audio();
    player.preload = 'auto';
    let gain = null, loaded = '', ticket = 0, started = false, tried = -1e9, away = false, yielded = false, retries = 0;

    function silence() {                // a short clip of real silence; some browsers call an empty one an error
        const n = 800, v = new DataView(new ArrayBuffer(44 + n));
        const text = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
        text(0, 'RIFF'); v.setUint32(4, 36 + n, true); text(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
        v.setUint16(22, 1, true); v.setUint32(24, 8000, true); v.setUint32(28, 8000, true); v.setUint16(32, 1, true);
        v.setUint16(34, 8, true); text(36, 'data'); v.setUint32(40, n, true);
        for (let i = 0; i < n; i++) v.setUint8(44 + i, 128);
        return URL.createObjectURL(new Blob([v.buffer], {type: 'audio/wav'}));
    }
    const SILENCE = silence();

    function connect() {
        if (gain) return;
        const ctx = window.tankAudio();
        gain = ctx.createGain();
        gain.gain.value = 0;
        ctx.createMediaElementSource(player).connect(gain).connect(ctx.destination);
    }
    function fade(to, seconds) {
        if (!gain) return;
        const now = window.tankAudio().currentTime;
        gain.gain.cancelScheduledValues(now);
        gain.gain.setValueAtTime(gain.gain.value, now);
        gain.gain.linearRampToValueAtTime(to * LOUD * volume, now + seconds);
    }
    function go() {
        if (away || !loaded || !playing || !player.paused) return;
        const p = player.play();
        if (p) p.then(() => { started = true; }, () => {});     // refused before the first touch: the next one tries again
    }
    function touched() {
        connect();
        if (loaded) go();
        else if (!started && playing) {
            player.src = SILENCE;
            const p = player.play();
            if (p) p.then(() => { started = true; }, () => {});
        }
    }
    for (const name of ['pointerup', 'touchend', 'click', 'keydown'])
        window.addEventListener(name, e => {
            // a held fire key repeats 30 times a second, and each try is slow in Safari; touches must all count on an iPad
            const now = performance.now();
            if (name === 'keydown' && (e.repeat || now - tried < 1000)) return;
            if (started && (!loaded || !player.paused)) return;
            tried = now;
            touched();
        }, true);

    async function next() {             // load and play the next usable file of what is playing
        const mine = ++ticket, now = playing;
        for (let i = 0; i < 2 * now.list.length; i++) {     // every file gets a second chance
            const file = now.list[now.index++ % now.list.length];
            if (file.bad > 1) continue;
            try {
                const answer = await fetch(file.url);
                if (!answer.ok) throw new Error(answer.status);
                const blob = await answer.blob();
                if (mine !== ticket) return;
                const old = loaded;
                loaded = URL.createObjectURL(blob);
                now.file = file;
                now.title = file.name;
                player.loop = now.list.length === 1;
                player.src = loaded;
                retries = 5;
                if (old) URL.revokeObjectURL(old);
                connect();
                go();
                fade(level, FADE);
                return;
            } catch (e) {
                if (mine !== ticket) return;
                file.bad++;
                trouble = `${file.name}: ${String(e.message || e).slice(0, 40)}`;
            }
        }
        if (mine === ticket) update();  // nothing in this list plays: choose() now skips it
    }
    player.addEventListener('playing', () => { if (playing && playing.file && player.src === loaded) playing.file.bad = 0; });
    player.addEventListener('ended', () => { if (playing && loaded && player.src === loaded) next(); });
    player.addEventListener('error', () => {
        if (!playing || !loaded || player.src !== loaded || !player.error) return;      // a late message about an earlier file
        playing.file.bad++;
        trouble = `${playing.file.name}: cannot play (${player.error.code})`;
        next();
    });

    // ---- what plays now

    function stop() {
        ticket++;
        playing = null;
        if (gain) gain.gain.value = 0;
        player.pause();
        if (loaded) URL.revokeObjectURL(loaded);
        loaded = '';
    }
    function choose() {
        const good = list => list.some(f => f.bad < 2);
        if (good(files[wanted])) return {key: 'own ' + wanted, list: files[wanted], own: true};
        if (good(files.any)) return {key: 'own any', list: files.any, own: true};
        return {key: 'tune ' + wanted, list: [{url: new URL(wanted + '.mp3', TUNES).href, name: 'built-in ' + wanted, bad: 0}], own: false};
    }
    function update() {
        if (!wanted || yielded) return;
        if (volume <= 0) { if (playing) stop(); return; }       // nobody listens
        if (!listed) { look(); return; }
        const choice = choose();
        if (!choice.own && performance.now() - listedAt > 15000) look();        // maybe there are songs by now
        if (playing && playing.key === choice.key) {            // the same music in the next state goes on playing
            fade(level, 0.3);
            return;
        }
        stop();
        playing = Object.assign(choice, {index: 0, title: '...'});
        next();
    }

    // ---- music only while the game is on the screen

    function leave() { if (!away) { away = true; player.pause(); } }
    function back() { if (away && !document.hidden) { away = false; go(); } }
    document.addEventListener('visibilitychange', () => { if (document.hidden) leave(); else back(); });
    window.addEventListener('pagehide', leave);
    window.addEventListener('pageshow', back);
    document.addEventListener('freeze', leave);
    let drawn = performance.now();
    const beat = now => { drawn = performance.now(); back(); requestAnimationFrame(beat); };
    requestAnimationFrame(beat);
    setInterval(() => {
        if (performance.now() - drawn > 3000) leave();          // the page is no longer drawn, whatever the reason
        else if (player.paused && loaded && !away && retries > 0) { retries--; go(); }      // a start can get lost: a few more tries
    }, 2000);

    // a copy of the game opened later in another tab or window takes the music over
    if (window.BroadcastChannel) {
        const others = new BroadcastChannel('tank-arena-music');
        others.onmessage = () => { if (!yielded) { yielded = true; stop(); trouble = 'playing in another tab'; } };
        others.postMessage('mine');
        for (const name of ['pointerdown', 'keydown'])      // until somebody plays here again
            window.addEventListener(name, () => {
                if (!yielded) return;
                yielded = false;
                trouble = '';
                others.postMessage('mine');
                update();
            }, true);
    }

    window.tankMusic = (name, lvl) => { wanted = name; level = lvl; update(); };
    window.tankMusicVolume = v => {
        const was = volume;
        volume = v;
        if (!was !== !v) update(); else fade(level, 0.1);
    };
    window.tankMusicInfo = () => (playing ? playing.title + (player.paused ? ' (waiting)' : '') : 'off')
        + (playing && playing.own ? '' : ` [${count} songs${trouble ? ', ' + trouble : ''}]`);
})();
