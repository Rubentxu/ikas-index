import asyncio
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.sync_api import sync_playwright


async def propose(config):
    params = StdioServerParameters(
        command=config["command"],
        args=config["args"],
        env={**config["env"], "PATH": os.environ["PATH"], "IK_MCP_CURATE": "1"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            r = await client.call_tool("search", {"question": "skills", "k": 1})
            ref = r.structuredContent["data"][0]
            assert ref["start"] == 72.5
            r = await client.call_tool("propose", {"id": ref["id"], "n": ref["n"]})
            assert r.structuredContent["data"]["status"] == "pending"


import json

with sync_playwright() as pw:
    b = pw.chromium.connect_over_cdp("http://127.0.0.1:9339")
    p = b.contexts[0].pages[0]
    p.set_default_timeout(4000)
    p.on("pageerror", lambda e: print("ERROR", e))
    root = p.locator(".ikas-panel")

    def snap(name):
        root.page.screenshot(path="/tmp/ikshots/" + name + ".png")

    def click(name):
        root.get_by_role("button", name=name, exact=True).first.click()

    def cmd(key):
        assert p.evaluate(
            '(id)=>app.commands.executeCommandById("ikas-index:"+id)', key
        ), key

    def close():
        root.page.keyboard.press("Escape")
        root.wait_for(state="hidden")

    try:
        p.wait_for_function('window.app?.plugins?.manifests?.["ikas-index"]')
        assert p.evaluate("app.vault.getName()") == "ikvault"
        if (
            p.evaluate("app.vault.adapter.getBasePath()") != "/tmp/ikvault"
            or not Path("/tmp/ikvault/.ikas-test-only").is_file()
        ):
            raise RuntimeError("Solo se ejecuta en el vault desechable del laboratorio")
        if (
            p.evaluate("app.vault.getAbstractFileByPath('Consulta.md')?.path")
            != "Consulta.md"
        ):
            raise ValueError("Falta Consulta.md")
        Path("/tmp/ikshots").mkdir(exist_ok=True)
        p.wait_for_function('app.plugins.plugins["ikas-index"]?.config')
        p.evaluate(
            "async()=>await app.workspace.getLeaf().openFile(app.vault.getAbstractFileByPath('Consulta.md'))"
        )
        p.wait_for_function("app.workspace.activeEditor?.editor")
        p.wait_for_timeout(500)
        for popup in p.context.pages[1:]:
            if "Settings - ikvault" in popup.locator("body").inner_text():
                popup.close()
        p.bring_to_front()
        p.locator(".cm-content").first.click()
        cmd("setup")
        root.get_by_text("Conectado", exact=False).wait_for()
        config = json.loads(root.locator("pre").inner_text())["mcpServers"][
            "ikas-index"
        ]
        assert config["env"]["IK_MCP_CURATE"] == "0"
        print("conexión OK")
        close()
        cmd("capture")
        root.locator("input").last.fill("/tmp/ikvault/demo.srt")
        click("Importar")
        root.get_by_text("Transcripción", exact=True).first.wait_for()
        print("import ok")
        close()
        p.evaluate(
            """()=>app.workspace.activeEditor.editor.setSelection({line:0,ch:0},{line:0,ch:12})"""
        )
        cmd("search")
        root.locator("article").first.wait_for()
        click("Anotar")
        root.get_by_placeholder("Anotación personal").fill("Revisar el ejemplo")
        click("Guardar anotación")
        click("Guardados")
        root.get_by_text("Revisar el ejemplo", exact=True).wait_for()
        click("Buscar")
        root.locator("article").nth(1).wait_for()
        snap("search")
        assert (
            "1:12"
            in root.locator("article")
            .filter(has=p.locator("strong"))
            .first.inner_text()
        )
        close()
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pool.submit(asyncio.run, propose(config)).result()
        assert (
            p.evaluate("app.workspace.activeEditor.editor.getValue().trim()")
            == "MCP y skills"
        )
        print("proposal MCP ok")
        cmd("pending")
        root.locator("pre").first.wait_for()
        snap("proposal")
        p.evaluate(
            "()=>app.workspace.activeEditor.editor.setValue('Modificación concurrente')"
        )
        click("Insertar en Consulta.md")
        p.get_by_text("La nota ha cambiado", exact=False).wait_for()
        assert (
            p.evaluate("app.workspace.activeEditor.editor.getValue()")
            == "Modificación concurrente"
        )
        print("conflict ok")
        p.evaluate("()=>app.workspace.activeEditor.editor.setValue('MCP y skills')")
        close()
        cmd("pending")
        click("Insertar en Consulta.md")
        root.wait_for(state="hidden")
        p.wait_for_function(
            "app.workspace.activeEditor.editor.getValue().includes('Las skills')"
        )
        print("insert ok")
        p.evaluate("()=>app.workspace.activeEditor.editor.undo()")
        p.wait_for_function(
            "!app.workspace.activeEditor.editor.getValue().includes('Las skills')"
        )
        print("undo ok")
        cmd("library")
        click("Transcripción")
        root.locator("select").filter(
            has=p.locator('option[value="video.webm"]')
        ).select_option(value="video.webm")
        p.wait_for_function(
            "document.querySelector('.ikas-panel video')?.readyState>=1"
        )
        click("1:12")
        p.wait_for_function(
            "document.querySelector('.ikas-panel .ik-active')?.textContent.includes('skills')"
        )
        print("media ok", root.locator("video").evaluate("e=>e.currentTime"))
        snap("media")
        close()
        cmd("library")
        click("Previsualizar ficha")
        click("Crear en Ikas/")
        p.wait_for_function(
            "app.vault.getMarkdownFiles().some(f=>f.path.startsWith('Ikas/'))"
        )
        close()
        cmd("base")
        p.wait_for_function("app.vault.getAbstractFileByPath('Ikas/Biblioteca.base')")
        p.evaluate(
            "async()=>await app.workspace.getLeaf().openFile(app.vault.getAbstractFileByPath('Ikas/Biblioteca.base'))"
        )
        p.locator(".bases-view").first.wait_for()
        p.wait_for_timeout(300)
        snap("base")
        assert "demo" in p.locator(".bases-view").first.inner_text()
        print("base ok")
        p.evaluate(
            """async()=>{const plugin=app.plugins.plugins['ikas-index'];plugin.config.folder="Ikas";await plugin.sync()}"""
        )
        assert p.evaluate(
            """async()=>{const plugin=app.plugins.plugins['ikas-index'];const r=await plugin.run('recall',{question:'skills'});return r.notes.length===1 && r.notes[0].path.startsWith("Ikas/")}"""
        )
        print("folder ok")
        p.evaluate("""async()=>{await app.plugins.disablePlugin("ikas-index");}""")
        assert not p.evaluate(
            "Object.keys(app.commands.commands).some(x=>x.startsWith('ikas-index:'))"
        )
        p.evaluate("""async()=>{await app.plugins.enablePlugin("ikas-index");}""")
        assert (
            p.evaluate(
                "Object.keys(app.commands.commands).filter(x=>x.startsWith('ikas-index:')).length"
            )
            == 10
        )
        print("reload ok")
    except Exception:
        print(p.locator("body").inner_text()[-600:])
        snap("error")
        raise
