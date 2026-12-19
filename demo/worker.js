// Runs the tool's Python code in the browser: the code exactly as it ran in the second blind test (demo/blind2_code), fetched from this repository, unchanged.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const ROOT = new URL("../", import.meta.url);
const FILES = ["__init__.py", "llm.py", "mask.py", "quote.py", "read.py", "rules.py", "topics.py"];

const ready = (async () => {
  const py = await loadPyodide();
  py.FS.mkdirTree("/app/blind2_code");
  const get = async (path) => {
    const r = await fetch(new URL(path, ROOT), { cache: "no-cache" });
    if (!r.ok) throw new Error(`could not load ${path}`);
    return r.text();
  };
  await Promise.all(FILES.map(async (f) => py.FS.writeFile(`/app/blind2_code/${f}`, await get(`demo/blind2_code/${f}`))));
  py.FS.writeFile("/app/replay.py", await get("demo/replay.py"));
  py.runPython("import sys, json\nsys.path.insert(0, '/app')\nimport replay");
  return py;
})();

ready.then(() => postMessage({ ready: true }), (e) => postMessage({ ready: false, error: String(e && e.message || e) }));

onmessage = async ({ data }) => {
  const { id, op, args } = data;
  try {
    const py = await ready;
    py.globals.set("ARGS", JSON.stringify(args));
    const out = py.runPython(`json.dumps(replay.${op}(**json.loads(ARGS)))`);
    postMessage({ id, result: JSON.parse(out) });
  } catch (e) {
    const text = String(e && e.message || e);
    const last = text.trim().split("\n").pop();
    postMessage({ id, error: last });
  }
};
