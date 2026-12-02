
from pathlib import Path
from datetime import datetime, timedelta
import sqlite3, json, io
import pandas as pd
import numpy as np

DB_PATH = Path(__file__).parent / "data" / "aircargo.db"
STAGES = ["Tiếp nhận","Soi chiếu an ninh","Cân đo","Phân loại","Lưu kho","Build-up","Bàn giao"]

DATA_SOURCES = [
 {"Nguồn":"National Statistics Office (NSO) – Statistical Yearbook 2024, bảng 349","Năm":"2020–2024 (2024 sơ bộ)","Chỉ tiêu":"Vận chuyển hàng hóa hàng không","Giá trị / đơn vị":"443,8 nghìn tấn năm 2024","Trạng thái":"DỮ LIỆU THỰC TẾ / SƠ BỘ","Đường dẫn":"https://www.nso.gov.vn/wp-content/uploads/2025/06/NGTK-Cuc-TK-2024_BQ.pdf"},
 {"Nguồn":"Civil Aviation Authority of Viet Nam (CAAV), số liệu thị trường được trình bày tại ICAO DGCA 60","Năm":"2019–2025F","Chỉ tiêu":"Cargo transport volume toàn thị trường","Giá trị / đơn vị":"2024: 1.295.888,1 tấn; 2025F: 1.469.807,3 tấn","Trạng thái":"2024 DỮ LIỆU THỰC TẾ; 2025F DỰ BÁO","Đường dẫn":"https://www.icao.int/sites/default/files/APAC/Meetings/2025/2025%20DGCA60/Agenda%20Item06-Economic%20Development%20of%20Air%20Transport/60-IP-06-03%20REVITALIZING%20VIETNAM%20AVIATION%20INDUSTRY%20-%20ADDRESSING%20AIRCRAFT%20SHORTAGES%20AND%20ADVANCING%20SUSTAINABLE%20GROWTH.pdf"},
 {"Nguồn":"Airports Corporation of Viet Nam (ACV) – Annual Report 2024","Năm":"2023–2024","Chỉ tiêu":"Cargo through ACV-managed airports","Giá trị / đơn vị":"2024: 1,54 triệu tấn","Trạng thái":"DỮ LIỆU THỰC TẾ – phạm vi hệ thống cảng ACV","Đường dẫn":"https://cafef1.mediacdn.vn/download/210425/acv-bao-cao-thuong-nien-2024-0-558322.pdf"},
 {"Nguồn":"Thông tin dự án Cảng HKQT Long Thành (đầu vào theo yêu cầu)","Năm":"Giai đoạn 1","Chỉ tiêu":"Công suất thiết kế hàng hóa","Giá trị / đơn vị":"1,2 triệu tấn/năm","Trạng thái":"CÔNG SUẤT THIẾT KẾ – không phải sản lượng khai thác","Đường dẫn":"Chưa gắn nguồn công bố trong bản demo"},
 {"Nguồn":"Cơ sở dữ liệu demo nội bộ SQLite","Năm":"Kịch bản demo","Chỉ tiêu":"Lô hàng, chuyến bay, tải trọng, thể tích, công đoạn","Giá trị / đơn vị":"Thay đổi theo thao tác người dùng","Trạng thái":"DỮ LIỆU MÔ PHỎNG","Đường dẫn":"data/aircargo.db"}
]

def conn():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB_PATH)
    c.row_factory=sqlite3.Row
    return c

