#!/usr/bin/env python3
"""field_check.py - Grok Bot Field Guide diagnostic and scoping CLI (GBS Playbook 05 // Sven).

Zero dependencies (Python 3.9+ standard library only).

Usage:
  python3 scripts/field_check.py diagnose --prompt "..." [--level newcomer|avid|stuck] [--json]
  python3 scripts/field_check.py diagnose --file examples/newcomer_vague.txt [--json]
  python3 scripts/field_check.py checklist --level newcomer|avid|stuck [--json]

Exit codes:
  0  ready (score >= 80 and no blocking issue)
  1  needs tightening
  2  usage error (missing input, unreadable file, empty prompt)
"""
import argparse
import json
import re
import sys

VERSION = "1.1.0"
LEVELS = ("newcomer", "avid", "stuck")
READY_THRESHOLD = 80
HELP_FOOTER = "Stuck on setup, loops, or workflows? Questions or feedback? Leave a reply to @Frohmanian on X or open a GitHub issue."

# ---------------------------------------------------------------- detectors
# Each failure mode has a weight; the readiness score is 100 minus the weights
# of the detected modes. Blocking modes always mean "needs tightening".

MODES = {
    "vague_hype": {
        "weight": 25,
        "blocking": True,
        "label": "Vague hype or unbounded goal",
        "fix": "Replace the outcome wish with one concrete artifact and one check that proves it works.",
    },
    "missing_deliverable": {
        "weight": 25,
        "blocking": True,
        "label": "No concrete deliverable named",
        "fix": "Name the exact artifact: a file, script, doc, test, report, or workflow, with its path.",
    },
    "missing_verification": {
        "weight": 25,
        "blocking": True,
        "label": "No verification criterion",
        "fix": "State how success is checked: a command, a test, an exit code, or a visible property of the artifact.",
    },
    "missing_stop_boundary": {
        "weight": 15,
        "blocking": False,
        "label": "No stop or safety boundary",
        "fix": "Add a stop rule: a retry limit, a time/token budget, files that must not change, or a confirm-before-publish rule.",
    },
    "multi_goal_bundling": {
        "weight": 10,
        "blocking": False,
        "label": "Multiple goals bundled in one prompt",
        "fix": "Split into one artifact per prompt; run them in sequence and verify each before the next.",
    },
}

HYPE_PATTERNS = [
    r"\bmake (?:me )?(?:a lot of |lots of |some )?money\b",
    r"\bmake (?:me )?\$\s?\d",
    r"\bmake (?:me )?rich\b",
    r"\bget rich\b",
    r"\bpassive income\b",
    r"\bfix (?:everything|it all|all (?:of )?(?:my|the) \w+)\b",
    r"\b(?:do|build|handle|solve|automate) everything\b",
    r"\beverything\b",
    r"\bmake (?:it|this|my \w+) (?:better|perfect|amazing|awesome|great|viral|popular)\b",
    r"\bgo viral\b",
    r"\b(?:10|100)x\b",
    r"\bgrow my (?:business|audience|following|account)\b",
    r"\bthe best (?:app|bot|tool|product|website) (?:ever|possible)\b",
    r"\bsomething (?:cool|amazing|awesome|impressive)\b",
    r"\bjust (?:make|do|build) (?:it|something)\b",
    r"\bwhatever (?:it takes|you think)\b",
    r"\bmagic\b",
    r"\bchange my life\b",
    r"\bhelp me with (?:my )?(?:business|life|everything|stuff)\b",
]

DELIVERABLE_PATTERNS = [
    r"\b[\w./-]+\.(?:py|md|txt|json|ya?ml|toml|csv|tsv|html|css|js|ts|sh|lean|tex|pdf|png|jpe?g|svg|rs|go|c|cpp|sql|ipynb|cff)\b",
    r"\b(?:script|cli|command[- ]line tool|file|document|doc|report|readme|table|spreadsheet|csv|json|yaml|"
    r"function|module|class|library|package|api|endpoint|test suite|unit tests?|tests?|workflow|skill|"
    r"playbook|routine|checklist|diagram|chart|plot|figure|image|card|deck|slides?|presentation|"
    r"pdf|website|web ?page|page|app|repo(?:sitory)?|patch|diff|commit|pull request|config(?:uration)?|"
    r"schema|query|notebook|dataset|summary|draft|email|post|thread|template|manifest|receipt|log|"
    r"certificate|proof|theorem|lemma|plan|outline|tutorial|guide|list|folder|directory)\b",
]

