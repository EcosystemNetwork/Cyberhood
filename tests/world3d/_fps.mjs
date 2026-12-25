import { launch, ready, sleep, AVENUES } from './harness.mjs';
const { player, kill } = await launch();
try { const p = await player('F'); const t = Date.now(); await p.go(AVENUES); console.log('ready', await ready(p, 60000), Date.now() - t, 'ms');
 const fps = () => p.ev(`new Promise((r) => { let n = 0; const t = performance.now(); (function f() { n++; performance.now() - t > 4000 ? r((n / 4).toFixed(1)) : requestAnimationFrame(f); })(); })`);
 console.log('fps', await fps());
 await p.ev(`document.querySelectorAll('.panel,.shop,.mini,.rstack,.actions,.help,#chat,#labels').forEach((e) => e.style.display = 'none'); 1`); console.log('fps, all UI hidden', await fps());
} finally { kill(); } process.exit(0);
