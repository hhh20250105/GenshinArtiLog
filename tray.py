from threading import Event, Thread
import webbrowser
from PIL import Image, ImageDraw
from pystray import Icon, Menu, MenuItem as Item

from catalog import ROOT


def run_tray(server, collector, address, open_page=False):
    image = Image.open(ROOT/"static/icons/15002-0.png").convert("RGBA")
    live = image.copy()
    ImageDraw.Draw(live).ellipse((104,104,160,160), fill="#18b48a", outline="white",width=6)
    end = Event()

    def toggle(icon, item):
        if collector.status()["running"]:
            collector.stop()
        else:
            collector.start()

    def close(icon, item):
        end.set()
        icon.stop()

    def choice(key, text):
        return Item(text, lambda icon,item: collector.status(**{key:not collector.status()[key]}),
                    checked=lambda item: collector.status()[key])

    def counts():
        state = collector.status()
        return f"已入库 {state['saved']} · 待确认 {state['pending']}"

    tray = Icon("relic-journal", image, "圣遗物手记", Menu(
        Item("打开圣遗物手记", lambda: webbrowser.open(address), default=True),
        Item(lambda item: counts(), None, enabled=False),
        Item(lambda item: collector.status()["message"], None, enabled=False),
        Menu.SEPARATOR,
        Item(lambda item: "停止后台采集" if collector.status()["running"] else "开始后台采集", toggle),
        choice("sound","记录提示音"),
        choice("auto","结算自动入库"),
        Menu.SEPARATOR,
        Item("退出手记", close)
    ))

    def setup(icon):
        icon.visible = True
        if open_page:
            webbrowser.open(address)
        previous = None
        while not end.is_set():
            state = collector.status()
            title = f"圣遗物手记 · {state['message']}\n{counts()}"
            current = (title, state["running"], state["auto"], state["sound"])
            if current != previous:
                icon.title = title
                if previous is None or current[1] != previous[1]:
                    icon.icon = live if current[1] else image
                icon.update_menu()
                previous = current
            end.wait(.75)

    Thread(target=server.run, daemon=True).start()
    try:
        tray.run(setup)
    finally:
        end.set()
        collector.stop(wait=True)
        server.close()
