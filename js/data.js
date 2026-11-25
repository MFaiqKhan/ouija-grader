// Loads the bundled files in ui/data/ (same origin, relative paths; no network beyond the
// page's own server). Each file is fetched once and cached, so run data is loaded on
// demand, one run file at a time (ouija-board requirements D1, Q7).

const cache = new Map();

export class DataMissing extends Error {}

export function loadJson(name) {
  if (!cache.has(name)) {
    const p = fetch(`data/${name}`).then((r) => {
      if (!r.ok) throw new DataMissing(name);
      return r.json();
    }).catch((err) => {
      cache.delete(name);
      throw err instanceof DataMissing ? err : new DataMissing(name);
    });
    cache.set(name, p);
  }
  return cache.get(name);
}

export const loadIndex = () => loadJson("index.json");
export const loadRun = (name) => loadJson(`${name}.json`);
