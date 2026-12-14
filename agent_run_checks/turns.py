"""Optional turn policy for the bridge. No command execution or content logging."""

import json
import posixpath
import re
import shlex

from .core import ALIASES, Verdict, completed, parse_call, fingerprint
from .wire import Rejected

_HAN = re.compile(r"[\u3400-\u9fff]")
# Deliberately match a complete, short conversational turn. A longer instruction
# containing one of these questions is still an ordinary work request.
_FOLLOWUP = re.compile(
    r"(?:现在|目前|刚才)?(?:"
    r"(?:请|麻烦)?(?:你)?(?:会|能|可以|请)?(?:用|说|讲)(?:中文|汉语)(?:说|回答|回复|解释)?(?:吗|么)?(?:你)?"
    r"|(?:这个)?(?:问题|任务|事情|工作)?(?:解决|修好|做完|完成|搞定|处理好)了?(?:吗|么|没有|没)"
    r"|(?:有(?:什么)?进展|进度怎么样|进展如何|结果(?:呢|怎么样)|结论(?:呢|是什么|是啥))"
    r"(?:了|吗|呢)?|说人话)"
)
_LITERAL = re.compile(
    r"翻译|译成|逐字|原文|照抄|转录|重复(?:输出|打印|朗读|.{0,8}次)|歌词|"
    r"英文|英语|[用以][\u3400-\u9fff]{1,4}语(?:写|说|回答|回复)|"
    r"\b(?:translate|literal|repeat|verbatim|reproduce|in english|csv|json|xml|yaml)\b", re.I
)
_DRAFT = re.compile(
    r"\b(?:let me (?:reconsider|check|think|try|see|look|run|first|just|verify|rethink)"
    r"|the user (?:asked|wants|is asking)|i (?:need|have) to (?:check|decide|figure|reconsider))\b",
    re.I,
)
_DENIED = re.compile(
    r"^(?:error\s*[:：]\s*)?(?:permission denied|access denied|not permitted|not allowed|"
    r"tool (?:is )?(?:disabled|not allowed)|权限不足|预设不允许|工具未开放|禁止使用)", re.I
)
_CONTROL = {"stop", "restart", "quiesce", "shutdown", "uninstall", "upgrade", "update"}
_MANAGERS = {"systemctl", "launchctl", "pm2", "service", "killall", "pkill"}


def plain_turn(body):
    """Return ordinary latest prose, or an empty string for ambiguous requests."""
    if body.get("response_format") or body.get("grammar"):
        return ""
    if body.get("tool_choice") not in (None, "auto", "none"):
        return ""
    msg = next((m for m in reversed(body["messages"]) if m.get("role") == "user"), {})
    value = msg.get("content", "")
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict) and value[0].get("type") == "text":
        value = value[0].get("text", "")
    if not isinstance(value, str) or _LITERAL.search(value):
        return ""
    return value.strip()


def prepare_turn(body):
    """Narrow tools on a clear follow-up. Keep the conversation and all budgets intact."""
    prompt = plain_turn(body)
    turns = body["messages"]
    if not prompt or turns[-1].get("role") != "user":
        return False
    norm = re.sub(r"[\s，。！？,.?!]+", "", prompt) if len(prompt) <= 80 else ""
    history = any(m.get("role") in ("assistant", "tool") for m in turns[:-1])
    if not history or not _FOLLOWUP.fullmatch(norm):
        return False
    body.pop("tools", None)
    body.pop("tool_choice", None)
    body.pop("parallel_tool_calls", None)
    turns.append({
        "role": "user",
        "content": "请直接用中文说明已有结果、证据和还没确认的部分。这一轮不用执行操作。",
    })
    return True


def _segments(cmd):
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    words = []
    for word in lex:
        if re.fullmatch(r"[;&|()]+", word):
            if words:
                yield words
            words = []
        else:
            words.append(word)
    if words:
        yield words


