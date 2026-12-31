"""A clean, constrained viewing context for each visit. No personal browser state."""
from __future__ import annotations

from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

from ..driver.playwright_driver import PlaywrightDriver

_PREVIEW = "https://preview.invalid/"
_SELECTOR = ('a[href],button,summary,select,input[type=checkbox],input[type=radio],'
             'input[type=search],input[type=submit],input[type=image],[role=button],[role=tab],[role=checkbox],[role=radio],'
             '[role=switch],[role=option],[role=searchbox]')
# The executor retains opaque DOM positions and destinations. Only the visible
# labels, states and per-frame numbers below cross the model boundary.
_DISCOVER = r"""els => {
 const dialog = document.querySelector('dialog[open], [role=dialog][aria-modal=true]');
 const visible = e => e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true});
 const active = dialog && visible(dialog) ? dialog : null;
 const items = [];
 const inside = e => !active || active.contains(e);
 const excluded = e => e.closest('[hidden],[inert],[aria-hidden=true],[aria-disabled=true]');
 const point = e => {
   if(!visible(e) || !inside(e)) return null;
   const r=e.getBoundingClientRect(), left=Math.max(0,r.left), right=Math.min(innerWidth,r.right),
         top=Math.max(0,r.top), bottom=Math.min(innerHeight,r.bottom);
   if(right-left<5 || bottom-top<5) return null;
   const x=(left+right)/2, y=(top+bottom)/2, hit=document.elementFromPoint(x,y);
   if(!e.contains(hit)) return null;
   return {x,y};
 };
 // Read only painted text on the chosen label. Avoid hidden input attributes,
 // hidden siblings, alternative labels and clipped instructions.
 const labelName = label => {
   const walker=document.createTreeWalker(label,NodeFilter.SHOW_TEXT), words=[];
   for(let t=walker.nextNode();t;t=walker.nextNode()){
     const host=t.parentElement;
     if(!t.data.trim() || host.closest('select,textarea') || excluded(host) || !visible(host)) continue;
     const style=getComputedStyle(host);
     if(style.color==='rgba(0, 0, 0, 0)' || style.webkitTextFillColor==='rgba(0, 0, 0, 0)') continue;
     const range=document.createRange();
     range.selectNodeContents(t);
     const rects=Array.from(range.getClientRects());
     if(rects.length && rects.every(r=>r.width>=1 && r.height>=5 && r.left>=0 && r.top>=0 &&
          r.right<=innerWidth && r.bottom<=innerHeight &&
          host.contains(document.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2)))) words.push(t.data);
   }
   return words.join(' ').trim();
 };
 const interactive='a[href],button,select,textarea,input,label,[contenteditable],[role=button],[role=link],[role=switch],[role=radio],[role=checkbox]';
 const labelPoint = el => {
   if(!el.matches('input[type=checkbox],input[type=radio]') || excluded(el) ||
      el.closest('a[href],button,[role=button],[role=link]')) return null;
   const eligible=[];
   for(const label of el.labels||[]){
     if(label.control!==el || excluded(label) || label.closest('a[href],button,[role=button],[role=link]')) continue;
     if(label.matches('[role],[contenteditable]') ||
        Array.from(label.querySelectorAll(interactive)).some(e=>e!==el)) continue;
     const p=point(label);
     if(!p) continue;
     const name=labelName(label);
     if(!name) continue;
     // Keep the relationship private. A changed binding invalidates this frame.
     const binding={type:el.type, name:el.name, label:Array.prototype.indexOf.call(document.getElementsByTagName('label'),label)};
     eligible.push({...p,name,binding});
   }
   return eligible.length===1 ? eligible[0] : null;
 };
 els.forEach((el,index) => {
   if (!inside(el) || el.matches(':disabled,[aria-disabled=true],:read-only:is(input[type=search])') ||
       el.closest('[inert]')) return;
   const candidate=point(el) || labelPoint(el);
   if(!candidate) return;
   const {x,y}=candidate;
   const tag=el.localName, declared=el.getAttribute('role');
   // Only forward recognized semantics. Invalid ARIA strings can carry arbitrary hints.
   const role=['button','link','tab','checkbox','radio','switch','option','searchbox','combobox',
               'menuitem','menuitemcheckbox','menuitemradio','treeitem','listbox'].includes(declared)
              ? declared : (tag==='input'?el.type:tag);
   const compact = s => (s||'').replace(/\s+/g,' ').trim().slice(0,180);
   // A sighted first-time visitor has no access to invisible descriptions or
   // tooltips that have not been displayed. Retain operable unnamed icons.
   const own=tag==='input' && el.type==='submit' ? el.value :
      tag==='input'||tag==='select'?'':labelName(el);
   const wrapper=el.labels && Array.from(el.labels).find(l=>inside(l)&&!excluded(l)&&visible(l));
   const label=compact(candidate.name || own || (wrapper && labelName(wrapper)) ||
      (el.matches(':placeholder-shown')?el.placeholder:''));
   const view={label,role};
   const item={view,index,x,y,tag,href:el.closest('a[href]')?.href||'', options:[]};
   if(candidate.binding) item.binding=candidate.binding;
   if(tag==='select'){
     view.selected=compact(el.selectedOptions[0]?.label);
     for(const o of el.options){
       if(!o.hidden && !o.closest('[hidden]') && !o.matches(':disabled') &&
          getComputedStyle(o).display!=='none') item.options.push({index:o.index,label:compact(o.label)});
     }
   }
   for(const k of ['pressed','checked','expanded','selected','current']){
     const v=el.getAttribute('aria-'+k);
     if(v==='true' || v==='false' || (v==='mixed' && ['pressed','checked'].includes(k)) ||
        (k==='current' && ['page','step','location','date','time'].includes(v))) view[k]=v;
   }
   if(tag==='summary') view.expanded=el.parentElement.open;
   if(tag==='input' && ['checkbox','radio'].includes(el.type)) view.checked=el.checked;
   item.search=tag==='input' && (el.type==='search' || (el.type==='text' && role==='searchbox'));
   item.transfer=el.hasAttribute('download');
   item.submit=!!el.form && ['submit','image'].includes(el.type);
   item.newtab=el.target && el.target!=='_self' || false;
   items.push(item);
 });
 const root=active && active.scrollHeight>active.clientHeight+1 ? active : document.scrollingElement;
 return {items, scroll:{up:root.scrollTop>1,down:root.scrollTop+root.clientHeight<root.scrollHeight-1,
        modal:!!active, top:Math.round(root.scrollTop), dialog:root===active}};
}"""
_GUARDS = r"""() => {
 let event = '';
 const note = kind => { if(!event) event = kind; };
 // A page can open a window or print on its own before a visitor acts.
 Object.defineProperty(window, '__alienVisitBegin', {value:()=>{event=''}});
 Object.defineProperty(window, '__alienVisitEffect', {get:()=>event});
 window.open = () => {note('external_intent'); return null;};
 window.print = () => note('transfer_intent');
 const block = (e,kind) => {e.preventDefault(); e.stopImmediatePropagation(); note(kind)};
 addEventListener('submit',e=>block(e,'submit_intent'),true);
 HTMLFormElement.prototype.submit = () => note('submit_intent');
 for(const kind of ['copy','cut']) addEventListener(kind,e=>block(e,'transfer_intent'),true);
 const exec = Document.prototype.execCommand;
 if(exec) Document.prototype.execCommand=function(command,...args){
   if(['copy','cut'].includes(String(command).toLowerCase())){
     note('transfer_intent');
     return false;
   }
   return exec.call(this,command,...args);
 };
 addEventListener('click',e=>{
   const a=e.target.closest?.('a[href]');
   if(!a) return;
   if(a.hasAttribute('download') || /^(blob|data):/.test(a.protocol)) block(e,'transfer_intent');
   else if(a.origin!==location.origin || (a.target && a.target!=='_self')) block(e,'external_intent');
 },true);
 if(navigator.clipboard) {
   for(const method of ['write','writeText'])
     navigator.clipboard[method]=async()=>{note('transfer_intent')};
 }
}"""


