const { test } = require("node:test"),
  assert = require("node:assert/strict");
const { JSDOM } = require("jsdom"),
  fs = require("fs"),
  path = require("path"),
  os = require("os");
const dom = new JSDOM("<body></body>");
global.window = dom.window;
const d = window.document;
const proto = window.HTMLElement.prototype;
proto.empty = function () {
  this.replaceChildren();
};
proto.addClass = function (s) {
  this.classList.add(s);
};
proto.createEl = function (tag, opts = {}) {
  const e = d.createElement(tag);
  for (const [k, v] of Object.entries(opts))
    e[k === "text" ? "textContent" : k] = v;
  this.append(e);
  return e;
};
proto.createDiv = function () {
  return this.createEl("div");
};
proto.createSpan = function (o) {
  return this.createEl("span", o);
};
let modal;
const messages = [];
class Modal {
  constructor(app) {
    this.app = app;
    this.contentEl = d.createElement("div");
    modal = this;
  }
  open() {
    this.onOpen();
  }
  close() {
    this.onClose();
  }
}
class Notice {
  constructor(text) {
    messages.push(text);
  }
}
class Plugin {}
const mod = require("node:module");
const old = mod._load;
mod._load = function (id, ...args) {
  if (id === "obsidian")
    return {
      Plugin,
      Modal,
      Notice,
      normalizePath: (s) => s,
      PluginSettingTab: class {},
      MarkdownView: class {},
    };
  return old.call(this, id, ...args);
};
const Ikas = require("./main.js").default;
mod._load = old;
const home = fs.mkdtempSync(path.join(os.tmpdir(), "ikas-test-"));
const p = new Ikas();
p.config = {
  home,
  bin: process.env.IK_TEST_BIN || path.resolve("../.venv/bin/ikas-index"),
  glossary: "",
  folder: "",
};
let value = "Mi nota",
  selection = "skills";
const view = {
  file: { path: "Notas/a.md" },
  editor: {
    getSelection: () => selection,
    getValue: () => value,
    getCursor: () => ({ line: 0, ch: value.length }),
    replaceRange: (s, pos) => {
      value += s;
    },
  },
};
p.app = { workspace: { getActiveViewOfType: () => view } };
const click = async (name) => {
  const btn = [...modal.contentEl.querySelectorAll("button")].find(
    (b) => b.textContent === name,
  );
  assert.ok(btn, name);
  await btn.onclick();
};
test("plugin compilado → CLI → SQLite → revisión y conflicto", async (t) => {
  t.after(() => fs.rmSync(home, { force: true, recursive: true }));
  await p.run("load", { path: path.resolve("../examples/demo.srt") });
  p.panel();
  for (let n = 0; n < 100 && !modal.contentEl.querySelector("article"); n++)
    await new Promise((r) => setTimeout(r, 25));
  assert.match(modal.contentEl.textContent, /1:12/);
  await click("Citar");
  assert.equal(value, "Mi nota");
  value = "Cambio concurrente";
  await click("Insertar en Notas/a.md");
  assert.match(messages.pop(), /cambiado/);
  assert.equal(value, "Cambio concurrente");
  await modal.render("pending");
  await click("Insertar en Notas/a.md");
  assert.match(value, /Cambio concurrente\n> Las skills/);
  assert.deepEqual(await p.run("pending"), []);
});
test("sync incremental de carpeta autorizada, renombrado y borrado", async () => {
  const config = {
    home: fs.mkdtempSync(path.join(os.tmpdir(), "ikas-sync-")),
    bin: p.config.bin,
    folder: "Apuntes",
    glossary: "",
  };
  try {
    p.config = config;
    let reads = 0,
      files = [
        { path: "Privado/a.md", stat: { mtime: 1, size: 9 } },
        { path: "Apuntes/b.md", stat: { mtime: 1, size: 9 } },
      ];
    p.app.vault = {
      getMarkdownFiles: () => files,
      cachedRead: async (f) => {
        reads++;
        assert.ok(f.path.startsWith("Apuntes/"));
        return "hidrología";
      },
    };
    await p.sync();
    await p.sync();
    assert.equal(reads, 1);
    files[1].path = "Apuntes/c.md";
    await p.sync();
    const hits = async () =>
      (await p.run("recall", { question: "hidrologia" })).notes;
    assert.deepEqual(
      (await hits()).map((n) => n.path),
      ["Apuntes/c.md"],
    );
    files.pop();
    await p.sync();
    assert.deepEqual(await hits(), []);
  } finally {
    fs.rmSync(config.home, { recursive: true, force: true });
  }
});
