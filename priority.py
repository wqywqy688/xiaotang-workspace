from datetime import datetime

PREP = 10
LIMITS = ((30,90),(240,65),(2880,37))
LONG = 60

def evaluate(due, minutes=0, now=None):
    if not due:
        return 12, "无截止时间"
    delta = (datetime.fromisoformat(due) - (now or datetime.now()).replace(second=0,microsecond=0)).total_seconds()/60
    free = delta - (minutes or 0) - PREP
    score = next((s for t,s in LIMITS if free <= t),12)
    return score, "已逾期" if delta < 0 else f"扣除耗时及准备{PREP}分后余{int(free)}分"

def refresh(conn, now=None):
    changed = []
    for row in conn.execute("SELECT * FROM active_tasks WHERE repeat_rule='' AND urgency_mode='auto' AND status NOT IN ('已完成','已归档')"):
        score,_ = evaluate(row["due_at"], row["minutes"], now)
        if score != row["urgency"]:
            changed.append((score,row["id"]))
    if changed:
        with conn:
            conn.executemany("UPDATE tasks SET urgency=? WHERE id=?",changed)
    return bool(changed)

def order(task):
    due = task["due_at"]
    delta = (datetime.fromisoformat(due)-datetime.now().replace(second=0,microsecond=0)).total_seconds()/60 if due else float("inf")
    group = (0 if delta < 0 else 1 if delta <= LIMITS[1][0] else
             2 if task["minutes"] >= LONG and evaluate(due,task["minutes"])[0]>=65 else 3)
    return group,delta,-task["importance"],-task["urgency"],task["id"]

def save(conn,key,data,payload,old=None):
    old = old or {}
    mode = payload.get("urgency_mode",old.get("urgency_mode","manual" if "urgency" in payload else "auto"))
    minutes = max(0,int(payload.get("minutes",old.get("minutes",0)) or 0))
    score = evaluate(data["due_at"],minutes)[0] if mode=="auto" else data["urgency"]
    conn.execute("UPDATE tasks SET urgency_mode=?, minutes=?, urgency=? WHERE id=?",
                 (mode,minutes,score,key))

def clusters(tasks,bounds,header):
    from collections import Counter
    from math import dist
    left,top,right,bottom = bounds
    mx,my = (left+right)/2,(top+bottom)/2
    counts = Counter((t["urgency"],t["importance"]) for t in tasks)
    regions = {}
    for task in tasks:
        u,i = task["urgency"],task["importance"]
        east,north = u>=50,i>=50
        region = regions.setdefault((east,north),{})
        x0,x1 = (mx+17,right-17) if east else (left+17,mx-17)
        y0,y1 = (top+header,my-17) if north else (my+17,bottom-header)
        x = max(x0,min(x1,left+(right-left)*u/100))
        y = max(y0,min(y1,bottom-(bottom-top)*i/100))
        choices = [(x,y)]
        if counts[u,i]<=2:
            choices.extend([(x+32,y),(x-32,y),(x,y+32),(x,y-32)])
        for pos in choices:
            if x0<=pos[0]<=x1 and y0<=pos[1]<=y1 and all(dist(pos,p)>=32 for p in region):
                region[pos] = [task]
                break
        else:
            closest = min(region,key=lambda p:dist((x,y),p),default=(x,y))
            region.setdefault(closest,[]).append(task)
    return [(x,y,items) for region in regions.values() for (x,y),items in region.items()]


def drag_values(drag,x,y,bounds):
    left,top,right,bottom = bounds
    ox,oy = drag["origin"]
    def shift(key,delta,length):
        start = drag["task"][key]
        return start if abs(delta)<4 else max(0,min(100,round(start+100*delta/length)))
    return shift("importance",oy-y,bottom-top),shift("urgency",x-ox,right-left)
