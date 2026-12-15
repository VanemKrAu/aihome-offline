import os
import re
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
DEFAULT_VIDEO = EXT / "assets" / "default-wallpaper.mp4"
DEFAULT_COVER = EXT / "assets" / "default-wallpaper-cover.png"
HAS_LOCAL_VIDEO = DEFAULT_VIDEO.is_file()
HAS_LOCAL_COVER = DEFAULT_COVER.is_file()


def screenshot_path(env_key, default_path):
    raw = os.environ.get(env_key)
    output = Path(raw).expanduser().resolve() if raw else default_path.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def path_for_report(path):
    try:
        return path.resolve().relative_to(BASE.resolve()).as_posix()
    except ValueError:
        return path.name


HOME_SHOT = screenshot_path("AIHOME_HOME_SCREENSHOT", PREVIEW / "preview-home.png")
SETTINGS_SHOT = screenshot_path("AIHOME_SETTINGS_SCREENSHOT", PREVIEW / "preview-settings.png")
HOVER_SHOT = screenshot_path("AIHOME_HOVER_SCREENSHOT", AGENT_TMP / "verify-hover-pill.png")

FIRST_PAINT_TRACE_JS = r"""
(() => {
  const trace = {
    clockValues: [],
    dateValues: [],
    quoteTextValues: [],
    quoteFromValues: [],
    bgStates: [],
    frames: [],
    gradientEver: false,
    zeroClockSeen: false,
    bootingSeen: false,
    firstFrame: null,
    finalFrame: null
  };
  window.__aihomeFirstPaintTrace = trace;
  const ZERO_CLOCK = /^\s*00\s*:\s*00\s*:\s*00\s*$/;
  let lastBgSig = '';
  function addUnique(arr, value) {
    if (!arr.includes(value)) arr.push(value);
  }
  function rectOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: +r.x.toFixed(2), y: +r.y.toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) };
  }
  function snap() {
    const clockEl = document.getElementById('clock-time');
    const dateEl = document.getElementById('date-line');
    const quoteEl = document.getElementById('quote-text');
    const quoteFromEl = document.getElementById('quote-from');
    const bg = document.getElementById('bg-stage');
    const video = document.getElementById('bg-video');
    const img = document.getElementById('bg-image');
    const cover = document.getElementById('bg-cover');
    const clockWrap = document.querySelector('.clock-wrap');
    const quoteSection = document.getElementById('quote-section');
    const searchSection = document.getElementById('search-section');
    const engineIcon = document.getElementById('engine-icon');
    const clockAmpm = document.getElementById('clock-ampm');
    const settingsDrawer = document.getElementById('settings-drawer');
    const clockText = clockEl ? clockEl.textContent.trim() : '';
    const dateText = dateEl ? dateEl.textContent.trim() : '';
    const quoteText = quoteEl ? quoteEl.textContent.trim() : '';
    const quoteFrom = quoteFromEl ? quoteFromEl.textContent.trim() : '';
    const booting = document.documentElement.classList.contains('is-booting');
    if (booting) trace.bootingSeen = true;
    const rootStyle = getComputedStyle(document.documentElement);
    const rootVars = {
      mask: rootStyle.getPropertyValue('--bg-mask-alpha').trim(),
      blur: rootStyle.getPropertyValue('--bg-blur').trim(),
      searchWidth: rootStyle.getPropertyValue('--search-width').trim(),
      searchHeight: rootStyle.getPropertyValue('--search-height').trim(),
      searchRadius: rootStyle.getPropertyValue('--search-radius').trim(),
      searchOpacity: rootStyle.getPropertyValue('--search-opacity').trim(),
      searchTop: rootStyle.getPropertyValue('--search-top').trim()
    };
    if (clockText) {
      addUnique(trace.clockValues, clockText);
      if (ZERO_CLOCK.test(clockText)) trace.zeroClockSeen = true;
    }
    if (dateText) addUnique(trace.dateValues, dateText);
    if (quoteText) {
      addUnique(trace.quoteTextValues, quoteText);
      addUnique(trace.quoteFromValues, quoteFrom);
    }
    if (!bg) return null;
    const state = {
      t: +performance.now().toFixed(1),
      clock: clockText,
      ampm: clockAmpm ? clockAmpm.textContent.trim() : '',
      date: dateText,
      quoteText,
      quoteFrom,
      searchHidden: Boolean(searchSection && searchSection.classList.contains('is-hidden-section')),
      quoteHidden: Boolean(quoteSection && quoteSection.classList.contains('is-hidden-section')),
      engineIconSrc: engineIcon ? (engineIcon.getAttribute('src') || '') : '',
      booting,
      drawerTransition: settingsDrawer ? getComputedStyle(settingsDrawer).transitionDuration : '',
      rootVars,
      gradient: bg.classList.contains('bg-stage--gradient'),
      coverVisible: Boolean(cover && !cover.classList.contains('is-hidden') && cover.hasAttribute('src')),
      coverSrc: cover ? (cover.getAttribute('src') || '') : '',
      videoVisible: Boolean(video && !video.classList.contains('is-hidden') && video.hasAttribute('src')),
      videoSrc: video ? (video.getAttribute('src') || '') : '',
      videoHasSrc: Boolean(video && video.hasAttribute('src')),
      videoOpacity: video ? getComputedStyle(video).opacity : '',
      videoReadyState: video ? video.readyState : 0,
      videoCurrentTime: video ? +video.currentTime.toFixed(3) : 0,
      imageVisible: Boolean(img && !img.classList.contains('is-hidden') && img.hasAttribute('src')),
      clockRect: rectOf(clockWrap),
      quoteRect: rectOf(quoteSection)
    };
    if (state.gradient) trace.gradientEver = true;
    const bgSig = [state.gradient, state.coverVisible, state.coverSrc, state.videoVisible, state.videoSrc, state.imageVisible].join('|');
    if (bgSig !== lastBgSig) {
      lastBgSig = bgSig;
      trace.bgStates.push(state);
    }
    return state;
  }
  try {
    new MutationObserver(() => {
      const state = snap();
      if (state && trace.frames.length) trace.finalFrame = { ...state };
    }).observe(document, {
      subtree: true,
      childList: true,
      attributes: true,
      characterData: true,
      attributeFilter: ['class', 'src', 'poster']
    });
  } catch (error) {}
  let frameCount = 0;
  const tick = () => {
    const state = snap();
    if (state) {
      trace.frames.push(state);
      if (trace.firstFrame === null && state.clock && state.date && state.quoteText) {
        trace.firstFrame = { ...state };
      }
      trace.finalFrame = { ...state };
    }
    if (frameCount++ < 11) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  document.addEventListener('DOMContentLoaded', () => { snap(); }, { once: true });
  window.addEventListener('load', () => { snap(); }, { once: true });
})();
"""

VIDEO_TAKEOVER_PROBE_JS = r"""
(() => {
  if (window.__aihomeVideoProbe) return;
  const probe = {
    start: performance.now(),
    firstPaint: null,
    srcMountedAt: null,
    srcMountedAtAbs: null,
    opacityStartAt: null,
    frameCallbacksAtOpacityStart: null,
    frameCallbacks: 0,
    mediaTimes: [],
    opacitySamples: [],
    coverHiddenEver: false
  };
  window.__aihomeVideoProbe = probe;
  let srcWatched = false;

  function snapFirstPaint() {
    if (probe.firstPaint) return;
    const clock = document.getElementById('clock-time');
    const cover = document.getElementById('bg-cover');
    const video = document.getElementById('bg-video');
    if (!clock || !clock.textContent.trim() || !cover || !video) return;
    probe.firstPaint = {
      t: +performance.now().toFixed(1),
      coverVisible: !cover.classList.contains('is-hidden') && cover.hasAttribute('src'),
      videoOpacity: getComputedStyle(video).opacity,
      videoHasSrc: video.hasAttribute('src'),
      videoHidden: video.classList.contains('is-hidden')
    };
  }

  function sampleOpacity(video) {
    if (probe.opacitySamples.length >= 180) return;
    const opacity = parseFloat(getComputedStyle(video).opacity);
    const cover = document.getElementById('bg-cover');
    const coverVisible = Boolean(cover && !cover.classList.contains('is-hidden') && cover.hasAttribute('src'));
    if (!coverVisible) probe.coverHiddenEver = true;
    if (opacity > 0.0001 && probe.opacityStartAt === null) {
      probe.opacityStartAt = +(performance.now() - probe.start).toFixed(1);
      probe.frameCallbacksAtOpacityStart = probe.frameCallbacks;
    }
    probe.opacitySamples.push({
      t: +(performance.now() - probe.start).toFixed(1),
      opacity: +opacity.toFixed(3),
      coverVisible
    });
    if (opacity < 0.999) requestAnimationFrame(() => sampleOpacity(video));
  }

  function watch() {
    snapFirstPaint();
    const video = document.getElementById('bg-video');
    if (!srcWatched && video && video.hasAttribute('src')) {
      srcWatched = true;
      probe.srcMountedAt = +(performance.now() - probe.start).toFixed(1);
      probe.srcMountedAtAbs = +performance.now().toFixed(1);
      if (typeof video.requestVideoFrameCallback === 'function') {
        const onFrame = (now, meta) => {
          probe.frameCallbacks += 1;
          if (meta && typeof meta.mediaTime === 'number') probe.mediaTimes.push(+meta.mediaTime.toFixed(4));
          if (probe.frameCallbacks < 90) video.requestVideoFrameCallback(onFrame);
        };
        video.requestVideoFrameCallback(onFrame);
      }
      sampleOpacity(video);
    }
    if (!probe.firstPaint || !srcWatched) requestAnimationFrame(watch);
  }
  requestAnimationFrame(watch);
})();
"""

