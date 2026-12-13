"""Exercise the standalone simulator in a real, offline Chromium page."""

import argparse
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SIMULATOR = (ROOT / "index.html").as_uri()
LOCALES = ("ja", "en", "zh-CN", "zh-TW", "ko")


def run(browser_path: str | None, screenshots: Path | None) -> None:
    checks = []
    page_errors = []
    external_requests = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=browser_path)
        context = browser.new_context(
            locale="en-US", viewport={"width": 1440, "height": 980}, offline=True
        )
        page = context.new_page()
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on(
            "request",
            lambda request: external_requests.append(request.url)
            if request.url.startswith(("https://", "http://"))
            else None,
        )
        page.clock.install()
        page.goto(SIMULATOR)

        def check(name, expression):
            assert page.evaluate(expression), name
            checks.append(name)
            print(f"PASS {name}", flush=True)

        def fresh():
            page.evaluate("view = 'kiosk'; lang = 'en'; confirmClear()")

        def start_payment(locale="zh-CN"):
            page.evaluate(
                "(locale) => { lang = locale; consent = true; go('package'); openPayment(); }",
                locale,
            )
            page.evaluate("electronicPay()")

        def scan_both():
            page.evaluate("capture()")
            page.clock.run_for(1150)
            page.evaluate("capture()")
            page.clock.run_for(2500)

        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=screenshots / "kiosk.png", full_page=True)

        check("loads_from_file_offline", "location.protocol === 'file:' && !navigator.onLine")

        # Traverse the main path with actual buttons and inputs.
        page.get_by_role("button", name="Begin your experience").click()
        page.get_by_role("button", name="简体中文").click()
        assert page.get_by_role("button", name="下一步").is_disabled()
        page.locator("#consent").check()
        page.locator("#digital").check()
        page.get_by_role("button", name="下一步").click()
        page.get_by_role("button", name="下一步").click()
        page.get_by_role("button", name="模拟电子支付", exact=True).click()
        for duration in (1150, 2500):
            page.get_by_role("button", name="使用固定样例模拟采集").click()
            page.clock.run_for(duration)
        check(
            "two_hand_sample_freezes_the_report",
            "session.hands.join(',') === 'right,left' && step === 'result' && !!session.report_id",
        )
        if screenshots:
            page.screenshot(path=screenshots / "report-result.png", full_page=True)
        page.locator(".content .primary").click()
        page.clock.run_for(1250)
        check("simulated_print_completes", "step === 'done' && session.status === 'COMPLETED'")
        page.locator(".content button.secondary").click()
        check("completed_session_opens_its_report", "view === 'report' && !!document.querySelector('.phone')")
        page.get_by_role("button", name="Session log").click()
        check("completed_order_visible_in_log", "document.querySelector('table').textContent.includes('COMPLETED')")
        with page.expect_download() as event:
            page.get_by_role("button", name="Export JSON").click()
        record = json.loads(event.value.path().read_text(encoding="utf-8"))
        assert event.value.suggested_filename == "kiosk-simulation.json"
        assert len(record["orders"]) == 1
        assert record["orders"][0]["status"] == "COMPLETED"
        assert record["orders"][0]["sample"] is True
        checks.append("synthetic_session_exports_as_json")
        print("PASS synthetic_session_exports_as_json", flush=True)

        page.reload()
        page.get_by_role("button", name="Session log").click()
        check("log_survives_reload", "document.querySelector('table').textContent.includes('COMPLETED')")
        page.get_by_role("button", name="Clear records").click()
        page.get_by_role("dialog").get_by_role("button", name="Clear records").click()
        check("log_can_be_cleared", "store.orders.length === 0 && store.logs.length === 0")

        for locale in LOCALES:
            fresh()
            start_payment(locale)
            scan_both()
            check(
                f"report_locale_{locale}",
                "step === 'result' && report.language === lang && report.keywords.length === 3",
            )
            check(
                f"report_fits_{locale}",
                """(() => {
                    const content = document.querySelector('.content');
                    return content.scrollHeight <= content.clientHeight + 3;
                })()""",
            )

        fresh()
        page.get_by_label("Scenario").select_option("NO_PAPER")
        start_payment()
        check("preflight_no_paper_blocks_payment", "session === null")

        fresh()
        start_payment()
        scan_both()
        report_id = page.evaluate("report.id")
        page.get_by_label("Scenario").select_option("NO_PAPER")
        page.evaluate("beginPrint()")
        check("no_paper_keeps_paid_session", "session.paid === 800 && session.print_status === 'WAITING_FOR_PAPER'")
        page.evaluate("resumePaper()")
        page.clock.run_for(1250)
        check(
            "replenishing_paper_prints_the_same_report",
            f"report.id === {json.dumps(report_id)} && session.print_status === 'PRINTED'",
        )

        fresh()
        page.get_by_label("Scenario").select_option("PAYMENT_UNKNOWN")
        start_payment()
        page.get_by_role("button", name="Reset session").click()
        check("unknown_payment_blocks_reset", "session.status === 'PAYMENT_UNKNOWN' && step === 'payment_unknown'")
        page.get_by_role("dialog").get_by_role("button", name="Close").click()
        page.locator(".content button").click()
        page.get_by_role("button", name="Confirm simulated payment").click()
        check("payment_reconciliation_resumes_session", "session.paid === 800 && step === 'right'")
        scan_both()
        page.get_by_label("Scenario").select_option("PRINT_UNKNOWN")
        page.evaluate("beginPrint(); resetExperience()")
        check("unknown_print_blocks_reset", "session.print_status === 'UNKNOWN' && step === 'print_unknown'")
        page.get_by_role("dialog").get_by_role("button", name="Close").click()
        page.locator(".content button").click()
        page.get_by_role("button", name="Confirm simulated print").click()
        check("print_reconciliation_completes_session", "session.status === 'COMPLETED'")

        fresh()
        page.get_by_label("Scenario").select_option("OFFLINE")
        start_payment("en")
        check("offline_blocks_card_payment", "session.paid === 0 && step === 'pay'")
        for amount in (500, 100, 100, 100):
            page.get_by_role("button", name=str(amount), exact=True).click()
        scan_both()
        check("offline_cash_uses_local_template", "session.paid === 800 && report.mode === 'LOCAL_TEMPLATE'")

        fresh()
        start_payment()
        page.get_by_label("Scenario").select_option("LOW_QUALITY")
        page.evaluate("capture()")
        check("poor_capture_collects_no_sample", "step === 'quality_error' && session.hands.length === 0")
        page.evaluate("retryCapture()")
        scan_both()
        check("poor_capture_can_be_retried", "step === 'result'")

        fresh()
        start_payment()
        page.get_by_label("Scenario").select_option("AI_TIMEOUT")
        scan_both()
        check("report_timeout_uses_local_template", "report.mode === 'LOCAL_TEMPLATE'")

        fresh()
        start_payment()
        page.evaluate("capture(); refundAndReset()")
        start_payment()
        page.clock.run_for(1150)
        check("old_capture_does_not_advance_new_session", "step === 'right' && session.hands.length === 0")

        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Report preview", exact=True).click()
        check("narrow_report_has_no_horizontal_overflow", "document.documentElement.scrollWidth <= 390")
        if screenshots:
            page.screenshot(path=screenshots / "report-mobile.png", full_page=True)

        # Browsers may disable storage for local files or private profiles.
        context.close()
        context = browser.new_context(locale="en-US", offline=True)
        page = context.new_page()
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.add_init_script(
            """Object.defineProperty(window, 'localStorage', {
                get() { throw new DOMException('Blocked by browser', 'SecurityError'); },
            });"""
        )
        page.goto(SIMULATOR)
        page.get_by_label("Scenario").select_option("OFFLINE")
        start_payment("en")
        page.get_by_role("button", name="Session log").click()
        check(
            "in_memory_fallback_keeps_simulation_usable",
            """step === 'pay' && store.orders.length === 1
                && document.querySelector('.session-log').textContent.includes('in memory')""",
        )

        assert not external_requests, f"Unexpected network requests: {external_requests}"
        checks.append("simulator_makes_no_http_requests")
        print("PASS simulator_makes_no_http_requests", flush=True)
        assert not page_errors, f"Browser errors: {page_errors}"
        checks.append("no_uncaught_browser_errors")
        print("PASS no_uncaught_browser_errors", flush=True)
        browser.close()

    print(f"{len(checks)} browser checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default=os.getenv("BROWSER_PATH"))
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    run(args.browser, args.screenshots)
