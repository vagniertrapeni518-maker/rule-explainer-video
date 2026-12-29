"""把分镜 JSON 和配音时长排成时间轴，并计算场地布局。"""
import math, copy, re

FW, FH = 130.0, 100.0
DEF_W = {"highlight":0.8,"signal":1.2,"tag":0.7,"hold":0.8,"release":0.7,"move":1.5,"carry":2.0,
         "pick":1.2,"drop":1.2,"throw":1.2,"handoff":1.6,"timer":0.1,"count":0.3,"done":0.1,"perform":2.2}
MIN_S = {"timer":0.03,"done":0.03,"count":0.15,"tag":0.25,"signal":0.7,"handoff":0.8,"move":0.6,"perform":1.6}

def subst(o, cur, nxt):
    if isinstance(o, str):
        return cur if o == "$cur" else nxt if o == "$next" else o
    if isinstance(o, list): return [subst(x,cur,nxt) for x in o]
    if isinstance(o, dict): return {k: subst(v,cur,nxt) for k,v in o.items()}
    return o

def uses_next(a):
    if isinstance(a, str): return a == "$next"
    if isinstance(a, list): return any(uses_next(x) for x in a)
    if isinstance(a, dict): return any(uses_next(v) for v in a.values())
    return False

def expand(acts):
    out = []
    for a in acts or []:
        op = a["op"]
        if op == "repeat":
            seq = a.get("each") or ([None]*int(a.get("times") or 1))
            first = len(out)
            for i,c in enumerate(seq):
                n = seq[i+1] if i+1 < len(seq) else None
                body = []
                for b in a["actions"]:
                    if n is None and uses_next(b): continue
                    body.append(subst(copy.deepcopy(b), c, n) if c is not None else copy.deepcopy(b))
                for e in expand(body):
                    e["_fast"] = True
                    e.pop("cue", None)
                    out.append(e)
            if a.get("cue") and len(out) > first: out[first]["cue"] = a["cue"]
            if a.get("w") and len(out) > first:
                for e in out[first:]: e["_scale"] = float(a["w"])
        elif op == "parallel":
            lanes = [l for l in (expand(l) for l in a["actions"]) if l]
            if lanes: out.append({"op":"parallel","lanes":lanes,"w":a.get("w"),"cue":a.get("cue")})
        elif op == "carry":
            out.append({"op":"hold","who":a["who"],"prop":a["prop"],"cue":a.get("cue")})
            m = dict(a); m["op"] = "move"; m.pop("cue", None); out.append(m)
        else:
            out.append(dict(a))
    return out

def weight(a):
    if a["op"] == "parallel":
        w = a.get("w") or max(sum(weight(x) for x in l) for l in a["lanes"])
        return w
    w = a.get("w") or DEF_W.get(a["op"], 1)
    return float(w) * (0.7 if a.get("_fast") else 1) * a.get("_scale", 1)

def minsec(a):
    if a["op"] == "parallel": return max(sum(minsec(x) for x in l) for l in a["lanes"])
    return MIN_S.get(a["op"], 0.45) * (0.6 if a.get("_fast") else 1)

def schedule(acts, t0, span):
    tot = sum(weight(a) for a in acts) or 1
    ev, t = [], t0
    for a in acts:
        d = span * weight(a) / tot
        if a["op"] == "parallel":
            for l in a["lanes"]: ev += schedule(l, t, d)
        else:
            e = {k:v for k,v in a.items() if not k.startswith("_") and k != "cue"}
            e["t0"], e["t1"] = round(t,3), round(t+d,3)
            ev.append(e)
        t += d
    return ev

