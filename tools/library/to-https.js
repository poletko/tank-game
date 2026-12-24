// Safari is slow on plain http: go to the same page at the https address if this device trusts it (otherwise stay here)
if (location.protocol === 'http:' && !/Ddg\//.test(navigator.userAgent)) {
    const fast = 'https://' + location.hostname + ':8443';
    fetch(fast + '/to-https.js', {mode: 'no-cors', cache: 'no-store'}).then(() => location.replace(fast + location.pathname), () => {});
}
