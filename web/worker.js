importScripts('engine.js', 'prep.js');
onmessage = e => { try { const r = Prep.prepare(e.data.t, e.data.options); postMessage({ r }); } catch (x) { postMessage({ error: x.message }); } };
