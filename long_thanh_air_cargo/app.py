
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime, timedelta
from pathlib import Path
from engine import (
    init_db, load_shipments, save_shipment, delete_shipment, seed_demo,
    run_ffd, optimize_flights_milp, simulate_terminal, run_what_if,
    get_alerts, export_shipments, DATA_SOURCES
)

st.set_page_config(page_title="LONG THANH AIR CARGO CONTROL", page_icon="✈️", layout="wide")
init_db()
if "page" not in st.session_state: st.session_state.page = "Dashboard"
if "last_sim" not in st.session_state: st.session_state.last_sim = None

st.markdown("""
<style>
:root {--navy:#10243A;--blue:#1769AA;--cyan:#28A6C8;--orange:#F59E0B;}
.block-container{padding-top:1.2rem;padding-bottom:2rem;max-width:1500px}
[data-testid="stSidebar"]{background:#10243A}
[data-testid="stSidebar"] *{color:#F4F7FB!important}
.hero{background:linear-gradient(110deg,#10243A,#1769AA);padding:25px 28px;border-radius:16px;color:white;margin-bottom:18px}
.hero h1{color:white;font-size:27px;margin:0}.hero p{color:#D8E8F5;margin:6px 0 0}
.kpi{background:#F4F7FB;border:1px solid #E3EAF1;border-radius:13px;padding:15px 17px;min-height:105px}
.kpi .label{font-size:12px;color:#627286}.kpi .value{font-size:27px;font-weight:750;color:#10243A;margin-top:4px}
.section{font-size:18px;font-weight:700;color:#10243A;margin:12px 0}
.smallnote{color:#6B7785;font-size:12px}
div[data-testid="stMetric"]{background:#F4F7FB;padding:12px;border-radius:12px}
.stButton>button{border-radius:9px}
</style>
""", unsafe_allow_html=True)

PAGES = ["Dashboard","Cargo Management","Cargo Consolidation","Flight Allocation","Terminal Simulation","What-if Analysis","Control Center","Data Sources","About System"]
with st.sidebar:
    st.markdown("## ✈️ LTAC CONTROL")
    st.caption("AIR CARGO MANAGEMENT")
    st.divider()
    for p in PAGES:
        if st.button(("▣  " if st.session_state.page==p else "　")+p, key="nav_"+p, use_container_width=True):
            st.session_state.page=p; st.rerun()
    st.divider()
    st.caption("DEMO ENVIRONMENT · v1.0")
    st.caption("Long Thanh International Airport")
page=st.session_state.page

def header(title, desc):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{desc}</p></div>',unsafe_allow_html=True)
def kpi(label,value,helptext=""):
    st.markdown(f'<div class="kpi"><div class="label">{label}</div><div class="value">{value}</div><div class="smallnote">{helptext}</div></div>',unsafe_allow_html=True)

df=load_shipments()
if df.empty:
    seed_demo(); df=load_shipments()