def origin(url):
    p = urlsplit(url)
    return (p.scheme, p.hostname, p.port or (443 if p.scheme == "https" else 80))


class VisitBrowser(PlaywrightDriver):
    """Lightweight separate lifecycle so ordinary QA keeps its existing policy."""

    def __init__(self, spec, profile, document):
        super().__init__(browser=spec["browser"], viewport={k:profile[k] for k in ("width", "height")})
        self.document = document
        self.entry = _PREVIEW if document is not None else spec["target"]
        self.fragment = spec["fragment"]
        self.terms = [v.strip() for v in profile["terms"].splitlines() if v.strip()]
        self.pending = None
        self._label_nodes = None
        self.blocked = 0
        self.effect = ""

    def _route(self, route):
        req = route.request
        if req.method == "GET" and req.resource_type in ("document", "script", "stylesheet", "image", "font"):
            if self.document is not None:
                if req.url.split("#")[0] == _PREVIEW and req.resource_type == "document":
                    return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=self.document)
            elif origin(req.url) == origin(self.entry) and req.redirected_from is None:
                # Fetch one hop so an HTTP redirect cannot bypass origin filtering.
                response = route.fetch(max_redirects=0, timeout=10000)
                if not 300 <= response.status < 400:
                    return route.fulfill(response=response)
        self.blocked += 1
        if req.is_navigation_request() and req.frame == self._page.main_frame:
            self.effect = "navigation_blocked"
        return route.abort()

    def __enter__(self):
        try:
            self._pw = sync_playwright().start()
            self._browser = self._launch_browser()
            self._context = self._browser.new_context(
                viewport=self._viewport, accept_downloads=False, permissions=[],
                service_workers="block", offline=self.document is not None)
            self._context.route("**/*", self._route)
            self._context.route_web_socket("**/*", lambda ws: ws.close())
            self._context.add_init_script("(" + _GUARDS + ")()")
            self._page = self._context.new_page()
            self._page.set_default_timeout(4000)
            self._page.on("download", lambda _: setattr(self, "effect", "transfer_intent"))
            self._page.on("dialog", lambda d: d.dismiss())
            response = self._page.goto(self.entry + ("#" + self.fragment if self.fragment else ""),
                                       wait_until="domcontentloaded", timeout=15000)
            if response is None or not response.ok:
                raise ValueError("Target unavailable")
            return self
        except BaseException:
            self.close()
            raise

    def __exit__(self, *args):
        self.close()

    def _scan(self):
        if origin(self._page.url) != origin(self.entry):
            raise ValueError("Visit left its permitted origin")
        return self._page.locator(_SELECTOR).evaluate_all(_DISCOVER)

    def observe(self):
        page = self._page
        page.wait_for_timeout(200)
        frame = self._scan()
        if len(frame["items"]) > 120:
            raise ValueError("Too many visible controls")
        public = dict(scroll=frame["scroll"], controls=[])
        for i, item in enumerate(frame["items"], 1):
            view = dict(item["view"], id=i)
            if item["search"] and self.terms:
                view["terms"] = self.terms
            if item["tag"] == "select":
                view["action"] = "open"
                if self.pending == item:
                    if len(item["options"]) > 150:
                        raise ValueError("Too many options")
                    view["options"] = [o["label"] for o in item["options"]]
            public["controls"].append(view)
        # Keep DOM references in the executor only. Replacing an option with an
        # identical-looking element must invalidate even an otherwise equal frame.
        if self._label_nodes is not None:
            self._label_nodes.dispose()
            self._label_nodes = None
        proxies = [[item["index"], item["binding"]["label"]]
                   for item in frame["items"] if "binding" in item]
        if proxies:
            self._label_nodes = page.evaluate_handle("""([selector,pairs]) => {
                const controls=document.querySelectorAll(selector), labels=document.getElementsByTagName('label');
                return pairs.map(([i,j])=>[controls[i],labels[j]]);
            }""", [_SELECTOR, proxies])
        png = page.screenshot(animations="disabled", timeout=4000)
        return public, png, frame

    def act(self, decision, frame):
        if self._scan() != frame:
            return "stale_target"
        page = self._page
        # Never attribute an unsolicited, earlier event to the next selection.
        page.evaluate("window.__alienVisitBegin()")
        self.effect = ""
        action = decision["action"]
        pending, self.pending = self.pending, None
        if action in ("up", "down"):
            scroll = frame["scroll"]
            if not scroll[action]:
                return "invalid_target"
            page.evaluate("""([modal,sign])=>{
              const root=modal?document.querySelector('dialog[open],[role=dialog][aria-modal=true]'):document.scrollingElement;
              root.scrollTop+=sign*root.clientHeight*.76;
            }""", [scroll["dialog"], 1 if action == "down" else -1])
            return "scrolled"
        i, choice = decision["id"] - 1, decision["choice"] - 1
        if not 0 <= i < len(frame["items"]):
            return "invalid_target"
        item = frame["items"][i]
        control = page.locator(_SELECTOR).nth(item["index"])
        if item["transfer"]:
            return "transfer_intent"
        if item["submit"]:
            return "submit_intent"
        if item["href"] and (item["newtab"] or origin(item["href"]) != origin(self.entry)):
            return "external_intent"
        if action == "open" and item["tag"] == "select":
            self.pending = item
            return "options_shown"
        if action == "select" and pending == item and 0 <= choice < len(item["options"]):
            control.select_option(index=item["options"][choice]["index"])
        elif action == "search" and item["search"] and 0 <= choice < len(self.terms):
            control.fill(self.terms[choice])
        elif action == "click" and item["tag"] != "select":
            if "binding" in item:
                if self._label_nodes is None or not self._label_nodes.evaluate("""(pairs,args)=>{
                    const [selector,i,j,x,y]=args;
                    const el=document.querySelectorAll(selector)[i];
                    const label=document.getElementsByTagName('label')[j];
                    return !!el && !!label && label.control===el && label.contains(document.elementFromPoint(x,y))
                        && pairs.some(([input,hit])=>input===el && hit===label);
                }""", [_SELECTOR, item["index"], item["binding"]["label"], item["x"], item["y"]]):
                    return "stale_target"
            page.mouse.click(item["x"], item["y"])
        else:
            return "invalid_target"
        page.wait_for_timeout(100)
        observed = page.evaluate("window.__alienVisitEffect")
        if observed in {"external_intent", "transfer_intent", "submit_intent"}:
            return observed
        return self.effect or {"click":"clicked", "search":"filled", "select":"selected"}[action]