VERIFICATION_PATTERNS = [
    r"\bverif(?:y|ied|ication|iable)\b",
    r"\btests?\b",
    r"\btested\b",
    r"\bexit code\b",
    r"\bexits? (?:with )?(?:code )?0\b",
    r"\bassert(?:s|ion|ions)?\b",
    r"\bcheck(?:s|ed|list)?\b",
    r"\bprove[sd]?\b",
    r"\bproof\b",
    r"\bpass(?:es|ing)?\b",
    r"\bfail(?:s|ing|ure)?\b",
    r"\bci\b",
    r"\bgreen\b",
    r"\blint(?:ed|er)?\b",
    r"\bsha-?256\b",
    r"\bhash(?:es)?\b",
    r"\bcompare[sd]?\b",
    r"\bdiff\b",
    r"\bexpected (?:output|result|value)\b",
    r"\bmust (?:equal|match|contain|return|print|produce|be)\b",
    r"\bshould (?:equal|match|contain|return|print|produce)\b",
    r"\bconfirm(?:ed)? that\b",
    r"\bsuccess (?:means|criterion|criteria|=|:)\b",
    r"\bdone when\b",
    r"\bacceptance criteria\b",
    r"\bshow (?:me )?(?:the )?(?:output|log|result|command|diff)\b",
]

STOP_PATTERNS = [
    r"(?<!don't )(?<!do not )(?<!never )\bstop(?:s|ping)?\b",
    r"\bhard stop\b",
    r"\buntil\b",
    r"\bat most\b",
    r"\bno more than\b",
    r"\bmax(?:imum)?\b",
    r"\blimit(?:ed)?\b",
    r"\bbudget\b",
    r"\btimeout\b",
    r"\bretr(?:y|ies) (?:limit|at most|up to|\d+)\b",
    r"\b(?:after|up to) \d+ (?:retries|attempts|tries|failures|runs)\b",
    r"\bdo not (?:modify|edit|change|touch|delete|push|post|publish|send|overwrite)\b",
    r"\bdon'?t (?:modify|edit|change|touch|delete|push|post|publish|send|overwrite)\b",
    r"\bnever (?:modify|edit|change|touch|delete|push|post|publish|send|overwrite)\b",
    r"\bwithout (?:my )?(?:explicit )?(?:confirmation|approval|permission)\b",
    r"\bask (?:me )?before\b",
    r"\bconfirm(?:ation)? (?:before|first)\b",
    r"\bread[- ]only\b",
    r"\bdry[- ]run\b",
    r"\bonly (?:edit|change|modify|touch)\b",
    r"\bscope[d]? (?:to|limit)\b",
    r"\bboundar(?:y|ies)\b",
    r"\bif .{0,40}\bfails?\b",
    r"\breport (?:back|the failure|what failed)\b",
]

ACTION_VERBS = (
    "make", "fix", "write", "build", "create", "rewrite", "improve", "optimi[sz]e", "generate",
    "design", "launch", "grow", "research", "analy[sz]e", "implement", "add", "update", "deploy",
    "publish", "refactor", "debug", "explain", "summari[sz]e", "translate", "convert", "migrate",
    "set up", "setup", "configure", "install", "test", "review", "document", "plan", "automate",
    "scrape", "clean", "figure out", "find", "draft", "post", "send", "render", "train",
)
_VERB = r"(?:" + "|".join(ACTION_VERBS) + r")"
_CLAUSE_START = re.compile(
    r"(?:^|[.;!?]\s+|,\s*(?:and\s+|then\s+|also\s+)?|\b(?:and|then|also|plus|as well as)\s+(?:also\s+)?)"
    r"(?:please\s+|can you\s+|could you\s+|i want you to\s+|i need you to\s+)?"
    r"(" + _VERB + r")\b",
    re.IGNORECASE,
)
_NUMBERED = re.compile(r"(?:^|\s)(?:\d+[.)]|[-*])\s+\S")