if page=="Dashboard":
    header("LONG THANH AIR CARGO CONTROL","Air Cargo Management & Operational Optimization System")
    st.info("Bản demo học tập. Lô hàng, chuyến bay và thông số vận hành trong hệ thống là **DỮ LIỆU MÔ PHỎNG**; không phải dữ liệu khai thác thực tế của sân bay Long Thành.")
    total=len(df); weight=float(df.weight_kg.sum()) if total else 0
    pending=int((df.status=="Pending").sum()) if total else 0
    flights=6
    c=st.columns(4)
    for col,args in zip(c,[("TỔNG LÔ HÀNG",f"{total:,}","Dữ liệu mô phỏng"),("TỔNG KHỐI LƯỢNG",f"{weight:,.0f} kg","Theo danh sách lô hàng"),("CHỜ XỬ LÝ",f"{pending:,}","Trạng thái Pending"),("CHUYẾN BAY MẪU",str(flights),"Kịch bản mô phỏng")]):
        with col:kpi(*args)
    st.markdown('<div class="section">Tổng quan hàng hóa</div>',unsafe_allow_html=True)
    a,b=st.columns([1.35,1])
    with a:
        if total:
            byroute=df.groupby("destination",as_index=False).weight_kg.sum().sort_values("weight_kg",ascending=False)
            st.plotly_chart(px.bar(byroute,x="destination",y="weight_kg",color="destination",title="Khối lượng theo điểm đến",labels={"destination":"Điểm đến","weight_kg":"Khối lượng (kg)"}),use_container_width=True)
    with b:
        if total:
            st.plotly_chart(px.pie(df,names="status",title="Cơ cấu trạng thái",hole=.55),use_container_width=True)
    st.markdown('<div class="section">Danh sách lô hàng mới nhất</div>',unsafe_allow_html=True)
    st.dataframe(df.sort_values("created_at",ascending=False).head(8),use_container_width=True,hide_index=True)
    st.caption("Tham chiếu dữ liệu ngành: NSO/CAAV công bố vận chuyển hàng hóa hàng không năm 2024 sơ bộ 443,8 nghìn tấn; ACV báo cáo sản lượng hàng hóa qua hệ thống cảng hàng không do ACV quản lý 1,54 triệu tấn. Hai phạm vi thống kê khác nhau, không dùng làm sản lượng Long Thành.")

elif page=="Cargo Management":
    header("Cargo Management","Quản lý vòng đời lô hàng · CRUD · tìm kiếm · CSV")
    with st.expander("＋ Thêm lô hàng",expanded=False):
        with st.form("new_cargo"):
            c=st.columns(3)
            cid=c[0].text_input("Mã lô hàng",value=f"LT-{datetime.now():%y%m%d%H%M%S}")
            origin=c[1].selectbox("Điểm đi",["SGN","HAN","DAD","VDO","CXR"])
            dest=c[2].selectbox("Điểm đến",["SIN","HKG","ICN","NRT","FRA","DXB","SGN","HAN"])
            c=st.columns(3)
            weight=c[0].number_input("Trọng lượng (kg)",1.0,50000.0,250.0)
            volume=c[1].number_input("Thể tích (m³)",0.01,500.0,1.2)
            priority=c[2].selectbox("Ưu tiên",["Normal","Express","Critical"])
            c=st.columns(3)
            goods=c[0].selectbox("Loại hàng",["General","Perishable","Dangerous","Valuable","Pharma"])
            due=c[1].date_input("Hạn xử lý",datetime.now().date()+timedelta(days=1))
            status=c[2].selectbox("Trạng thái",["Pending","Consolidated","Allocated","Processing","Completed"])
            if st.form_submit_button("Lưu lô hàng",type="primary"):
                if origin==dest: st.error("Điểm đi và điểm đến phải khác nhau.")
                else:
                    save_shipment(dict(cargo_id=cid,origin=origin,destination=dest,weight_kg=weight,volume_m3=volume,priority=priority,goods_type=goods,due_at=str(due),status=status))
                    st.success("Đã lưu lô hàng."); st.rerun()
    q=st.text_input("Tìm theo mã, tuyến hoặc loại hàng")
    f1,f2,f3=st.columns(3)
    status_filter=f1.multiselect("Trạng thái",sorted(df.status.unique()),default=sorted(df.status.unique()))
    dest_filter=f2.multiselect("Điểm đến",sorted(df.destination.unique()))
    type_filter=f3.multiselect("Loại hàng",sorted(df.goods_type.unique()))
    view=df[df.status.isin(status_filter)]
    if dest_filter:view=view[view.destination.isin(dest_filter)]
    if type_filter:view=view[view.goods_type.isin(type_filter)]
    if q:
        view=view[view.astype(str).apply(lambda row:row.str.contains(q,case=False).any(),axis=1)]
    st.dataframe(view,use_container_width=True,hide_index=True)
    st.download_button("⬇ Xuất CSV",export_shipments(view), "cargo_shipments.csv","text/csv")
    up=st.file_uploader("Nhập CSV lô hàng",type=["csv"])
    if up:
        try:
            incoming=pd.read_csv(up)
            required={"cargo_id","origin","destination","weight_kg","volume_m3","goods_type"}
            if not required.issubset(incoming.columns): st.error("CSV thiếu cột bắt buộc: "+", ".join(sorted(required-set(incoming.columns))))
            elif st.button("Xác nhận nhập dữ liệu CSV"):
                for _,r in incoming.iterrows():
                    save_shipment({**r.to_dict(),"priority":r.get("priority","Normal"),"status":r.get("status","Pending"),"due_at":str(r.get("due_at",""))})
                st.success(f"Đã nhập {len(incoming)} dòng.");st.rerun()
        except Exception as e: st.error(f"Không đọc được CSV: {e}")
    st.markdown("**Sửa / xóa lô hàng**")
    if len(df):
        selected=st.selectbox("Chọn mã lô",df.cargo_id.tolist())
        row=df[df.cargo_id==selected].iloc[0]
        c1,c2=st.columns(2)
        with c1:
            new_status=st.selectbox("Cập nhật trạng thái",["Pending","Consolidated","Allocated","Processing","Completed"],index=["Pending","Consolidated","Allocated","Processing","Completed"].index(row.status))
            if st.button("Cập nhật trạng thái"):
                save_shipment({**row.to_dict(),"status":new_status});st.success("Đã cập nhật.");st.rerun()
        with c2:
            if st.button("Xóa lô hàng",type="secondary"):
                delete_shipment(selected);st.success("Đã xóa.");st.rerun()

