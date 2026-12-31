"""Bounded plain-text gestures on synthetic offline visits only."""

import hashlib
import re
import unicodedata

from ..llm.metering import MeteringSink

MAX_CHARS = 1000
# No credential or contact data in the edit channel, including an attempted
# paste from a prompt. This is a backstop, not a personal-data classifier.
_PRIVATE = re.compile(
    r"\S+@\S+|(?:\d[ ().+-]*){7,}|(?:password|passcode|secret|api[ _-]?key|token)\s*[:=]",
    re.I,
)


class EditingSink(MeteringSink):
    """Account for all attempts without archiving raw outputs, even malformed JSON."""

    def finish_call(self, call_id, status, text=None, error=None):
        super().finish_call(call_id, status, error=error)


def validate_edit(decision, control):
    operation, text = decision.get("operation"), decision.get("text")
    if (
        control.get("action") != "edit"
        or decision.get("choice") != 0
        or operation not in ("replace", "append", "clear")
        or not isinstance(text, str)
        or len(text) > MAX_CHARS
        or (text != "" if operation == "clear" else not text.strip())
        or any(unicodedata.category(c) in {"Cc", "Cs", "Zl", "Zp"} and c != "\n" for c in text)
        or ("\n" in text and not control.get("multiline"))
        or _PRIVATE.search(unicodedata.normalize("NFKC", text))
    ):
        raise ValueError("Invalid plain text edit")


def fingerprint(value):
    return dict(length=len(value), sha256=hashlib.sha256(value.encode("utf-8")).hexdigest())


def observed_fields(frame):
    """Private evidence only. A number is scoped to one browser document."""
    return [
        dict(id=i, field=item["edit"]["key"], value=fingerprint(item["edit"]["value"]))
        for i, item in enumerate(frame["items"], 1) if "edit" in item
    ]


def field_changes(previous, current):
    """Correlate only the exact same element. Never align by label or position."""
    before = {f["field"]: f["value"] for f in previous.get("fields", ())}
    if previous.get("edit", {}).get("after") is not None:
        # Compare with the confirmed value, so a delayed reset remains visible.
        before[previous["edit"]["field"]] = previous["edit"]["after"]
    return [
        dict(id=f["id"], field=f["field"], before=before[f["field"]], after=f["value"])
        for f in current.get("fields", ())
        if f["field"] in before and before[f["field"]] != f["value"]
    ]


def planned_edit(decision, item):
    """Return an archival record and a transient value for the native setter."""
    validate_edit(decision, item["view"])
    field = item["edit"]
    before = field["value"]
    append = decision["operation"] == "append"
    prefix = before if append else ""
    text = decision["text"]
    requested = prefix + text
    applied = requested
    if field["limit"] >= 0:
        # HTML maxlength counts UTF-16 code units. Never cut a surrogate pair
        # or shorten existing over-limit content during an append.
        room = max(0, field["limit"] * 2 - len(prefix.encode("utf-16-le")))
        inserted = text.encode("utf-16-le")[:room].decode("utf-16-le", "ignore")
        # A proposal that cannot fit must not silently erase existing text.
        applied = before if text and not inserted.strip() else prefix + inserted
    record = dict(
        field=field["key"], operation=decision["operation"], status="planned",
        before=fingerprint(before), proposed=fingerprint(text), requested=fingerprint(requested),
        candidate=fingerprint(applied), truncated=applied != requested, after=None,
    )
    # An innocuous suffix can complete a contact detail across two actions.
    if len(applied) > 8192 or _PRIVATE.search(unicodedata.normalize("NFKC", applied)):
        return record, None
    return record, applied


def edit_result(record, status, final):
    """A different value alone cannot confirm that the visitor's text was kept."""
    after = fingerprint(final) if final is not None else None
    record["after"] = after
    if status == "stale":
        result = "stale_target"
    elif after is None:
        status, result = "unconfirmed", "edit_unconfirmed"
    elif status == "cancelled":
        result = "edit_rejected"
    elif after == record["before"]:
        if record["candidate"] == after:
            status, result = "unchanged", "edit_unchanged"
        else:
            status, result = "reverted", "edit_rejected"
    elif after != record["candidate"]:
        status, result = "rewritten", "edit_rewritten"
    else:
        status = "truncated" if record["truncated"] else "applied"
        result = "cleared" if record["operation"] == "clear" else "edited"
    record["status"] = status
    return result