LOOP_HINTS = [
    r"\bloop(?:s|ing|ed)?\b", r"\bstuck\b", r"\bstall(?:s|ed|ing)?\b", r"\bkeep(?:s)? (?:trying|retrying|failing|saying|doing)\b",
    r"\bagain and again\b", r"\bover and over\b", r"\bsame (?:error|thing|mistake)\b",
    r"\bburn(?:s|ing|ed)? (?:tokens|credits|usage)\b", r"\btokens?\b", r"\bsays? (?:it'?s |it is )?done\b",
    r"\bclaims? (?:it'?s |it is )?(?:done|finished|fixed)\b", r"\bhallucinat", r"\bnot (?:actually )?done\b",
    r"\bbroken\b", r"\bdoesn'?t work\b", r"\bnot working\b", r"\bsloppy\b", r"\bwrong\b", r"\berror\b",
    r"\bconnector\b", r"\bauth\b",
]

AVID_HINTS = [
    r"\bskill\.md\b", r"\bskills?\b", r"\broutines?\b", r"\bci\b", r"\bworkflow\b", r"\bbudget\b",
    r"\btruth[- ]gate\b", r"\bpipeline\b", r"\bscale\b", r"\breusable\b", r"\bautomat",
]


def _find(patterns, text):
    hits = []
    for p in patterns:
        for m in re.finditer(p, text, re.IGNORECASE):
            frag = m.group(0).strip()
            low = frag.lower()
            if not frag or any(low in h.lower() for h in hits):
                continue
            hits = [h for h in hits if h.lower() not in low]
            hits.append(frag)
    return hits


def _negated_stop(text):
    return bool(re.search(r"\b(?:don'?t|do not|never) stop\b|\bkeep going (?:forever|until it works)\b|\buntil it works\b", text, re.IGNORECASE))


def count_goals(text):
    verbs = []
    for m in _CLAUSE_START.finditer(text):
        v = m.group(1).lower()
        if v not in verbs:
            verbs.append(v)
    numbered = len(_NUMBERED.findall(text))
    return verbs, numbered


def detect(text):
    """Return {mode: [evidence, ...]} for every detected failure mode."""
    issues = {}
    hype = _find(HYPE_PATTERNS, text)
    # "everything" inside a bounded phrase like "check everything passes" is rare; keep it flagged.
    if hype:
        issues["vague_hype"] = hype[:4]
    if not _find(DELIVERABLE_PATTERNS, text):
        issues["missing_deliverable"] = ["no file name, path, or artifact noun found"]
    if not _find(VERIFICATION_PATTERNS, text):
        issues["missing_verification"] = ["no test, command, exit code, or acceptance criterion found"]
    stops = _find(STOP_PATTERNS, text)
    if not stops or (_negated_stop(text) and all(s.lower() in ("stop", "until") for s in stops)):
        ev = ["no retry limit, budget, or do-not-touch boundary found"]
        if _negated_stop(text):
            ev = ["open-ended instruction ('" + _find([r"\b(?:don'?t|do not|never) stop\b", r"\buntil it works\b"], text)[0] + "') with no hard stop"]
        issues["missing_stop_boundary"] = ev
    verbs, numbered = count_goals(text)
    if len(verbs) >= 3 or numbered >= 3:
        ev = []
        if len(verbs) >= 3:
            ev.append("distinct asks: " + ", ".join(verbs[:6]))
        if numbered >= 3:
            ev.append("%d list items in one prompt" % numbered)
        issues["multi_goal_bundling"] = ev
    return issues


def score(issues):
    s = 100 - sum(MODES[k]["weight"] for k in issues)
    return max(0, min(100, s))


def is_ready(issues, sc):
    return sc >= READY_THRESHOLD and not any(MODES[k]["blocking"] for k in issues)


def infer_level(text, issues):
    if _find(LOOP_HINTS, text):
        return "stuck"
    if _find(AVID_HINTS, text):
        return "avid"
    if issues:
        return "newcomer"
    return "avid"


