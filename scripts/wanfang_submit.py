"""Automate Wanfang AIGC submission, prepaid energy payment, polling, and report download via Chrome CDP."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdp import CDPClient, find_page_ws


def submit_check(file_path: str, title: str, author: str, use_energy_card: bool = False):
    ws_url, _, _ = find_page_ws("wanfangdata.com.cn")
    cdp = CDPClient(ws_url)

    cdp.eval_js('location.href = "https://jc.wanfangdata.com.cn/AIGCPaper"')
    time.sleep(3)

    cdp.eval_js(
        f"""
    (() => {{
      const inputs = document.querySelectorAll("input.el-input__inner");
      function setVal(el, val) {{
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
        setter.call(el, val);
        el.dispatchEvent(new Event("input", {{bubbles: true}}));
        el.dispatchEvent(new Event("change", {{bubbles: true}}));
      }}
      if (inputs[0]) setVal(inputs[0], {json.dumps(title)});
      if (inputs[1]) setVal(inputs[1], {json.dumps(author)});
    }})()
    """
    )

    doc = cdp.call("DOM.getDocument", {"depth": -1})
    node = cdp.call(
        "DOM.querySelector",
        {"nodeId": doc["root"]["nodeId"], "selector": "input.el-upload__input"},
    )
    cdp.call("DOM.setFileInputFiles", {"nodeId": node["nodeId"], "files": [file_path]})
    time.sleep(3.5)

    cdp.eval_js("document.querySelector('#subBtn').click()")
    time.sleep(3.5)

    if not use_energy_card:
        print("Order submitted; stopped at payment page for manual checkout.")
        cdp.close()
        return

    cdp.eval_js(
        """
    (() => {
      const el = Array.from(document.querySelectorAll("*"))
        .find(e => e.children.length === 0 && (e.innerText || "").trim() === "充值卡支付");
      if (el) { el.click(); if (el.parentElement) el.parentElement.click(); }
    })()
    """
    )
    time.sleep(1.5)

    cdp.eval_js(
        """
    (() => {
      const el = Array.from(document.querySelectorAll("button, a, div, span"))
        .find(e => e.children.length === 0 && (e.innerText || "").trim() === "确认支付");
      if (el) el.click();
    })()
    """
    )
    time.sleep(1.5)

    cdp.eval_js(
        """
    (() => {
      const btn = Array.from(document.querySelectorAll("button, .el-button"))
        .find(b => b.offsetParent !== null && (b.innerText || "").trim() === "确定");
      if (btn) btn.click();
    })()
    """
    )
    time.sleep(4)

    cdp.eval_js('location.href = "https://jc.wanfangdata.com.cn/checkResults"')
    time.sleep(3)

    for attempt in range(40):
        rows = cdp.eval_js(
            """
        (() => Array.from(document.querySelectorAll("tbody tr"))
          .slice(0, 3)
          .map(r => r.innerText.replace(/\\s+/g, " ").trim()))()
        """
        )
        print(f"[poll {attempt}] {rows[0] if rows else 'EMPTY'}")
        if rows and ("检测成功" in rows[0] or "疑似AI生成比" in rows[0]):
            cdp.eval_js(
                "(() => { const el = document.querySelector('tbody tr .download'); if (el) el.click(); })()"
            )
            time.sleep(5)
            print("Report download triggered.")
            break
        time.sleep(6)
        cdp.eval_js("location.reload()")
        time.sleep(2.5)

    cdp.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Submit file to Wanfang AIGC via Chrome CDP")
    parser.add_argument("file", help="Absolute path to .txt or .docx file")
    parser.add_argument("--title", required=True, help="Normal academic paper title")
    parser.add_argument("--author", default="测试", help="Author name")
    parser.add_argument("--pay-energy", action="store_true", help="Pay with prepaid energy card and download report")
    args = parser.parse_args()
    submit_check(args.file, args.title, args.author, args.pay_energy)