QUOTES = json.loads((EXT / "data" / "quotes.json").read_text(encoding="utf-8"))
QUOTE_BY_TEXT = {item["hitokoto"]: item for item in QUOTES}


def expected_quote_from(text: str) -> str:
    item = QUOTE_BY_TEXT.get(text)
    assert item is not None, f"quote not found in local quotes.json: {text!r}"
    parts = [part for part in [item.get("from", ""), item.get("creator", "")] if part]
    return " · ".join(parts)


EXPECTED_DATE_LINE = ""
EXPECTED_DATE_PLAIN = ""
ZERO_CLOCK_RE = re.compile(r"^\s*00\s*:\s*00\s*:\s*00\s*$")


def sanitize_src(src: str) -> str:
    if not src:
        return ""
    if src.startswith("data:image/"):
        return src[:24] + "..."
    return src


def is_media_stream_abort(url: str, failure: str) -> bool:
    return failure == "net::ERR_ABORTED" and url.startswith("chrome-extension://") and url.endswith("/assets/default-wallpaper.mp4")


def css_time_seconds(value: str) -> float:
    first = (value or "").split(",")[0].strip()
    if first.endswith("ms"):
        try:
            return float(first[:-2]) / 1000.0
        except ValueError:
            return 0.0
    if first.endswith("s"):
        try:
            return float(first[:-1])
        except ValueError:
            return 0.0
    return 0.0


def assert_trace_layout(trace: dict, label: str, expected_date: str = None,
                        clock_pattern: str = r"\d{2} : \d{2} : \d{2}",
                        expected_quote_text: str = None) -> dict:
    if expected_date is None:
        expected_date = EXPECTED_DATE_LINE
    assert trace["zeroClockSeen"] is False, (label, trace)
    frames = trace["frames"]
    assert frames, (label, "no rAF frames captured")
    first = frames[0]
    assert first["clock"] and not ZERO_CLOCK_RE.fullmatch(first["clock"]), (label, "first clock", first)
    assert re.fullmatch(clock_pattern, first["clock"]), (label, "first clock format", first)
    assert first["date"] == expected_date, (label, "first date", first, trace["dateValues"])
    assert first["quoteText"], (label, "first quote", first)
    if expected_quote_text is not None:
        assert first["quoteText"] == expected_quote_text, (label, "first quote mismatch", first, expected_quote_text)
    assert trace["dateValues"] == [expected_date], (label, "date changed", trace["dateValues"])
    assert trace["quoteTextValues"] == [first["quoteText"]], (label, "quote text changed", trace["quoteTextValues"])
    assert trace["quoteFromValues"] == [first["quoteFrom"]], (label, "quote from changed", trace["quoteFromValues"])
    for frame in frames:
        assert frame["clock"] and not ZERO_CLOCK_RE.fullmatch(frame["clock"]), (label, "clock frame", frame)
        assert re.fullmatch(clock_pattern, frame["clock"]), (label, "clock frame format", frame)
        assert frame["date"] == first["date"], (label, "date frame mismatch", frame, first)
        assert frame["quoteText"] == first["quoteText"], (label, "quote frame mismatch", frame, first)
        assert frame["quoteFrom"] == first["quoteFrom"], (label, "quote from frame mismatch", frame, first)
    final = trace.get("finalFrame") or frames[-1]
    for candidate in frames[1:] + [final]:
        for key in ("clockRect", "quoteRect"):
            a = first.get(key)
            b = candidate.get(key)
            assert a and b, (label, "missing rect", key, a, b)
            assert abs(a["x"] - b["x"]) <= 0.01 and abs(a["y"] - b["y"]) <= 0.01, (label, "rect move", key, a, b)
            assert abs(a["w"] - b["w"]) <= 0.01 and abs(a["h"] - b["h"]) <= 0.01, (label, "rect resize", key, a, b)
    first_vars = first.get("rootVars")
    final_vars = final.get("rootVars")
    if first_vars and final_vars:
        assert first_vars == final_vars, (label, "root vars changed", first_vars, final_vars)

    def compact(state: dict) -> dict:
        return {
            "clock": state["clock"],
            "ampm": state.get("ampm", ""),
            "date": state["date"],
            "quoteText": state["quoteText"],
            "quoteFrom": state["quoteFrom"],
            "searchHidden": state.get("searchHidden", False),
            "quoteHidden": state.get("quoteHidden", False),
            "engineIconSrc": state.get("engineIconSrc", ""),
            "booting": state.get("booting", False),
            "drawerTransition": state.get("drawerTransition", ""),
            "rootVars": state.get("rootVars", {}),
            "clockRect": state["clockRect"],
            "quoteRect": state["quoteRect"],
            "gradient": state["gradient"],
            "coverVisible": state["coverVisible"],
            "coverSrc": sanitize_src(state.get("coverSrc", "")),
            "videoVisible": state["videoVisible"],
            "videoSrc": state.get("videoSrc", ""),
            "videoHasSrc": state.get("videoHasSrc", False),
            "videoOpacity": state.get("videoOpacity", ""),
            "videoReadyState": state.get("videoReadyState", 0),
            "videoCurrentTime": state.get("videoCurrentTime", 0),
            "imageVisible": state["imageVisible"],
        }
    return {
        "first_frame": compact(first),
        "final_frame": compact(final),
        "frames_checked": len(frames),
        "date_values": trace["dateValues"],
        "quote_text_values": trace["quoteTextValues"],
        "quote_from_values": trace["quoteFromValues"],
        "zero_clock_seen": trace["zeroClockSeen"],
        "gradient_ever": trace["gradientEver"],
        "booting_seen": trace.get("bootingSeen", False),
        "bg_state_changes": len(trace["bgStates"]),
    }