def controls_service(cmd, protected, depth=0):
    """Recognise common, literal lifecycle commands. Host permissions remain mandatory."""
    if not isinstance(cmd, str) or not protected or depth > 3:
        return False
    try:
        for words in _segments(cmd):
            i = 0
            while i < len(words) and (
                words[i] in ("sudo", "env", "command", "exec", "time", "nohup", "then", "do", "if")
                or re.match(r"^[A-Za-z_]\w*=", words[i])
            ):
                i += 1
            if i == len(words):
                continue
            name = posixpath.basename(words[i])
            args = words[i+1:]
            if name in ("sh", "zsh", "bash", "dash") and len(args) > 1:
                if re.fullmatch(r"-[a-z]*c[a-z]*", args[0]) and controls_service(
                    args[1], protected, depth + 1
                ):
                    return True
            rest = [w for w in args if not w.startswith("-")]
            if name in protected and rest:
                if rest[0] in ("server", "gateway"):
                    rest = rest[1:]
                if rest and rest[0] in _CONTROL:
                    return True
            if name in _MANAGERS and (
                name in {"pkill", "killall"}
                or set(rest) & (_CONTROL | {"kill", "unload", "bootout", "disable", "kickstart"})
            ):
                if any(posixpath.basename(w).removesuffix(".service") in protected for w in rest):
                    return True
    except ValueError:
        return False
    return False


def check_actions(body, calls, protected, aliases=None, guard_turns=False):
    """Additional checks after the complete batch has passed core validation."""
    if not calls:
        return Verdict()
    msgs = body["messages"]
    start = next((i for i in reversed(range(len(msgs))) if msgs[i].get("role") == "user"), 0)
    refused = set()
    if guard_turns:
        for _, name, params, result in completed(msgs[start:]):
            if isinstance(result, str) and _DENIED.search(result.strip()):
                refused.add(fingerprint([name, params]))
    kinds = ALIASES if aliases is None else aliases
    for call in calls:
        name, params = parse_call(call)
        if kinds.get(name) == "shell" or name == "shell":
            if controls_service(params.get("command", params.get("cmd")), protected):
                return Verdict("host_lifecycle", name)
        if fingerprint([name, params]) in refused:
            return Verdict("permission_denied", name)
    return Verdict()


def english_draft(text):
    """Detect leaked planning, not an occasional English term or a code fragment."""
    if not isinstance(text, str):
        return False
    first = text[:640].lstrip()
    if not re.match("[A-Za-z]", first) or _HAN.search(first):
        return False
    if re.search(r"[\x60{}]|(?:^|\n)\s*(?:#|>|[|]|~~~|[-*] )", first):
        return False
    return len(first) >= 64 and len(_DRAFT.findall(first)) >= 2


def wants_chinese(body):
    return bool(_HAN.search(plain_turn(body)))


def checked_intro(lines):
    """Hold only an ambiguous ASCII opening, never a reasoning or tool frame."""
    lines = iter(lines)
    staged, text, size = [], "", 0
    for line in lines:
        if not line.startswith(b"data:"):
            if staged:
                staged.append(line)
                size += len(line)
                if size >= 65536:
                    break
            else:
                yield line
            continue
        raw = line[5:].strip()
        if not raw or raw == b"[DONE]":
            staged.append(line)
            break
        obj = json.loads(raw)
        choices = obj.get("choices") or []
        choice = choices[0] if choices else {}
        d = choice.get("delta") or {}
        staged.append(line)
        size += len(line)
        # Forward reasoning right away, then inspect the first visible prose.
        # Once a frame is sent, the bridge will not retry a rejected opening.
        if (not text and not d.get("content") and "reasoning_content" in d
                and not d.get("tool_calls") and not choice.get("finish_reason")):
            yield from staged
            staged, size = [], 0
            continue
        # Flush promptly for structured or tool events.
        if set(d) - {"content", "role"} or not choices or obj.get("error"):
            break
        piece = d.get("content") or ""
        if not isinstance(piece, str):
            break
        text += piece[:640]
        if english_draft(text):
            raise Rejected(Verdict("visible_draft"))
        stripped = text.lstrip()
        if (choice.get("finish_reason") or len(text) >= 640 or size >= 65536
                or (stripped and not re.match("[A-Za-z]", stripped)) or _HAN.search(text)
                or (len(text) >= 80 and not _DRAFT.search(text))):
            break
    yield from staged
    yield from lines