def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS shipments(
          cargo_id TEXT PRIMARY KEY, origin TEXT, destination TEXT, weight_kg REAL,
          volume_m3 REAL, priority TEXT, goods_type TEXT, due_at TEXT,
          status TEXT, created_at TEXT)""")
        count=c.execute("SELECT COUNT(*) FROM shipments").fetchone()[0]
    if count==0: seed_demo()

def seed_demo():
    rng=np.random.default_rng(17)
    dests=["SIN","HKG","ICN","NRT","FRA","DXB"]
    types=["General","Perishable","Dangerous","Valuable","Pharma"]
    rows=[]
    for i in range(1,61):
        dest=dests[(i-1)%len(dests)]
        rows.append(dict(cargo_id=f"LT-DEMO-{i:04d}",origin="SGN",destination=dest,
            weight_kg=round(float(rng.uniform(40,1250)),1),volume_m3=round(float(rng.uniform(.2,5.5)),2),
            priority=["Normal","Express","Critical"][i%3],goods_type=types[i%5],
            due_at=(datetime.now()+timedelta(hours=int(rng.integers(3,72)))).strftime("%Y-%m-%d %H:%M"),
            status=["Pending","Pending","Consolidated","Allocated","Processing"][i%5],
            created_at=datetime.now().isoformat(timespec="seconds")))
    for r in rows: save_shipment(r)

def load_shipments():
    with conn() as c: df=pd.read_sql_query("SELECT * FROM shipments",c)
    return df

def save_shipment(r):
    defaults={"priority":"Normal","status":"Pending","due_at":"","created_at":datetime.now().isoformat(timespec="seconds")}
    x={**defaults,**r}
    cols=["cargo_id","origin","destination","weight_kg","volume_m3","priority","goods_type","due_at","status","created_at"]
    vals=[str(x.get(k,"")) if k not in ("weight_kg","volume_m3") else float(x.get(k,0)) for k in cols]
    with conn() as c:
        c.execute(f"INSERT OR REPLACE INTO shipments({','.join(cols)}) VALUES({','.join(['?']*len(cols))})",vals)

def delete_shipment(cid):
    with conn() as c:c.execute("DELETE FROM shipments WHERE cargo_id=?",(cid,))

def export_shipments(df):
    return df.to_csv(index=False).encode("utf-8-sig")

def compatible(a,b):
    # dangerous goods segregated from other categories; pharma/perishable only same class
    if a=="Dangerous" or b=="Dangerous": return a==b
    if a in ("Pharma","Perishable") or b in ("Pharma","Perishable"): return a==b
    return True

def run_ffd(df,max_weight,max_volume):
    if df.empty:return pd.DataFrame(),[]
    data=df.sort_values("weight_kg",ascending=False).to_dict("records")
    bins=[]
    for item in data:
        placed=False
        for i,b in enumerate(bins):
            if b["destination"]!=item["destination"]:continue
            if not compatible(b["goods_type"],item["goods_type"]):continue
            if b["weight"]+float(item["weight_kg"])<=max_weight and b["volume"]+float(item["volume_m3"])<=max_volume:
                b["items"].append(item["cargo_id"]);b["weight"]+=float(item["weight_kg"]);b["volume"]+=float(item["volume_m3"]);placed=True;break
        if not placed:
            if float(item["weight_kg"])<=max_weight and float(item["volume_m3"])<=max_volume:
                bins.append({"destination":item["destination"],"goods_type":item["goods_type"],"items":[item["cargo_id"]],"weight":float(item["weight_kg"]),"volume":float(item["volume_m3"])})
            else: item.setdefault("_unassigned",True)
    assigned={x for b in bins for x in b["items"]}
    unassigned=[r["cargo_id"] for r in data if r["cargo_id"] not in assigned]
    out=pd.DataFrame([{"ULD":f"ULD-{i+1:03d}","Destination":b["destination"],"Compatibility":b["goods_type"],"Cargo IDs":", ".join(b["items"]),"Pieces":len(b["items"]),"Weight (kg)":round(b["weight"],1),"Volume (m³)":round(b["volume"],2)} for i,b in enumerate(bins)])
    return out,unassigned

def optimize_flights_milp(shipments,flights):
    try:
        from ortools.linear_solver import pywraplp
    except ImportError as e: raise RuntimeError("OR-Tools chưa được cài. Chạy pip install ortools.") from e
    if shipments.empty or flights.empty:return pd.DataFrame(),shipments.cargo_id.tolist(),"Không có dữ liệu để phân bổ."
    solver=pywraplp.Solver.CreateSolver("SCIP") or pywraplp.Solver.CreateSolver("CBC")
    if solver is None:raise RuntimeError("Không tìm thấy backend MILP SCIP/CBC.")
    x={}
    for i,s in shipments.reset_index(drop=True).iterrows():
        for j,f in flights.reset_index(drop=True).iterrows():
            valid=(str(s.origin)==str(f.origin) and str(s.destination)==str(f.destination)
                   and compatible(str(s.goods_type),str(s.goods_type)))
            if valid:x[i,j]=solver.BoolVar(f"x_{i}_{j}")
    for i in range(len(shipments)):
        vars_i=[v for (ii,j),v in x.items() if ii==i]
        if vars_i:solver.Add(solver.Sum(vars_i)<=1)
    for j,f in flights.reset_index(drop=True).iterrows():
        vars_j=[(i,v) for (i,jj),v in x.items() if jj==j]
        if vars_j:
            solver.Add(solver.Sum(float(shipments.iloc[i].weight_kg)*v for i,v in vars_j)<=float(f.capacity_kg))
            solver.Add(solver.Sum(float(shipments.iloc[i].volume_m3)*v for i,v in vars_j)<=float(f.capacity_m3))
    priority={"Normal":1,"Express":3,"Critical":5}
    solver.Maximize(solver.Sum(priority.get(str(shipments.iloc[i].priority),1)*v for (i,j),v in x.items()))
    status=solver.Solve()
    if status not in (pywraplp.Solver.OPTIMAL,pywraplp.Solver.FEASIBLE):
        return pd.DataFrame(),shipments.cargo_id.tolist(),"Không tìm được phương án khả thi."
    rows=[];assigned=set()
    for (i,j),v in x.items():
        if v.solution_value()>.5:
            s=shipments.iloc[i];f=flights.iloc[j];assigned.add(s.cargo_id)
            rows.append({"Flight":f.flight_id,"Cargo ID":s.cargo_id,"Route":f"{f.origin} → {f.destination}","Weight (kg)":s.weight_kg,"Volume (m³)":s.volume_m3,"Priority":s.priority})
    unassigned=[c for c in shipments.cargo_id if c not in assigned]
    return pd.DataFrame(rows),unassigned,("Tối ưu toàn cục (OPTIMAL)." if status==pywraplp.Solver.OPTIMAL else "Đã tìm thấy nghiệm khả thi (FEASIBLE), chưa chứng minh tối ưu.")

def simulate_terminal(n,staff,equipment):
    try:import simpy
    except ImportError as e:raise RuntimeError("SimPy chưa được cài. Chạy pip install simpy.") from e
    env=simpy.Environment()
    resources=[simpy.Resource(env,capacity=max(1,int(staff))) for _ in STAGES]
    machines=[simpy.Resource(env,capacity=max(1,int(equipment))) for _ in STAGES]
    waits=[];finish=[];busy=[0.0]*len(STAGES)
    means=[3.5,5.0,2.0,3.0,8.0,6.0,2.5]
    def cargo_job(cid):
        start=env.now
        for idx,stage in enumerate(STAGES):
            qstart=env.now
            with resources[idx].request() as sr, machines[idx].request() as mr:
                yield sr & mr
                waits.append(env.now-qstart)
                duration=float(np.random.triangular(means[idx]*.65,means[idx],means[idx]*1.5))
                busy[idx]+=duration
                yield env.timeout(duration)
        finish.append(env.now-start)
    for i in range(n):env.process(cargo_job(i))
    env.run()
    makespan=max((env.now,1))
    stages=pd.DataFrame({"stage":STAGES,"busy_minutes":busy,"mean_service_minutes":means})
    return {"makespan":makespan,"avg_wait":float(np.mean(waits)) if waits else 0,"throughput":n/(makespan/60),"stages":stages}

def run_what_if(base,scenario,impact):
    base=max(1,int(base));capacity=base
    input_n=base
    if scenario.startswith("Tăng sản lượng"):
        input_n=int(round(base*(1+(0.2 if "20%" in scenario else .4))))
    elif scenario=="Hủy chuyến bay":
        capacity=int(base*.82)
    elif scenario=="Gián đoạn thiết bị":
        capacity=int(base*(1-impact/100*.65))
    elif scenario=="Tăng nhân viên":
        capacity=int(base*(1+impact/100*.35))
    backlog=max(0,input_n-capacity)
    return {"input":input_n,"capacity":capacity,"backlog":backlog,"backlog_change":backlog-max(0,base-base),"note":"Ước tính minh họa theo hệ số kịch bản do người dùng chọn; không phải dự báo vận hành hoặc số đo thực tế."}

def get_alerts(df):
    alerts=[]
    if df.empty:return alerts
    for _,r in df.iterrows():
        if float(r.weight_kg)>3000 or float(r.volume_m3)>15:
            alerts.append({"level":"Critical","title":f"Lô {r.cargo_id} vượt ngưỡng xử lý mẫu","detail":f"{r.weight_kg} kg · {r.volume_m3} m³"})
        try:
            due=pd.to_datetime(r.due_at)
            hours=(due-pd.Timestamp.now()).total_seconds()/3600
            if 0<=hours<=6 and r.status not in ("Completed",):
                alerts.append({"level":"Warning","title":f"Lô {r.cargo_id} sắp đến hạn","detail":f"Còn khoảng {hours:.1f} giờ"})
            elif hours<0 and r.status!="Completed":
                alerts.append({"level":"Critical","title":f"Lô {r.cargo_id} quá hạn","detail":f"Hạn xử lý: {r.due_at}"})
        except Exception:pass
    if len(df[df.status.isin(["Pending","Processing"])])>max(15,len(df)*.45):
        alerts.append({"level":"Warning","title":"Nguy cơ ùn tắc đầu vào","detail":"Số lô Pending/Processing vượt ngưỡng 45% hoặc 15 lô."})
    return alerts[:30]