profile_dir = Path(tempfile.mkdtemp(prefix="aihome-profile-", dir=str(AGENT_TMP)))
tmp_dir = Path(tempfile.mkdtemp(prefix="aihome-tmp-", dir=str(AGENT_TMP)))
extra_tmp_dirs = []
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
        page.add_init_script(FIRST_PAINT_TRACE_JS)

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
        if HAS_LOCAL_VIDEO:
            page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        else:
            page.wait_for_function("""() => {
              const stage = document.getElementById('bg-stage');
              return stage && getComputedStyle(stage).backgroundImage.includes('gradient');
            }""", timeout=10000)
        time.sleep(2.2)

        page_url = page.url
        assert page_url.startswith("chrome-extension://") and page_url.endswith("/newtab.html"), f"newtab override failed: {page_url}"
        report["checks"]["newtab_override"] = True

        expected_dates = page.evaluate("""() => {
          const now = new Date();
          const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
          const plain = `${now.getFullYear()} 年 ${now.getMonth() + 1} 月 ${now.getDate()} 日 ${weekdays[now.getDay()]}`;
          const info = window.AiHomeLunar.getDateInfo(now.getFullYear(), now.getMonth() + 1, now.getDate());
          return { plain, full: window.AiHomeLunar.formatDateLine(info, true) };
        }""")
        EXPECTED_DATE_PLAIN = expected_dates["plain"]
        EXPECTED_DATE_LINE = expected_dates["full"]
        assert re.fullmatch(r"\d{4} 年 \d{1,2} 月 \d{1,2} 日 星期[一二三四五六日] .+", EXPECTED_DATE_LINE), expected_dates

        main_trace = page.evaluate("() => window.__aihomeFirstPaintTrace")
        main_summary = assert_trace_layout(main_trace, "main_daily")
        for value in main_trace["clockValues"]:
            assert re.fullmatch(r"\d{2} : \d{2} : \d{2}", value), main_trace["clockValues"]
        if HAS_LOCAL_VIDEO:
            assert main_trace["gradientEver"] is False, main_trace
            assert main_summary["final_frame"]["videoVisible"] is True, main_summary
        else:
            assert main_trace["gradientEver"] is True, main_trace
        assert main_summary["booting_seen"] is True, main_summary
        assert main_summary["first_frame"]["booting"] is True, main_summary
        assert main_summary["final_frame"]["booting"] is False, main_summary
        assert css_time_seconds(main_summary["first_frame"]["drawerTransition"]) == 0.0, main_summary
        boot_guard = page.evaluate("""() => ({
          bootingNow: document.documentElement.classList.contains('is-booting'),
          drawerTransition: getComputedStyle(document.getElementById('settings-drawer')).transitionDuration,
          metaColorScheme: document.querySelector('meta[name="color-scheme"]').content,
          computedColorScheme: getComputedStyle(document.documentElement).colorScheme
        })""")
        assert boot_guard["bootingNow"] is False, boot_guard
        assert css_time_seconds(boot_guard["drawerTransition"]) > 0.01, boot_guard
        assert boot_guard["metaColorScheme"] == "dark" and "dark" in boot_guard["computedColorScheme"], boot_guard
        report["checks"]["boot_transition_guard"] = boot_guard
        report["checks"]["first_paint_clock"] = {
            "zero_clock_seen": main_trace["zeroClockSeen"],
            "clock_values": main_trace["clockValues"][:6],
            "gradient_ever": main_trace["gradientEver"],
            "layout": main_summary,
        }

        # 1. 日期/农历 UI（按本机当天日期动态生成期望，对齐原版 Minimalism 副标题）
        date_line_text = page.locator("#date-line").inner_text()
        assert date_line_text == EXPECTED_DATE_LINE, f"date line mismatch: {date_line_text!r} != {EXPECTED_DATE_LINE!r}"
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

        # 3. 默认背景状态：存在本地默认 MP4 时自动播放视频，否则回退纯 CSS 深海渐变
        if HAS_LOCAL_VIDEO:
            bg_info = page.evaluate("""() => {
              const stage = document.getElementById('bg-stage');
              const v = document.getElementById('bg-video');
              const img = document.getElementById('bg-image');
              const cover = document.getElementById('bg-cover');
              const card = document.querySelector('.wp-card.is-default');
              const coverImg = card ? card.querySelector('img') : null;
              const preview = card ? card.querySelector('.wp-default-preview') : null;
              return {
                mode: 'video',
                readyState: v.readyState,
                videoWidth: v.videoWidth,
                videoHeight: v.videoHeight,
                paused: v.paused,
                muted: v.muted,
                loop: v.loop,
                playsInline: v.playsInline,
                videoOpacity: parseFloat(getComputedStyle(v).opacity),
                currentSrc: v.currentSrc,
                videoPoster: v.getAttribute('poster'),
                videoHidden: v.classList.contains('is-hidden'),
                coverVisible: Boolean(cover && !cover.classList.contains('is-hidden') && cover.hasAttribute('src')),
                coverSrc: cover ? (cover.getAttribute('src') || '') : '',
                imageHidden: img.classList.contains('is-hidden'),
                imageHasSrc: img.hasAttribute('src'),
                gradientClass: stage.classList.contains('bg-stage--gradient'),
                stageBackgroundColor: getComputedStyle(stage).backgroundColor,
                packageEntryApi: typeof chrome !== 'undefined' && !!chrome.runtime && typeof chrome.runtime.getPackageDirectoryEntry === 'function',
                defaultCardHasCover: Boolean(coverImg && coverImg.getAttribute('src') === 'assets/default-wallpaper-cover.png'),
                defaultPreviewGradient: preview ? getComputedStyle(preview).backgroundImage.includes('gradient') : false,
                resourceUrls: performance.getEntriesByType('resource').map((r) => r.name)
              };
            }""")
            assert bg_info["readyState"] >= 2, bg_info
            assert bg_info["videoWidth"] == 1920 and bg_info["videoHeight"] == 1080, bg_info
            assert bg_info["paused"] is False and bg_info["muted"] is True and bg_info["loop"] is True and bg_info["playsInline"] is True, bg_info
            assert bg_info["currentSrc"].endswith("/assets/default-wallpaper.mp4"), bg_info
            assert bg_info["videoHidden"] is False, bg_info
            assert bg_info["videoOpacity"] >= 0.999, bg_info
            assert bg_info["videoPoster"] is None, bg_info
            assert bg_info["imageHidden"] is True and bg_info["imageHasSrc"] is False, bg_info
            assert bg_info["gradientClass"] is False, bg_info
            assert bg_info["stageBackgroundColor"] == "rgb(5, 9, 17)", bg_info
            assert bg_info["packageEntryApi"] is True, bg_info
            if HAS_LOCAL_COVER:
                assert bg_info["coverVisible"] is True and bg_info["coverSrc"] == "assets/default-wallpaper-cover.png", bg_info
                assert bg_info["defaultCardHasCover"] is True, bg_info
            else:
                assert bg_info["coverVisible"] is False and bg_info["defaultPreviewGradient"] is True, bg_info
            assert all("__definitely_missing__" not in url for url in bg_info["resourceUrls"]), bg_info["resourceUrls"]
            bg_info["currentSrc"] = "assets/default-wallpaper.mp4"
            bg_info["resourceUrls"] = [url.split("/")[-1] for url in bg_info["resourceUrls"]]
            report["checks"]["default_background"] = bg_info
        else:
            bg_info = page.evaluate("""() => {
              const stage = document.getElementById('bg-stage');
              const v = document.getElementById('bg-video');
              const img = document.getElementById('bg-image');
              const card = document.querySelector('.wp-card.is-default');
              const coverImg = card ? card.querySelector('img') : null;
              const preview = card ? card.querySelector('.wp-default-preview') : null;
              const sb = getComputedStyle(stage);
              const resourceUrls = performance.getEntriesByType('resource').map((r) => r.name);
              return {
                mode: 'gradient',
                backgroundImage: sb.backgroundImage,
                hasGradient: sb.backgroundImage.includes('radial-gradient') && sb.backgroundImage.includes('linear-gradient'),
                videoHidden: v.classList.contains('is-hidden'),
                videoHasSrc: v.hasAttribute('src'),
                videoPoster: v.getAttribute('poster'),
                videoReadyState: v.readyState,
                imageHidden: img.classList.contains('is-hidden'),
                imageHasSrc: img.hasAttribute('src'),
                packageEntryApi: typeof chrome !== 'undefined' && !!chrome.runtime && typeof chrome.runtime.getPackageDirectoryEntry === 'function',
                defaultCardHasCover: Boolean(coverImg),
                defaultPreviewGradient: preview ? getComputedStyle(preview).backgroundImage.includes('gradient') : false,
                resourceUrls: resourceUrls
              };
            }""")
            assert bg_info["hasGradient"], bg_info
            assert bg_info["videoHidden"] is True and bg_info["videoHasSrc"] is False and bg_info["videoPoster"] is None, bg_info
            assert bg_info["imageHidden"] is True and bg_info["imageHasSrc"] is False, bg_info
            gradient_class = page.evaluate("() => document.getElementById('bg-stage').classList.contains('bg-stage--gradient')")
            assert gradient_class is True, gradient_class
            assert bg_info["packageEntryApi"] is True, bg_info
            assert bg_info["defaultCardHasCover"] is False and bg_info["defaultPreviewGradient"] is True, bg_info
            assert all("default-wallpaper" not in url for url in bg_info["resourceUrls"]), bg_info["resourceUrls"]
            bg_info["resourceUrls"] = [url.split("/")[-1] for url in bg_info["resourceUrls"]]
            report["checks"]["default_background"] = bg_info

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
        home_shot = HOME_SHOT
        page.screenshot(path=str(home_shot))
        report["screenshots"]["home"] = path_for_report(home_shot)

        # 6. 每日一言悬停胶囊：必须紧贴文字正下方居中（不再相对 1040px 容器右对齐跑偏）
        page.locator("#quote-text").hover()
        time.sleep(0.4)
        pill_state = page.evaluate("""() => {
          const pill = document.getElementById('quote-hover-pill');
          const ps = getComputedStyle(pill);
          const btn = document.getElementById('quote-refresh');
          const bs = getComputedStyle(btn);
          const pillRect = pill.getBoundingClientRect();
          const textRect = document.getElementById('quote-text').getBoundingClientRect();
          const sectionRect = document.getElementById('quote-section').getBoundingClientRect();
          const pillCenterX = pillRect.left + pillRect.width / 2;
          const textCenterX = textRect.left + textRect.width / 2;
          return {
            opacity: ps.opacity,
            backgroundColor: ps.backgroundColor,
            backdropFilter: ps.backdropFilter,
            borderRadius: ps.borderRadius,
            padding: ps.padding,
            whiteSpace: ps.whiteSpace,
            pillRect: { x:+pillRect.x.toFixed(1), y:+pillRect.y.toFixed(1), w:+pillRect.width.toFixed(1), h:+pillRect.height.toFixed(1) },
            textRect: { x:+textRect.x.toFixed(1), y:+textRect.y.toFixed(1), w:+textRect.width.toFixed(1), h:+textRect.height.toFixed(1) },
            sectionRect: { x:+sectionRect.x.toFixed(1), y:+sectionRect.y.toFixed(1), w:+sectionRect.width.toFixed(1), h:+sectionRect.height.toFixed(1) },
            textCenterX: +textCenterX.toFixed(2),
            pillCenterX: +pillCenterX.toFixed(2),
            centerDeltaX: +(pillCenterX - textCenterX).toFixed(2),
            topGap: +(pillRect.top - textRect.bottom).toFixed(2),
            pillInsideSectionX: pillRect.left >= sectionRect.left - 1 && pillRect.right <= sectionRect.right + 1,
            pillInsideViewport: pillRect.left >= 0 && pillRect.right <= window.innerWidth && pillRect.top >= 0 && pillRect.bottom <= window.innerHeight,
            actionWidth: bs.width, actionHeight: bs.height, actionColor: bs.color, actionBg: bs.backgroundColor
          };
        }""")
        actions_opacity = pill_state["opacity"]
        assert float(actions_opacity) > 0.9, pill_state
        assert pill_state["backgroundColor"] == "rgba(255, 255, 255, 0.5)", pill_state
        assert pill_state["backdropFilter"] == "blur(20px)", pill_state
        assert pill_state["borderRadius"] == "31px", pill_state
        assert pill_state["padding"] == "4px 16px", pill_state
        assert pill_state["whiteSpace"] == "nowrap", pill_state
        assert abs(pill_state["centerDeltaX"]) <= 2.5, pill_state
        assert abs(pill_state["topGap"] - 8) <= 2.0, pill_state
        assert abs(pill_state["textCenterX"] - 800) <= 2.5, pill_state
        assert pill_state["pillInsideSectionX"] is True, pill_state
        assert pill_state["pillInsideViewport"] is True, pill_state
        assert pill_state["actionWidth"] == "32px" and pill_state["actionHeight"] == "32px", pill_state
        assert pill_state["actionColor"] == "rgb(51, 51, 51)" and pill_state["actionBg"] == "rgba(0, 0, 0, 0)", pill_state

        # 6b. 鼠标从文字向下穿过 8px 间隙滑向胶囊时保持可见可点
        text_rect = pill_state["textRect"]
        pill_rect = pill_state["pillRect"]
        page.mouse.move(text_rect["x"] + text_rect["w"] / 2, text_rect["y"] + text_rect["h"] + 4)
        time.sleep(0.12)
        opacity_in_gap = page.evaluate("() => parseFloat(getComputedStyle(document.getElementById('quote-hover-pill')).opacity)")
        assert opacity_in_gap > 0.9, opacity_in_gap
        page.mouse.move(pill_rect["x"] + pill_rect["w"] / 2, pill_rect["y"] + pill_rect["h"] / 2, steps=4)
        time.sleep(0.15)
        opacity_on_pill = page.evaluate("() => parseFloat(getComputedStyle(document.getElementById('quote-hover-pill')).opacity)")
        assert opacity_on_pill > 0.9, opacity_on_pill
        assert page.locator("#quote-refresh").is_visible()
        hover_shot = HOVER_SHOT
        page.screenshot(path=str(hover_shot))
        report["screenshots"]["hover_pill"] = path_for_report(hover_shot)
        pill_state["opacity_in_gap"] = opacity_in_gap
        pill_state["opacity_on_pill"] = opacity_on_pill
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
        settings_shot = SETTINGS_SHOT
        page.screenshot(path=str(settings_shot))
        report["screenshots"]["settings"] = path_for_report(settings_shot)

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

        # 自定义壁纸预览缓存：新开标签页在 IndexedDB 读取完成前先用缩略图托底
        page.wait_for_function("""(id) => {
          try {
            const c = JSON.parse(localStorage.getItem('aihome_offline_custom_preview_v1') || 'null');
            return Boolean(c && c.id === id && typeof c.dataUrl === 'string' && c.dataUrl.startsWith('data:image/'));
          } catch (error) {
            return false;
          }
        }""", arg=imported_id, timeout=10000)
        custom_console_errors = []
        custom_page_errors = []
        custom_external_requests = []
        custom_failed_requests = []

        def cp_on_console(msg):
            if msg.type == "error":
                custom_console_errors.append(msg.text)

        def cp_on_pageerror(err):
            custom_page_errors.append(str(err))

        def cp_on_request(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                custom_external_requests.append(req.url)

        def cp_on_requestfailed(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                custom_failed_requests.append(req.url)

        custom_page = ctx.new_page()
        custom_page.add_init_script(FIRST_PAINT_TRACE_JS)
        custom_page.on("console", cp_on_console)
        custom_page.on("pageerror", cp_on_pageerror)
        custom_page.on("request", cp_on_request)
        custom_page.on("requestfailed", cp_on_requestfailed)
        custom_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        custom_page.wait_for_selector("#clock", timeout=10000)
        custom_page.wait_for_function("""() => {
          const img = document.getElementById('bg-image');
          return img && !img.classList.contains('is-hidden') && img.currentSrc.startsWith('blob:');
        }""", timeout=20000)
        time.sleep(0.6)
        custom_trace = custom_page.evaluate("() => window.__aihomeFirstPaintTrace")
        custom_summary = assert_trace_layout(custom_trace, "custom_preview")
        assert custom_trace["gradientEver"] is False, custom_trace
        assert custom_summary["first_frame"]["gradient"] is False, custom_summary
        assert custom_summary["first_frame"]["coverVisible"] is True, custom_summary
        assert custom_trace["firstFrame"]["coverSrc"].startswith("data:image/"), custom_trace["firstFrame"]
        assert custom_summary["final_frame"]["imageVisible"] is True, custom_summary
        assert not custom_console_errors, custom_console_errors
        assert not custom_page_errors, custom_page_errors
        assert not custom_external_requests, custom_external_requests
        assert not custom_failed_requests, custom_failed_requests
        report["checks"]["custom_preview_first_paint"] = {
            "layout": custom_summary,
            "console_errors": len(custom_console_errors),
            "page_errors": len(custom_page_errors),
            "external_requests": len(custom_external_requests),
            "failed_requests": len(custom_failed_requests),
        }
        custom_page.close()

        # 切回默认壁纸（有本地默认视频则播放视频，否则回退 CSS 渐变）
        page.locator("#wallpaper-grid .wp-card.is-default").click()
        if HAS_LOCAL_VIDEO:
            page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              const img = document.getElementById('bg-image');
              return v && !v.classList.contains('is-hidden') && v.currentSrc.endsWith('/assets/default-wallpaper.mp4')
                && v.readyState >= 2 && !v.paused
                && img.classList.contains('is-hidden') && !img.hasAttribute('src');
            }""", timeout=20000)
        else:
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
        report["checks"]["wallpaper_switch_back"] = {"active": back_default, "mode": "video" if HAS_LOCAL_VIDEO else "gradient"}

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
        custom_preview_after = page.evaluate("() => localStorage.getItem('aihome_offline_custom_preview_v1')")
        assert custom_preview_after is None, custom_preview_after
        report["checks"]["wallpaper_delete"] = {"remaining_records": idb_after_delete, "custom_preview_cleared": True}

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

        # 12b. 首帧防闪烁验证：同一 profile 下第二次打开新标签页（命中本地缓存）
        if HAS_LOCAL_VIDEO:
            page.wait_for_function("""() => {
              try {
                const c = JSON.parse(localStorage.getItem('aihome_offline_default_assets_v1') || 'null');
                return Boolean(c && c.hasVideo === true);
              } catch (error) {
                return false;
              }
            }""", timeout=5000)
        trace_console_errors = []
        trace_page_errors = []
        trace_external_requests = []
        trace_failed_requests = []

        def tr_on_console(msg):
            if msg.type == "error":
                trace_console_errors.append(msg.text)

        def tr_on_pageerror(err):
            trace_page_errors.append(str(err))

        def tr_on_request(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                trace_external_requests.append(req.url)

        def tr_on_requestfailed(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                trace_failed_requests.append(req.url)

        trace_page = ctx.new_page()
        trace_page.add_init_script(FIRST_PAINT_TRACE_JS)
        trace_page.on("console", tr_on_console)
        trace_page.on("pageerror", tr_on_pageerror)
        trace_page.on("request", tr_on_request)
        trace_page.on("requestfailed", tr_on_requestfailed)
        trace_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        trace_page.wait_for_selector("#clock", timeout=10000)
        if HAS_LOCAL_VIDEO:
            trace_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        else:
            trace_page.wait_for_function("""() => {
              const stage = document.getElementById('bg-stage');
              return stage && getComputedStyle(stage).backgroundImage.includes('gradient');
            }""", timeout=10000)
        time.sleep(0.8)
        paint_trace = trace_page.evaluate("() => window.__aihomeFirstPaintTrace")
        paint_summary = assert_trace_layout(paint_trace, "second_open_daily")
        for value in paint_trace["clockValues"]:
            assert re.fullmatch(r"\d{2} : \d{2} : \d{2}", value), paint_trace["clockValues"]
        if HAS_LOCAL_VIDEO:
            assert paint_trace["gradientEver"] is False, paint_trace
            assert paint_summary["first_frame"]["gradient"] is False, paint_summary
            assert paint_summary["first_frame"]["coverVisible"] is True, paint_summary
            if HAS_LOCAL_COVER:
                assert paint_trace["firstFrame"]["coverSrc"] == "assets/default-wallpaper-cover.png", paint_trace["firstFrame"]
            assert paint_summary["final_frame"]["videoVisible"] is True, paint_summary
            assert paint_summary["final_frame"]["videoSrc"] == "assets/default-wallpaper.mp4", paint_summary
            assert paint_summary["final_frame"]["gradient"] is False, paint_summary
        else:
            assert paint_trace["gradientEver"] is True, paint_trace
            assert paint_summary["first_frame"]["gradient"] is True, paint_summary
            assert paint_summary["first_frame"]["coverVisible"] is False, paint_summary
            assert paint_summary["first_frame"]["videoVisible"] is False, paint_summary
            assert paint_summary["final_frame"]["gradient"] is True, paint_summary
        assert not trace_console_errors, trace_console_errors
        assert not trace_page_errors, trace_page_errors
        assert not trace_external_requests, trace_external_requests
        assert not trace_failed_requests, trace_failed_requests
        report["checks"]["first_paint_no_flash"] = {
            "layout": paint_summary,
            "first_frame": paint_summary["first_frame"],
            "clock_values": paint_trace["clockValues"][:5],
            "gradient_ever": paint_trace["gradientEver"],
            "zero_clock_seen": paint_trace["zeroClockSeen"],
            "console_errors": len(trace_console_errors),
            "page_errors": len(trace_page_errors),
            "external_requests": len(trace_external_requests),
            "failed_requests": len(trace_failed_requests),
        }
        trace_page.close()

        # 12b2. 视频平滑接管：首帧封面托底、空闲后挂载、连续帧推进后轻淡入、持续播放
        if HAS_LOCAL_VIDEO:
            video_console_errors = []
            video_page_errors = []
            video_external_requests = []
            video_failed_requests = []
            video_ignored_media_aborts = []
            video_bad_responses = []

            def vp_on_console(msg):
                if msg.type == "error":
                    video_console_errors.append(msg.text)

            def vp_on_pageerror(err):
                video_page_errors.append(str(err))

            def vp_on_request(req):
                if req.url.startswith("http://") or req.url.startswith("https://"):
                    video_external_requests.append(req.url)

            def vp_on_requestfailed(req):
                if is_media_stream_abort(req.url, req.failure or ""):
                    video_ignored_media_aborts.append(req.url)
                else:
                    video_failed_requests.append({"url": req.url, "failure": req.failure})

            def vp_on_response(resp):
                if resp.status >= 400:
                    video_bad_responses.append({"url": resp.url, "status": resp.status})

            video_page = ctx.new_page()
            video_page.add_init_script(FIRST_PAINT_TRACE_JS)
            video_page.add_init_script(VIDEO_TAKEOVER_PROBE_JS)
            video_page.on("console", vp_on_console)
            video_page.on("pageerror", vp_on_pageerror)
            video_page.on("request", vp_on_request)
            video_page.on("requestfailed", vp_on_requestfailed)
            video_page.on("response", vp_on_response)
            video_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
            video_page.wait_for_selector("#clock", timeout=10000)
            video_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              const p = window.__aihomeVideoProbe;
              return Boolean(p && p.firstPaint && p.srcMountedAtAbs != null && v
                && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused
                && parseFloat(getComputedStyle(v).opacity) >= 0.999);
            }""", timeout=20000)
            t_play_1 = video_page.evaluate("() => document.getElementById('bg-video').currentTime")
            time.sleep(0.65)
            t_play_2 = video_page.evaluate("() => document.getElementById('bg-video').currentTime")
            assert t_play_2 > t_play_1 + 0.25, (t_play_1, t_play_2)
            video_trace = video_page.evaluate("() => window.__aihomeFirstPaintTrace")
            video_probe = video_page.evaluate("() => window.__aihomeVideoProbe")
            video_summary = assert_trace_layout(video_trace, "video_smooth_takeover")
            video_state = video_page.evaluate("""() => {
              const v = document.getElementById('bg-video');
              const cover = document.getElementById('bg-cover');
              const cs = getComputedStyle(v);
              const st = v.__aihomeVideoTakeover || null;
              return {
                opacity: parseFloat(cs.opacity),
                transitionProperty: cs.transitionProperty,
                transitionDuration: cs.transitionDuration,
                readyState: v.readyState,
                videoWidth: v.videoWidth,
                videoHeight: v.videoHeight,
                paused: v.paused,
                muted: v.muted,
                loop: v.loop,
                currentSrc: v.currentSrc,
                coverVisible: Boolean(cover && !cover.classList.contains('is-hidden') && cover.hasAttribute('src')),
                coverSrc: cover ? (cover.getAttribute('src') || '') : '',
                supportsRvfc: typeof v.requestVideoFrameCallback === 'function',
                revealStreak: st ? st.streak : 0,
                revealed: st ? Boolean(st.revealed) : false
              };
            }""")
            fp = video_probe["firstPaint"]
            assert fp["coverVisible"] is True, fp
            assert fp["videoHasSrc"] is False, fp
            assert fp["videoHidden"] is True, fp
            assert float(fp["videoOpacity"]) == 0.0, fp
            assert video_summary["first_frame"]["coverVisible"] is True, video_summary
            assert video_summary["first_frame"]["videoHasSrc"] is False, video_summary
            assert video_summary["first_frame"]["videoVisible"] is False, video_summary
            assert video_probe["srcMountedAtAbs"] is not None and video_probe["srcMountedAtAbs"] > fp["t"], (fp, video_probe)
            samples = video_probe["opacitySamples"]
            assert len(samples) >= 2, samples
            assert any(s["opacity"] <= 0.01 for s in samples), samples
            assert any(0.02 < s["opacity"] < 0.98 for s in samples), samples
            assert samples[-1]["opacity"] >= 0.999, samples
            assert video_probe["coverHiddenEver"] is False, video_probe
            assert all(s["coverVisible"] for s in samples), samples
            assert video_probe["opacityStartAt"] is not None, video_probe
            assert len(video_probe["mediaTimes"]) >= 3, video_probe["mediaTimes"]
            increasing_pairs = sum(1 for i in range(len(video_probe["mediaTimes"]) - 1) if video_probe["mediaTimes"][i + 1] > video_probe["mediaTimes"][i])
            assert increasing_pairs >= 2, video_probe["mediaTimes"]
            if video_state["supportsRvfc"]:
                assert video_probe["frameCallbacks"] >= 3, video_probe
                assert video_probe["frameCallbacksAtOpacityStart"] is not None and video_probe["frameCallbacksAtOpacityStart"] >= 3, video_probe
                assert video_state["revealed"] is True and video_state["revealStreak"] >= 3, video_state
            assert "opacity" in video_state["transitionProperty"], video_state
            assert any(d.strip() == "0.35s" for d in video_state["transitionDuration"].split(",")), video_state
            assert video_state["opacity"] >= 0.999, video_state
            assert video_state["readyState"] >= 2 and video_state["videoWidth"] == 1920 and video_state["videoHeight"] == 1080, video_state
            assert video_state["paused"] is False and video_state["muted"] is True and video_state["loop"] is True, video_state
            assert video_state["currentSrc"].endswith("/assets/default-wallpaper.mp4"), video_state
            assert video_state["coverVisible"] is True and video_state["coverSrc"] == "assets/default-wallpaper-cover.png", video_state
            assert not video_console_errors, video_console_errors
            assert not video_page_errors, video_page_errors
            assert not video_external_requests, video_external_requests
            assert not video_failed_requests, video_failed_requests
            assert not video_bad_responses, video_bad_responses
            report["checks"]["video_smooth_takeover"] = {
                "first_paint": fp,
                "src_mounted_after_first_paint_ms": round(video_probe["srcMountedAtAbs"] - fp["t"], 1),
                "first_frame": video_summary["first_frame"],
                "final_state": video_state,
                "frame_callbacks": video_probe["frameCallbacks"],
                "frame_callbacks_at_opacity_start": video_probe["frameCallbacksAtOpacityStart"],
                "media_times_head": video_probe["mediaTimes"][:8],
                "opacity_samples": samples,
                "play_current_time": {"t1": round(t_play_1, 3), "t2": round(t_play_2, 3)},
                "console_errors": len(video_console_errors),
                "page_errors": len(video_page_errors),
                "external_requests": len(video_external_requests),
                "failed_requests": len(video_failed_requests),
                "bad_responses": len(video_bad_responses),
                "ignored_media_aborts": len(video_ignored_media_aborts),
            }
            video_page.close()

        # 12c. 随机模式首帧防闪烁：预抽下一句展示 + 后台预抽下下次，不改当前已显示文本
        page.locator("#settings-btn").click()
        page.wait_for_selector("#settings-drawer.open", timeout=5000)
        page.locator("#quote-mode [data-quote-mode='random']").click()
        page.wait_for_function("""() => {
          try {
            const s = JSON.parse(localStorage.getItem('aihome_offline_settings_v1') || 'null');
            const n = JSON.parse(localStorage.getItem('aihome_offline_next_quote_v1') || 'null');
            return Boolean(s && s.quoteMode === 'random' && n && typeof n.hitokoto === 'string' && n.hitokoto);
          } catch (error) {
            return false;
          }
        }""", timeout=5000)
        page.keyboard.press("Escape")
        page.wait_for_function("() => !document.getElementById('settings-drawer').classList.contains('open')", timeout=5000)
        next_before = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_next_quote_v1'))")
        assert next_before and next_before.get("hitokoto"), next_before

        random_console_errors = []
        random_page_errors = []
        random_external_requests = []
        random_failed_requests = []

        def rnd_on_console(msg):
            if msg.type == "error":
                random_console_errors.append(msg.text)

        def rnd_on_pageerror(err):
            random_page_errors.append(str(err))

        def rnd_on_request(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                random_external_requests.append(req.url)

        def rnd_on_requestfailed(req):
            if req.url.startswith("http://") or req.url.startswith("https://"):
                random_failed_requests.append(req.url)

        random_page = ctx.new_page()
        random_page.add_init_script(FIRST_PAINT_TRACE_JS)
        random_page.on("console", rnd_on_console)
        random_page.on("pageerror", rnd_on_pageerror)
        random_page.on("request", rnd_on_request)
        random_page.on("requestfailed", rnd_on_requestfailed)
        random_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        random_page.wait_for_selector("#clock", timeout=10000)
        if HAS_LOCAL_VIDEO:
            random_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        random_page.wait_for_function("""() => {
          try {
            const shown = document.getElementById('quote-text').textContent.trim();
            const next = JSON.parse(localStorage.getItem('aihome_offline_next_quote_v1') || 'null');
            return Boolean(shown && next && next.hitokoto && next.hitokoto !== shown);
          } catch (error) {
            return false;
          }
        }""", timeout=10000)
        time.sleep(0.8)
        random_trace = random_page.evaluate("() => window.__aihomeFirstPaintTrace")
        random_summary = assert_trace_layout(random_trace, "random_quote")
        displayed_text = random_page.locator("#quote-text").inner_text()
        displayed_from = random_page.locator("#quote-from").inner_text()
        expected_from_before = " · ".join([part for part in [next_before.get("from", ""), next_before.get("creator", "")] if part])
        assert displayed_text == next_before["hitokoto"], (next_before, displayed_text)
        assert displayed_from == expected_from_before, (next_before, displayed_from, expected_from_before)
        assert random_trace["quoteTextValues"] == [next_before["hitokoto"]], random_trace["quoteTextValues"]
        next_after = random_page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_next_quote_v1'))")
        assert next_after and next_after.get("hitokoto") and next_after["hitokoto"] != displayed_text, (displayed_text, next_after)
        assert not random_console_errors, random_console_errors
        assert not random_page_errors, random_page_errors
        assert not random_external_requests, random_external_requests
        assert not random_failed_requests, random_failed_requests
        report["checks"]["first_paint_random_quote"] = {
            "pre_drawn_quote": next_before,
            "displayed": {"text": displayed_text, "from": displayed_from},
            "next_pre_drawn_after_load": next_after,
            "layout": random_summary,
            "console_errors": len(random_console_errors),
            "page_errors": len(random_page_errors),
            "external_requests": len(random_external_requests),
            "failed_requests": len(random_failed_requests),
        }
        random_page.close()

        # 12d. SVG 引擎首帧：切换 Google 并清空引擎 UI 缓存，验证首帧直接 .svg、无 bing.png/404
        page.locator("#settings-btn").click()
        page.wait_for_selector("#settings-drawer.open", timeout=5000)
        page.select_option("#engine-select", "google")
        page.wait_for_function("() => document.getElementById('engine-icon').src.endsWith('/assets/engines/google.svg')", timeout=5000)
        page.keyboard.press("Escape")
        page.wait_for_function("() => !document.getElementById('settings-drawer').classList.contains('open')", timeout=5000)
        page.evaluate("() => localStorage.removeItem('aihome_offline_engine_ui_v1')")

        svg_console_errors = []
        svg_page_errors = []
        svg_requests = []
        svg_failed_requests = []
        svg_ignored_media_aborts = []
        svg_bad_responses = []

        def svg_on_console(msg):
            if msg.type == "error":
                svg_console_errors.append(msg.text)

        def svg_on_pageerror(err):
            svg_page_errors.append(str(err))

        def svg_on_request(req):
            svg_requests.append(req.url)

        def svg_on_requestfailed(req):
            if is_media_stream_abort(req.url, req.failure or ""):
                svg_ignored_media_aborts.append(req.url)
            else:
                svg_failed_requests.append({"url": req.url, "failure": req.failure})

        def svg_on_response(resp):
            if resp.status >= 400:
                svg_bad_responses.append({"url": resp.url, "status": resp.status})

        svg_page = ctx.new_page()
        svg_page.add_init_script(FIRST_PAINT_TRACE_JS)
        svg_page.on("console", svg_on_console)
        svg_page.on("pageerror", svg_on_pageerror)
        svg_page.on("request", svg_on_request)
        svg_page.on("requestfailed", svg_on_requestfailed)
        svg_page.on("response", svg_on_response)
        svg_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        svg_page.wait_for_selector("#clock", timeout=10000)
        if HAS_LOCAL_VIDEO:
            svg_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        svg_page.wait_for_function("""() => {
          try {
            const shown = document.getElementById('quote-text').textContent.trim();
            const next = JSON.parse(localStorage.getItem('aihome_offline_next_quote_v1') || 'null');
            return Boolean(shown && next && next.hitokoto && next.hitokoto !== shown);
          } catch (error) {
            return false;
          }
        }""", timeout=10000)
        time.sleep(0.8)
        svg_trace = svg_page.evaluate("() => window.__aihomeFirstPaintTrace")
        svg_summary = assert_trace_layout(svg_trace, "svg_engine")
        assert svg_summary["first_frame"]["engineIconSrc"] == "assets/engines/google.svg", svg_summary
        assert svg_page.locator("#search-input").get_attribute("placeholder") == "使用 Google 搜索，或输入网址"
        assert not any(url.lower().endswith("/assets/engines/bing.png") for url in svg_requests), svg_requests
        assert not any("/assets/engines/" in url and url.lower().endswith(".png") for url in svg_requests), svg_requests
        assert any(url.lower().endswith("/assets/engines/google.svg") for url in svg_requests), svg_requests
        assert not svg_console_errors, svg_console_errors
        assert not svg_page_errors, svg_page_errors
        assert not svg_failed_requests, svg_failed_requests
        assert not svg_bad_responses, svg_bad_responses
        report["checks"]["svg_engine_first_paint"] = {
            "first_engine_icon": svg_summary["first_frame"]["engineIconSrc"],
            "engine_icon_requests": sorted({url.split("/assets/engines/")[-1] for url in svg_requests if "/assets/engines/" in url}),
            "bad_responses": len(svg_bad_responses),
            "failed_requests": len(svg_failed_requests),
            "console_errors": len(svg_console_errors),
            "page_errors": len(svg_page_errors),
            "layout": svg_summary,
        }
        svg_page.close()

        # 12e. 多设置组合 + 自定义语录首帧 zero-mutation 验证
        custom_text = "自定义测试语录：静水流深，首帧不闪。"
        custom_from = "测试出处"
        custom_creator = "测试作者"
        page.locator("#settings-btn").click()
        page.wait_for_selector("#settings-drawer.open", timeout=5000)
        page.locator("#quote-mode [data-quote-mode='daily']").click()
        if page.locator("#quote-manager").is_hidden():
            page.locator("#toggle-quote-manager").click()
            page.wait_for_selector("#quote-manager:not(.hidden)", timeout=5000)
        page.locator("#custom-quote-text").fill(custom_text)
        page.locator("#custom-quote-from").fill(custom_from)
        page.locator("#custom-quote-creator").fill(custom_creator)
        page.locator("#custom-quote-add").click()
        page.wait_for_function("""(text) => {
          try {
            const list = JSON.parse(localStorage.getItem('aihome_offline_custom_quotes_v1') || '[]');
            return list.some((q) => q.hitokoto === text);
          } catch (error) {
            return false;
          }
        }""", arg=custom_text, timeout=5000)
        page.evaluate("""(q) => {
          const d = new Date();
          const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
          localStorage.setItem('aihome_offline_quote_cache_v1', JSON.stringify({
            mode: 'daily', date: key, hitokoto: q.hitokoto, from: q.from, creator: q.creator
          }));
        }""", {"hitokoto": custom_text, "from": custom_from, "creator": custom_creator})

        combo_a_values = {
            "opt-show-seconds": False,
            "opt-24h": False,
            "opt-show-lunar": False,
            "opt-show-search": False,
            "mask-range": 35,
            "blur-range": 8,
            "search-width-range": 50,
            "search-height-range": 72,
            "search-radius-range": 20,
            "search-opacity-range": 60,
            "search-top-range": 30,
        }
        page.evaluate("""(values) => {
          for (const [id, value] of Object.entries(values)) {
            const el = document.getElementById(id);
            if (!el) throw new Error('missing control ' + id);
            if (el.type === 'checkbox') {
              el.checked = Boolean(value);
              el.dispatchEvent(new Event('change', { bubbles: true }));
            } else {
              el.value = String(value);
              el.dispatchEvent(new Event('input', { bubbles: true }));
            }
          }
        }""", combo_a_values)
        expected_vars = {
            "mask": "0.35",
            "blur": "8px",
            "searchWidth": "50vw",
            "searchHeight": "72px",
            "searchRadius": "20px",
            "searchOpacity": "0.6",
            "searchTop": "30vh",
        }
        stored_combo = page.evaluate("() => JSON.parse(localStorage.getItem('aihome_offline_settings_v1'))")
        assert stored_combo["engine"] == "google", stored_combo
        assert stored_combo["showSeconds"] is False and stored_combo["use24Hour"] is False, stored_combo
        assert stored_combo["showLunar"] is False and stored_combo["showSearch"] is False and stored_combo["showQuote"] is True, stored_combo
        assert stored_combo["mask"] == 35 and stored_combo["blur"] == 8, stored_combo
        assert stored_combo["searchWidth"] == 50 and stored_combo["searchHeight"] == 72 and stored_combo["searchRadius"] == 20 and stored_combo["searchOpacity"] == 60 and stored_combo["searchTop"] == 30, stored_combo

        combo_a_console_errors = []
        combo_a_page_errors = []
        combo_a_requests = []
        combo_a_failed_requests = []
        combo_a_ignored_media_aborts = []
        combo_a_bad_responses = []

        def ca_on_console(msg):
            if msg.type == "error":
                combo_a_console_errors.append(msg.text)

        def ca_on_pageerror(err):
            combo_a_page_errors.append(str(err))

        def ca_on_request(req):
            combo_a_requests.append(req.url)

        def ca_on_requestfailed(req):
            if is_media_stream_abort(req.url, req.failure or ""):
                combo_a_ignored_media_aborts.append(req.url)
            else:
                combo_a_failed_requests.append({"url": req.url, "failure": req.failure})

        def ca_on_response(resp):
            if resp.status >= 400:
                combo_a_bad_responses.append({"url": resp.url, "status": resp.status})

        combo_a_page = ctx.new_page()
        combo_a_page.add_init_script(FIRST_PAINT_TRACE_JS)
        combo_a_page.on("console", ca_on_console)
        combo_a_page.on("pageerror", ca_on_pageerror)
        combo_a_page.on("request", ca_on_request)
        combo_a_page.on("requestfailed", ca_on_requestfailed)
        combo_a_page.on("response", ca_on_response)
        combo_a_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        combo_a_page.wait_for_selector("#clock", timeout=10000)
        if HAS_LOCAL_VIDEO:
            combo_a_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        time.sleep(0.9)
        combo_a_trace = combo_a_page.evaluate("() => window.__aihomeFirstPaintTrace")
        combo_a_summary = assert_trace_layout(
            combo_a_trace,
            "settings_combo_a",
            expected_date=EXPECTED_DATE_PLAIN,
            clock_pattern=r"\d{2} : \d{2}",
            expected_quote_text=custom_text,
        )
        ca_first = combo_a_summary["first_frame"]
        ca_final = combo_a_summary["final_frame"]
        assert ca_first["quoteFrom"] == f"{custom_from} · {custom_creator}", ca_first
        assert ca_first["ampm"] in ("上午", "下午") and ca_first["ampm"] == ca_final["ampm"], ca_first
        assert ca_first["searchHidden"] is True and ca_first["quoteHidden"] is False, ca_first
        assert ca_first["engineIconSrc"] == "assets/engines/google.svg", ca_first
        assert ca_first["rootVars"] == expected_vars, ca_first
        assert not any("/assets/engines/" in url and url.lower().endswith(".png") for url in combo_a_requests), combo_a_requests
        assert not combo_a_console_errors, combo_a_console_errors
        assert not combo_a_page_errors, combo_a_page_errors
        assert not combo_a_failed_requests, combo_a_failed_requests
        assert not combo_a_bad_responses, combo_a_bad_responses
        report["checks"]["settings_combo_a_first_paint"] = {
            "first_clock": ca_first["clock"],
            "ampm": ca_first["ampm"],
            "date": ca_first["date"],
            "quoteText": ca_first["quoteText"],
            "quoteFrom": ca_first["quoteFrom"],
            "searchHidden": ca_first["searchHidden"],
            "quoteHidden": ca_first["quoteHidden"],
            "engineIconSrc": ca_first["engineIconSrc"],
            "rootVars": ca_first["rootVars"],
            "layout": combo_a_summary,
            "console_errors": len(combo_a_console_errors),
            "page_errors": len(combo_a_page_errors),
            "failed_requests": len(combo_a_failed_requests),
            "bad_responses": len(combo_a_bad_responses),
        }
        combo_a_page.close()

        combo_b_values = {
            "opt-show-seconds": True,
            "opt-24h": True,
            "opt-show-lunar": True,
            "opt-show-search": True,
            "opt-show-quote": False,
        }
        page.evaluate("""(values) => {
          for (const [id, value] of Object.entries(values)) {
            const el = document.getElementById(id);
            if (!el) throw new Error('missing control ' + id);
            el.checked = Boolean(value);
            el.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }""", combo_b_values)
        combo_b_console_errors = []
        combo_b_page_errors = []
        combo_b_requests = []
        combo_b_failed_requests = []
        combo_b_ignored_media_aborts = []
        combo_b_bad_responses = []

        def cb_on_console(msg):
            if msg.type == "error":
                combo_b_console_errors.append(msg.text)

        def cb_on_pageerror(err):
            combo_b_page_errors.append(str(err))

        def cb_on_request(req):
            combo_b_requests.append(req.url)

        def cb_on_requestfailed(req):
            if is_media_stream_abort(req.url, req.failure or ""):
                combo_b_ignored_media_aborts.append(req.url)
            else:
                combo_b_failed_requests.append({"url": req.url, "failure": req.failure})

        def cb_on_response(resp):
            if resp.status >= 400:
                combo_b_bad_responses.append({"url": resp.url, "status": resp.status})

        combo_b_page = ctx.new_page()
        combo_b_page.add_init_script(FIRST_PAINT_TRACE_JS)
        combo_b_page.on("console", cb_on_console)
        combo_b_page.on("pageerror", cb_on_pageerror)
        combo_b_page.on("request", cb_on_request)
        combo_b_page.on("requestfailed", cb_on_requestfailed)
        combo_b_page.on("response", cb_on_response)
        combo_b_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        combo_b_page.wait_for_selector("#clock", timeout=10000)
        if HAS_LOCAL_VIDEO:
            combo_b_page.wait_for_function("""() => {
              const v = document.getElementById('bg-video');
              return v && !v.classList.contains('is-hidden') && v.readyState >= 2 && v.videoWidth > 0 && !v.paused;
            }""", timeout=20000)
        time.sleep(0.9)
        combo_b_trace = combo_b_page.evaluate("() => window.__aihomeFirstPaintTrace")
        combo_b_summary = assert_trace_layout(
            combo_b_trace,
            "settings_combo_b",
            expected_date=EXPECTED_DATE_LINE,
            clock_pattern=r"\d{2} : \d{2} : \d{2}",
            expected_quote_text=custom_text,
        )
        cb_first = combo_b_summary["first_frame"]
        assert cb_first["searchHidden"] is False and cb_first["quoteHidden"] is True, cb_first
        assert cb_first["engineIconSrc"] == "assets/engines/google.svg", cb_first
        assert cb_first["rootVars"] == expected_vars, cb_first
        assert cb_first["quoteFrom"] == f"{custom_from} · {custom_creator}", cb_first
        assert not any("/assets/engines/" in url and url.lower().endswith(".png") for url in combo_b_requests), combo_b_requests
        assert not combo_b_console_errors, combo_b_console_errors
        assert not combo_b_page_errors, combo_b_page_errors
        assert not combo_b_failed_requests, combo_b_failed_requests
        assert not combo_b_bad_responses, combo_b_bad_responses
        report["checks"]["settings_combo_b_first_paint"] = {
            "first_clock": cb_first["clock"],
            "date": cb_first["date"],
            "quoteText": cb_first["quoteText"],
            "quoteFrom": cb_first["quoteFrom"],
            "searchHidden": cb_first["searchHidden"],
            "quoteHidden": cb_first["quoteHidden"],
            "engineIconSrc": cb_first["engineIconSrc"],
            "rootVars": cb_first["rootVars"],
            "layout": combo_b_summary,
            "console_errors": len(combo_b_console_errors),
            "page_errors": len(combo_b_page_errors),
            "failed_requests": len(combo_b_failed_requests),
            "bad_responses": len(combo_b_bad_responses),
        }
        combo_b_page.close()

        # 12f. prefers-reduced-motion：动效减弱且交互仍正常
        reduced_console_errors = []
        reduced_page_errors = []
        reduced_page = ctx.new_page()
        reduced_page.emulate_media(reduced_motion="reduce")
        reduced_page.on("console", lambda msg: reduced_console_errors.append(msg.text) if msg.type == "error" else None)
        reduced_page.on("pageerror", lambda err: reduced_page_errors.append(str(err)))
        reduced_page.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
        reduced_page.wait_for_selector("#clock", timeout=10000)
        time.sleep(0.6)
        reduced_info = reduced_page.evaluate("""() => ({
          reduced: matchMedia('(prefers-reduced-motion: reduce)').matches,
          booting: document.documentElement.classList.contains('is-booting'),
          drawerTransition: getComputedStyle(document.getElementById('settings-drawer')).transitionDuration,
          clock: document.getElementById('clock-time').textContent.trim()
        })""")
        assert reduced_info["reduced"] is True, reduced_info
        assert reduced_info["booting"] is False, reduced_info
        assert reduced_info["clock"] and not ZERO_CLOCK_RE.fullmatch(reduced_info["clock"]), reduced_info
        assert css_time_seconds(reduced_info["drawerTransition"]) <= 0.001, reduced_info
        reduced_page.locator("#settings-btn").click()
        reduced_page.wait_for_selector("#settings-drawer.open", timeout=5000)
        reduced_page.keyboard.press("Escape")
        reduced_page.wait_for_function("() => !document.getElementById('settings-drawer').classList.contains('open')", timeout=5000)
        assert not reduced_console_errors, reduced_console_errors
        assert not reduced_page_errors, reduced_page_errors
        report["checks"]["reduced_motion_guard"] = {
            **reduced_info,
            "console_errors": len(reduced_console_errors),
            "page_errors": len(reduced_page_errors),
        }
        reduced_page.close()
        ctx.close()

        # 13. 无本地默认 MP4/封面场景：临时扩展副本验证 CSS 渐变静默回退
        if HAS_LOCAL_VIDEO:
            fallback_profile = Path(tempfile.mkdtemp(prefix="aihome-fallback-profile-", dir=str(AGENT_TMP)))
            fallback_tmp = Path(tempfile.mkdtemp(prefix="aihome-fallback-tmp-", dir=str(AGENT_TMP)))
            fallback_ext = Path(tempfile.mkdtemp(prefix="aihome-noassets-ext-", dir=str(AGENT_TMP)))
            extra_tmp_dirs.extend([fallback_profile, fallback_tmp, fallback_ext])
            shutil.copytree(
                EXT,
                fallback_ext,
                ignore=shutil.ignore_patterns("default-wallpaper.mp4", "default-wallpaper-cover.png"),
                dirs_exist_ok=True,
            )
            os.environ["TEMP"] = str(fallback_tmp)
            os.environ["TMP"] = str(fallback_tmp)
            os.environ["TMPDIR"] = str(fallback_tmp)
            fctx = p.chromium.launch_persistent_context(
                user_data_dir=str(fallback_profile),
                executable_path=EDGE,
                headless=True,
                viewport={"width": 1600, "height": 900},
                device_scale_factor=1,
                args=[
                    f"--disable-extensions-except={fallback_ext}",
                    f"--load-extension={fallback_ext}",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--autoplay-policy=no-user-gesture-required",
                    "--disable-features=msEdgeFirstRunExperience",
                ],
            )
            fpage = fctx.pages[0] if fctx.pages else fctx.new_page()
            fpage.add_init_script(FIRST_PAINT_TRACE_JS)
            f_console_errors = []
            f_page_errors = []
            f_external_requests = []
            f_failed_requests = []

            def f_on_console(msg):
                if msg.type == "error":
                    f_console_errors.append(msg.text)

            def f_on_pageerror(err):
                f_page_errors.append(str(err))

            def f_on_request(req):
                if req.url.startswith("http://") or req.url.startswith("https://"):
                    f_external_requests.append(req.url)

            def f_on_requestfailed(req):
                if req.url.startswith("http://") or req.url.startswith("https://"):
                    f_failed_requests.append(req.url)

            fpage.on("console", f_on_console)
            fpage.on("pageerror", f_on_pageerror)
            fpage.on("request", f_on_request)
            fpage.on("requestfailed", f_on_requestfailed)
            fpage.goto("edge://newtab/", wait_until="domcontentloaded", timeout=20000)
            fpage.wait_for_selector("#clock", timeout=10000)
            fpage.wait_for_function("""() => {
              const stage = document.getElementById('bg-stage');
              return stage && getComputedStyle(stage).backgroundImage.includes('gradient');
            }""", timeout=10000)
            time.sleep(1.2)
            fallback_info = fpage.evaluate("""() => {
              const stage = document.getElementById('bg-stage');
              const v = document.getElementById('bg-video');
              const img = document.getElementById('bg-image');
              const card = document.querySelector('.wp-card.is-default');
              const preview = card ? card.querySelector('.wp-default-preview') : null;
              const coverImg = card ? card.querySelector('img') : null;
              const sb = getComputedStyle(stage);
              return {
                mode: 'gradient',
                hasGradient: sb.backgroundImage.includes('radial-gradient') && sb.backgroundImage.includes('linear-gradient'),
                videoHidden: v.classList.contains('is-hidden'),
                videoHasSrc: v.hasAttribute('src'),
                videoPoster: v.getAttribute('poster'),
                imageHidden: img.classList.contains('is-hidden'),
                imageHasSrc: img.hasAttribute('src'),
                packageEntryApi: typeof chrome !== 'undefined' && !!chrome.runtime && typeof chrome.runtime.getPackageDirectoryEntry === 'function',
                defaultCardHasCover: Boolean(coverImg),
                defaultPreviewGradient: preview ? getComputedStyle(preview).backgroundImage.includes('gradient') : false,
                resourceUrls: performance.getEntriesByType('resource').map((r) => r.name)
              };
            }""")
            assert fallback_info["hasGradient"], fallback_info
            assert fallback_info["videoHidden"] is True and fallback_info["videoHasSrc"] is False and fallback_info["videoPoster"] is None, fallback_info
            assert fallback_info["imageHidden"] is True and fallback_info["imageHasSrc"] is False, fallback_info
            assert fallback_info["packageEntryApi"] is True, fallback_info
            assert fallback_info["defaultCardHasCover"] is False and fallback_info["defaultPreviewGradient"] is True, fallback_info
            assert all("default-wallpaper" not in url for url in fallback_info["resourceUrls"]), fallback_info["resourceUrls"]
            assert not f_console_errors, f_console_errors
            assert not f_page_errors, f_page_errors
            assert not f_external_requests, f_external_requests
            assert not f_failed_requests, f_failed_requests
            fallback_trace = fpage.evaluate("() => window.__aihomeFirstPaintTrace")
            fallback_summary = assert_trace_layout(fallback_trace, "fallback_gradient")
            assert fallback_trace["gradientEver"] is True, fallback_trace
            assert fallback_summary["first_frame"]["coverVisible"] is False, fallback_summary
            assert fallback_summary["final_frame"]["gradient"] is True, fallback_summary
            assert fallback_summary["final_frame"]["videoVisible"] is False, fallback_summary
            fallback_info["resourceUrls"] = [url.split("/")[-1] for url in fallback_info["resourceUrls"]]
            report["checks"]["default_gradient_fallback"] = {
                **fallback_info,
                "layout": fallback_summary,
                "zero_clock_seen": fallback_trace["zeroClockSeen"],
                "clock_values": fallback_trace["clockValues"][:5],
                "console_errors": len(f_console_errors),
                "page_errors": len(f_page_errors),
                "external_requests": len(f_external_requests),
                "failed_requests": len(f_failed_requests),
            }
            fctx.close()
        else:
            report["checks"]["default_gradient_fallback"] = {"mode": "gradient", "covered_by": "primary_without_local_assets"}
        report["status"] = "PASS"
finally:
    try:
        for extra_dir in extra_tmp_dirs:
            shutil.rmtree(extra_dir, ignore_errors=True)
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
