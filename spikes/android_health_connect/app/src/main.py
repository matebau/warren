import flet as ft

from warren_health_connect import HealthConnect


EXPECTED_STEPS = [None, 111, None, 222, None, 444, None]
STATUS = {
    "ready": "Steps access granted.",
    "denied": "Steps access denied or revoked.",
    "unavailable": "Health Connect is unavailable.",
    "update_required": "Install or update Health Connect and try again.",
    "empty": "No step data in the seven complete local days (7 missing totals).",
    "error": "Health Connect could not complete the request.",
}


def main(page: ft.Page) -> None:
    page.title = "Warren Health Connect Spike"
    page.padding = 20
    page.scroll = ft.ScrollMode.AUTO
    connector = HealthConnect()
    message = ft.Text("Check availability or request access to Steps.", selectable=True)

    async def run(action):
        for button in buttons:
            button.disabled = True
        message.value = "Checking Health Connect…"
        page.update()
        try:
            result = await action()
            status = result["status"]
            message.value = STATUS.get(status, STATUS["error"])
            if status == "ok":
                days = result["days"]
                if [day["steps"] for day in days] == EXPECTED_STEPS:
                    matches = [f'{day["date"]}: {day["steps"]}' for day in days if day["steps"] is not None]
                    message.value = "Synthetic check passed in Python.\n" + "\n".join(matches) + "\n4 missing totals."
                else:
                    message.value = "Steps received in Python. Values differ from the synthetic fixture."
        except (RuntimeError, TimeoutError):
            message.value = STATUS["error"]
        finally:
            for button in buttons:
                button.disabled = False
            page.update()

    async def check(_):
        await run(connector.status)

    async def request(_):
        await run(connector.request_steps)

    async def query(_):
        await run(connector.read_daily_steps)

    buttons = [
        ft.OutlinedButton("Check availability and access", on_click=check),
        ft.Button("Request Steps access", on_click=request),
        ft.Button("Read seven complete days", on_click=query),
    ]
    page.add(ft.Text("Health Connect", size=24), *buttons, message)


ft.run(main)