# Hidden attributes can veto an edit. They can never supply a model-visible label.
ELIGIBLE = r"""(el, label) => {
 const type=el.getAttribute('type');
 const role=el.getAttribute('role');
 if(!(el.localName==='textarea' || (el.localName==='input' && (type===null || /^text$/i.test(type)))) ||
    (role!==null && role!=='textbox') || !label ||
    el.closest('[inert],[hidden],[aria-hidden=true],[aria-disabled=true],[aria-readonly=true],'+
               '[contenteditable],button,a[href],[role=button],[role=link]') ||
    el.matches(':disabled,:read-only,[list],[pattern],[multiple],[autofill]') ||
    !['','off'].includes(el.autocomplete) || (el.hasAttribute('autocomplete') && !/^off$/i.test(el.getAttribute('autocomplete'))) ||
    !['','text'].includes(el.inputMode) || (el.hasAttribute('inputmode') && !/^text$/i.test(el.getAttribute('inputmode'))) ||
    el.value.length>8192 || /[\uD800-\uDFFF]/u.test(el.value)) return false;
 const css=getComputedStyle(el);
 if(css.webkitTextSecurity!=='none' || css.webkitTextFillColor==='rgba(0, 0, 0, 0)' ||
    css.color==='rgba(0, 0, 0, 0)' || parseFloat(css.fontSize)<5 || css.pointerEvents==='none') return false;
 const hints=[label, el.id, el.name, el.placeholder, el.title, el.getAttribute('aria-label'),
   ...Array.from(el.labels || [],l=>l.textContent),
   ...(el.getAttribute('aria-labelledby')||'').split(/\s+/).filter(Boolean).map(k=>document.getElementById(k)?.textContent)
 ].join(' ').normalize('NFKC').replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase();
 const privateField=/pass(?:word|code|phrase)|security.?code|verif(?:y|ication).?code|one.?time|e.?mail|phone|mobile|contact|address|postal|zip.?code|card|credit|debit|payment|billing|account|iban|routing|signature|secret|token|api.?key|username|user.?id|login|birth|passport|national.?id|social.?security|(?:^|[^a-z])(?:pin|otp|mfa|2fa|cvv|cvc|pan|cc|tel|sms|ssn|name|pwd|fax)(?:[^a-z]|$)|验证码|校验码|口令|密码|密钥|住址|地址|邮编|邮箱|邮件|电邮|联系|手机|电话|姓名|卡号|付款|支付|银行卡|信用卡|证件|身份|账号|账户|парол|почт|телефон|мобил|адрес|номер карт|оплат|имя|фамил|код подтверждения/iu;
 return !privateField.test(hints) && !/\S+@\S+|(?:\d[ ().+-]*){7,}/.test(el.value);
}"""

# Execute synchronously on a pinned node. Focus and beforeinput may run arbitrary
# page handlers, so repeat the same discovery checks immediately before writing.
WRITE = r"""([registry,selector,wanted,value,operation]) => {
 const discover = __DISCOVER__;
 const node=document.querySelectorAll(selector)[wanted.index];
 const same=()=>{
   const all=Array.from(document.querySelectorAll(selector));
   if(!node || !node.isConnected || all[wanted.index]!==node) return false;
   const item=discover(all,registry).items.find(it=>it.index===wanted.index);
   return item && item.view.label===wanted.view.label &&
          item.edit?.key===wanted.edit.key && item.edit.value===wanted.edit.value &&
          item.edit.limit===wanted.edit.limit && item.edit.name===wanted.edit.name &&
          item.edit.id===wanted.edit.id;
 };
 if(!same()) return 'stale';
 if(value===node.value) return 'unchanged';
 node.focus({preventScroll:true});
 if(window.__alienVisitEffect) return 'cancelled';
 if(!same() || document.activeElement!==node) return 'stale';
 const append=operation==='append', clear=operation==='clear';
 node.setSelectionRange(append ? node.value.length : 0,node.value.length);
 const args={bubbles:true,composed:true,inputType:clear?'deleteContentBackward':'insertText',
             data:clear?null:append?value.slice(node.value.length):value};
 if(!node.dispatchEvent(new InputEvent('beforeinput',{...args,cancelable:true})) ||
    window.__alienVisitEffect) return 'cancelled';
 if(!same() || document.activeElement!==node) return 'stale';
 const proto=node.localName==='textarea'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
 Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);
 node.dispatchEvent(new InputEvent('input',args));
 return 'written';
}"""