CN = "零一二三四五六七八九"
def cn_num(n):
    n = int(n)
    if n < 10: return CN[n]
    if n < 20: return "十" + (CN[n%10] if n%10 else "")
    if n < 100: return CN[n//10] + "十" + (CN[n%10] if n%10 else "")
    return str(n)

MOVE_OPS = {"move","pick","drop","throw","handoff","perform","parallel","hold","count"}
SYNC_GAP = 0.16  # 最后一次放置和计数达标，至少比结果字幕早这么多秒

def is_score(a):
    return a["op"] == "count" or (a["op"] in ("drop","throw","perform") and bool(a.get("score")))

def walk_ops(a):
    if a["op"] == "parallel":
        for l in a["lanes"]:
            for x in l: yield from walk_ops(x)
    else: yield a

def score_of(a):
    s = 0
    for x in walk_ops(a):
        if x["op"] == "count": s += x.get("delta") or 0
        elif is_score(x): s += x.get("count") or (3 if x["op"] == "perform" else 1)
    return s

# 表示结果已经达成的说法
RESULT_RE = re.compile(r"全部|全都|全员|放满|装满|投满|颠满|跳满|做满|数满|完成|结束|停止|停表|获胜|胜出|率先|最先|最终|冲线|冲过终点|到达终点|过线|"
                       r"都(?:已经|已)?(?:放|投|装|进|入|送|拿|搬|过|越|到|做|跑|冲|落|回|齐|好|完|交|填|摆|码|运)")
END_RE = re.compile(r"结束|停止|停表|胜出|获胜")
REL_RE = re.compile(r"依次|类推|重复|同样|后面|其余|其他|剩下|接着|下一|轮流|接力|继续")

def time_at(v, i):
    """第 i 个字在这段旁白中的时间。"""
    marks = v.get("marks") or []
    txt = v["text"]; n = max(1, len(txt))
    if not marks: return v["dur"] * i / n
    prev = (0, 0.0)
    for m in marks:
        if m[0] >= i:
            if m[0] == prev[0]: return m[1]
            return prev[1] + (m[1]-prev[1])*(i-prev[0])/(m[0]-prev[0])
        prev = m
    return v["dur"]

def clause_start(txt, i):
    while i > 0 and txt[i-1] in " \u3000":
        i -= 1
    j = max(txt.rfind(c, 0, i) for c in "，。；！？,;!?")
    k = j + 1
    while k < len(txt) and txt[k] in " \u3000\n": k += 1
    return k

def clause_end(txt, j):
    for k in range(j, len(txt)):
        if txt[k] in "，。；！？,;!?": return k
    return len(txt)

def progress(a):
    return any(x["op"] in MOVE_OPS for x in walk_ops(a))

def result_point(acts, v, counter, reaches):
    """找到这一步的结果句位置。返回 (结果句起始字, 应在此前做完的动作下标) 或 None。"""
    txt = v["text"]
    last_m = max([k for k,a in enumerate(acts) if progress(a)], default=-1)
    if last_m < 0: return None
    tail = acts[last_m+1:]
    closing = any((a["op"]=="timer" and a.get("state")=="stop") or a["op"] in ("signal","done") for a in tail)
    scored = any(score_of(a) for a in acts)
    placed = any(x["op"] in ("drop","throw") for a in acts for x in walk_ops(a))
    cands = []; strong = []
    for m in RESULT_RE.finditer(txt):
        s0, w = m.start(), m.group(0)
        before = txt[max(0, s0-2):s0]
        if re.search(r"(没|没有|未|尚未)$", before): continue
        cl = txt[clause_start(txt, s0):clause_end(txt, s0)]
        # “全员一起出发”不是结果
        if w == "全员" and not re.search(r"过|到|完|冲|齐|结束|停", cl): continue
        # 本步没有达标、没有停表时，“完成”“最终”可能只是过程描述
        if not (reaches or closing or placed or scored) :
            if w not in ("结束","停表","停止","获胜","胜出","冲线","冲过终点","到达终点","过线","完成"): continue
        j0 = clause_start(txt, s0)
        cands.append(j0)
        if (reaches or closing) and (w in ("全部","全都","完成","结束","停表") or w.endswith("满") or (w.startswith("都") and j0 > 0)): strong.append(j0)
    if reaches and counter and counter.get("total"):
        tot = counter["total"]
        for s in {str(tot), cn_num(tot)}:
            for m in re.finditer(r"(?<![零一二三四五六七八九十百0-9])" + re.escape(s) + r"(?![零一二三四五六七八九十百0-9])", txt):
                j0 = clause_start(txt, m.start())
                cands.append(j0)
                if j0 >= len(txt)*0.2: strong.append(j0)
    if not cands: return None
    if strong:
        cands = strong + [c for c in cands if c >= len(txt)*0.2]
        return min(cands), last_m+1
    late = [c for c in cands if c >= len(txt)*0.2]
    if late:
        # 没有停表、也没达标的步骤，只认靠近结尾的结果说法
        if not (reaches or closing or placed or scored):
            late = [c for c in late if c >= len(txt)*0.5]
            if not late: return None
        j = min(late)
    elif reaches or closing:
        j = min(cands)
    else:
        return None
    return j, last_m+1

MAX_S = {"signal":2.2, "highlight":3.0, "timer":0.2, "done":0.2, "tag":1.2}

def _room(acts):
    return sum(minsec(a) for a in acts)

def plan_step(acts, v, counter, reaches=None):
    """返回 (动作结束时刻, 分段 [(动作列表, 起点, 长度)], 旁白起点, 同步信息)。时间相对本步。
    结果句出现（字幕亮起）之前，前面的放置、计数和其他动作都已经做完。"""
    if reaches is None: reaches = bool(counter and counter.get("total"))
    txt = v["text"]
    lead = 0.12
    cues = []; pos = 0
    for k, a in enumerate(acts):
        c = a.get("cue")
        if not c: continue
        j = txt.find(c, pos)
        if j < 0: continue
        pos = j + 1
        cues.append((k, time_at(v, j)))
    rp = result_point(acts, v, counter, reaches)
    hard = None; sync = None
    out = list(cues)
    if not cues:
        f0 = next((k for k,a in enumerate(acts) if a.get("_fast")), None)
        if f0:
            prev = [a for a in acts[:f0] if progress(a)]
            clauses = [m.start() for m in re.finditer(r"[^，。；！？,;!?]+", txt)]
            if prev and len(clauses) > 1:
                for c0 in clauses[1:]:
                    if REL_RE.search(txt[c0:clause_end(txt,c0)]):
                        if c0 < len(txt)*0.6 and not rp: out.append((f0, time_at(v, c0)))
                        elif c0 < len(txt)*0.6 and rp and c0 < rp[0] and f0 < rp[1]:
                            # 有结果截止时，前面的动作不独占时间，按动作权重分摊
                            w0 = sum(weight(a) for a in acts[:f0]); w1 = sum(weight(a) for a in acts[:rp[1]])
                            fair = (time_at(v, rp[0]) - SYNC_GAP) * w0 / max(w1, 1e-6)
                            out.append((f0, min(time_at(v, c0), fair + 0.4)))
                        break
    if rp:
        j, kd = rp
        at = time_at(v, j)
        if j == 0: at = 0.0
        # 给前面的动作留出最少的展示时间；不够时把旁白整体往后挪
        need = 0.08 + min(6.0, _room(acts[:kd]) * (0.8 if j == 0 else 0.35))
        if lead + at - SYNC_GAP < need: lead = need + SYNC_GAP - at
        pre = [(k, x) for k,x in out if k < kd and x < at - 0.3]
        post = [(k, x) for k,x in cues if k > kd and x > at + 0.1]
        hard = kd
        rest = acts[kd:]
        stops = [a for a in rest if a["op"]=="timer" and a.get("state")=="stop"]
        m = END_RE.search(txt, clause_end(txt, j))
        mid = [(kd, at)]
        if not post and stops and m and len(rest) > len(stops) and not cues:
            others = [a for a in rest if a not in stops]
            acts[kd:] = others + stops
            mid.append((kd + len(others), time_at(v, m.start())))
        out = pre + mid + post
        sync = {"cut": j, "at": lead + at, "k": kd}
    end = lead + v["dur"] * 0.93
    bounds, idx, t = [], 0, 0.08
    for (k, at) in out + [(len(acts), None)]:
        if k < idx: continue
        part = acts[idx:k]
        if at is None:
            if not part: break
            tgt = max(end, t + _room(part) * 0.6, t + 0.4)
            cap = sum(MAX_S.get(a["op"], 99) for a in part)
            if out: tgt = min(tgt, t + cap)
            bounds.append((part, t, tgt-t)); t = tgt
            break
        tgt = lead + at
        if hard is not None and k == hard:
            fin = tgt - SYNC_GAP
            if part: bounds.append((part, t, max(0.05, fin - t)))
            t, idx = tgt, k
            continue
        if part:
            tgt = max(tgt, t + _room(part) * 0.5)
            if hard is not None and k < hard:
                # 给硬截止前剩下的动作留空间
                lim = sync["at"] - SYNC_GAP - _room(acts[k:hard]) * 0.3
                tgt = min(tgt, max(t + 0.05, lim))
            bounds.append((part, t, tgt-t))
        elif hard is not None and k < hard:
            tgt = min(tgt, sync["at"] - SYNC_GAP - _room(acts[k:hard]) * 0.3)
        t, idx = max(tgt, t), k
    return t, bounds, lead, sync

CENTER_RE = re.compile(r"中央|中间|中心|正中|当中|中部")

def detect_center(field, rules, steps):
    zones = field["zones"]
    for z in zones:
        if z.get("anchor") == "center": return z["id"]
    props = field.get("props") or []
    texts = list(rules or []) + [s.get("narration","") for s in steps]
    best = None
    for txt in texts:
        for cl in re.split(r"[，。；！？,;!?]", txt):
            m = CENTER_RE.search(cl)
            if not m: continue
            for z in zones:
                if z.get("anchor") == "free" or z.get("kind") in ("start","point"): continue
                names = [z.get("label") or ""] + [p.get("label") or "" for p in props if p.get("at")==z["id"]]
                for nm in names:
                    if len(nm) < 1: continue
                    hit = cl.find(nm)
                    if hit < 0 and len(nm) > 2: hit = cl.find(nm[-2:])
                    if hit >= 0:
                        dist = abs(hit - m.start())
                        if best is None or dist < best[0]: best = (dist, z["id"])
        if best: return best[1]
    for z in zones:
        if z.get("anchor") != "free" and z.get("x")==50 and z.get("y")==50 and z.get("kind") not in ("start","point"):
            return z["id"]
    return None

def prop_r(p):
    return min(9, (p.get("size") or (7 if p.get("role")=="tool" else 12))/2)

def group_extent(g):
    n = g["count"]
    pr = g["pr"]
    f = g.get("formation")
    sp = pr*1.8
    if n == 1: return pr*1.6, pr*1.6
    if f == "row": return min(26, sp*(n-1)/2 + pr*1.4), pr*1.6
    if f == "column": return pr*1.6, min(26, sp*(n-1)/2 + pr*1.4)
    d = pr*0.9 + n*0.75
    return d*1.15 + pr*1.3, d*0.75 + pr*1.5

def layout(field, center=None, scale=1.0):
    zones = {}
    for z in field["zones"]:
        z = dict(z)
        x, y = z.get("x", 50), z.get("y", 50)
        if z["id"] == center or z.get("anchor") == "center":
            x = y = 50; z["lock"] = True
        elif z.get("anchor") == "center_x":
            x = 50; z["lockx"] = True
        elif z.get("anchor") == "center_y":
            y = 50; z["locky"] = True
        z["X"] = max(5,min(95,x))*FW/100
        z["Y"] = max(5,min(95,y))*FH/100
        z["R"] = max(4, min(36, z.get("size") or (6 if z.get("kind")=="point" else 16)))/2
        zones[z["id"]] = z
    props = [dict(p) for p in field.get("props") or []]
    groups = [dict(g) for g in field["groups"]]
    people = sum(max(1, int(g.get("count") or 1)) for g in groups)
    for g in groups:
        n = max(1, min(24, int(g.get("count") or 1))); g["count"] = n
        pr = 3.3 if n <= 6 else 2.6
        if people > 16: pr *= 0.85
        nf = sum(1 for q in groups if q.get("formation") in ("row","column") and int(q.get("count") or 1) >= 4)
        if nf and people >= 8: pr = min(pr, 2.5)
        g["pr"] = pr * scale
        ex, ey = group_extent(g)
        g["ex"], g["ey"] = ex, ey
        g["R"] = max(min(ex, 13), min(ey, 13), 5)
    tools = [p for p in props if p.get("role") in ("container","tool") and p.get("shape") != "band"]
    cr = max([prop_r(p) for p in tools] or [0])
    by = {}
    for g in groups: by.setdefault(g["zone"], []).append(g)
    dirs = {"left":(-1,0),"right":(1,0),"up":(0,-1),"down":(0,1)}
    for zid, gs in by.items():
        z = zones[zid]
        if len(gs) > 1:
            for g in gs:
                if g.get("formation") in ("row","column") and g["count"] <= 4:
                    g["formation"] = "cluster"; g["ex"], g["ey"] = group_extent(g); g["R"] = max(min(g["ex"],13), min(g["ey"],13), 5)
        fx = max(max(g["ex"] for g in gs), cr + 4)
        fy = max(max(g["ey"] for g in gs), cr + 4)
        fr = max(min(fx, 13), min(fy, 13))
        pref = z.get("queue") if z.get("queue") in dirs else ("left" if z["X"]<FW/2 else "right")
        cz = next((q for q in zones.values() if q.get("lock") and q is not z), None)
        if cz is not None and len(gs) > 1:
            ddx, ddy = z.get("x",50)-50, z.get("y",50)-50
            # 有居中区域时，队伍垂直于朝向中心的方向排开，避免挤进中心或压到其他区域
            others = [q for q in zones.values() if q is not z and q is not cz]
            if abs(ddx) >= abs(ddy):
                oy = sum((q.get("y",50)-z.get("y",50)) for q in others) if others else 0
                pref = "down" if oy <= 0 else "up"
            else:
                ox_ = sum((q.get("x",50)-z.get("x",50)) for q in others) if others else 0
                pref = "right" if ox_ <= 0 else "left"
        along = fx if pref in ("left","right") else fy
        gap = along*1.9
        lim = (FW if pref in ("left","right") else FH) - 10
        if gap*(len(gs)-1) + 2*along > lim:
            gap = max(along*1.2, (lim - 2*along)/max(1,len(gs)-1))
        dx,dy = dirs[pref]
        z["queue"], z["fr"], z["gap"], z["qd"], z["fx"], z["fy"] = pref, fr, gap, (dx,dy), fx, fy
        L = gap*(len(gs)-1)
        xs=[0,dx*L]; ys=[0,dy*L]
        box=[min(xs)-fx, min(ys)-fy-2, max(xs)+fx, max(ys)+fy]
        parked=[p for p in props if p.get("role") in ("container","tool") and p.get("at")==zid]
        z["park"]=[]
        for i,p in enumerate(parked):
            pr=prop_r(p)
            if dx==0:
                sg=-1 if z["X"]<FW/2 else 1; ox,oy=sg*(fx+pr+1), i*(2*pr+2)
            else:
                sg=-1 if z["Y"]<FH/2 else 1; ox,oy=i*(2*pr+2), sg*(fy+pr+1)
            z["park"].append([p["id"],ox,oy])
            box=[min(box[0],ox-pr),min(box[1],oy-pr),max(box[2],ox+pr),max(box[3],oy+pr+2)]
        z["box0"]=box
    for g in groups: g["_gx"] = zones[g["zone"]]["X"]
    def ext(z):
        if "box0" in z:
            b=z["box0"]; return [z["X"]+b[0], z["Y"]+b[1], z["X"]+b[2], z["Y"]+b[3]]
        sh=z.get("shape")
        if sh=="line":
            L = z.get("Lr") or z["R"]
            ext_g = max([g["ex"] for g in groups] or [6])
            if z.get("kind")=="finish":
                gx = sum(g.get("_gx",0) for g in groups)/max(1,len(groups))
                right = gx < z["X"]
                return [z["X"]-(2 if right else 2*ext_g+3), z["Y"]-min(L,40), z["X"]+(2*ext_g+3 if right else 2), z["Y"]+min(L,40)+1.5]
            return [z["X"]-2, z["Y"]-min(L,40), z["X"]+2, z["Y"]+min(L,40)+1.5]
        else: rx = z["R"]*(1.2 if sh=="rect" else 1); ry = z["R"]*(0.85 if sh=="rect" else 1)
        return [z["X"]-rx, z["Y"]-ry-(3 if sh=='rect' else 0), z["X"]+rx, z["Y"]+ry+1.5]
    M = 4
    zs=list(zones.values())
    anchor = [z for z in zs if z.get("lock")]
    if anchor:
        c = anchor[0]
        # 以居中区域为基准，其余区域按相对方位摆放
        cz = next(z for z in field["zones"] if z["id"]==c["id"])
        cx, cy = cz.get("x",50), cz.get("y",50)
        for z in zs:
            if z is c or z.get("lock"): continue
            ox, oy = z.get("x",50), z.get("y",50)
            if not z.get("lockx"):
                d = ox - cx
                z["X"] = FW/2 + (d * FW/100) * (1.0 if abs(d)>0 else 0)
            if not z.get("locky"):
                z["Y"] = FH/2 + (oy - cy)
    def clampz(z):
        if z.get("lock"): return
        e=ext(z)
        if not z.get("lockx"):
            if e[2]-e[0] > FW-2*M: z["X"] += FW/2-(e[0]+e[2])/2
            elif e[0]<M: z["X"]+=M-e[0]
            elif e[2]>FW-M: z["X"]-=e[2]-(FW-M)
        if not z.get("locky"):
            if e[3]-e[1] > FH-2*M: z["Y"] += FH/2-(e[1]+e[3])/2
            elif e[1]<M: z["Y"]+=M-e[1]
            elif e[3]>FH-M: z["Y"]-=e[3]-(FH-M)
    need = (max(cr, 5)+4)*2.4
    if len(zs) > 4: need *= 0.55
    if anchor: need *= 0.6
    def free(z, ax):
        return not (z.get("lock") or z.get("lock"+ax))
    for _ in range(600):
        moved=False
        for i in range(len(zs)):
            for j in range(i+1,len(zs)):
                A,B=zs[i],zs[j]; ea,eb=ext(A),ext(B)
                nd = need if A.get("kind")!="point" and B.get("kind")!="point" else 4
                if A.get("shape")=="line" or B.get("shape")=="line": nd *= 0.5
                nx, ny = nd, nd*0.7
                ox=min(ea[2],eb[2])-max(ea[0],eb[0])+nx; oy=min(ea[3],eb[3])-max(ea[1],eb[1])+ny
                if ox>0 and oy>0:
                    ca=((ea[0]+ea[2])/2,(ea[1]+ea[3])/2); cb=((eb[0]+eb[2])/2,(eb[1]+eb[3])/2)
                    L = A if A.get("lock") else B if B.get("lock") else None
                    if L is not None:
                        O = B if L is A else A; O_ = B if L is A else A
                        # 非居中区域沿原来的方位被推开
                        dx = O.get("x",50) - L.get("x",50); dy = O.get("y",50) - L.get("y",50)
                        if abs(dx) >= abs(dy): ax="x"
                        else: ax="y"
                        if not free(O, ax): ax = "y" if ax=="x" else "x"
                        if not free(O, ax): continue
                        s = (1 if (dx if ax=="x" else dy) >= 0 else -1)
                        e = ext(O)
                        K = ax.upper()
                        lim_hit = (s>0 and (e[2] if ax=="x" else e[3]) >= (FW if ax=="x" else FH)-M-0.1) or (s<0 and (e[0] if ax=="x" else e[1]) <= M+0.1)
                        if lim_hit:
                            # 推到边了，改沿另一轴避让
                            o2 = "y" if ax=="x" else "x"
                            if not free(O, o2): continue
                            co, cl = (cb, ca) if O is B else (ca, cb)
                            k2 = 1 if o2=="y" else 0
                            s2 = 1 if co[k2] >= cl[k2] else -1
                            O[o2.upper()] += s2*0.5
                        else:
                            O[K] += s*0.6
                        moved=True; continue
                    ax = "x" if ox < oy else "y"
                    s = 1 if cb[0 if ax=="x" else 1] >= ca[0 if ax=="x" else 1] else -1
                    d = min(ox if ax=="x" else oy, 1)/2
                    fa, fb = free(A,ax), free(B,ax)
                    if fa: A[ax.upper()] -= s*d*(1 if fb else 2)
                    if fb: B[ax.upper()] += s*d*(1 if fa else 2)
                    moved = moved or fa or fb
        for z in zs: clampz(z)
        if not moved: break
    es=[ext(z) for z in zs]
    if not anchor:
        ox=(FW-(max(e[2] for e in es)+min(e[0] for e in es)))/2; oy=(FH-(max(e[3] for e in es)+min(e[1] for e in es)))/2
        for z in zs:
            if free(z,"x"): z["X"]+=ox
            if free(z,"y"): z["Y"]+=oy
    else:
        # 居中布局时，如果左右两侧都空，允许同侧区域适当上下散开
        pass
    if not anchor:
        pts = [z for z in zs if z.get("kind")=="point"]
        solid = [z for z in zs if z.get("kind")!="point"]
        for p in pts:
            left = [z for z in solid if z.get("x",50) < p.get("x",50)]
            right = [z for z in solid if z.get("x",50) > p.get("x",50)]
            if left and right:
                L = max(left, key=lambda z:z.get("x",50)); Rr = min(right, key=lambda z:z.get("x",50))
                u = (p.get("x",50)-L.get("x",50))/max(1e-6, Rr.get("x",50)-L.get("x",50))
                lx = ext(L)[2]; rx = Rr["X"] if Rr.get("shape")=="line" else ext(Rr)[0]
                if rx > lx+6: p["X"] = lx + (rx-lx)*max(0.2,min(0.8,u))
            near = min(solid, key=lambda z: abs(z.get("y",50)-p.get("y",50))) if solid else None
            if near is not None and near.get("kind")=="start" and abs(near.get("y",50)-p.get("y",50)) < 10:
                p["Y"] = near["Y"] + (p.get("y",50)-near.get("y",50))
    for zid, gs in by.items():
        z=zones[zid]; dx,dy=z["qd"]
        for i,g in enumerate(gs):
            g["X"],g["Y"]=z["X"]+dx*z["gap"]*i, z["Y"]+dy*z["gap"]*i; g.pop("_gx",None)
    for z in zs:
        if z.get("shape")=="line" and z.get("kind")=="finish":
            ys=[g["Y"] for g in groups]
            z["Y"]=(min(ys)+max(ys))/2
            z["Lr"]=max(z["R"], (max(ys)-min(ys))/2 + max(g["ey"] for g in groups))
    return {"zones":zs,"groups":groups,"props":props,"W":FW,"H":FH,"center":center}

def build(scene, voices, photo=None):
    steps = scene["steps"]
    rules = scene.get("rules") or []
    meter = scene.get("meter") or {}
    counter = meter.get("counter")
    segs, events, subs, fast = [], [], [], []
    t = 0.0
    intro = voices[0]
    d = max(intro["dur"]+0.8, 3.5)
    segs.append({"kind":"intro","t0":t,"t1":t+d,"a0":t+0.3})
    t += d
    total_so_far = 0; syncs = []
    for i,st in enumerate(steps):
        v = voices[i+1]
        acts = expand(st.get("actions"))
        before = total_so_far
        total_so_far += sum(score_of(a) for a in acts)
        tot = (counter or {}).get("total")
        reaches = bool(tot) and before < tot <= total_so_far
        end, parts, lead, sync = plan_step(acts, v, counter, reaches)
        d = max(lead + v["dur"]+0.38, end+0.25, 2.0)
        if sync:
            syncs.append({"step":i, "result_t": round(t+sync["at"],3)})
            if sync["cut"] > 0:
                from audio import subtitles
                v = dict(v, subs=subtitles(v["text"], v.get("marks") or [], v["dur"], sync["cut"]))
        segs.append({"kind":"step","i":i,"t0":t,"t1":t+d,"a0":t+lead,"_v":v,"heading":st.get("heading") or "","rule":st.get("rule_index"),"narration":st["narration"]})
        for part, s0, span in parts:
            ev = schedule(part, t+s0, span)
            events += ev
            fa = [e for e,a in zip(ev, [a for a in part if a["op"]!="parallel"]) if a.get("_fast")] if all(a["op"]!="parallel" for a in part) else []
            if fa and len(fa) >= 3 and (fa[-1]["t1"]-fa[0]["t0"])/len(fa) < 0.6:
                fast.append([fa[0]["t0"], fa[-1]["t1"]])
        t += d
    o = voices[-1]
    d = max(o["dur"]+1.6, 4.0)
    segs.append({"kind":"outro","t0":t,"t1":t+d,"a0":t+0.3})
    t += d
    for s,v in zip(segs,voices):
        v = s.pop("_v", v)
        s["file"]=v["file"]
        for a,b,tx in v["subs"]:
            subs.append([s["a0"]+a, s["a0"]+b+ (0.25 if b>=v["dur"]-1e-3 else 0), tx])
    events.sort(key=lambda e:e["t0"])
    opts = scene.get("output") or {}
    c = detect_center(scene["field"], rules, steps)
    f = layout(scene["field"], c, float(opts.get("person_scale") or 1))
    return {"meta":scene["meta"],"outro":scene["outro"],"meter":meter,
            "field":f,"segs":segs,"events":events,"subs":subs,"duration":t,"fast":fast,
            "rules":rules,"photo":photo,"opts":opts,
            "steps":[s.get("heading") or "" for s in steps],"sync":syncs}