elif page=="Cargo Consolidation":
    header("Cargo Consolidation","Gom lô theo First Fit Decreasing (FFD) với ràng buộc tương thích")
    st.caption("FFD sắp xếp giảm dần theo trọng lượng; chỉ gom cùng tuyến và nhóm tương thích, đồng thời kiểm tra cả tải trọng và thể tích.")
    c=st.columns(3)
    maxw=c[0].number_input("Giới hạn trọng lượng/ULD (kg)",100.0,100000.0,3000.0)
    maxv=c[1].number_input("Giới hạn thể tích/ULD (m³)",0.1,1000.0,15.0)
    selected_routes=c[2].multiselect("Lọc tuyến",sorted(df.destination.unique()),default=sorted(df.destination.unique()))
    if st.button("Chạy thuật toán FFD",type="primary"):
        res,unassigned=run_ffd(df[df.destination.isin(selected_routes)],maxw,maxv)
        st.session_state.ffd=res;st.session_state.unassigned=unassigned
    if "ffd" in st.session_state:
        res=st.session_state.ffd
        st.success(f"Đã tạo {len(res)} nhóm/ULD · {len(st.session_state.unassigned)} lô chưa xếp được")
        st.dataframe(res,use_container_width=True,hide_index=True)
        if st.session_state.unassigned:st.warning("Chưa xếp được: "+", ".join(st.session_state.unassigned))
        st.download_button("Tải kết quả gom hàng",res.to_csv(index=False).encode("utf-8-sig"),"consolidation_result.csv","text/csv")

