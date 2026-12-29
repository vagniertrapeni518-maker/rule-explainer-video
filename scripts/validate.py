"""分镜 JSON 校验。返回 (错误列表, 提醒列表)。"""
import math, re
from timeline import expand

OPS = {"highlight","signal","tag","hold","release","move","carry","pick","drop","throw","handoff","timer","count","done","repeat","parallel","perform"}
ROLES = {"container","tool","item","obstacle","marker"}
KINDS = {"start","source","target","finish","area","point"}
COLORS = ("red","orange","yellow","green","teal","blue","purple","pink")
ZSHAPES = ("circle","rect","ring","line")
ANCHORS = ("center","center_x","center_y","free")
QUEUES = ("left","right","up","down")
FORMS = ("cluster","row","column")
ARRANGE = ("scatter","hline","vline")
PATHS = ("straight","slalom","around")
STYLES = ("bounce","jump","wave","shake","pull")
LAYOUTS = ("h","v","horizontal","vertical","landscape","portrait","横屏","竖屏","both","all","全部")
VOICES = ("female","male","lively","none","system")
TTS = ("online","local")
PH = {"$cur","$next"}
RESERVED = PH | {"home","all","__proto__","constructor","prototype"}
MAX_REPEAT, MAX_STEP_ACTS, MAX_ACTS, MAX_DEPTH = 30, 240, 600, 3

