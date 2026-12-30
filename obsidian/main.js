"use strict";
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// main.ts
var main_exports = {};
__export(main_exports, {
  default: () => Ikas
});
module.exports = __toCommonJS(main_exports);
var import_obsidian = require("obsidian");
var import_node_os = require("node:os");
var import_node_path2 = require("node:path");

// bridge.ts
var import_node_child_process = require("node:child_process");
var import_node_path = require("node:path");
function call(config, op, args = {}) {
  if (!(0, import_node_path.isAbsolute)(config.bin) || !(0, import_node_path.isAbsolute)(config.home))
    throw Error("Configura las rutas absolutas del ejecutable y del \xEDndice.");
  return new Promise((resolve, reject) => {
    const child = (0, import_node_child_process.spawn)(config.bin, ["call", op], {
      shell: false,
      windowsHide: true,
      env: {
        ...process.env,
        IK_HOME: config.home,
        IK_GLOSSARY: config.glossary
      },
      timeout: 36e5
    });
    let out = "", err = "";
    child.stdout.setEncoding("utf8").on("data", (s) => {
      out += s;
      if (out.length > 16e6) child.kill();
    });
    child.stderr.setEncoding("utf8").on("data", (s) => {
      err = (err + s).slice(-2e3);
    });
    child.once("error", reject);
    child.once("close", (code) => {
      try {
        if (code !== 0) throw Error(err || "El proceso se interrumpi\xF3");
        resolve(JSON.parse(out));
      } catch (e) {
        reject(e);
      }
    });
    child.stdin.on("error", reject);
    child.stdin.end(JSON.stringify(args));
  });
}
function insert(editor, original, pos, markdown) {
  if (editor.getValue() !== original)
    throw Error("La nota ha cambiado. Vuelve a abrir la propuesta.");
  editor.replaceRange("\n" + markdown + "\n", pos);
}