def _goal_phrase(text):
    t = " ".join(text.split())
    t = t.rstrip(".! ")
    return t if len(t) <= 160 else t[:157].rstrip() + "..."


def scoped_template(text, issues, level):
    goal = _goal_phrase(text)
    lines = [
        "Goal (one artifact): <name the single file, script, doc, or workflow to produce>.",
        "  Original request: \"%s\"" % goal,
        "Inputs: <files, data, or context the bot may use>.",
        "Deliverable: <exact path, e.g. out/result.md or scripts/tool.py>.",
        "Verification: run <exact command, e.g. python3 -m unittest discover -s tests -v>;",
        "  success = exit code 0 and <visible property of the artifact>. Show me the command output.",
        "Stop rule: at most <N> attempts; do not modify <files/paths>; ask before any push, post, send, or delete.",
    ]
    if "multi_goal_bundling" in issues:
        lines.append("Later (separate prompts, one each): <goal 2>, <goal 3>.")
    if level == "stuck":
        lines.append("Recovery: stop the current run, report the last command, its exit code, and the exact error;")
        lines.append("  do not claim done without the verification output above.")
    elif level == "avid":
        lines.append("Reuse: if this works twice, save it as a SKILL.md with the same verification gate.")
    return "\n".join(lines)


NEXT_STEPS = {
    "newcomer": [
        "Pick one artifact for this prompt (a script, doc, or workflow) and name its path.",
        "Say how you will check it: a command to run or a property you can see.",
        "Swap outcome wishes ('make money', 'fix everything') for a testable deliverable.",
        "Ask the bot to show the command output, not just say it is done.",
    ],
    "avid": [
        "Turn a win that repeated twice into a SKILL.md with its verification gate written in.",
        "Prefer event-driven routines (run on change) over frequent polling.",
        "Pipe verbose logs and build output through a token-budget wrapper before they reach context.",
        "Run an executable truth gate so docs and READMEs match the live build before shipping.",
    ],
    "stuck": [
        "Looping or stalling: stop the run, narrow to one artifact, and add a hard stop (e.g. 2 retries, then report).",
        "Token burn: route verbose logs through a budget wrapper and ask for summaries plus exit codes.",
        "Silent 'done' claims: require the exit code and the artifact path as proof before accepting.",
        "Broken connector: check authentication first; do not improvise workarounds or scrape credentials.",
    ],
}


# ---------------------------------------------------------------- quick asks
QUICK_ASK_NOTE = (
    "Quick ask: no build checks needed. For build tasks, name the artifact, the check and a stop rule."
)
QUICK_ASK_MAX_WORDS = 30