def is_num(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def is_int(x): return isinstance(x,int) and not isinstance(x,bool)

def show(v):
    r = repr(v)
    return r if len(r) <= 40 else r[:37] + "…"

def validate(s):
    try:
        E, W = _validate(s)
    except Exception as e:  # 兜底：任何意外都按校验失败处理
        E, W = [f"分镜结构有问题，无法检查（{type(e).__name__}: {e}）。请对照 assets/sample.json 检查各字段"], []
    return E[:40] + ([f"还有 {len(E)-40} 处问题，先改完上面这些"] if len(E) > 40 else []), W


def _validate(s):
    E, W = [], []
    if not isinstance(s, dict): return ["JSON 顶层必须是对象 {...}"], W

    def obj(parent, k, where, req=False):
        v = parent.get(k)
        if v is None:
            if req: E.append(f"缺少 {where}，请写成对象 {{...}}")
            return {}
        if not isinstance(v, dict): E.append(f"{where} 必须是对象 {{...}}，现在是 {show(v)}"); return {}
        return v
    def lst(parent, k, where, req=False, mx=200):
        v = parent.get(k)
        if v is None:
            if req: E.append(f"缺少 {where}")
            return []
        if not isinstance(v, list): E.append(f"{where} 必须是数组 [...]，现在是 {show(v)}"); return []
        if req and not v: E.append(f"{where} 为空，至少写一项")
        if len(v) > mx: E.append(f"{where} 最多 {mx} 项，现在有 {len(v)} 项，请精简"); return v[:mx]
        return v
    def txt(parent, k, where, req=False, mx=300):
        v = parent.get(k)
        if v is None or (isinstance(v,str) and not v.strip()):
            if req: E.append(f"缺少 {where}")
            return ""
        if not isinstance(v, str): E.append(f"{where} 必须是字符串（加英文双引号），现在是 {show(v)}"); return ""
        if len(v) > mx: E.append(f"{where} 太长，最多 {mx} 个字，请缩短")
        return v
    def num(parent, k, where, lo, hi, integer=False, hint=""):
        if parent.get(k) is None: return None
        v = parent.get(k)
        ok = is_int(v) if integer else is_num(v)
        if not ok or not lo <= v <= hi:
            E.append(f"{where} 要是 {lo}–{hi} 之间的{'整数' if integer else '数字'}，现在是 {show(v)}{hint}"); return None
        return v
    def enum(parent, k, where, opts):
        v = parent.get(k)
        if v is None: return None
        if not isinstance(v,str) or v not in opts:
            E.append(f"{where} 只能是 {' / '.join(opts)}，现在是 {show(v)}"); return None
        return v
    def boolean(parent, k, where):
        v = parent.get(k)
        if v is not None and not isinstance(v, bool): E.append(f"{where} 只能是 true 或 false，现在是 {show(v)}")
    def color_ok(c): return isinstance(c,str) and (c in COLORS or re.fullmatch(r"#[0-9a-fA-F]{6}", c))
    def color(parent, k, where):
        c = parent.get(k)
        if c is not None and not color_ok(c): E.append(f"{where} 只能用 {' / '.join(COLORS)}，现在是 {show(c)}")

    # ---- meta
    m = obj(s, "meta", "meta", True)
    txt(m, "title", "meta.title（项目名）", True, 40)
    txt(m, "intro", "meta.intro（片头旁白）", True, 120)
    if is_int(m.get("code")): E.append(f"meta.code 要写成字符串，例如 \"{m['code']}\"")
    else: txt(m, "code", "meta.code", mx=20)
    txt(m, "players", "meta.players（参赛人数原文，例如“每队8人”）", mx=40)
    tot_p = num(m, "total", "meta.total（总人数）", 0, 1000, True)
    fem = num(m, "female", "meta.female（女生人数）", 0, 1000, True)
    if tot_p and fem and fem > tot_p: E.append("meta.female 不能大于 meta.total")
    color(m, "theme", "meta.theme")

    rules = lst(s, "rules", "rules", mx=30)
    for i,r in enumerate(rules):
        if not isinstance(r,str) or not r.strip(): E.append(f"rules 第{i+1}条必须是非空字符串"); break
        if len(r) > 300: E.append(f"rules 第{i+1}条太长，请拆短")

    # ---- source
    src = obj(s, "source", "source")
    img = txt(src, "image", "source.image", mx=400)
    if img and ".." in re.split(r"[\\/]", img): E.append("source.image 不能包含 ..，请把图片复制到项目文件夹并只写文件名")
    box = src.get("photo_box")
    if box is not None and box is not False:
        if not isinstance(box,list) or len(box) != 4 or not all(is_num(x) for x in box):
            E.append(f"source.photo_box 要写成 [左, 上, 右, 下] 四个数字，没有照片写 null；现在是 {show(box)}")
        else:
            l,t,r,b = box
            if any(x < 0 or x > 1 for x in box): E.append(f"source.photo_box 的四个数都要用 0–1 的小数（占图片宽高的比例），现在是 {show(box)}")
            elif l >= r: E.append(f"source.photo_box 左右颠倒或宽度为 0：左边 {l} 必须小于右边 {r}，请交换第 1、3 个数")
            elif t >= b: E.append(f"source.photo_box 上下颠倒或高度为 0：上边 {t} 必须小于下边 {b}，请交换第 2、4 个数")
            elif r-l < 0.03 or b-t < 0.03: E.append("source.photo_box 太小，请重新框出照片；没有照片写 null")

    # ---- output
    o_ = obj(s, "output", "output")
    lay = o_.get("layouts")
    if lay is not None:
        L_ = [lay] if isinstance(lay,str) else lay
        if not isinstance(L_,list) or not L_ or not all(isinstance(x,str) and x in LAYOUTS for x in L_):
            E.append(f"output.layouts 只能写 [\"h\",\"v\"]、[\"h\"] 或 [\"v\"]，现在是 {show(lay)}")
    for k in ("ratio","aspect","aspect_ratio","比例"):
        if k in o_ and o_[k] not in ("16:9","9:16"):
            E.append(f"output.{k} 的比例 {show(o_[k])} 不支持，只支持 16:9 和 9:16。建议删掉这个字段，改用 output.layouts（h 横屏、v 竖屏）")
    boolean(o_, "music", "output.music")
    num(o_, "music_volume", "output.music_volume", 0, 0.5, hint="，一般 0.05–0.2")
    mf = txt(o_, "music_file", "output.music_file", mx=400)
    if mf and ".." in re.split(r"[\\/]", mf): E.append("output.music_file 不能包含 ..，请把音乐复制到项目文件夹并只写文件名")
    vo = o_.get("voice")
    if vo is not None and not (isinstance(vo,str) and (vo in VOICES or re.fullmatch(r"zh-CN-[A-Za-z]+Neural", vo))):
        E.append(f"output.voice 只能是 female / male / lively / none，现在是 {show(vo)}")
    enum(o_, "tts", "output.tts（配音方式）", TTS)
    num(o_, "rate", "output.rate（语速百分比）", -30, 60, True)
    num(o_, "max_seconds", "output.max_seconds", 15, 180)
    num(o_, "person_scale", "output.person_scale（人物大小倍数）", 0.6, 1.8, hint="，一般 0.8–1.3")
    num(o_, "fps", "output.fps", 10, 30, True)
    for k in ("ratio","aspect","aspect_ratio","比例"):
        if k in s: E.append(f"顶层字段 {k} 不支持。画面比例用 output.layouts 表示")

    # ---- field
    f = obj(s, "field", "field", True)
    def index(key, name, mx):
        d = {}
        for i,x in enumerate(lst(f, key, f"field.{key}", mx=mx)):
            if not isinstance(x, dict): E.append(f"{name}第{i+1}项必须是对象"); continue
            i_ = x.get("id")
            if not isinstance(i_,str) or not i_.strip(): E.append(f"{name}第{i+1}项缺少字符串 id"); continue
            if i_ in RESERVED or i_.startswith("$"): E.append(f"{name} id 不能用「{i_}」，请换一个英文小写名字"); continue
            if i_ in d: E.append(f"{name} id 重复：{i_}")
            d[i_] = x
            txt(x, "label", f"{name} {i_} 的 label", mx=20)
            color(x, "color", f"{name} {i_} 的 color")
        return d
    Z, G, P = index("zones","区域",20), index("groups","小组",24), index("props","道具",30)
    if set(Z) & set(G) or set(Z) & set(P) or set(G) & set(P): E.append("区域、小组、道具的 id 不能重名")
    if not Z: E.append("field.zones 为空，至少写一个区域")
    if not G: E.append("field.groups 为空，至少写一个小组")
    for zid,z in Z.items():
        w = f"区域 {zid}"
        enum(z,"kind",w+" 的 kind",tuple(sorted(KINDS)))
        enum(z,"shape",w+" 的 shape",ZSHAPES)
        enum(z,"anchor",w+" 的 anchor",ANCHORS)
        enum(z,"queue",w+" 的 queue",QUEUES)
        boolean(z,"enter",w+" 的 enter")
        for k in ("x","y"):
            if k in z and z[k] is None: E.append(f"{w} 的 {k} 不能为空，请写 0–100 之间的数字")
            num(z,k,w+f" 的 {k}",0,100)
        num(z,"size",w+" 的 size",2,60,hint="，一般 10–32")
    if sum(1 for z in Z.values() if z.get("anchor")=="center") > 1: E.append("只能有一个区域设 anchor=center")
    for gid,g in G.items():
        w = f"小组 {gid}"
        if not isinstance(g.get("zone"),str) or g.get("zone") not in Z: E.append(f"{w} 的 zone「{g.get('zone')}」不存在")
        c = num(g,"count",w+" 的 count（人数）",1,100,True)
        if c and c > 24: W.append(f"{w} 超过 24 人，画面只画 24 人")
        fm = num(g,"female",w+" 的 female",0,100,True)
        if fm and fm > (c or 1): E.append(f"{w} 的 female 不能大于 count")
        enum(g,"formation",w+" 的 formation",FORMS)
    for pid,p in P.items():
        w = f"道具 {pid}"
        if not isinstance(p.get("role"),str) or p.get("role") not in ROLES: E.append(f"{w} 的 role 只能是 {'/'.join(sorted(ROLES))}")
        at = p.get("at")
        if not isinstance(at,str) or (at not in Z and at not in G): E.append(f"{w} 的 at「{at}」不存在")
        c = num(p,"count",w+" 的 count（数量）",1,200,True)
        role = p.get("role")
        if c and role in ("obstacle","marker") and c > 40: E.append(f"{w} 的 count 最多 40")
        elif c and role == "item" and c > 60: W.append(f"{w} 数量很多，画面会比较挤")
        txt(p,"shape",w+" 的 shape",mx=20)
        num(p,"size",w+" 的 size",1,40,hint="，容器一般 10–16")
        num(p,"spread",w+" 的 spread",0,120)
        enum(p,"arrangement",w+" 的 arrangement",ARRANGE)
        boolean(p,"legend",w+" 的 legend")
        for c_ in lst(p,"colors",w+" 的 colors",mx=20):
            if not color_ok(c_): E.append(f"{w} 的 colors 里有不支持的颜色 {show(c_)}"); break

    # ---- actions
    def chk(v, pool, where, extra=(), scope=False):
        if isinstance(v,str) and v.startswith("$"):
            if v not in PH: E.append(f"{where} 用了不认识的占位符 {v}，只能用 $cur 或 $next"); return False
            if not scope: E.append(f"{where} 在 repeat 的 each 循环之外用了 {v}。{v} 只能写在带 each 的 repeat 的 actions 里，这里请换成具体 id"); return False
            if pool is G or any(g in pool for g in G): return True
            E.append(f"{where} 这里不能用 {v}，占位符只能代替小组 id"); return False
        if isinstance(v,str) and (v in extra or v in pool): return True
        E.append(f"{where} 引用了不存在的 id：{show(v)}"); return False
    def role_of(v, ok, where, msg):
        if v in P and P[v].get("role") not in ok: E.append(f"{where} {msg}")

    def walk(acts, step, scope=False, depth=0):
        """返回展开后的动作数。"""
        if not isinstance(acts, list): E.append(f"{step} 的 actions 必须是数组"); return 0
        n_all = 0
        for i,a in enumerate(acts):
            w = f"{step} 第{i+1}个动作"
            if not isinstance(a, dict): E.append(f"{w} 不是对象"); continue
            op = a.get("op")
            if not isinstance(op,str) or op not in OPS: E.append(f"{w} 的 op「{op}」不认识，可用的动作见 references/schema.md"); continue
            w += f"（{op}）"
            if any(isinstance(k,str) and k.startswith("_") for k in a): E.append(f"{w} 不能有下划线开头的字段"); continue
            num(a,"w",w+" 的 w（相对时长）",0.1,10)
            txt(a,"cue",w+" 的 cue",mx=60)
            txt(a,"text",w+" 的 text",mx=30)
            boolean(a,"score",w+" 的 score")
            num(a,"count",w+" 的 count",1,200,True)
            C = lambda v,pool,ex=(): chk(v,pool,w,ex,scope)
            if op in ("repeat","parallel") and depth >= MAX_DEPTH: E.append(f"{w} 嵌套太深，最多 {MAX_DEPTH} 层"); continue
            if op == "repeat":
                each, times = a.get("each"), a.get("times")
                nrep = 0
                if each is not None and times is not None: E.append(f"{w} 的 each 和 times 只写一个"); continue
                if each is not None:
                    if not isinstance(each,list) or not each: E.append(f"{w} 的 each 要是非空的小组 id 数组"); continue
                    if scope: E.append(f"{w} 不要在带 each 的 repeat 里再套一层 each"); continue
                    for e in each: chk(e, G, w+" 的 each")
                    nrep = len(each)
                elif times is not None:
                    nrep = num(a,"times",w+" 的 times",1,MAX_REPEAT,True) or 0
                else: E.append(f"{w} 需要 each 或 times"); continue
                body = a.get("actions")
                if not isinstance(body,list) or not body: E.append(f"{w} 缺少要重复的 actions 数组"); continue
                n_all += nrep * walk(body, w, scope or each is not None, depth+1)
                continue
            if op == "parallel":
                L = a.get("actions")
                if not isinstance(L,list) or not L or not all(isinstance(l,list) and l for l in L): E.append(f"{w} 的 actions 要写成 [[动作...],[动作...]]"); continue
                if len(L) > 8: E.append(f"{w} 最多 8 路"); continue
                for j,l in enumerate(L): n_all += walk(l, f"{w} 第{j+1}路", scope, depth+1)
                continue
            n_all += 2 if op == "carry" else 1
            if op in ("move","carry","hold","release","pick","drop","throw","done","perform"): C(a.get("who"), G)
            if op == "tag":
                x = a.get("who")
                xs = x if isinstance(x,list) else [x]
                if not xs: E.append(f"{w} 的 who 为空")
                for y in xs: C(y, G, ("all",))
                if not a.get("text"): E.append(f"{w} 缺少 text")
            if op == "signal" and not a.get("text"): E.append(f"{w} 缺少 text")
            for k in ("into","around","obstacles","via","path"):
                if a.get(k) is not None and isinstance(a.get(k),str) and a[k].startswith("$"): E.append(f"{w} 的 {k} 不能用占位符 {a[k]}")
            if op in ("move","carry"):
                to = a.get("to")
                if isinstance(to,str) and to in G: E.append(f"{w} 的 to 只能是区域 id 或 home")
                else: chk(to, Z, w+" 的 to", ("home",), scope)
                for v in lst(a,"via",w+" 的 via",mx=10): chk(v, Z, w+" 的 via", (), scope)
                pa = enum(a,"path",w+" 的 path",PATHS)
                if a.get("obstacles") is not None: chk(a["obstacles"], P, w+" 的 obstacles", (), scope)
                if a.get("around") is not None: chk(a["around"], Z, w+" 的 around", (), scope)
                elif pa == "around": E.append(f"{w} 用了 path=around，但没写 around（要绕的区域 id）")
            if op in ("drop","throw"): chk(a.get("to"), Z, w+" 的 to", (), scope)
            if op in ("pick","drop","throw") and chk(a.get("item"), P, w+" 的 item", (), scope):
                role_of(a["item"], ("item",), w, "的 item 必须是 role=item 的道具")
            if op == "pick":
                C(a.get("from"), {**Z, **G, **{k:v for k,v in P.items() if v.get("role") in ("container","tool")}})
                if a.get("into") is not None and chk(a["into"], P, w+" 的 into", (), scope):
                    role_of(a["into"], ("container","tool"), w, "的 into 必须是容器")
            if op == "release" and a.get("to") is not None: chk(a["to"], Z, w+" 的 to", (), scope)
            if op in ("hold","release","carry") or (op in ("handoff","perform") and a.get("prop") is not None):
                if chk(a.get("prop"), P, w+" 的 prop", (), scope):
                    role_of(a["prop"], ("container","tool"), w, "的 prop 必须是 container 或 tool；小物件请用 pick/drop")
            if op == "perform":
                enum(a,"style",w+" 的 style",STYLES)
                if a.get("item") is not None: chk(a["item"], P, w+" 的 item", (), scope)
            if op == "handoff":
                C(a.get("from"), G); C(a.get("to"), G)
                if isinstance(a.get("from"),str) and a.get("from") == a.get("to"): E.append(f"{w} 的 from 和 to 不能是同一个小组")
            if op == "highlight": C(a.get("target"), {**Z, **G, **P})
            if op == "timer" and enum(a,"state",w+" 的 state",("start","stop")) is None and a.get("state") is None:
                E.append(f"{w} 缺少 state，写 start 或 stop")
            if op == "count":
                d = num(a,"delta",w+" 的 delta",-200,200,True)
                if a.get("delta") is None or d == 0: E.append(f"{w} 的 delta 要是不为 0 的整数，例如 1")
            if op not in ("count","pick","drop","throw","perform") and a.get("score"): E.append(f"{w} 不能计分，请去掉 score 或改用 drop、throw、perform、count")
        return n_all

    steps = lst(s, "steps", "steps", True, 15)
    good = []; total_acts = 0
    for i,st in enumerate(steps):
        w = f"第{i+1}步"
        if not isinstance(st, dict): E.append(f"{w} 必须是对象"); continue
        good.append(st)
        n = txt(st,"narration",w+"的 narration",True,200)
        txt(st,"heading",w+"的 heading",mx=16)
        num(st,"pace",w+"的 pace（节奏）",0.5,2.0,hint="，1 为正常，1.3 表示放慢")
        ri = st.get("rule_index")
        if ri is not None:
            if not is_int(ri): E.append(f"{w}的 rule_index 要是整数，从 0 开始")
            elif rules and not 0 <= ri < len(rules): W.append(f"{w}的 rule_index 超出 rules 范围")
        acts = st.get("actions")
        if acts is None: acts = []
        if isinstance(acts,list) and n:
            for a in acts:
                if isinstance(a,dict) and isinstance(a.get("cue"),str) and a["cue"] and a["cue"] not in n:
                    E.append(f"{w}的 cue「{a['cue']}」不在这一步的旁白里，请改成旁白原文里的几个字")
        k = walk(acts, w)
        total_acts += k
        if k > MAX_STEP_ACTS: E.append(f"{w}展开后有 {k} 个动作，超过上限 {MAX_STEP_ACTS}。请减少重复次数，或把多次搬运合并成一次并加大 count")
    if total_acts > MAX_ACTS: E.append(f"整片展开后有 {total_acts} 个动作，超过上限 {MAX_ACTS}。请减少重复或合并搬运")

    o = obj(s, "outro", "outro", True)
    txt(o,"narration","outro.narration",True,160)
    txt(o,"ranking","outro.ranking",True,60)
    for p_ in lst(o,"points","outro.points",mx=6):
        if not isinstance(p_,str) or not p_.strip() or len(p_) > 40: E.append("outro.points 的每一条要是 40 字以内的字符串"); break
    mt = obj(s,"meter","meter")
    boolean(mt,"timer","meter.timer")
    c = mt.get("counter")
    if c is not None and not isinstance(c, dict): E.append("meter.counter 要是对象或 null"); c = None
    if c is not None:
        txt(c,"label","meter.counter.label",mx=16); txt(c,"unit","meter.counter.unit",mx=6)
        num(c,"total","meter.counter.total",1,1000,True,hint="，规则没规定总数就不要写 total")

    if E: return E, W
    inv = {k:{p["at"]:p.get("count") or 1} for k,p in P.items() if p.get("role")=="item"}
    hold = {k:(p["at"] if p["at"] in G else None) for k,p in P.items() if p.get("role") in ("container","tool")}
    tot = 0
    def flat(acts):
        for a in acts:
            if a["op"]=="parallel":
                for l in a["lanes"]: yield from flat(l)
            else: yield a
    for i,st in enumerate(good):
        for a in flat(expand(st.get("actions"))):
            op=a["op"]; w=f"第{i+1}步（{op}）"
            if op=="hold":
                hold[a["prop"]]=a["who"]
            elif op=="release": hold[a["prop"]]=None
            elif op=="handoff":
                if a["from"] == a["to"]: E.append(f"{w}：同一小组不能交接给自己"); continue
                if a.get("prop"):
                    if hold[a["prop"]]!=a["from"]: W.append(f"{w}：{a['from']} 此时没有拿着 {a['prop']}")
                    hold[a["prop"]]=a["to"]
            elif op in ("pick","drop","throw"):
                I=inv[a["item"]]; k=a.get("count") or 1
                src_ = a["from"] if op=="pick" else next((h for h,g in hold.items() if g==a["who"] and I.get(h)), a["who"])
                dst = (a.get("into") or a["who"]) if op=="pick" else a["to"]
                if src_ == dst: E.append(f"{w}：取放的起点和终点相同"); continue
                have=I.get(src_,0)
                if have < k: E.append(f"{w}：{a['item']} 在 {src_} 只有 {have} 个，不够 {k} 个"); return E, W
                I[src_]=have-k; I[dst]=I.get(dst,0)+k
                if op!="pick" and a.get("score"): tot+=k
            elif op=="perform" and a.get("score"): tot+=a.get("count") or 3
            elif op=="count": tot+=a.get("delta",0)
    if c and c.get("total") and tot != c["total"]: E.append(f"计数累加是 {tot}，和 meter.counter.total={c['total']} 不一致，请核对各动作的 count 和 score")
    if not E:
        import timeline
        texts = [m["intro"]] + [st["narration"] for st in good] + [o["narration"]]
        vs = [{"file":"","dur":max(1.2,len(t)/4.5),"subs":[[0,1,t]],"text":t,"marks":[]} for t in texts]
        timeline.build(s, vs)
    return E, W
