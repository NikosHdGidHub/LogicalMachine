import os
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread

@contextmanager
def serve():
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:yield f"http://127.0.0.1:{server.server_port}/viewer.html"
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

import unittest
from playwright.sync_api import sync_playwright
from pke.data import ROOT

class Viewer(unittest.TestCase):
    def test_local_file_and_navigation(self):
        with serve() as url, sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("PKE_CHROMIUM") or None,args=["--no-sandbox"])
            page=browser.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector(".vertex")
            page.locator("#file").set_input_files(str(ROOT/"knowledge.json"))
            page.wait_for_selector(".vertex")
            self.assertEqual(page.locator(".vertex").count(),len(__import__("json").loads((ROOT/"knowledge.json").read_text())["nodes"]))
            panel=page.locator("#detail")
            panel.get_by_role("button",name="TX",exact=True).first.click()
            self.assertIn("Передатчик готов",panel.inner_text())
            panel.get_by_role("button",name="BOTH",exact=True).first.click()
            self.assertIn("and_ind",panel.inner_text())
            self.assertIn("81%",panel.inner_text())
            page.locator("#search").fill("ровно одно")
            self.assertEqual(page.locator(".vertex").count(),1)
            page.locator(".vertex").click()
            self.assertIn("ровно одно",panel.inner_text())
            page.locator("#search").fill("")
            page.locator("#mode").select_option("cycle")
            page.get_by_role("button",name="U Резерв повторяет состояние дублёра",exact=True).click()
            self.assertIn("ambiguous",panel.inner_text())
            page.locator("#file").set_input_files(dict(name="bad.json",mimeType="application/json",buffer=b"oops"))
            page.wait_for_function('document.querySelector("#error").textContent.includes("Ошибка загрузки")')
            self.assertFalse(errors,errors)
            browser.close()