# Quick asks are informational only. Anything about producing or changing
# artifacts, running agent work, or taking an action keeps strict scoring.
QUICK_ASK_EXCLUDE = re.compile(
    r"\b(?:"
    r"files?|cod(?:e|es|ing)|repos?|repositor(?:y|ies)|deploy\w*|pipelines?|script\w*|"
    r"git|github|gitlab|ci|cli|apis?|apps?|applications?|websites?|web ?pages?|web ?sites?|"
    r"bots?|agents?|workflows?|routines?|automat\w*|program(?:s|ming)?|software|"
    r"functions?|modules?|endpoints?|databases?|servers?|docker|containers?|"
    r"python|javascript|typescript|sql|html|css|json|yaml|csv|"
    r"build\w*|built|fix\w*|debug\w*|refactor\w*|implement\w*|install\w*|"
    r"configur\w*|migrat\w*|writ(?:e|es|ing)|rewrit\w*|creat\w*|generat\w*|develop\w*|design\w*|"
    r"publish\w*|push\w*|commit\w*|merg(?:e|es|ing)|pull requests?|"
    r"test(?:s|ing)?|bugs?|errors?|"
    r"documents?|docs?|readme|reports?|spreadsheets?|slides?|presentations?|datasets?|"
    r"folders?|director(?:y|ies)|skills?|playbooks?|templates?|"
    r"delet\w*|remov\w*|overwrit\w*|send\w*|emails?|scrap(?:e|es|ing)|upload\w*|download\w*|"
    r"buy\w*|purchas\w*|pay\w*|transfer\w*|"
    r"steps?|step-by-step|plan\w*|research|analy[sz]\w*|optimi[sz]\w*|launch\w*|improve\w*|"
    r"forever|until|keep|monitor\w*|every (?:day|hour|week|morning)|daily|constantly|"
    r"make|making|do something|success\w*|famous|viral|millionaire|rich|wealthy|grow\w*"
    r")\b",
    re.IGNORECASE,
)
QUICK_ASK_MULTI = re.compile(
    r"[;,:]|\n|\r|[.!?]\s*\S|"
    r"\b(?:then|also|plus|afterwards|after that|meanwhile|firstly|secondly|finally)\b|"
    r"(?<=\S)\s+(?:what(?:'s| is| are)|where(?:'s| is| are)|when(?:'s| is| does)|who(?:'s| is)|how(?:'s| is))\b|"
    r"\b(?:and|or|&)\s+(?:(?:can|could|will|would|please)\s+)?"
    r"(?:you\s+)?(?:what|what's|where|where's|when|who|why|how|which|is|are|do|does|did|"
    r"find|tell|show|give|get|look|search|recommend|suggest|check|make|call|book|order|"
    r"remind|set|start|stop|run|add|update|explain|translate|help)\b",
    re.IGNORECASE,
)
QUICK_ASK_START = re.compile(
    r"^(?:"
    r"what|what's|whats|where|where's|wheres|when|when's|who|who's|whose|which|why|how|how's|"
    r"is|are|was|were|do|does|did|can|could|will|would|should|has|have|"
    r"find|look up|lookup|search for|recommend|suggest|show me|tell me|give me|get me|"
    r"explain|translate|convert|define|any|weather|forecast|"
    r"i'm looking for|looking for"
    r")\s+(.+)$",
    re.IGNORECASE,
)
QUICK_ASK_FILLER = {
    "a", "an", "the", "me", "my", "us", "it", "this", "that", "something", "anything",
    "stuff", "things", "thing", "cool", "good", "great", "nice", "best", "better",
    "some", "any", "i", "you", "we", "do", "should", "can", "could", "would", "is",
    "are", "to", "for", "of", "now", "please", "up", "with", "about", "help", "all",
    "life", "be", "am", "what's", "what", "how", "there", "here", "just", "now",
}
QUICK_ASK_CASUAL = r"(?:lol|lmao|haha|hah|please|pls|plz|thanks|thank you|thx|ty)"


def is_quick_ask(text):
    """True for one short, conversational, informational lookup or question."""
    t = text.strip().lower().replace("\u2019", "'")
    if not t or len(t) > 240 or len(t.split()) > QUICK_ASK_MAX_WORDS:
        return False
    if _find(HYPE_PATTERNS, t) or _find(LOOP_HINTS, t) or QUICK_ASK_EXCLUDE.search(t):
        return False
    # Paths, file names, URLs, commands and structured formatting.
    if re.search(r"[/\\@\x60{}<>=$]|\w\.\w", t):
        return False
    if len(_NUMBERED.findall(t)) or _find(STOP_PATTERNS, t):
        return False

    # Strip conversational openers, including "Hey, ..." and "quick question: ...".
    opener = re.compile(
        r"^(?:(?:hey|hi|hello|yo|ok|okay|so|um|uh|quick question|just wondering|please|pls|plz)"
        r"(?:\s+(?:grok|sven))?(?:\s*[,!:]\s*|\s+))+"
    )
    t = opener.sub("", t, count=1).strip()
    # Strip trailing punctuation, emoji and casual fillers.
    trailing = re.compile(r"(?:\s+" + QUICK_ASK_CASUAL + r"|[\s?!.\u2600-\u27bf\U0001f300-\U0001faff])+$")
    t = trailing.sub("", t).strip()
    time_safe = re.sub(r"(?<=\d):(?=\d{2}\b)", "", t)
    if QUICK_ASK_MULTI.search(time_safe):
        return False
    verbs, numbered = count_goals(t)
    if len(verbs) > 1 or numbered:
        return False

    t = re.sub(r"^(?:(?:can|could|will|would) (?:you|u)(?: please| pls)?|help me|please)\s+", "", t)
    m = QUICK_ASK_START.match(t)
    if not m:
        return False
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", m.group(1))
    if not any(w not in QUICK_ASK_FILLER for w in words):
        return False
    return True


