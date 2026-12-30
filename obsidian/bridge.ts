import { spawn } from "node:child_process";
import { isAbsolute } from "node:path";
export interface Config {
  bin: string;
  home: string;
  folder: string;
  glossary: string;
}
export function call(
  config: Config,
  op: string,
  args: object = {},
): Promise<any> {
  if (!isAbsolute(config.bin) || !isAbsolute(config.home))
    throw Error("Configura las rutas absolutas del ejecutable y del índice.");
  return new Promise((resolve, reject) => {
    const child = spawn(config.bin, ["call", op], {
      shell: false,
      windowsHide: true,
      env: {
        ...process.env,
        IK_HOME: config.home,
        IK_GLOSSARY: config.glossary,
      },
      timeout: 3600000,
    });
    let out = "",
      err = "";
    child.stdout.setEncoding("utf8").on("data", (s: string) => {
      out += s;
      if (out.length > 16000000) child.kill();
    });
    child.stderr.setEncoding("utf8").on("data", (s: string) => {
      err = (err + s).slice(-2000);
    });
    child.once("error", reject);
    child.once("close", (code) => {
      try {
        if (code !== 0) throw Error(err || "El proceso se interrumpió");
        resolve(JSON.parse(out));
      } catch (e) {
        reject(e);
      }
    });
    child.stdin.on("error", reject);
    child.stdin.end(JSON.stringify(args));
  });
}
export function insert(
  editor: {
    getValue: () => string;
    replaceRange: (s: string, pos: any) => void;
  },
  original: string,
  pos: any,
  markdown: string,
) {
  if (editor.getValue() !== original)
    throw Error("La nota ha cambiado. Vuelve a abrir la propuesta.");
  editor.replaceRange("\n" + markdown + "\n", pos);
}
