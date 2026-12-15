import os
import json
import time
import shutil
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
EXT = BASE / "extension"
PREVIEW = BASE / "preview"
AGENT_TMP = BASE / ".agent_tmp"
AGENT_TMP.mkdir(parents=True, exist_ok=True)
PREVIEW.mkdir(parents=True, exist_ok=True)


def find_browser():
    env_path = os.environ.get("BROWSER_PATH")
    candidates = [
        env_path,
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise RuntimeError("未找到 Edge/Chrome，可通过环境变量 BROWSER_PATH 指定浏览器可执行文件")


EDGE = find_browser()
TEST_IMAGE = EXT / "assets" / "icons" / "icon128.png"

QUOTES = json.loads((EXT / "data" / "quotes.json").read_text(encoding="utf-8"))
QUOTE_BY_TEXT = {item["hitokoto"]: item for item in QUOTES}


def expected_quote_from(text: str) -> str:
    item = QUOTE_BY_TEXT.get(text)
    assert item is not None, f"quote not found in local quotes.json: {text!r}"
    parts = [part for part in [item.get("from", ""), item.get("creator", "")] if part]
    return " · ".join(parts)

profile_dir = Path(tempfile.mkdtemp(prefix="aihome-profile-", dir=str(AGENT_TMP)))
tmp_dir = Path(tempfile.mkdtemp(prefix="aihome-tmp-", dir=str(AGENT_TMP)))
os.environ["TEMP"] = str(tmp_dir)
os.environ["TMP"] = str(tmp_dir)
os.environ["TMPDIR"] = str(tmp_dir)

report = {
    "status": "FAIL",
    "checks": {},
    "console_errors": [],
    "page_errors": [],
    "external_requests": [],
    "failed_requests": [],
    "screenshots": {},
}

try:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            executable_path=EDGE,
            headless=True,
            viewport={"width": 1600, "height": 900},
            device_scale_factor=1,
            args=[
                f"--disable-extensions-except={EXT}",
                f"--load-extension={EXT}",
                "--no-first-run",
                "--no-default-browser-check",
                "--autoplay-policy=no-user-gesture-required",
                "--disable-features=msEdgeFirstRunExperience",
            ],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        console_errors = []
        page_errors = []
        external_requests = []
        failed_requests = []
        internal_aborted = []

        def on_console(msg):
            if msg.type == "error":
                console_errors.append(msg.text)

        def on_pageerror(err):
            page_errors.append(str(err))

        def on_request(req):
            url = req.url
            if url.startswith("http://") or url.startswith("https://"):
                external_requests.append({"method": req.method, "url": url, "type": req.resource_type})

        def on_requestfailed(req):
            url = req.url
            if url.startswith("http://") or url.startswith("https://"):
                failed_requests.append({"url": url, "failure": req.failure})
            elif url.startswith("chrome-extension://"):
                internal_aborted.append({"url": url, "failure": req.failure})

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("request", on_request)
        page.on("requestfailed", on_requestfailed)

        # 通过 edge://newtab 验证 newtab override
        page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        page.wait_for_selector("#clock", timeout=10000)
        page.wait_for_function("""() => {
          const stage = document.getElementById('bg-stage');
          return stage && getComputedStyle(stage).backgroundImage.includes('gradient');
        }""", timeout=10000)
        time.sleep(2.2)

        page_url = page.url
        assert page_url.startswith("chrome-extension://") and page_url.endswith("/newtab.html"), f"newtab override failed: {page_url}"
        report["checks"]["newtab_override"] = True

        # 1. 日期/农历 UI（本机日期 2026-12-15，对齐原版 Minimalism 副标题）
        date_line_text = page.locator("#date-line").inner_text()
        assert date_line_text == "2026 年 12 月 15 日 星期二 初七 · 今天无日程", f"date line mismatch: {date_line_text!r}"
        report["checks"]["date_line"] = {"text": date_line_text}

        # 农历模块关键日期直接断言（页面内动态 import）
        lunar_checks = page.evaluate("""async () => {
          const m = await import('./js/lunar.js');
          const c1 = m.getDateInfo(2026, 12, 15);
          const c2 = m.getDateInfo(2026, 2, 17);
          const c3 = m.getDateInfo(2026, 9, 25);
          const c4 = m.getDateInfo(2027, 2, 5);
          const c5 = m.getDateInfo(2027, 2, 6);
          const c6 = m.getDateInfo(2025, 7, 25);
          return {
            c1: { y: c1.lunar.yearGanZhi, text: c1.lunar.lunarText, m: c1.lunar.monthGanZhi, d: c1.lunar.dayGanZhi },
            c2: { text: c2.lunar.lunarText, f: c2.festivals },
            c3: { text: c3.lunar.lunarText, f: c3.festivals },
            c4: { y: c4.lunar.yearGanZhi, text: c4.lunar.lunarText, f: c4.festivals },
            c5: { y: c5.lunar.yearGanZhi, text: c5.lunar.lunarText, f: c5.festivals },
            c6: { y: c6.lunar.yearGanZhi, text: c6.lunar.lunarText, leap: c6.lunar.isLeap },
          };
        }""")
        assert lunar_checks["c1"] == {"y": "丙午", "text": "十一月初七", "m": "庚子", "d": "癸亥"}, lunar_checks["c1"]
        assert lunar_checks["c2"]["text"] == "正月初一" and "春节" in lunar_checks["c2"]["f"], lunar_checks["c2"]
        assert lunar_checks["c3"]["text"] == "八月十五" and "中秋节" in lunar_checks["c3"]["f"], lunar_checks["c3"]
        assert lunar_checks["c4"]["y"] == "丙午" and lunar_checks["c4"]["text"] == "腊月廿九" and "除夕" in lunar_checks["c4"]["f"], lunar_checks["c4"]
        assert lunar_checks["c5"]["y"] == "丁未" and lunar_checks["c5"]["text"] == "正月初一" and "春节" in lunar_checks["c5"]["f"], lunar_checks["c5"]
        assert lunar_checks["c6"]["y"] == "乙巳" and lunar_checks["c6"]["text"] == "闰六月初一" and lunar_checks["c6"]["leap"] is True, lunar_checks["c6"]
        report["checks"]["lunar_page_api"] = lunar_checks

        # 2. 时钟跳动与格式（还原原版 HH : mm : ss 带空格格式）
        clock_before = page.locator("#clock-time").inner_text()
        assert __import__("re").fullmatch(r"\d{2} : \d{2} : \d{2}", clock_before), clock_before
        time.sleep(1.35)
        clock_after = page.locator("#clock-time").inner_text()
        assert clock_before != clock_after, f"clock did not tick: {clock_before} -> {clock_after}"
        report["checks"]["clock_tick"] = {"before": clock_before, "after": clock_after}

        # 3. 默认纯 CSS 深海渐变背景状态（无默认图片/视频文件请求）
        bg_info = page.evaluate("""() => {
          const stage = document.getElementById('bg-stage');
          const v = document.getElementById('bg-video');
          const img = document.getElementById('bg-image');
          const preview = document.querySelector('.wp-card.is-default .wp-default-preview');
          const sb = getComputedStyle(stage);
          const resourceUrls = performance.getEntriesByType('resource').map((r) => r.name);
          return {
            backgroundImage: sb.backgroundImage,
            hasGradient: sb.backgroundImage.includes('radial-gradient') && sb.backgroundImage.includes('linear-gradient'),
            videoHidden: v.classList.contains('is-hidden'),
            videoHasSrc: v.hasAttribute('src'),
            videoPoster: v.getAttribute('poster'),
            videoReadyState: v.readyState,
            imageHidden: img.classList.contains('is-hidden'),
            imageHasSrc: img.hasAttribute('src'),
            defaultPreviewGradient: preview ? getComputedStyle(preview).backgroundImage.includes('gradient') : false,
            resourceUrls: resourceUrls
          };
        }""")
        assert bg_info["hasGradient"], bg_info
        assert bg_info["videoHidden"] is True and bg_info["videoHasSrc"] is False and bg_info["videoPoster"] is None, bg_info
        assert bg_info["imageHidden"] is True and bg_info["imageHasSrc"] is False, bg_info
        assert bg_info["defaultPreviewGradient"] is True, bg_info
        assert all("default-wallpaper" not in url for url in bg_info["resourceUrls"]), bg_info["resourceUrls"]
        bg_info["resourceUrls"] = [url.split("/")[-1] for url in bg_info["resourceUrls"]]
        report["checks"]["default_gradient_wallpaper"] = bg_info

        clock_style = page.evaluate("""() => {
          const clockEl = document.getElementById('clock');
          const dateEl = document.getElementById('date-line');
          const quoteEl = document.getElementById('quote-section');
          const sc = getComputedStyle(clockEl);
          const sd = getComputedStyle(dateEl);
          const sq = getComputedStyle(quoteEl);
          const r = (el) => { const b = el.getBoundingClientRect(); return { x:+b.x.toFixed(2), y:+b.y.toFixed(2), w:+b.width.toFixed(2), h:+b.height.toFixed(2) }; };
          const minimalism = document.querySelector('.minimalism');
          return {
            fontWeight: sc.fontWeight,
            fontSize: sc.fontSize,
            fontFamily: sc.fontFamily,
            letterSpacing: sc.letterSpacing,
            lineHeight: sc.lineHeight,
            textShadow: sc.textShadow,
            textAlign: sc.textAlign,
            color: sc.color,
            dateFontSize: sd.fontSize,
            dateFontWeight: sd.fontWeight,
            dateFontFamily: sd.fontFamily,
            dateLineHeight: sd.lineHeight,
            dateTextAlign: sd.textAlign,
            quoteFontSize: sq.fontSize,
            quoteFontWeight: sq.fontWeight,
            quoteFontFamily: sq.fontFamily,
            quoteTextShadow: sq.textShadow,
            bodyFontFamily: getComputedStyle(document.body).fontFamily,
            rects: {
              minimalism: r(minimalism),
              clock: r(clockEl),
              date: r(dateEl),
              quote: r(quoteEl)
            }
          };
        }""")
        assert clock_style["fontWeight"] == "700", clock_style
        assert clock_style["fontSize"] == "80px", clock_style
        assert '"Segoe UI"' in clock_style["fontFamily"] and "Arial" in clock_style["fontFamily"] and "sans-serif" in clock_style["fontFamily"], clock_style
        assert "Times New Roman" not in clock_style["fontFamily"], clock_style
        assert clock_style["letterSpacing"] == "normal", clock_style
        assert clock_style["textShadow"] == "none", clock_style
        assert clock_style["textAlign"] == "center", clock_style
        assert clock_style["color"] == "rgb(255, 255, 255)", clock_style
        assert clock_style["dateFontSize"] == "16px", clock_style
        assert clock_style["dateFontWeight"] == "400", clock_style
        assert '"Segoe UI"' in clock_style["dateFontFamily"] and "Times New Roman" not in clock_style["dateFontFamily"], clock_style
        assert clock_style["quoteFontSize"] == "28px", clock_style
        assert clock_style["quoteFontWeight"] == "400", clock_style
        assert '"Segoe UI"' in clock_style["quoteFontFamily"] and "Times New Roman" not in clock_style["quoteFontFamily"], clock_style
        assert clock_style["quoteTextShadow"] == "none", clock_style
        assert '"Segoe UI"' in clock_style["bodyFontFamily"], clock_style
        # 对齐原版 1600x900 实测坐标（Original Ground Truth）：
        # .minimalism top 15%=135px；.large 高 106px；.clock gap 10px；.sentence 高约 77px，top≈432px
        rc = clock_style["rects"]
        assert abs(rc["clock"]["y"] - 135) <= 1.5, rc
        assert abs(rc["clock"]["h"] - 106) <= 2.5, rc
        assert abs((rc["clock"]["x"] + rc["clock"]["w"] / 2) - 800) <= 2, rc
        assert abs(rc["date"]["y"] - 251) <= 2, rc
        assert abs(rc["date"]["h"] - 21) <= 2, rc
        assert abs(rc["quote"]["y"] - 432) <= 2.5, rc
        assert abs(rc["quote"]["h"] - 77) <= 5, rc
        assert abs((rc["quote"]["x"] + rc["quote"]["w"] / 2) - 800) <= 2, rc
        report["checks"]["clock_style"] = clock_style

        # 3b. 搜索框、右上角齿轮与每日一言默认态 1:1 Ground Truth 校验
        ui_style = page.evaluate("""() => {
          const props = (el, keys) => {
            const cs = getComputedStyle(el);
            const b = el.getBoundingClientRect();
            const out = { rect: { x:+b.x.toFixed(2), y:+b.y.toFixed(2), w:+b.width.toFixed(2), h:+b.height.toFixed(2) } };
            for (const k of keys) out[k] = cs[k];
            return out;
          };
          const section = document.getElementById('search-section');
          const form = document.getElementById('search-form');
          const btn = document.getElementById('engine-btn');
          const img = document.getElementById('engine-icon');
          const chevron = document.querySelector('.chevron');
          const input = document.getElementById('search-input');
          const submit = document.getElementById('search-submit');
          const submitSvg = submit.querySelector('svg');
          const gear = document.getElementById('settings-btn');
          const gearSvg = gear.querySelector('svg');
          const pill = document.getElementById('quote-hover-pill');
          const ph = getComputedStyle(input, '::placeholder');
          return {
            section: props(section, ['padding', 'top', 'zIndex']),
            form: props(form, ['borderRadius', 'backgroundColor', 'boxShadow', 'backdropFilter', 'border']),
            engineBtn: props(btn, ['padding', 'borderRadius', 'backgroundColor', 'gap']),
            engineIcon: props(img, ['objectFit', 'borderRadius']),
            chevron: props(chevron, ['color', 'opacity']),
            input: props(input, ['fontFamily', 'fontSize', 'fontWeight', 'color', 'padding', 'backgroundColor']),
            placeholder: { color: ph.color, fontFamily: ph.fontFamily, fontSize: ph.fontSize, fontWeight: ph.fontWeight },
            submit: props(submit, ['padding', 'backgroundColor', 'color', 'marginRight']),
            submitSvg: props(submitSvg, ['color']),
            gear: props(gear, ['backgroundColor', 'borderTopWidth', 'borderTopStyle', 'boxShadow', 'padding', 'borderRadius']),
            gearSvg: props(gearSvg, ['color']),
            pillDefault: props(pill, ['opacity', 'backgroundColor', 'backdropFilter', 'borderRadius', 'padding']),
            quoteMarks: document.querySelectorAll('.quote-mark').length,
            quoteFromText: document.getElementById('quote-from').textContent
          };
        }""")
        s = ui_style
        # 搜索框外层：38vw=608px，高 64px，top 36vh=324px，padding 6px 8px
        assert abs(s["section"]["rect"]["w"] - 608) <= 1.5, s["section"]
        assert abs(s["section"]["rect"]["h"] - 64) <= 1, s["section"]
        assert abs(s["section"]["rect"]["y"] - 324) <= 1.5, s["section"]
        assert abs(s["section"]["rect"]["x"] - 496) <= 1.5, s["section"]
        assert s["section"]["padding"] == "6px 8px", s["section"]
        # 内层胶囊：592x52，圆角 30px，rgba(255,255,255,0.8)，无阴影无模糊
        assert abs(s["form"]["rect"]["x"] - 504) <= 1.5 and abs(s["form"]["rect"]["y"] - 330) <= 1.5, s["form"]
        assert abs(s["form"]["rect"]["w"] - 592) <= 1.5 and abs(s["form"]["rect"]["h"] - 52) <= 1, s["form"]
        assert s["form"]["borderRadius"] == "30px", s["form"]
        assert s["form"]["backgroundColor"] == "rgba(255, 255, 255, 0.8)", s["form"]
        assert s["form"]["boxShadow"] == "none", s["form"]
        assert s["form"]["backdropFilter"] == "none", s["form"]
        assert s["form"]["border"] == "0px none rgb(44, 62, 80)" or s["form"]["border"].startswith("0px none"), s["form"]
        # 左侧引擎区、输入框、右侧放大镜
        assert abs(s["engineBtn"]["rect"]["h"] - 52) <= 1, s["engineBtn"]
        assert s["engineBtn"]["padding"] == "0px 16px", s["engineBtn"]
        assert s["engineBtn"]["gap"] == "4px", s["engineBtn"]
        assert s["engineIcon"]["objectFit"] == "contain", s["engineIcon"]
        assert s["engineIcon"]["rect"]["w"] == 24 and s["engineIcon"]["rect"]["h"] == 24, s["engineIcon"]
        assert s["chevron"]["opacity"] == "0.5", s["chevron"]
        assert s["input"]["fontFamily"] == "Arial", s["input"]
        assert s["input"]["fontSize"] == "14px" and s["input"]["fontWeight"] == "400", s["input"]
        assert s["input"]["padding"] == "0px 0px 0px 4px", s["input"]
        assert s["placeholder"]["color"] == "rgb(117, 117, 117)", s["placeholder"]
        assert s["placeholder"]["fontFamily"] == "Arial" and s["placeholder"]["fontSize"] == "14px", s["placeholder"]
        assert s["submit"]["rect"]["h"] == 52 and abs(s["submit"]["rect"]["w"] - 47) <= 1, s["submit"]
        assert s["submit"]["backgroundColor"] == "rgba(0, 0, 0, 0)", s["submit"]
        assert s["submit"]["color"] == "rgb(120, 120, 120)", s["submit"]
        assert s["submitSvg"]["color"] == "rgb(120, 120, 120)" and s["submitSvg"]["rect"]["w"] == 15, s["submitSvg"]
        # 右上角齿轮：46x46、padding 12、无边框无底色无阴影、22px 白色图标，right/top 10px
        assert abs(s["gear"]["rect"]["x"] - 1544) <= 1 and abs(s["gear"]["rect"]["y"] - 10) <= 1, s["gear"]
        assert s["gear"]["rect"]["w"] == 46 and s["gear"]["rect"]["h"] == 46, s["gear"]
        assert s["gear"]["backgroundColor"] == "rgba(0, 0, 0, 0)", s["gear"]
        assert s["gear"]["borderTopWidth"] == "0px" and s["gear"]["boxShadow"] == "none", s["gear"]
        assert s["gear"]["padding"] == "12px" and s["gear"]["borderRadius"] == "46px", s["gear"]
        assert abs(s["gearSvg"]["rect"]["x"] - 1556) <= 1 and abs(s["gearSvg"]["rect"]["y"] - 22) <= 1, s["gearSvg"]
        assert s["gearSvg"]["rect"]["w"] == 22 and s["gearSvg"]["rect"]["h"] == 22, s["gearSvg"]
        assert s["gearSvg"]["color"] == "rgb(255, 255, 255)", s["gearSvg"]
        # 每日一言默认态：无「」引号、无出处行长期占位、悬停胶囊默认透明
        assert s["quoteMarks"] == 0, s["quoteMarks"]
        assert s["pillDefault"]["opacity"] == "0", s["pillDefault"]
        assert s["pillDefault"]["backgroundColor"] == "rgba(255, 255, 255, 0.5)", s["pillDefault"]
        assert s["pillDefault"]["backdropFilter"] == "blur(20px)", s["pillDefault"]
        assert s["pillDefault"]["borderRadius"] == "31px", s["pillDefault"]
        assert s["pillDefault"]["padding"] == "4px 16px", s["pillDefault"]
        report["checks"]["ui_ground_truth_style"] = ui_style

        # 4. 每日一言首屏显示与出处配对校验
        quote_before = page.locator("#quote-text").inner_text()
        quote_from_before = page.locator("#quote-from").inner_text()
        assert len(quote_before) > 2, quote_before
        expected_before = expected_quote_from(quote_before)
        assert quote_from_before == expected_before, (quote_before, quote_from_before, expected_before)
        quote_style = page.evaluate("""() => {
          const s = getComputedStyle(document.getElementById('quote-text'));
          return { fontSize: s.fontSize, fontWeight: s.fontWeight, fontFamily: s.fontFamily };
        }""")
        assert quote_style["fontSize"] == "28px", quote_style
        assert quote_style["fontWeight"] == "400", quote_style
        assert '"Segoe UI"' in quote_style["fontFamily"] and "Times New Roman" not in quote_style["fontFamily"], quote_style
        report["checks"]["quote_font_style"] = quote_style
        if "四月天" in quote_before:
            assert "林徽因" in quote_from_before and "张爱玲" not in quote_from_before, (quote_before, quote_from_before)

        # 5. 首页截图（纯净默认状态：无焦点、鼠标远离一言操作按钮）
        page.evaluate("() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); }")
        page.mouse.move(40, 860)
        time.sleep(0.4)
        home_shot = PREVIEW / "preview-home.png"
        page.screenshot(path=str(home_shot))
        report["screenshots"]["home"] = "preview/preview-home.png"

        # 6. 每日一言悬停胶囊（原生 .sentence-open 样式）与换一句（校验换句前后正文与出处均匹配）
        page.locator("#quote-section").hover()
        time.sleep(0.4)
        pill_state = page.evaluate("""() => {
          const pill = document.getElementById('quote-hover-pill');
          const ps = getComputedStyle(pill);
          const btn = document.getElementById('quote-refresh');
          const bs = getComputedStyle(btn);
          const r = pill.getBoundingClientRect();
          const quoteRect = document.getElementById('quote-section').getBoundingClientRect();
          return {
            opacity: ps.opacity,
            backgroundColor: ps.backgroundColor,
            backdropFilter: ps.backdropFilter,
            borderRadius: ps.borderRadius,
            padding: ps.padding,
            rect: { x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1) },
            rightOffset: +(quoteRect.right - r.right).toFixed(1),
            bottomOffset: +(r.bottom - quoteRect.bottom).toFixed(1),
            actionWidth: bs.width, actionHeight: bs.height, actionColor: bs.color, actionBg: bs.backgroundColor
          };
        }""")
        actions_opacity = pill_state["opacity"]
        assert float(actions_opacity) > 0.9, pill_state
        assert pill_state["backgroundColor"] == "rgba(255, 255, 255, 0.5)", pill_state
        assert pill_state["backdropFilter"] == "blur(20px)", pill_state
        assert pill_state["borderRadius"] == "31px", pill_state
        assert pill_state["padding"] == "4px 16px", pill_state
        assert abs(pill_state["rightOffset"] - 40) <= 1.5, pill_state
        assert abs(pill_state["bottomOffset"] - 20) <= 1.5, pill_state
        assert pill_state["actionWidth"] == "32px" and pill_state["actionHeight"] == "32px", pill_state
        assert pill_state["actionColor"] == "rgb(51, 51, 51)" and pill_state["actionBg"] == "rgba(0, 0, 0, 0)", pill_state
        report["checks"]["quote_action_style"] = pill_state
        page.locator("#quote-refresh").click()
        page.wait_for_function("(old) => document.getElementById('quote-text').textContent !== old", arg=quote_before, timeout=5000)
        quote_after = page.locator("#quote-text").inner_text()
        quote_from_after = page.locator("#quote-from").inner_text()
        assert quote_after != quote_before, (quote_before, quote_after)
        expected_after = expected_quote_from(quote_after)
        assert quote_from_after == expected_after, (quote_after, quote_from_after, expected_after)
        if "四月天" in quote_after:
            assert "林徽因" in quote_from_after and "张爱玲" not in quote_from_after, (quote_after, quote_from_after)
        report["checks"]["quote"] = {
            "before": {"text": quote_before, "from": quote_from_before},
            "after": {"text": quote_after, "from": quote_from_after},
            "matched_local_library": True,
            "actions_opacity": actions_opacity,
        }

        # 7. 打开设置抽屉并截图
        page.locator("#settings-btn").click()
        page.wait_for_selector("#settings-drawer.open", timeout=5000)
        page.wait_for_selector("#wallpaper-grid .wp-card.is-default", timeout=5000)
        time.sleep(0.45)
        settings_shot = PREVIEW / "preview-settings.png"
        page.screenshot(path=str(settings_shot))
        report["screenshots"]["settings"] = "preview/preview-settings.png"

        # 7. 切换搜索引擎（下拉：百度 -> 必应）
        page.select_option("#engine-select", "baidu")
        page.wait_for_function("() => document.getElementById('engine-icon').src.endsWith('/assets/engines/baidu.png')", timeout=5000)
        stored_baidu = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_settings_v1')).engine")
        assert stored_baidu == "baidu", stored_baidu
        page.select_option("#engine-select", "bing")
        page.wait_for_function("() => document.getElementById('engine-icon').src.endsWith('/assets/engines/bing.png')", timeout=5000)
        stored_bing = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_settings_v1')).engine")
        assert stored_bing == "bing", stored_bing
        report["checks"]["engine_switch_settings"] = {"baidu": stored_baidu, "bing": stored_bing}

        # 8. 调节遮罩
        page.eval_on_selector("#mask-range", "(el) => { el.value = '35'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        mask_state = page.evaluate("""() => ({
          alpha: getComputedStyle(document.documentElement).getPropertyValue('--bg-mask-alpha').trim(),
          label: document.getElementById('mask-value').textContent,
          stored: JSON.parse(localStorage.getItem('aihome_offline_settings_v1')).mask
        })""")
        assert mask_state["alpha"] == "0.35" and mask_state["label"] == "35%" and mask_state["stored"] == 35, mask_state
        page.eval_on_selector("#mask-range", "(el) => { el.value = '0'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        report["checks"]["mask_adjust"] = mask_state

        # 8b. 搜索框外观微调（默认值与原版一致，调整后即时生效并可持久化）
        defaults = page.evaluate("""() => {
          const rootStyle = getComputedStyle(document.documentElement);
          return {
            width: document.getElementById('search-width-range').value,
            height: document.getElementById('search-height-range').value,
            radius: document.getElementById('search-radius-range').value,
            opacity: document.getElementById('search-opacity-range').value,
            top: document.getElementById('search-top-range').value,
            cssWidth: rootStyle.getPropertyValue('--search-width').trim(),
            cssHeight: rootStyle.getPropertyValue('--search-height').trim(),
            cssRadius: rootStyle.getPropertyValue('--search-radius').trim(),
            cssOpacity: rootStyle.getPropertyValue('--search-opacity').trim(),
            cssTop: rootStyle.getPropertyValue('--search-top').trim()
          };
        }""")
        assert defaults == {
            "width": "38", "height": "64", "radius": "30", "opacity": "80", "top": "36",
            "cssWidth": "38vw", "cssHeight": "64px", "cssRadius": "30px", "cssOpacity": "0.8", "cssTop": "36vh",
        }, defaults
        page.eval_on_selector("#search-opacity-range", "(el) => { el.value = '60'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        page.eval_on_selector("#search-width-range", "(el) => { el.value = '50'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        time.sleep(0.35)
        adjusted = page.evaluate("""() => ({
          opacityVar: getComputedStyle(document.documentElement).getPropertyValue('--search-opacity').trim(),
          widthVar: getComputedStyle(document.documentElement).getPropertyValue('--search-width').trim(),
          opacityLabel: document.getElementById('search-opacity-value').textContent,
          widthLabel: document.getElementById('search-width-value').textContent,
          bg: getComputedStyle(document.getElementById('search-form')).backgroundColor,
          width: document.getElementById('search-form').getBoundingClientRect().width,
          stored: JSON.parse(localStorage.getItem('aihome_offline_settings_v1'))
        })""")
        assert adjusted["opacityVar"] == "0.6" and adjusted["opacityLabel"] == "60%", adjusted
        assert adjusted["widthVar"] == "50vw" and adjusted["widthLabel"] == "50vw", adjusted
        assert adjusted["bg"] == "rgba(255, 255, 255, 0.6)", adjusted
        assert abs(adjusted["width"] - 784) <= 1.5, adjusted
        assert adjusted["stored"]["searchOpacity"] == 60 and adjusted["stored"]["searchWidth"] == 50, adjusted
        # 恢复默认，避免影响后续截图/导入测试
        page.eval_on_selector("#search-opacity-range", "(el) => { el.value = '80'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        page.eval_on_selector("#search-width-range", "(el) => { el.value = '38'; el.dispatchEvent(new Event('input', { bubbles: true })); }")
        report["checks"]["search_adjust"] = {"defaults": defaults, "adjusted": {k: adjusted[k] for k in ("opacityVar", "widthVar", "opacityLabel", "widthLabel", "bg", "width")}}

        # 9. 导入本地测试图片壁纸，验证 IndexedDB 与切回默认渐变背景
        page.set_input_files("#wallpaper-file", str(TEST_IMAGE))
        page.wait_for_function("() => document.querySelectorAll('#wallpaper-grid .wp-card').length === 2", timeout=20000)
        page.wait_for_function("() => { const img = document.getElementById('bg-image'); return img && !img.classList.contains('is-hidden') && img.currentSrc.startsWith('blob:'); }", timeout=20000)
        idb_records = page.evaluate("""() => new Promise((resolve, reject) => {
          const req = indexedDB.open('AiHomeOfflineDB', 1);
          req.onerror = () => reject(req.error);
          req.onsuccess = () => {
            const db = req.result;
            const tx = db.transaction('wallpapers', 'readonly');
            const getAll = tx.objectStore('wallpapers').getAll();
            getAll.onsuccess = () => resolve(getAll.result.map((r) => ({
              id: r.id, name: r.name, kind: r.kind, mime: r.mime, size: r.size,
              hasBlob: r.blob instanceof Blob, hasThumb: r.thumbBlob instanceof Blob
            })));
            getAll.onerror = () => reject(getAll.error);
          };
        })""")
        assert len(idb_records) == 1 and idb_records[0]["kind"] == "image" and idb_records[0]["hasBlob"] and idb_records[0]["hasThumb"], idb_records
        imported_id = idb_records[0]["id"]
        current_wp = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_settings_v1')).wallpaperId")
        assert current_wp == imported_id, (current_wp, imported_id)
        report["checks"]["wallpaper_import"] = {"record": idb_records[0], "active": current_wp}

        # 切回默认静谧渐变背景
        page.locator("#wallpaper-grid .wp-card.is-default").click()
        page.wait_for_function("""() => {
          const v = document.getElementById('bg-video');
          const img = document.getElementById('bg-image');
          const stage = document.getElementById('bg-stage');
          return v.classList.contains('is-hidden') && !v.hasAttribute('src')
            && img.classList.contains('is-hidden') && !img.hasAttribute('src')
            && getComputedStyle(stage).backgroundImage.includes('gradient');
        }""", timeout=20000)
        back_default = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_settings_v1')).wallpaperId")
        assert back_default == "default", back_default
        report["checks"]["wallpaper_switch_back"] = {"active": back_default}

        # 删除导入的测试壁纸
        custom_card = page.locator("#wallpaper-grid .wp-card:not(.is-default)")
        custom_card.hover()
        custom_card.locator(".wp-delete").click()
        page.wait_for_function("() => document.querySelectorAll('#wallpaper-grid .wp-card').length === 1", timeout=10000)
        idb_after_delete = page.evaluate("""() => new Promise((resolve, reject) => {
          const req = indexedDB.open('AiHomeOfflineDB', 1);
          req.onerror = () => reject(req.error);
          req.onsuccess = () => {
            const db = req.result;
            const tx = db.transaction('wallpapers', 'readonly');
            const getAll = tx.objectStore('wallpapers').getAll();
            getAll.onsuccess = () => resolve(getAll.result.length);
            getAll.onerror = () => reject(getAll.error);
          };
        })""")
        assert idb_after_delete == 0, idb_after_delete
        report["checks"]["wallpaper_delete"] = {"remaining_records": idb_after_delete}

        # ESC 关闭抽屉
        page.keyboard.press("Escape")
        page.wait_for_function("() => !document.getElementById('settings-drawer').classList.contains('open')", timeout=5000)
        drawer_aria = page.get_attribute("#settings-drawer", "aria-hidden")
        assert drawer_aria == "true", drawer_aria
        report["checks"]["drawer_close_esc"] = True

        # 10. 主界面引擎浮层切换（必应 -> 百度 -> 必应）
        page.locator("#engine-btn").click()
        page.wait_for_selector("#engine-popover:not(.hidden)", timeout=5000)
        option_count = page.locator("#engine-popover .engine-option").count()
        assert option_count == 8, option_count
        page.locator("#engine-popover .engine-option[data-engine='baidu']").click()
        page.wait_for_function("() => document.getElementById('engine-icon').src.endsWith('/assets/engines/baidu.png')", timeout=5000)
        page.locator("#engine-btn").click()
        page.wait_for_selector("#engine-popover:not(.hidden)", timeout=5000)
        page.locator("#engine-popover .engine-option[data-engine='bing']").click()
        page.wait_for_function("() => document.getElementById('engine-icon').src.endsWith('/assets/engines/bing.png')", timeout=5000)
        report["checks"]["engine_popover_switch"] = {"options": option_count, "final": "bing"}

        # 11. 输入时不产生任何联想外联请求
        page.locator("#search-input").fill("测试关键词")
        time.sleep(0.6)
        page.locator("#search-input").fill("")
        time.sleep(0.2)
        report["checks"]["no_suggestion_requests"] = len(external_requests) == 0

        # 12. 离线/错误检查
        report["console_errors"] = console_errors
        report["page_errors"] = page_errors
        report["external_requests"] = external_requests
        report["failed_requests"] = failed_requests
        report["internal_aborted_requests_count"] = len(internal_aborted)
        assert not console_errors, console_errors
        assert not page_errors, page_errors
        assert not external_requests, external_requests
        assert not failed_requests, failed_requests
        report["checks"]["zero_console_page_errors"] = True
        report["checks"]["zero_external_requests"] = True
        report["checks"]["zero_failed_requests"] = True
        report["status"] = "PASS"
        ctx.close()
finally:
    try:
        shutil.rmtree(profile_dir, ignore_errors=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception:
        pass

out_file = BASE / "tests" / "browser-test-report.json"
out_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "status": report["status"],
    "checks": list(report["checks"].keys()),
    "console_errors": len(report["console_errors"]),
    "page_errors": len(report["page_errors"]),
    "external_requests": len(report["external_requests"]),
    "failed_requests": len(report["failed_requests"]),
    "screenshots": report["screenshots"],
}, ensure_ascii=True, indent=2))