def diagnose(text, level=None):
    issues = detect(text)
    sc = score(issues)
    ready = is_ready(issues, sc)
    lvl = level or infer_level(text, issues)
    if is_quick_ask(text):
        return {
            "tool": "field_check",
            "version": VERSION,
            "prompt": text.strip(),
            "level": lvl,
            "level_source": "flag" if level else "inferred",
            "mode": "quick_ask",
            "score": 100,
            "threshold": READY_THRESHOLD,
            "status": "ready",
            "note": QUICK_ASK_NOTE,
            "issues": [],
            "checks": [],
            "scoped_template": "",
            "next_steps": ["Send the question as is and check the answer."],
            "help": HELP_FOOTER,
        }
    ordered = [k for k in MODES if k in issues]
    return {
        "tool": "field_check",
        "version": VERSION,
        "prompt": text.strip(),
        "level": lvl,
        "level_source": "flag" if level else "inferred",
        "score": sc,
        "threshold": READY_THRESHOLD,
        "status": "ready" if ready else "needs_tightening",
        "issues": [
            {
                "mode": k,
                "label": MODES[k]["label"],
                "weight": MODES[k]["weight"],
                "blocking": MODES[k]["blocking"],
                "evidence": issues[k],
                "fix": MODES[k]["fix"],
            }
            for k in ordered
        ],
        "checks": [
            {"mode": k, "label": MODES[k]["label"], "ok": k not in issues}
            for k in MODES
        ],
        "scoped_template": scoped_template(text, issues, lvl),
        "next_steps": NEXT_STEPS[lvl],
        "help": HELP_FOOTER,
    }


CHECKLISTS = {
    "newcomer": {
        "title": "01 / NEWCOMERS - YOUR FIRST 15 MINUTES",
        "items": [
            "One artifact per prompt: ask for a single script, doc, test, or workflow.",
            "Name the exact verification check: the command to run or the property to see.",
            "Never ask for vague magic ('make $10k', 'fix everything'); ask for a testable output.",
            "Give the inputs and the output path so the bot does not guess.",
            "Ask for the command output as proof, not a 'done' message.",
            "Add a stop rule: retry limit, and ask before anything is pushed, posted, or sent.",
            "Run: python3 scripts/field_check.py diagnose --prompt \"<your prompt>\" --level newcomer",
        ],
    },
    "avid": {
        "title": "02 / AVID USERS - SCALE WITHOUT NOISE",
        "items": [
            "Save repeatable wins as SKILL.md playbooks with the verification gate written in.",
            "Use event-driven routines (trigger on change) instead of polling spam.",
            "Budget tokens: pipe verbose logs and build output through token-budget-autopilot.",
            "Run executable truth gates (truth-gate-kit) so docs match the live build before shipping.",
            "Keep one artifact per task even in long pipelines; chain verified steps.",
            "Keep secrets in environment variables; never paste tokens into prompts or commits.",
            "Run: python3 scripts/field_check.py diagnose --file workflow.txt --level avid",
        ],
    },
    "stuck": {
        "title": "03 / STUCK OR BURNING TOKENS? 60-SECOND RESET",
        "items": [
            "Stop the current run before sending another message.",
            "Looping or stalling -> narrow the scope to one artifact and add a hard stop rule.",
            "Token burn -> pipe verbose logs through a budget wrapper; ask for summaries and exit codes.",
            "Silent 'done' claims -> require the exit code and the artifact path as proof.",
            "Broken connector -> check authentication first; never improvise workarounds.",
            "Sloppy output -> restate the deliverable and the exact check, then re-run once.",
            "Run: python3 scripts/field_check.py diagnose --file stuck_prompt.txt --level stuck",
        ],
    },
}


def checklist(level):
    c = CHECKLISTS[level]
    return {
        "tool": "field_check",
        "version": VERSION,
        "level": level,
        "title": c["title"],
        "items": list(c["items"]),
        "help": HELP_FOOTER,
    }