elif page=="Flight Allocation":
    header("Flight Allocation","Phân bổ lô hàng lên chuyến bay bằng OR-Tools MILP")
    st.caption("Mô hình tối đa hóa tổng điểm ưu tiên của hàng được nhận; ràng buộc tải trọng, thể tích, tuyến bay, hàng tương thích và mỗi lô chỉ lên một chuyến.")
    flights=pd.DataFrame([
      ["LT-F001","SGN","SIN",8000,42,"2026-12-04 08:00"],["LT-F002","SGN","HKG",9500,48,"2026-12-04 10:30"],
      ["LT-F003","SGN","ICN",12000,60,"2026-12-04 13:00"],["LT-F004","SGN","NRT",10000,52,"2026-12-04 16:00"],
      ["LT-F005","SGN","FRA",14000,70,"2026-12-05 01:00"],["LT-F006","SGN","DXB",11000,58,"2026-12-05 03:00"]],
      columns=["flight_id","origin","destination","capacity_kg","capacity_m3","departure"])
    st.warning("DỮ LIỆU MÔ PHỎNG — chuyến bay và sức chứa không phải lịch bay hoặc tải cung ứng thực tế.")
    with st.expander("Chỉnh sửa chuyến bay mẫu"):
        flights=st.data_editor(flights,num_rows="dynamic",use_container_width=True)
    st.dataframe(flights,use_container_width=True,hide_index=True)
    if st.button("Tối ưu phân bổ MILP",type="primary"):
        try:
            result,unassigned,solver_msg=optimize_flights_milp(df,flights)
            st.session_state.alloc=result;st.session_state.alloc_unassigned=unassigned;st.session_state.solver_msg=solver_msg
        except Exception as e: st.error(f"Không thể chạy MILP: {e}. Kiểm tra cài đặt OR-Tools.")
    if "alloc" in st.session_state:
        st.success(st.session_state.solver_msg)
        st.dataframe(st.session_state.alloc,use_container_width=True,hide_index=True)
        if st.session_state.alloc_unassigned:st.warning("Chưa phân bổ: "+", ".join(st.session_state.alloc_unassigned))
        st.download_button("Tải kết quả phân bổ",st.session_state.alloc.to_csv(index=False).encode("utf-8-sig"),"flight_allocation.csv","text/csv")

elif page=="Terminal Simulation":
    header("Terminal Simulation","Discrete-Event Simulation (DES) bằng SimPy")
    st.caption("Mô phỏng 7 công đoạn: tiếp nhận → soi chiếu an ninh → cân đo → phân loại → lưu kho → build-up → bàn giao.")
    c=st.columns(3)
    n=c[0].slider("Số lô đưa vào mô phỏng",10,300,80,10)
    staff=c[1].slider("Nhân sự mỗi công đoạn",1,12,3)
    equipment=c[2].slider("Thiết bị mỗi công đoạn",1,8,2)
    if st.button("▶ Chạy mô phỏng DES",type="primary"):
        try:st.session_state.last_sim=simulate_terminal(n,staff,equipment)
        except Exception as e:st.error(f"Mô phỏng thất bại: {e}. Hãy cài SimPy.")
    if st.session_state.last_sim:
        sim=st.session_state.last_sim
        c=st.columns(3)
        c[0].metric("Thời gian hoàn tất",f"{sim['makespan']:.1f} phút")
        c[1].metric("Thời gian chờ TB",f"{sim['avg_wait']:.1f} phút")
        c[2].metric("Thông lượng",f"{sim['throughput']:.1f} lô/giờ")
        st.plotly_chart(px.bar(sim["stages"],x="stage",y="busy_minutes",color="stage",title="Tổng thời gian bận theo công đoạn"),use_container_width=True)
        st.dataframe(sim["stages"],use_container_width=True,hide_index=True)

