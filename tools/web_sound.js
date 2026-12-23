// Plays the game's sounds with the browser's own audio system.
//
// pygame's mixer in a browser feeds sound through a ScriptProcessorNode on the same thread as the game, which crackles
// in Safari whatever the buffer size. Here every sound is handed over once at startup and played on the audio thread.
// tanks.py (class Sounds) calls tankSoundLoad(name, rate, base64 of 16-bit mono), tankSoundPlay(name)
// and tankSoundVolume(0..1).
(() => {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;                       // tanks.py then falls back to pygame's mixer
    const VOLUME = 0.6, MAX_VOICES = 24;    // VOLUME leaves headroom for overlapping sounds at 100 %
    const sounds = {};
    let ctx = null, out = null, voices = 0;

    function context() {
        if (!ctx) {
            ctx = new Ctx({latencyHint: 'interactive'});
            const master = ctx.createGain(), limiter = ctx.createDynamicsCompressor();
            master.gain.value = VOLUME;
            limiter.threshold.value = -6;   // only touches the peaks when many loud sounds overlap
            limiter.ratio.value = 12;
            limiter.attack.value = 0.002;
            limiter.release.value = 0.12;
            master.connect(limiter);
            limiter.connect(ctx.destination);
            out = master;
        }
        return ctx;
    }

    // browsers allow sound only after a click, tap or key press, and an iPad suspends it when the app is switched
    function wake() {
        const c = context();
        if (c.state !== 'running') c.resume().catch(() => {});
    }
    for (const name of ['pointerdown', 'pointerup', 'touchend', 'click', 'keydown'])
        window.addEventListener(name, e => { if (!e.repeat) wake(); }, true);
    document.addEventListener('visibilitychange', () => {       // no music from a tab nobody sees
        if (!ctx) return;
        if (document.hidden) ctx.suspend().catch(() => {}); else wake();
    });
    window.addEventListener('pagehide', () => { if (ctx) ctx.suspend().catch(() => {}); });
    window.addEventListener('pageshow', () => { if (ctx) wake(); });
    window.tankAudio = context;             // for web_music.js

    window.tankSoundLoad = (name, rate, data) => {
        const raw = atob(data), n = raw.length >> 1;
        const buffer = context().createBuffer(1, n, rate), ch = buffer.getChannelData(0);
        for (let i = 0; i < n; i++) {
            const v = raw.charCodeAt(2 * i) | raw.charCodeAt(2 * i + 1) << 8;
            ch[i] = (v > 32767 ? v - 65536 : v) / 32768;
        }
        sounds[name] = buffer;
        return n;
    };
    window.tankSoundVolume = v => {         // 0 to 1
        context();
        out.gain.value = VOLUME * v;
    };
    window.tankSoundPlay = name => {
        const buffer = sounds[name];
        if (!buffer || voices >= MAX_VOICES || ctx.state !== 'running') return 0;   // don't queue up sounds while asleep
        const src = ctx.createBufferSource();
        src.buffer = buffer;
        src.connect(out);
        src.onended = () => { voices--; src.disconnect(); };
        voices++;
        src.start();
        return 1;
    };
    window.tankSoundInfo = () => ctx ? `${Object.keys(sounds).length} sounds ${ctx.state} ${ctx.sampleRate}` : 'no sound';
})();