// main.ts
var defaults = {
  bin: (0, import_node_path2.join)((0, import_node_os.homedir)(), ".local/share/ikas-index/venv/bin/ikas-index"),
  folder: "",
  home: (0, import_node_path2.join)((0, import_node_os.homedir)(), ".local/share/ikas-index"),
  glossary: ""
};
function warn(e) {
  new import_obsidian.Notice(String(e), 8e3);
}
function button(el, text, run) {
  const b = el.createEl("button", { text });
  b.onclick = async () => {
    b.disabled = true;
    try {
      await run();
    } catch (e) {
      warn(e);
    } finally {
      b.disabled = false;
    }
  };
  return b;
}
function field(el, placeholder, value = "") {
  const input = el.createEl("input", { type: "text", placeholder });
  input.value = value;
  return input;
}
function time(t) {
  return t === null ? "Texto" : Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
}
var Ikas = class extends import_obsidian.Plugin {
  config = defaults;
  timer;
  revisions = /* @__PURE__ */ new Map();
  running = Promise.resolve();
  async onload() {
    const stored = this.app.loadLocalStorage("ikas-index-settings");
    this.config = {
      ...defaults,
      home: (0, import_node_path2.join)(defaults.home, "vaults", crypto.randomUUID()),
      ...stored
    };
    this.app.saveLocalStorage("ikas-index-settings", this.config);
    this.addSettingTab(new Settings(this.app, this));
    this.addRibbonIcon("book-open", "Ikas Index", () => this.panel());
    for (const [id, name] of Object.entries({
      search: "Buscar o preguntar",
      library: "Biblioteca y reproducci\xF3n",
      capture: "A\xF1adir fuente",
      pending: "Revisar propuestas",
      digest: "Preguntas pendientes",
      bookmarks: "Marcadores",
      due: "Repasar tarjetas"
    })) {
      this.addCommand({ id, name, callback: () => this.panel(id) });
    }
    this.addCommand({
      id: "sync",
      name: "Sincronizar carpeta autorizada",
      callback: () => {
        this.revisions.clear();
        this.sync().then(() => new import_obsidian.Notice("Carpeta sincronizada")).catch(warn);
      }
    });
    this.addCommand({
      id: "base",
      name: "Crear vista de biblioteca",
      callback: () => this.base().catch(warn)
    });
    this.registerEvent(
      this.app.workspace.on("editor-menu", (menu, editor) => {
        if (editor.getSelection())
          menu.addItem(
            (item) => item.setTitle("Buscar en Ikas Index").onClick(() => this.panel())
          );
      })
    );
    this.app.workspace.onLayoutReady(() => {
      if (this.config.folder) this.schedule();
    });
    for (const event of ["create", "modify", "rename", "delete"]) {
      const schedule = () => {
        if (this.config.folder) this.schedule();
      };
      if (event === "rename")
        this.registerEvent(this.app.vault.on("rename", schedule));
      else if (event === "delete")
        this.registerEvent(this.app.vault.on("delete", schedule));
      else if (event === "modify")
        this.registerEvent(this.app.vault.on("modify", schedule));
      else this.registerEvent(this.app.vault.on("create", schedule));
    }
  }
  onunload() {
    window.clearTimeout(this.timer);
  }
  schedule() {
    window.clearTimeout(this.timer);
    this.timer = window.setTimeout(() => this.sync().catch(warn), 1800);
  }
  panel(mode = "search") {
    new Panel(this, mode).open();
  }
  async run(op, args = {}) {
    return call(this.config, op, args);
  }
  sync() {
    this.running = this.running.catch(() => {
    }).then(async () => {
      const folder = this.config.folder.trim();
      if (!folder) throw Error("Elige una carpeta de notas en los ajustes.");
      const prefix = (0, import_obsidian.normalizePath)(folder) + "/";
      const files = this.app.vault.getMarkdownFiles().filter((f) => f.path.startsWith(prefix));
      const paths = files.map((f) => f.path);
      const updates = [];
      const next = /* @__PURE__ */ new Map();
      for (const file of files) {
        const rev = file.stat.mtime + ":" + file.stat.size;
        next.set(file.path, rev);
        if (this.revisions.get(file.path) === rev) continue;
        updates.push({
          path: file.path,
          body: await this.app.vault.cachedRead(file)
        });
      }
      if (updates.length || next.size !== this.revisions.size || !paths.length)
        await this.run("sync_notes", { paths, updates });
      this.revisions = next;
    });
    return this.running;
  }
  async base() {
    const vault = this.app.vault;
    if (!vault.getAbstractFileByPath("Ikas")) await vault.createFolder("Ikas");
    await vault.create(
      "Ikas/Biblioteca.base",
      `filters:
  and:
    - 'file.inFolder("Ikas")'
    - 'file.ext == "md"'
views:
  - type: table
    name: Biblioteca
    order:
      - file.name
      - title
      - channel
      - duration
      - url
`
    );
    new import_obsidian.Notice("Vista creada en Ikas/Biblioteca.base");
  }
};
var Settings = class extends import_obsidian.PluginSettingTab {
  constructor(app, pluginRef) {
    super(app, pluginRef);
    this.pluginRef = pluginRef;
  }
  pluginRef;
  display() {
    const p = this.pluginRef;
    this.containerEl.empty();
    for (const [key, name] of Object.entries({
      bin: "Ejecutable ikas-index \xB7 ruta absoluta",
      home: "\xCDndice dedicado a este vault \xB7 ruta absoluta",
      glossary: "Glosario JSON opcional \xB7 ruta absoluta",
      folder: "Carpeta autorizada para indexar Markdown \xB7 relativa al vault"
    })) {
      new import_obsidian.Setting(this.containerEl).setName(name).addText(
        (t) => t.setValue(p.config[key]).onChange(async (v) => {
          p.config[key] = v;
          p.revisions.clear();
          p.app.saveLocalStorage("ikas-index-settings", p.config);
        })
      );
    }
    this.containerEl.createEl("p", {
      text: "Usa un \xEDndice distinto por vault. La carpeta se copia al \xEDndice local y ser\xE1 consultable mediante MCP. Sincroniza despu\xE9s de cambiarla. Usa el bot\xF3n para retirar la copia."
    });
    button(this.containerEl, "Retirar notas del \xEDndice", async () => {
      p.config.folder = "";
      window.clearTimeout(p.timer);
      p.revisions.clear();
      p.app.saveLocalStorage("ikas-index-settings", p.config);
      await p.running.catch(() => {
      });
      await p.run("sync_notes", { updates: [], paths: [] });
      this.display();
    });
  }
};
var Panel = class extends import_obsidian.Modal {
  constructor(plugin, mode) {
    super(plugin.app);
    this.plugin = plugin;
    this.mode = mode;
    this.view = this.app.workspace.getActiveViewOfType(import_obsidian.MarkdownView);
  }
  plugin;
  mode;
  view;
  result;
  query;
  media;
  run(op, args = {}) {
    return this.plugin.run(op, args);
  }
  clear() {
    this.media?.pause();
    this.result.empty();
  }
  onClose() {
    this.clear();
    this.contentEl.empty();
  }
  onOpen() {
    const root = this.contentEl;
    root.addClass("ikas-panel");
    root.createEl("h2", { text: "Ikas Index" });
    this.query = field(
      root,
      "Pregunta, tema o URL de YouTube",
      this.view?.editor.getSelection() || ""
    );
    const bar = root.createDiv("ik-row");
    button(bar, "Buscar", () => this.search());
    button(bar, "Pregunta", async () => {
      const r = await this.run("ask", { question: this.query.value });
      this.clear();
      for (const c of r.claims || [])
        this.result.createEl("p", { text: c.text + " [" + c.source + "]" });
      this.refs(r.sources);
      for (const h of r.chapters || [])
        this.result.createEl("a", { text: h.label, href: h.url });
    });
    button(bar, "Seguir", async () => {
      await this.run("watch", { question: this.query.value });
      new import_obsidian.Notice("Pregunta guardada");
    });
    button(bar, "Lista \xB7 5 min", async () => {
      const r = await this.run("playlist", {
        question: this.query.value,
        seconds: 300
      });
      this.clear();
      this.result.createEl("small", {
        text: r.seconds + " s de pasajes sin revisar"
      });
      this.refs(r.clips);
    });
    for (const [key, label] of Object.entries({
      library: "Biblioteca",
      capture: "A\xF1adir",
      pending: "Propuestas",
      digest: "Preguntas",
      bookmarks: "Guardados",
      due: "Repasar"
    }))
      button(bar, label, () => this.render(key));
    this.result = root.createDiv();
    this.query.onkeydown = (e) => {
      if (e.key === "Enter") this.search().catch(warn);
    };
    this.render(this.mode).catch(warn);
  }
  async search() {
    const r = await this.run("recall", { question: this.query.value });
    this.clear();
    for (const note of r.notes) {
      const item = this.result.createEl("article");
      button(item, note.path, () => {
        this.close();
        return this.app.workspace.openLinkText(note.path, "");
      });
      item.createEl("p", { text: note.excerpt });
    }
    this.refs(r.sources);
  }
  refs(rows) {
    if (!rows.length)
      this.result.createEl("small", { text: "Sin pasajes de fuentes." });
    for (const r of rows) {
      const a = this.result.createEl("article");
      a.createEl("strong", { text: r.title + " \xB7 " + time(r.start) });
      a.createEl("p", { text: r.quote });
      if (r.annotation) a.createEl("p", { text: r.annotation });
      const bar = a.createDiv("ik-row");
      if (r.url) bar.createEl("a", { text: "Abrir fuente", href: r.url });
      const args = { id: r.id, n: r.n };
      button(bar, "Citar", async () => {
        const receipt = await this.run("propose", args);
        if (receipt.status !== "pending")
          await this.run("resolve", { token: receipt.token, state: "pending" });
        await this.render("pending");
      });
      button(
        bar,
        "Guardar",
        () => this.run("review", { ...args, kind: "saved" }).then(
          () => new import_obsidian.Notice("Guardado")
        )
      );
      button(bar, "Visto", async () => {
        await this.run("review", { ...args, kind: "seen" });
        a.remove();
      });
      button(bar, "Similares", async () => {
        const refs = await this.run("related", args);
        this.clear();
        this.refs(refs);
      });
      button(bar, "Tarjeta", () => {
        const q = field(a, "Escribe la pregunta");
        button(a, "Crear tarjeta", async () => {
          await this.run("card", { ...args, prompt: q.value });
          new import_obsidian.Notice("Tarjeta creada");
        });
        q.focus();
      });
      button(bar, "Contexto", async () => {
        const rows2 = await this.run("window", args);
        this.clear();
        this.refs(rows2);
      });
    }
  }
  async render(mode) {
    this.clear();
    if (mode === "search") {
      if (/^https:\/\/(?:[\w.-]+\.)?(?:youtube\.com|youtu\.be)\//.test(
        this.query.value
      ))
        return this.render("capture");
      if (this.query.value) return this.search();
      this.query.focus();
      return;
    }
    if (mode === "capture") {
      this.result.createEl("p", {
        text: "Pega la URL arriba para inspeccionar o encolar. Tambi\xE9n puedes importar un archivo local. Si indicas una URL al importar, se asociar\xE1 al mismo v\xEDdeo."
      });
      const url = () => this.query.value.trim();
      button(this.result, "Inspeccionar", async () => {
        const d = await this.run("inspect", { url: url() });
        this.result.createEl("p", {
          text: d.title + " \xB7 " + d.chapters.length + " cap\xEDtulos"
        });
      });
      button(this.result, "Encolar", async () => {
        await this.run("enqueue", { url: url() });
        await this.render(mode);
      });
      button(this.result, "Procesar siguiente", async () => {
        const r = await this.run("work");
        new import_obsidian.Notice(r.state);
        await this.render(mode);
      });
      const path = field(
        this.result,
        "Ruta absoluta de TXT, SRT, VTT, MD, PDF o multimedia"
      );
      button(this.result, "Importar", async () => {
        await this.run("load", {
          path: path.value,
          ...url() ? { url: url() } : {}
        });
        await this.render("library");
      });
      for (const j of await this.run("jobs")) {
        const a = this.result.createEl("article");
        a.createEl("p", {
          text: j.job + " \xB7 " + j.state + " " + (j.result?.reason || j.result?.error || "")
        });
        if (["failed", "cancelled", "partial", "queued"].includes(j.state))
          button(
            a,
            j.state === "queued" ? "Cancelar" : "Reintentar",
            async () => {
              await this.run("control", {
                job: j.job,
                action: j.state === "queued" ? "cancel" : "resume"
              });
              await this.render(mode);
            }
          );
      }
      return;
    }
    if (mode === "library") {
      const docs = await this.run("list");
      if (!docs.length)
        this.result.createEl("p", { text: "A\xF1ade una fuente para comenzar." });
      for (const d of docs) {
        const a = this.result.createEl("article");
        a.createEl("strong", { text: d.title });
        a.createEl("p", { text: d.summary });
        button(a, "Transcripci\xF3n", () => this.player(d));
        button(a, "Previsualizar ficha", async () => {
          const body = await this.run("note", { id: d.id });
          this.clear();
          this.result.createEl("pre", { text: body });
          button(this.result, "Crear en Ikas/", async () => {
            const v = this.app.vault;
            if (!v.getAbstractFileByPath("Ikas")) await v.createFolder("Ikas");
            await v.create("Ikas/" + d.id + ".md", body);
            new import_obsidian.Notice("Ficha creada");
          });
        });
      }
      return;
    }
    const rows = await this.run(mode);
    if (!rows.length) this.result.createEl("p", { text: "Nada pendiente." });
    if (mode === "bookmarks") this.refs(rows);
    if (mode === "due")
      for (const card of rows) {
        const a = this.result.createEl("article");
        a.createEl("strong", { text: card.prompt });
        button(a, "Ver respuesta", () => {
          a.createEl("p", { text: card.answer.quote });
          for (const remembered of [true, false])
            button(a, remembered ? "Recordado" : "Repetir", async () => {
              await this.run("grade", {
                id: card.answer.id,
                n: card.answer.n,
                remembered
              });
              a.remove();
            });
        });
      }
    if (mode === "digest")
      for (const r of await this.run("questions")) {
        button(this.result, "Seguir \xB7 " + r.question, async () => {
          await this.run("watch", { question: r.question });
          new import_obsidian.Notice("Pregunta guardada");
        });
      }
    if (mode === "digest")
      for (const q of rows) {
        this.result.createEl("h3", { text: q.question });
        button(this.result, "Dejar de seguir", async () => {
          await this.run("watch", { question: q.question, remove: true });
          await this.render(mode);
        });
        this.refs(q.sources);
      }
    if (mode === "pending") {
      const view = this.view, original = view?.editor.getValue(), pos = view?.editor.getCursor("to"), file = view?.file;
      for (const r of rows) {
        const a = this.result.createEl("article");
        a.createEl("pre", { text: r.markdown });
        if (view && file && original !== void 0 && pos)
          button(a, "Insertar en " + file.path, async () => {
            if (view.file !== file || this.app.workspace.getActiveViewOfType(import_obsidian.MarkdownView) !== view)
              throw Error("La nota activa ha cambiado");
            insert(view.editor, original, pos, r.markdown);
            this.close();
            await this.run("resolve", { token: r.token, state: "inserted" });
          });
        else
          a.createEl("small", {
            text: "Abre una nota Markdown para insertar."
          });
        button(a, "Descartar", async () => {
          await this.run("resolve", { token: r.token, state: "dismissed" });
          a.remove();
        });
      }
    }
  }
  async player(doc) {
    const rows = await this.run("fragments", { id: doc.id });
    this.clear();
    const media = this.media = this.result.createEl("video");
    media.controls = true;
    const selector = this.result.createEl("select");
    selector.createEl("option", {
      text: "Seleccionar audio o v\xEDdeo del vault",
      value: ""
    });
    for (const f of this.app.vault.getFiles().filter((f2) => /^(mp3|wav|webm|mp4|ogg|m4a)$/i.test(f2.extension)))
      selector.createEl("option", { text: f.path, value: f.path });
    selector.onchange = () => {
      const f = this.app.vault.getAbstractFileByPath(selector.value);
      if (f instanceof import_obsidian.TFile) media.src = this.app.vault.getResourcePath(f);
    };
    button(this.result, "Escuchar texto", () => {
      const u = new SpeechSynthesisUtterance(
        rows.map((r) => r.body).join(" ")
      );
      const voice = speechSynthesis.getVoices().find((v) => v.localService && v.lang.startsWith("es"));
      if (!voice) throw Error("Sin voz local en espa\xF1ol");
      u.voice = voice;
      speechSynthesis.speak(u);
    });
    button(this.result, "Detener voz", () => speechSynthesis.cancel());
    let active = -1;
    const nodes = rows.map((r, i) => {
      const a = this.result.createEl("article");
      button(a, time(r.start), async () => {
        if (media.src && r.start !== null) {
          media.currentTime = r.start;
          await media.play();
        } else if (doc.url)
          window.open(
            doc.url + "&t=" + Math.floor(r.start || 0) + "s",
            "_blank",
            "noopener"
          );
      });
      a.createSpan({ text: " " + r.body });
      button(
        a,
        "Marcar",
        () => this.run("review", { id: doc.id, n: r.n, kind: "saved" }).then(
          () => new import_obsidian.Notice("Guardado")
        )
      );
      return a;
    });
    media.ontimeupdate = () => {
      const n = rows.findIndex(
        (r) => r.start !== null && r.start <= media.currentTime && (r.end === null || r.end > media.currentTime)
      );
      if (n !== active) {
        nodes[active]?.removeClass("ik-active");
        nodes[n]?.addClass("ik-active");
        nodes[n]?.scrollIntoView({ block: "nearest" });
        active = n;
      }
    };
  }
};
