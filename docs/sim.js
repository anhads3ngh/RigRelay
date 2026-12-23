// Pure functions keep playback identical to the original simulated feed.
function signal(rig, t, events) {
  const x = t + (rig === 'R02' ? 29 : 0);
  const active = e => e.start <= t && t < e.end;
  if (events.some(e => e.kind === 'fault' && active(e))) return null;
  const high = events.some(e => e.kind === 'spike' && active(e));
  const wave = Math.sin(x / 8) + .42 * Math.cos(x / 3) + .17 * Math.sin(x * 17);
  const kpa = high ? 19900 + wave * 610 : 14200 + wave * 1190 + 510 * Math.sin(x / 20);
  return [Math.round(kpa), Math.round(117 + 5 * wave + 3 * Math.sin(x / 4)),
    +(32 + 2.1 * Math.cos(x / 5) + .7 * wave).toFixed(1)];
}

function series(rig, end, length, events) {
  return Array.from({length:length+1}, (_,i) => signal(rig,end-length+i,events));
}

function inject(events, kind, start) {
  const end = start + (kind === 'fault' ? 15 : 10);
  events.push({kind,start,end});
}

function trace(rows, key, x, y) {
  let move = true, d = '';
  rows.forEach((row,i) => {
    if (!row) { move = true; return; }
    d += (move ? 'M' : 'L') + x(i).toFixed(2) + ' ' + y(row[key]).toFixed(2);
    move = false;
  });
  return d;
}
if (typeof module !== 'undefined') module.exports = {signal,series,inject,trace};
