#!/usr/bin/env python3
"""Render the 5-card GBS Playbook 05 visual deck (1600x1050 PNG) with headless Chrome.

Usage: python3 tools/render_cards.py
Reads live data (unit-test count and the three example diagnoses) so the cards
show executed values rather than hand-typed ones. All paths are relative to
this repository; the Sven portrait is vendored at cards/assets/.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(KIT, "cards")
PORTRAIT = os.path.join(CARDS, "assets", "sven_avatar.png")
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
W, H = 1600, 1050

F = "/usr/share/fonts/truetype/sand-box/google"
FONTS = f"""
@font-face {{ font-family:'Space Grotesk'; src:url('file://{F}/Space Grotesk/SpaceGrotesk-VariableFont_wght.ttf'); font-weight:300 700; }}
@font-face {{ font-family:'Inter'; src:url('file://{F}/Inter/Inter-VariableFont_opsz,wght.ttf'); font-weight:100 900; }}
@font-face {{ font-family:'JetBrains Mono'; src:url('file://{F}/JetBrains Mono/JetBrainsMono-VariableFont_wght.ttf'); font-weight:100 800; }}
"""

CSS = FONTS + """
* { box-sizing:border-box; margin:0; padding:0; }
html,body { width:1600px; height:1050px; overflow:hidden; background:#08090B; }
body { color:#F4F6F8; font-family:'Inter',sans-serif; position:relative;
  background: radial-gradient(1200px 700px at 85% 10%, rgba(16,185,129,0.09), transparent 60%), linear-gradient(#08090B,#08090B); }
.frame { position:absolute; inset:28px; border:1px solid #1E232B; pointer-events:none; }
.frame:after { content:''; position:absolute; left:-1px; top:-1px; width:64px; height:64px; border-left:2px solid #34D399; border-top:2px solid #34D399; }
.frame:before { content:''; position:absolute; right:-1px; bottom:-1px; width:64px; height:64px; border-right:2px solid #34D399; border-bottom:2px solid #34D399; }
.top { position:absolute; left:88px; right:88px; top:64px; display:flex; justify-content:space-between; align-items:center;
  font-family:'JetBrains Mono',monospace; font-size:20px; letter-spacing:3px; color:#A6B0BD; }
.top .brand { color:#F4F6F8; font-weight:600; }
.rule { position:absolute; left:88px; right:88px; height:1px; background:#1E232B; }
.rule[style='top:112px'] { background:linear-gradient(to right, #10B981 0, #10B981 120px, #1E232B 120px); }
.em { color:#34D399; }
.foot { position:absolute; left:88px; right:88px; bottom:56px; display:flex; justify-content:space-between;
  font-family:'JetBrains Mono',monospace; font-size:18px; letter-spacing:2.5px; color:#A6B0BD; }
.wrap { position:absolute; left:88px; right:88px; top:146px; }
.kicker { font-family:'JetBrains Mono',monospace; font-size:22px; letter-spacing:4px; color:#A6B0BD; }
.kicker b { color:#F4F6F8; font-weight:600; }
h2.head { font-family:'Space Grotesk',sans-serif; font-weight:700; font-size:58px; letter-spacing:-1.5px; margin-top:12px; line-height:1.05; }
.box { border:1px solid #1E232B; background:#0B0D10; padding:26px 30px; }
.lbl { font-family:'JetBrains Mono',monospace; font-size:17px; letter-spacing:3px; color:#A6B0BD; margin-bottom:14px; }
pre { font-family:'JetBrains Mono',monospace; font-size:19px; line-height:1.55; color:#F4F6F8; white-space:pre; }
.p { color:#A6B0BD; }
.cta { border:1px solid #10B981; background:#0E1115; }
"""


def e(s):
    return html.escape(str(s))


def page(body, extra_css=""):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}{extra_css}</style></head><body><div class='frame'></div>{body}</body></html>"


def header(right):
    return f"<div class='top'><span class='brand'>GBS <span class='em'>//</span> SVEN</span><span>{e(right)}</span></div><div class='rule' style='top:112px'></div>"


def footer(left, right):
    return f"<div class='rule' style='bottom:104px'></div><div class='foot'><span>{e(left)}</span><span>{e(right)}</span></div>"


def shot(name, doc, tmp):
    src = os.path.join(tmp, name + ".html")
    with open(src, "w", encoding="utf-8") as f:
        f.write(doc)
    out = os.path.join(CARDS, name + ".png")
    subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size={W},{H}",
                    "--virtual-time-budget=3000", f"--screenshot={out}", "file://" + src],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out


def run(args):
    return subprocess.run([sys.executable] + args, cwd=KIT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def live():
    d = {}
    t = run(["-m", "unittest", "discover", "-s", "tests"])
    m = re.search(r"Ran (\d+) tests", t.stderr)
    d["tests"] = int(m.group(1)) if m else "?"
    failed = re.search(r"failures=(\d+)", t.stderr)
    errors = re.search(r"errors=(\d+)", t.stderr)
    d["tests_ok"] = t.returncode == 0
    d["ex"] = {}
    for name in ("newcomer_vague", "stuck_loop", "avid_scoped"):
        p = run(["scripts/field_check.py", "diagnose", "--file", f"examples/{name}.txt", "--json"])
        j = json.loads(p.stdout)
        d["ex"][name] = {"score": j["score"], "status": j["status"], "exit": p.returncode,
                         "level": j["level"], "issues": [i["mode"] for i in j["issues"]]}
    return d


def blended_portrait(tmp):
    from PIL import Image
    im = Image.open(PORTRAIT).convert("RGB")
    bg = (8, 9, 11)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            lum = max(r, g, b)
            if lum < 22:
                t = lum / 22.0
                px[x, y] = tuple(round(bg[i] * (1 - t) + (r, g, b)[i] * t) for i in range(3))
    out = os.path.join(tmp, "sven.png")
    im.save(out)
    return out


# ------------------------------------------------------------------ cards
def card_cover(d, tmp):
    portrait = blended_portrait(tmp)
    css = """
    .pic { position:absolute; right:28px; top:113px; width:820px; height:832px; overflow:hidden; }
    .pic img { position:absolute; right:-10px; top:-40px; width:900px; height:900px;
      -webkit-mask-image: linear-gradient(to right, transparent 0%, #000 30%, #000 100%), linear-gradient(to bottom, #000 82%, transparent 100%);
      -webkit-mask-composite: source-in; }
    .copy { position:absolute; left:88px; top:190px; width:820px; z-index:2; }
    .tag { display:inline-block; border:1px solid #10B981; padding:10px 18px; font-family:'JetBrains Mono',monospace; font-size:20px; letter-spacing:4px; color:#F4F6F8; }
    h1.cover { font-family:'Space Grotesk',sans-serif; font-weight:700; font-size:104px; line-height:0.96; letter-spacing:-3px; margin-top:40px; }
    h1.cover span { display:block; color:#A6B0BD; }
    .sub { margin-top:36px; font-size:31px; line-height:1.38; color:#F4F6F8; width:640px; font-weight:400; }
    .meta { margin-top:44px; display:flex; gap:14px; flex-wrap:wrap; width:640px; }
    .chip { font-family:'JetBrains Mono',monospace; font-size:18px; letter-spacing:2px; color:#A6B0BD; border:1px solid #1E232B; padding:9px 14px; background:#0C0E12; }
    .name { position:absolute; right:88px; bottom:128px; text-align:right; font-family:'JetBrains Mono',monospace; letter-spacing:4px; font-size:20px; color:#A6B0BD; z-index:3;}
    .name b { display:block; font-family:'Space Grotesk'; font-size:40px; letter-spacing:6px; color:#F4F6F8; }
    """
    body = f"""
    <div class='pic'><img src='file://{portrait}'></div>
    {header("COMMUNITY FIELD GUIDE")}
    <div class='copy'>
      <div class='tag'>GBS PLAYBOOK 05 // SVEN</div>
      <h1 class='cover'>THE GROK BOT<span>FIELD GUIDE</span></h1>
      <div class='sub'>Zero-hype playbook for newcomers, power users, and anyone whose bot is stuck in loops</div>
      <div class='meta'>
        <div class='chip'>NEWCOMERS</div><div class='chip'>AVID USERS</div><div class='chip'>STUCK? RESET</div><div class='chip'>MIT</div>
      </div>
    </div>
    <div class='name'><b>SVEN</b>GBS MASCOT</div>
    {footer("THE GROK BOT FIELD GUIDE", "PLAYBOOK 05 / 05")}
    """
    return page(body, css)


def card_newcomers(d):
    css = """
    .grid { display:grid; grid-template-columns: 860px 1fr; gap:28px; margin-top:34px; }
    .r { display:flex; gap:26px; padding:26px 0; border-bottom:1px solid #1E232B; }
    .r:last-child { border-bottom:none; }
    .n { font-family:'Space Grotesk'; font-weight:700; font-size:54px; color:#A6B0BD; width:70px; line-height:1; }
    .t { font-family:'Space Grotesk'; font-weight:600; font-size:34px; line-height:1.15; }
    .d { margin-top:10px; font-size:23px; line-height:1.4; color:#A6B0BD; }
    .bad { color:#A6B0BD; text-decoration: line-through; text-decoration-color:#6b7380; }
    .ex { margin-top:16px; }
    .score { display:flex; justify-content:space-between; align-items:baseline; padding:14px 0; border-bottom:1px solid #1E232B; }
    .score .k { font-family:'JetBrains Mono',monospace; font-size:18px; color:#A6B0BD; }
    .score .v { font-family:'Space Grotesk'; font-weight:700; font-size:40px; }
    .small { font-family:'JetBrains Mono',monospace; font-size:17px; color:#A6B0BD; margin-top:6px; }
    """
    nv, av = d["ex"]["newcomer_vague"], d["ex"]["avid_scoped"]
    rules = [
        ("One artifact per prompt", "Ask for a single script, doc, test, or workflow, and name its path."),
        ("Name the exact verification check", "Say which command to run, or which property of the output proves it works."),
        ("Never ask for vague magic", "Skip &ldquo;make $10k&rdquo; or &ldquo;fix everything&rdquo;. Ask for a testable script, doc, or workflow."),
    ]
    rows = "".join(f"<div class='r'><div class='n'>0{i}</div><div><div class='t'>{t}</div><div class='d'>{s}</div></div></div>"
                   for i, (t, s) in enumerate(rules, 1))
    body = f"""
    {header("NEWCOMERS")}
    <div class='wrap'>
      <div class='kicker'><b>01</b> / NEWCOMERS &mdash; YOUR FIRST 15 MINUTES</div>
      <h2 class='head'>Three rules that beat most bad runs.</h2>
      <div class='grid'>
        <div class='box' style='padding-top:6px; padding-bottom:6px'>{rows}</div>
        <div>
          <div class='box'>
            <div class='lbl'>VAGUE PROMPT</div>
            <pre style='font-size:17px; white-space:pre-wrap'>examples/newcomer_vague.txt</pre>
            <div class='score'><span class='k'>READINESS</span><span class='v'>{nv['score']}/100</span></div>
            <div class='small'>exit {nv['exit']} &middot; {e(nv['status'].replace('_', ' ').upper())}</div>
            <div class='small'>{len(nv['issues'])} failure modes detected</div>
          </div>
          <div class='box' style='margin-top:22px; border-color:#A6B0BD'>
            <div class='lbl'>SCOPED PROMPT</div>
            <pre style='font-size:17px; white-space:pre-wrap'>examples/avid_scoped.txt</pre>
            <div class='score'><span class='k'>READINESS</span><span class='v'>{av['score']}/100</span></div>
            <div class='small'>exit {av['exit']} &middot; {e(av['status'].replace('_', ' ').upper())}</div>
          </div>
        </div>
      </div>
    </div>
    {footer("GBS PLAYBOOK 05 // SVEN", "scripts/field_check.py diagnose")}
    """
    return page(body, css)


def card_avid(d):
    css = """
    .grid { display:grid; grid-template-columns: 1fr 1fr; gap:24px; margin-top:34px; }
    .c { border:1px solid #1E232B; background:#0B0D10; padding:28px 30px; min-height:262px; }
    .c .n { font-family:'JetBrains Mono',monospace; font-size:18px; letter-spacing:3px; color:#A6B0BD; }
    .c .t { font-family:'Space Grotesk'; font-weight:600; font-size:34px; margin-top:12px; line-height:1.15; }
    .c .d { margin-top:12px; font-size:23px; line-height:1.42; color:#C9D0D8; }
    .c code { font-family:'JetBrains Mono',monospace; font-size:21px; color:#F4F6F8; }
    """
    items = [
        ("01", "Repeatable wins &rarr; SKILL.md", "When a workflow works twice, save it as a <code>SKILL.md</code> playbook with its verification gate written in."),
        ("02", "Event-driven routines", "Trigger runs on change instead of polling spam, so the bot works when there is something to do."),
        ("03", "Token-budget large outputs", "Pipe verbose logs and build output through <code>token-budget-autopilot</code> before they reach context."),
        ("04", "Executable truth gates", "Run <code>truth-gate-kit</code> before shipping so READMEs and write-ups match the live build."),
    ]
    cells = "".join(f"<div class='c'><div class='n'>{n}</div><div class='t'>{t}</div><div class='d'>{s}</div></div>" for n, t, s in items)
    body = f"""
    {header("AVID USERS")}
    <div class='wrap'>
      <div class='kicker'><b>02</b> / AVID USERS &mdash; SCALE WITHOUT NOISE</div>
      <h2 class='head'>From one-off chats to verified workflows.</h2>
      <div class='grid'>{cells}</div>
    </div>
    {footer("GBS PLAYBOOK 05 // SVEN", "skill/SKILL.md")}
    """
    return page(body, css)


def card_recovery(d):
    css = """
    table { width:100%; border-collapse:collapse; margin-top:34px; }
    th { text-align:left; font-family:'JetBrains Mono',monospace; font-size:18px; letter-spacing:3px; color:#A6B0BD; font-weight:500;
         padding:0 24px 16px 24px; border-bottom:1px solid #A6B0BD; }
    td { padding:26px 24px; border-bottom:1px solid #1E232B; vertical-align:middle; font-size:26px; line-height:1.35; }
    td.s { font-family:'Space Grotesk'; font-weight:600; font-size:30px; width:440px; }
    td.a { color:#F4F6F8; }
    td .arrow { color:#A6B0BD; font-family:'JetBrains Mono',monospace; margin-right:14px; }
    tr:nth-child(even) td { background:#0B0D10; }
    .note { margin-top:26px; font-family:'JetBrains Mono',monospace; font-size:19px; letter-spacing:1px; color:#A6B0BD; }
    """
    rows = [
        ("Looping or stalling", "Narrow the scope to one artifact and add a hard stop rule."),
        ("Token burn", "Pipe verbose logs through a budget wrapper."),
        ("Silent &ldquo;done&rdquo; claims", "Require the exit code + artifact proof."),
        ("Broken connector", "Check authentication first; never improvise workarounds."),
    ]
    trs = "".join(f"<tr><td class='s'>{s}</td><td class='a'><span class='arrow'>&rarr;</span>{a}</td></tr>" for s, a in rows)
    st = d["ex"]["stuck_loop"]
    body = f"""
    {header("RECOVERY")}
    <div class='wrap'>
      <div class='kicker'><b>03</b> / STUCK OR BURNING TOKENS? 60-SECOND RESET</div>
      <h2 class='head'>Stop. Narrow. Prove it.</h2>
      <table>
        <tr><th>SYMPTOM</th><th>RECOVERY MOVE</th></tr>
        {trs}
      </table>
      <div class='note'>examples/stuck_loop.txt &rarr; readiness {st['score']}/100 &middot; exit {st['exit']} &middot; {len(st['issues'])} issues flagged</div>
    </div>
    {footer("GBS PLAYBOOK 05 // SVEN", "checklist --level stuck")}
    """
    return page(body, css)


def card_quickstart(d, tmp):
    portrait = blended_portrait(tmp)
    css = """
    .grid { display:grid; grid-template-columns: 1fr 1fr; gap:24px; margin-top:30px; }
    .res { display:grid; grid-template-columns: repeat(4, 1fr); border:1px solid #1E232B; margin-top:22px; }
    .res > div { padding:18px 26px; border-right:1px solid #1E232B; }
    .res > div:last-child { border-right:none; }
    .res .k { font-family:'JetBrains Mono',monospace; font-size:16px; letter-spacing:3px; color:#A6B0BD; }
    .res .v { font-family:'Space Grotesk'; font-weight:600; font-size:28px; margin-top:6px; }
    .cta { margin-top:22px; padding:26px 34px; display:flex; align-items:center; gap:30px; position:relative; overflow:hidden; }
    .cta .txt { flex:1; }
    .cta .h { font-family:'JetBrains Mono',monospace; font-size:18px; letter-spacing:4px; color:#A6B0BD; }
    .cta .m { font-family:'Space Grotesk'; font-weight:700; font-size:38px; line-height:1.18; margin-top:10px; }
    .cta .m span { color:#A6B0BD; }
    .cta img { width:170px; height:150px; object-fit:cover; object-position:50% 8%;
       -webkit-mask-image: radial-gradient(circle, #000 62%, transparent 100%); }
    """
    verdict = "passed" if d["tests_ok"] else "FAILED"
    body = f"""
    {header("QUICKSTART + SUPPORT")}
    <div class='wrap'>
      <div class='kicker'><b>04</b> / RUN THE DIAGNOSTIC + NEED HELP? REPLY OR OPEN AN ISSUE</div>
      <h2 class='head'>Check the prompt. Ship the proof.</h2>
      <div class='grid'>
        <div class='box'><div class='lbl'>CLI</div><pre style='font-size:18px'><span class='p'>$</span> git clone https://github.com/BenFrohman/grokbot-field-guide
<span class='p'>$</span> cd grokbot-field-guide
<span class='p'>$</span> python3 -m unittest discover -s tests -v
<span class='p'>$</span> python3 scripts/field_check.py diagnose \\
    --file examples/newcomer_vague.txt
<span class='p'>$</span> python3 scripts/field_check.py checklist \\
    --level stuck</pre></div>
        <div class='box'><div class='lbl'>GROK BOT SKILL INSTALL</div><pre><span class='p'>$</span> mkdir -p .grok/skills/grokbot-field-guide
<span class='p'>$</span> cp skill/SKILL.md \\
    .grok/skills/grokbot-field-guide/</pre>
          <div class='lbl' style='margin-top:26px'>JSON + EXIT CODES</div><pre><span class='p'>$</span> python3 scripts/field_check.py diagnose \\
    --file examples/avid_scoped.txt --json
<span class='p'>#</span> 0 = ready &middot; 1 = needs tightening</pre></div>
      </div>
      <div class='res'>
        <div><div class='k'>UNIT TESTS</div><div class='v'>{d['tests']} tests {verdict}</div></div>
        <div><div class='k'>SCOPED EXAMPLE</div><div class='v'>{d['ex']['avid_scoped']['score']}/100 ready</div></div>
        <div><div class='k'>DEPENDENCIES</div><div class='v'>Python 3 stdlib only</div></div>
        <div><div class='k'>LICENSE</div><div class='v'>MIT</div></div>
      </div>
      <div class='cta'>
        <div class='txt'>
          <div class='h'>COMMUNITY SUPPORT</div>
          <div class='m'>Questions or feedback?<br><span>Leave a reply to @Frohmanian on X or open a GitHub issue.</span></div>
        </div>
        <img src='file://{portrait}'>
      </div>
    </div>
    {footer("GBS // SVEN", "MIT © 2026 BENJAMIN FROHMAN")}
    """
    return page(body, css)


def main():
    if not CHROME:
        sys.exit("headless Chrome not found")
    os.makedirs(CARDS, exist_ok=True)
    d = live()
    with tempfile.TemporaryDirectory() as tmp:
        shot("card_01_cover", card_cover(d, tmp), tmp)
        shot("card_02_newcomers", card_newcomers(d), tmp)
        shot("card_03_avid", card_avid(d), tmp)
        shot("card_04_recovery", card_recovery(d), tmp)
        shot("card_05_quickstart", card_quickstart(d, tmp), tmp)
    from PIL import Image
    for n in sorted(os.listdir(CARDS)):
        if n.endswith(".png"):
            print(n, Image.open(os.path.join(CARDS, n)).size)
    print(json.dumps({k: d[k] for k in ("tests", "tests_ok", "ex")}))


if __name__ == "__main__":
    main()
