# Kiosk Flow Simulator

A standalone browser simulator for testing self-service kiosk flows and their recovery paths. The sample kiosk produces a synthetic palm-themed keepsake. It runs locally from one HTML file with no server or runtime dependencies.

## Try it

1. Download **index.html** from the [latest release](https://github.com/yinx0918-bot/kiosk-flow-simulator/releases/latest).
2. Open it in a desktop browser and start the kiosk flow. The sample supports English, Japanese, Simplified Chinese, Traditional Chinese, and Korean.
3. Use **Scenario** to switch fault conditions before the affected step. Open **Session log** to inspect simulated orders, export JSON, or clear local records.

| Scenario | What to check |
| --- | --- |
| Normal | Simulate a payment, accept two synthetic samples, then print the report. |
| Network offline | Pay with simulated coins and finish using the local report template. |
| Printer out of paper | Before payment, payment pauses. After payment, refill paper to print the original report. |
| Unknown payment or print outcome | Confirm the outcome in the reconciliation dialog to continue the same session. |
| Poor capture quality | Retry and continue the capture flow. |
| Report generation timeout | The local report template completes delivery. |

The demo uses synthetic data and virtual payment, capture, and printing. Session snapshots and events are stored in the current browser when local storage is available. Use **Clear records** to remove them. The simulator falls back to in-memory operation if the browser blocks local storage.

## Adapt it

The `dict` object in `index.html` contains the visitor-facing translations and sample report copy. The kiosk screens live in `kioskContent()`. The scenario selector drives payment, capture, report, and print transitions. Use `tests/browser_smoke.py` as a reference when adding a scene or changing a transition.

## Run the browser tests

Use Python 3.12 and run these commands from the repository root.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python tests/browser_smoke.py
```

On Linux, `python -m playwright install --with-deps chromium` also installs the system packages Chromium needs. The suite opens the HTML through a file URL with Chromium offline and uses a virtual clock to exercise the simulated device delays.

To share a reproducible issue, include the browser, chosen scenario, the step that failed, and the expected behavior.

## 中文快速开始

从 [发行版](https://github.com/yinx0918-bot/kiosk-flow-simulator/releases/latest) 下载 `index.html`，用桌面浏览器打开即可。进入终端后可选日语、英语、简体中文、繁体中文和韩语。通过顶部的故障场景菜单复现断网、缺纸、采集质量不合格，以及支付或打印结果不明。在操作记录页查看并导出合成订单和事件。

## License

[MIT](LICENSE)