# ---------------------------------------------------------------- rendering
def render_diagnose(r):
    out = []
    if r.get("mode") == "quick_ask":
        return "\n".join([
            "GROK BOT FIELD CHECK // diagnose",
            "level: %s (%s)" % (r["level"], r["level_source"]),
            "mode: quick ask",
            "prompt: %s" % _goal_phrase(r["prompt"]),
            "",
            "readiness score: %d/100  (ready threshold %d)" % (r["score"], r["threshold"]),
            "status: %s" % ("READY" if r["status"] == "ready" else "NEEDS TIGHTENING"),
            "",
            r["note"],
            "",
            r["help"],
        ])
    out.append("GROK BOT FIELD CHECK // diagnose")
    out.append("level: %s (%s)" % (r["level"], r["level_source"]))
    out.append("prompt: %s" % _goal_phrase(r["prompt"]))
    out.append("")
    for c in r["checks"]:
        out.append("  [%s] %s" % ("PASS" if c["ok"] else "FAIL", c["label"]))
    out.append("")
    out.append("readiness score: %d/100  (ready threshold %d)" % (r["score"], r["threshold"]))
    out.append("status: %s" % ("READY" if r["status"] == "ready" else "NEEDS TIGHTENING"))
    if r["issues"]:
        out.append("")
        out.append("detected issues:")
        for i in r["issues"]:
            out.append("  - %s (-%d): %s" % (i["label"], i["weight"], "; ".join(i["evidence"])))
            out.append("      fix: %s" % i["fix"])
    out.append("")
    out.append("rewritten scoped template:")
    for line in r["scoped_template"].splitlines():
        out.append("  | " + line)
    out.append("")
    out.append("next steps (%s):" % r["level"])
    for n, s in enumerate(r["next_steps"], 1):
        out.append("  %d. %s" % (n, s))
    out.append("")
    out.append(r["help"])
    return "\n".join(out)


def render_checklist(r):
    out = [r["title"], ""]
    for n, item in enumerate(r["items"], 1):
        out.append("  [ ] %d. %s" % (n, item))
    out.append("")
    out.append(r["help"])
    return "\n".join(out)


# ---------------------------------------------------------------- CLI
def build_parser():
    p = argparse.ArgumentParser(
        prog="field_check.py",
        description="Grok Bot Field Guide: score prompts for scope, deliverable, verification, and stop rules.",
    )
    p.add_argument("--version", action="version", version="field_check " + VERSION)
    sub = p.add_subparsers(dest="command")

    d = sub.add_parser("diagnose", help="score a prompt or workflow")
    src = d.add_mutually_exclusive_group()
    src.add_argument("--prompt", help="prompt text to diagnose")
    src.add_argument("--file", help="file containing the prompt text ('-' for stdin)")
    d.add_argument("--level", choices=LEVELS, help="segment for next steps (default: inferred)")
    d.add_argument("--json", action="store_true", help="structured JSON output")

    c = sub.add_parser("checklist", help="print a segment field checklist")
    c.add_argument("--level", choices=LEVELS, required=True)
    c.add_argument("--json", action="store_true", help="structured JSON output")
    return p


def _read_input(args):
    if args.prompt is not None:
        return args.prompt
    if args.file is not None:
        if args.file == "-":
            return sys.stdin.read()
        with open(args.file, "r", encoding="utf-8") as f:
            return f.read()
    if not sys.stdin.isatty():
        data = sys.stdin.read()
        if data.strip():
            return data
    return None


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    if args.command == "checklist":
        r = checklist(args.level)
        print(json.dumps(r, indent=2) if args.json else render_checklist(r))
        return 0
    try:
        text = _read_input(args)
    except (OSError, UnicodeDecodeError) as exc:
        print("field_check: cannot read input: %s" % exc, file=sys.stderr)
        return 2
    if text is None or not text.strip():
        print("field_check: provide a non-empty --prompt or --file", file=sys.stderr)
        return 2
    r = diagnose(text, args.level)
    print(json.dumps(r, indent=2) if args.json else render_diagnose(r))
    return 0 if r["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