elif page=="What-if Analysis":
    header("What-if Analysis","Kiểm tra độ nhạy năng lực khai thác theo các kịch bản")
    base=len(df)
    c=st.columns(2)
    scenario=c[0].selectbox("Kịch bản",["Tăng sản lượng 20%","Tăng sản lượng 40%","Hủy chuyến bay","Gián đoạn thiết bị","Tăng nhân viên"])
    impact=c[1].slider("Mức tác động / tài nguyên bổ sung",0,100,20,5)
    if st.button("Chạy kịch bản",type="primary"):
        st.session_state.whatif=run_what_if(base,scenario,impact)
    if "whatif" in st.session_state:
        r=st.session_state.whatif
        a,b,c=st.columns(3)
        a.metric("Sản lượng đầu vào",f"{r['input']:,}")
        b.metric("Năng lực xử lý ước tính",f"{r['capacity']:,}")
        c.metric("Tồn đọng mô phỏng",f"{r['backlog']:,}",delta=f"{r['backlog_change']:+,}")
        st.plotly_chart(px.bar(pd.DataFrame({"Chỉ tiêu":["Đầu vào","Năng lực","Tồn đọng"],"Lô":[r["input"],r["capacity"],r["backlog"]]}),x="Chỉ tiêu",y="Lô",title="Kết quả kịch bản"),use_container_width=True)
        st.info(r["note"])

elif page=="Control Center":
    header("Control Center","Giám sát rủi ro vận hành và cảnh báo cần xử lý")
    alerts=get_alerts(df)
    if not alerts:st.success("Chưa phát hiện cảnh báo từ dữ liệu mô phỏng hiện tại.")
    for a in alerts:
        (st.error if a["level"]=="Critical" else st.warning)(f"**{a['level']} · {a['title']}** — {a['detail']}")
    st.markdown("**Ngưỡng giám sát chuyến bay (dữ liệu mô phỏng)**")
    st.caption("Cảnh báo chuyến gần đầy tải, lô hàng vượt ngưỡng, sắp đến hạn và nguy cơ ùn tắc được tính từ dữ liệu demo; không phải cảnh báo vận hành sân bay thật.")

elif page=="Data Sources":
    header("Data Sources","Nguồn dữ liệu, phạm vi, năm, đơn vị và trạng thái")
    st.dataframe(pd.DataFrame(DATA_SOURCES),use_container_width=True,hide_index=True)
    st.markdown("### Phân loại dữ liệu")
    st.markdown("- **Dữ liệu thực tế:** số liệu công bố bởi cơ quan thống kê / cơ quan hàng không / doanh nghiệp khai thác.\n- **Dữ liệu dự báo:** ước tính hoặc dự báo được nguồn công bố, phải ghi rõ kỳ dự báo.\n- **Dữ liệu mô phỏng:** lô hàng, chuyến bay, năng lực từng công đoạn, thời gian xử lý và kịch bản trong demo.")
    st.warning("Công suất thiết kế giai đoạn 1 của Long Thành là 1,2 triệu tấn hàng hóa/năm theo giả định thông tin dự án được cung cấp trong yêu cầu. Đây là công suất thiết kế, KHÔNG phải sản lượng khai thác thực tế.")
elif page=="About System":
    header("About System","Mục tiêu, kiến trúc và giới hạn của bản demo")
    st.markdown("""
    ### Mục tiêu
    Mô phỏng hệ thống quản trị hàng hóa hàng không và hỗ trợ ra quyết định vận hành tại nhà ga hàng hóa sân bay Long Thành.
    ### Kiến trúc
    - **Streamlit**: giao diện và tương tác.
    - **Pandas / NumPy**: xử lý dữ liệu.
    - **Plotly**: trực quan hóa.
    - **OR-Tools**: mô hình phân bổ MILP.
    - **SimPy**: mô phỏng sự kiện rời rạc DES.
    - **SQLite**: lưu lô hàng cục bộ.
    ### Giới hạn
    - Đây là prototype phục vụ học tập, không phải hệ thống điều hành khai thác sân bay.
    - Không kết nối API thật với WebCargo, Vietnam Airlines hoặc ACV.
    - Chuyến bay, lô hàng, công suất thiết bị và nhân sự demo đều là dữ liệu mô phỏng.
    - Không thay thế quy trình an ninh, hàng nguy hiểm, hải quan hoặc quyết định điều độ thực tế.
    """)
    st.markdown("### Công nghệ")
    st.code("Python · Streamlit · Pandas · NumPy · Plotly · OR-Tools · SimPy · SQLite")
