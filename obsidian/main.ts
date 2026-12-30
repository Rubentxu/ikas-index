import {
  Plugin,
  Modal,
  Notice,
  PluginSettingTab,
  Setting,
  MarkdownView,
  TFile,
  FileSystemAdapter,
  normalizePath,
} from "obsidian";
import { homedir } from "node:os";
import { createHash } from "node:crypto";
import { join } from "node:path";
import { call, Config, insert } from "./bridge";
const defaults: Config = {
  bin: join(homedir(), ".local/share/ikas-index/venv/bin/ikas-index"),
  folder: "",
  home: join(homedir(), ".local/share/ikas-index"),
  glossary: "",
};
function warn(e: unknown) {
  new Notice(String(e), 8000);
}
function button(el: HTMLElement, text: string, run: () => unknown) {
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
function field(el: HTMLElement, placeholder: string, value = "") {
  const input = el.createEl("input", { type: "text", placeholder });
  input.value = value;
  return input;
}
function time(t: number | null) {
  return t === null
    ? "Texto"
    : Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
}
export default class Ikas extends Plugin {
  config = defaults;
  timer?: number;
  revisions = new Map<string, string>();
  running: Promise<void> = Promise.resolve();
  async onload() {
    const stored = this.app.loadLocalStorage("ikas-index-settings");
    const adapter = this.app.vault.adapter;
    const vaultKey =
      adapter instanceof FileSystemAdapter
        ? createHash("sha256")
            .update(adapter.getBasePath())
            .digest("hex")
            .slice(0, 24)
        : crypto.randomUUID();
    this.config = {
      ...defaults,
      home: join(defaults.home, "vaults", vaultKey),
      ...stored,
    };
    this.app.saveLocalStorage("ikas-index-settings", this.config);
    this.addSettingTab(new Settings(this.app, this));
    this.addRibbonIcon("book-open", "Ikas Index", () => this.panel());
    for (const [id, name] of Object.entries({
      search: "Buscar o preguntar",
      setup: "Comprobar instalación y copiar configuración MCP",
      library: "Biblioteca y reproducción",
      capture: "Añadir fuente",
      pending: "Revisar propuestas",
      digest: "Preguntas pendientes",
      bookmarks: "Marcadores",
      due: "Repasar tarjetas",
    })) {
      this.addCommand({ id, name, callback: () => this.panel(id) });
    }
    this.addCommand({
      id: "sync",
      name: "Sincronizar carpeta autorizada",
      callback: () => {
        this.revisions.clear();
        this.sync()
          .then(() => new Notice("Carpeta sincronizada"))
          .catch(warn);
      },
    });
    this.addCommand({
      id: "base",
      name: "Crear vista de biblioteca",
      callback: () => this.base().catch(warn),
    });
    this.registerEvent(
      this.app.workspace.on("editor-menu", (menu, editor) => {
        if (editor.getSelection())
          menu.addItem((item) =>
            item.setTitle("Buscar en Ikas Index").onClick(() => this.panel()),
          );
      }),
    );
    this.app.workspace.onLayoutReady(() => {
      if (this.config.folder) this.schedule();
    });
    for (const event of ["create", "modify", "rename", "delete"] as const) {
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
  async run(op: string, args: object = {}) {
    return call(this.config, op, args);
  }
  sync() {
    this.running = this.running
      .catch(() => {})
      .then(async () => {
        const folder = this.config.folder.trim();
        if (!folder) throw Error("Elige una carpeta de notas en los ajustes.");
        const prefix = normalizePath(folder) + "/";
        const files = this.app.vault
          .getMarkdownFiles()
          .filter((f) => f.path.startsWith(prefix));
        const paths = files.map((f) => f.path);
        const updates = [];
        const next = new Map<string, string>();
        for (const file of files) {
          const rev = file.stat.mtime + ":" + file.stat.size;
          next.set(file.path, rev);
          if (this.revisions.get(file.path) === rev) continue;
          updates.push({
            path: file.path,
            body: await this.app.vault.cachedRead(file),
          });
        }
        if (
          updates.length ||
          next.size !== this.revisions.size ||
          !paths.length
        )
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
      "filters:\n  and:\n    - 'file.inFolder(\"Ikas\")'\n    - 'file.ext == \"md\"'\nviews:\n  - type: table\n    name: Biblioteca\n    order:\n      - file.name\n      - title\n      - channel\n      - duration\n      - url\n",
    );
    new Notice("Vista creada en Ikas/Biblioteca.base");
  }
}
class Settings extends PluginSettingTab {
  display() {
    const p = this.pluginRef;
    this.containerEl.empty();
    button(this.containerEl, "Comprobar instalación y configurar MCP", () =>
      p.panel("setup"),
    );
    for (const [key, name] of Object.entries({
      bin: "Ejecutable ikas-index · ruta absoluta",
      home: "Índice dedicado a este vault · ruta absoluta",
      glossary: "Glosario JSON opcional · ruta absoluta",
      folder: "Carpeta autorizada para indexar Markdown · relativa al vault",
    })) {
      new Setting(this.containerEl).setName(name).addText((t) =>
        t.setValue(p.config[key as keyof Config]).onChange(async (v) => {
          p.config[key as keyof Config] = v;
          p.revisions.clear();
          p.app.saveLocalStorage("ikas-index-settings", p.config);
        }),
      );
    }
    this.containerEl.createEl("p", {
      text: "Usa un índice distinto por vault. La carpeta se copia al índice local y será consultable mediante MCP. Sincroniza después de cambiarla. Usa el botón para retirar la copia.",
    });
    button(this.containerEl, "Retirar notas del índice", async () => {
      p.config.folder = "";
      window.clearTimeout(p.timer);
      p.revisions.clear();
      p.app.saveLocalStorage("ikas-index-settings", p.config);
      await p.running.catch(() => {});
      await p.run("sync_notes", { updates: [], paths: [] });
      this.display();
    });
  }
  constructor(
    app: import("obsidian").App,
    private pluginRef: Ikas,
  ) {
    super(app, pluginRef);
  }
}
class Panel extends Modal {
  sourceView: MarkdownView | null;
  result!: HTMLElement;
  query!: HTMLInputElement;
  media?: HTMLVideoElement;
  constructor(
    public plugin: Ikas,
    public panelMode: string,
  ) {
    super(plugin.app);
    this.sourceView = this.app.workspace.getActiveViewOfType(MarkdownView);
  }
  run(op: string, args: object = {}) {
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
    this.modalEl?.addClass("ikas-dialog");
    const header = root.createDiv("ik-header");
    header.createEl("h2", { text: "Ikas Index" });
    button(header, "Conexión", () => this.render("setup"));
    const nav = root.createDiv("ik-nav");
    this.query = field(
      root,
      "Pregunta, tema o URL de YouTube",
      this.sourceView?.editor.getSelection() || "",
    );
    const bar = root.createDiv("ik-row");
    button(bar, "Buscar", () => this.search()).classList.add("mod-cta");
    button(bar, "Pregunta", async () => {
      const r = await this.run("ask", { question: this.query.value });
      this.clear();
      for (const c of r.claims || [])
        this.result.createEl("p", { text: "Interpretación sin verificar [" + c.source + "] · " + (c.interpretation || c.text) });
      this.refs(r.sources);
      for (const h of r.chapters || [])
        this.result.createEl("a", { text: h.label, href: h.url });
    });
    button(bar, "Seguir", async () => {
      await this.run("watch", { question: this.query.value });
      new Notice("Pregunta guardada");
    });
    const duration = bar.createEl("select");
    duration.setAttribute("aria-label", "Duración máxima");
    for (const minutes of [5, 10, 20, 30, 60])
      duration.createEl("option", {
        value: String(minutes * 60),
        text: minutes + " min",
      });
    button(bar, "Crear lista", async () => {
      const r = await this.run("playlist", {
        question: this.query.value,
        seconds: Number(duration.value),
      });
      this.clear();
      this.result.createEl("small", {
        text: r.seconds + " s de pasajes sin revisar",
      });
      this.refs(r.clips);
    });
    for (const [key, label] of Object.entries({
      library: "Biblioteca",
      capture: "Añadir",
      pending: "Propuestas",
      digest: "Preguntas",
      bookmarks: "Guardados",
      due: "Repasar",
    }))
      button(nav, label, () => this.render(key));
    this.result = root.createDiv();
    this.query.onkeydown = (e) => {
      if (e.key === "Enter") this.search().catch(warn);
    };
    this.render(this.panelMode).catch(warn);
  }
  async search() {
    if (
      /^https:\/\/(?:[\w.-]+\.)?(?:youtube\.com|youtu\.be)\//.test(
        this.query.value,
      )
    )
      return this.render("capture");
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
  refs(rows: any[]) {
    if (!rows.length)
      this.result.createEl("small", { text: "Sin pasajes de fuentes." });
    for (const [position, r] of rows.entries()) {
      const a = this.result.createEl("article");
      a.createEl("small", {
        text: "[" + (position + 1) + "] " + (r.via ? "Relacionado · " : ""),
      });
      a.createEl("strong", { text: r.title + " · " + time(r.start) });
      a.createEl("p", { text: r.quote });
      if (r.annotation) a.createEl("p", { text: r.annotation });
      const bar = a.createDiv("ik-row");
      if (r.url) bar.createEl("a", { text: "Abrir fuente", href: r.url });
      const args = { id: r.id, n: r.n };
      button(bar, "Traducir", async () => {
        const translated = await this.run("translate", args);
        a.createEl("p", { text: "Traducción automática sin verificar · " + translated.translation });
      });
      button(bar, "Citar", async () => {
        const receipt = await this.run("propose", args);
        if (receipt.status !== "pending")
          await this.run("resolve", { token: receipt.token, state: "pending" });
        await this.render("pending");
      });
      button(bar, "Anotar", () => {
        const note = field(a, "Anotación personal", r.annotation || "");
        button(a, "Guardar anotación", async () => {
          await this.run("review", {
            ...args,
            kind: "saved",
            value: note.value,
          });
          new Notice("Anotación guardada");
        });
        note.focus();
      });
      button(bar, "Guardar", () =>
        this.run("review", {
          ...args,
          kind: "saved",
          value: r.annotation || "",
        }).then(() => new Notice("Guardado")),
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
          new Notice("Tarjeta creada");
        });
        q.focus();
      });
      button(bar, "Contexto", async () => {
        const rows = await this.run("window", args);
        this.clear();
        this.refs(rows);
      });
    }
  }
  async render(mode: string): Promise<void> {
    this.clear();
    if (mode === "setup") {
      const cfg = this.plugin.config;
      this.result.createEl("h3", { text: "Conexión local" });
      const report = this.result.createEl("p", { text: "Comprobando motor…" });
      try {
        const data = await this.run("discover");
        const v = this.plugin.manifest.version;
        report.textContent =
          "Plugin " +
          v +
          " · Motor " +
          data.version +
          (data.version === v
            ? " · Conectado"
            : " · Actualiza ambos componentes");
      } catch (e) {
        report.textContent =
          "No se pudo iniciar el motor. Revisa la ruta del ejecutable en Ajustes → Ikas Index. " +
          String(e);
      }
      this.result.createEl("small", {
        text: "El cliente MCP podrá leer las fuentes y las notas autorizadas de este índice. Usa un cliente de confianza.",
      });
      const sample = JSON.stringify(
        {
          mcpServers: {
            "ikas-index": {
              command: cfg.bin,
              args: ["mcp"],
              env: {
                IK_HOME: cfg.home,
                IK_MCP_COMPACT: "1",
                IK_MCP_CURATE: "0",
                IK_GLOSSARY: cfg.glossary,
              },
            },
          },
        },
        null,
        2,
      );
      this.result.createEl("pre", { text: sample });
      button(this.result, "Copiar configuración MCP", async () => {
        await navigator.clipboard.writeText(sample);
        new Notice("Configuración copiada");
      });
      return;
    }
    if (mode === "search") {
      if (
        /^https:\/\/(?:[\w.-]+\.)?(?:youtube\.com|youtu\.be)\//.test(
          this.query.value,
        )
      )
        return this.render("capture");
      if (this.query.value) return this.search();
      this.result.createEl("h3", { text: "Busca una idea o añade una fuente" });
      this.result.createEl("p", {
        text: "Selecciona un pasaje en una nota para buscar su procedencia. También puedes importar un archivo o pegar una URL de YouTube.",
      });
      button(this.result, "Añadir fuente", () => this.render("capture"));
      this.query.focus();
      return;
    }
    if (mode === "capture") {
      this.result.createEl("p", {
        text: "Pega la URL arriba para inspeccionar o encolar. También puedes importar un archivo local. Si indicas una URL al importar, se asociará al mismo vídeo.",
      });
      if (!/^https:\/\//.test(this.query.value)) this.query.value = "";
      const url = () => this.query.value.trim();
      button(this.result, "Inspeccionar", async () => {
        const d = await this.run("inspect", { url: url() });
        this.result.createEl("p", {
          text: d.title + " · " + d.chapters.length + " capítulos",
        });
      });
      button(this.result, "Encolar", async () => {
        await this.run("enqueue", { url: url() });
        await this.render(mode);
      });
      button(this.result, "Procesar siguiente", async () => {
        const r = await this.run("work");
        new Notice(r.state);
        await this.render(mode);
      });
      const path = field(
        this.result,
        "Ruta absoluta de TXT, SRT, VTT, MD, PDF o multimedia",
      );
      const adapter = this.app.vault.adapter;
      if (adapter instanceof FileSystemAdapter) {
        const select = this.result.createEl("select");
        select.createEl("option", {
          value: "",
          text: "Elegir un archivo del vault…",
        });
        for (const f of this.app.vault
          .getFiles()
          .filter((f) =>
            /^(srt|vtt|txt|md|pdf|mp3|wav|webm|mp4|ogg|m4a|opus|mkv)$/i.test(
              f.extension,
            ),
          ))
          select.createEl("option", { text: f.path, value: f.path });
        select.onchange = () => {
          path.value = select.value ? adapter.getFullPath(select.value) : "";
        };
      }
      button(this.result, "Importar", async () => {
        await this.run("load", {
          path: path.value,
          ...(url() ? { url: url() } : {}),
        });
        await this.render("library");
      });
      for (const j of await this.run("jobs")) {
        const a = this.result.createEl("article");
        a.createEl("p", {
          text:
            j.job +
            " · " +
            j.state +
            " " +
            (j.result?.reason || j.result?.error || ""),
        });
        if (["failed", "cancelled", "partial", "queued"].includes(j.state))
          button(
            a,
            j.state === "queued" ? "Cancelar" : "Reintentar",
            async () => {
              await this.run("control", {
                job: j.job,
                action: j.state === "queued" ? "cancel" : "resume",
              });
              await this.render(mode);
            },
          );
      }
      return;
    }
    if (mode === "library") {
      const docs = await this.run("list");
      if (!docs.length)
        this.result.createEl("p", { text: "Añade una fuente para comenzar." });
      for (const d of docs) {
        const a = this.result.createEl("article");
        a.createEl("strong", { text: d.title });
        a.createEl("p", { text: d.summary });
        button(a, "Transcripción", () => this.player(d));
        button(a, "Previsualizar ficha", async () => {
          const body = await this.run("note", { id: d.id });
          this.clear();
          this.result.createEl("pre", { text: body });
          button(this.result, "Crear en Ikas/", async () => {
            const v = this.app.vault;
            if (!v.getAbstractFileByPath("Ikas")) await v.createFolder("Ikas");
            await v.create("Ikas/" + d.id + ".md", body);
            new Notice("Ficha creada");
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
                remembered,
              });
              a.remove();
            });
        });
      }
    if (mode === "digest")
      for (const r of await this.run("questions")) {
        button(this.result, "Seguir · " + r.question, async () => {
          await this.run("watch", { question: r.question });
          new Notice("Pregunta guardada");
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
      const view = this.sourceView,
        original = view?.editor.getValue(),
        pos = view?.editor.getCursor("to"),
        file = view?.file;
      for (const r of rows) {
        const a = this.result.createEl("article");
        a.createEl("pre", { text: r.markdown });
        if (view && file && original !== undefined && pos)
          button(a, "Insertar en " + file.path, async () => {
            if (
              view.file !== file ||
              this.app.workspace.getActiveViewOfType(MarkdownView) !== view
            )
              throw Error("La nota activa ha cambiado");
            insert(view.editor, original, pos, r.markdown);
            this.close();
            await this.run("resolve", { token: r.token, state: "inserted" });
          });
        else
          a.createEl("small", {
            text: "Abre una nota Markdown para insertar.",
          });
        button(a, "Descartar", async () => {
          await this.run("resolve", { token: r.token, state: "dismissed" });
          a.remove();
        });
      }
    }
  }
  async player(doc: any) {
    const rows = await this.run("fragments", { id: doc.id });
    this.clear();
    const media = (this.media = this.result.createEl("video"));
    media.controls = true;
    const selector = this.result.createEl("select");
    selector.createEl("option", {
      text: "Seleccionar audio o vídeo del vault",
      value: "",
    });
    for (const f of this.app.vault
      .getFiles()
      .filter((f) => /^(mp3|wav|webm|mp4|ogg|m4a)$/i.test(f.extension)))
      selector.createEl("option", { text: f.path, value: f.path });
    selector.onchange = () => {
      const f = this.app.vault.getAbstractFileByPath(selector.value);
      if (f instanceof TFile) media.src = this.app.vault.getResourcePath(f);
    };
    button(this.result, "Escuchar texto", () => {
      const u = new SpeechSynthesisUtterance(
        rows.map((r: any) => r.body).join(" "),
      );
      const voice = speechSynthesis
        .getVoices()
        .find((v) => v.localService && v.lang.startsWith("es"));
      if (!voice) throw Error("Sin voz local en español");
      u.voice = voice;
      speechSynthesis.speak(u);
    });
    button(this.result, "Detener voz", () => speechSynthesis.cancel());
    let active = -1;
    const nodes = rows.map((r: any, i: number) => {
      const a = this.result.createEl("article");
      const seek = button(a, time(r.start), async () => {
        if (media.src && r.start !== null) {
          media.currentTime = r.start;
          await media.play();
        } else if (!doc.url)
          new Notice(
            "Selecciona un archivo multimedia del vault para reproducir este pasaje",
          );
        else
          window.open(
            doc.url + "&t=" + Math.floor(r.start || 0) + "s",
            "_blank",
            "noopener",
          );
      });
      if (!doc.url && r.start === null) seek.disabled = true;
      a.createSpan({ text: " " + r.body });
      button(a, "Marcar", () =>
        this.run("review", { id: doc.id, n: r.n, kind: "saved" }).then(
          () => new Notice("Guardado"),
        ),
      );
      return a;
    });
    media.ontimeupdate = () => {
      const n = rows.findIndex(
        (r: any) =>
          r.start !== null &&
          r.start <= media.currentTime &&
          (r.end === null || r.end > media.currentTime),
      );
      if (n !== active) {
        nodes[active]?.removeClass("ik-active");
        nodes[n]?.addClass("ik-active");
        nodes[n]?.scrollIntoView({ block: "nearest" });
        active = n;
      }
    };
  }
}
