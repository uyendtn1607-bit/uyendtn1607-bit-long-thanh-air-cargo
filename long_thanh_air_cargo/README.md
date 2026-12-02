
# LONG THANH AIR CARGO CONTROL
**Air Cargo Management & Operational Optimization System**

Prototype Streamlit phục vụ học tập và thuyết trình E-Logistics. Không phải hệ thống điều hành khai thác sân bay thật.

## Chức năng
- Dashboard KPI và biểu đồ Plotly
- Cargo Management: CRUD, tìm kiếm, lọc, import/export CSV
- Cargo Consolidation: First Fit Decreasing, ràng buộc tuyến, trọng lượng, thể tích, tương thích hàng
- Flight Allocation: OR-Tools MILP, sức chứa trọng lượng/thể tích, tuyến bay, mỗi lô tối đa một chuyến
- Terminal Simulation: SimPy DES qua 7 công đoạn
- What-if: tăng sản lượng 20%/40%, hủy chuyến, gián đoạn thiết bị, tăng nhân sự
- Control Center: cảnh báo giới hạn, quá hạn, sắp đến hạn, ùn tắc
- Data Sources: nguồn, năm, đơn vị, trạng thái và đường dẫn

## Dữ liệu và tính trung thực
- Lô hàng, chuyến bay, sức chứa, công đoạn, nhân sự và thời gian xử lý: **DỮ LIỆU MÔ PHỎNG**.
- NSO Statistical Yearbook 2024: vận chuyển hàng hóa hàng không năm 2024 sơ bộ 443,8 nghìn tấn.
- CAAV data presented at ICAO DGCA 60: tổng cargo volume 2024 là 1.295.888,1 tấn; 2025F là dự báo, không phải kết quả thực tế.
- ACV Annual Report 2024: cargo volume qua hệ thống cảng do ACV quản lý 1,54 triệu tấn. Phạm vi thống kê khác NSO/CAAV, không cộng gộp.
- 1,2 triệu tấn/năm được hiển thị là **công suất thiết kế giai đoạn 1 Long Thành**, không phải sản lượng khai thác thực tế.
- Không có kết nối API thật với WebCargo, Vietnam Airlines hoặc ACV.

## Chạy local (Windows)
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```
Mở `http://localhost:8501`.

## Deploy Streamlit Community Cloud
1. Đưa toàn bộ project lên một GitHub repository.
2. Mở https://share.streamlit.io/ và đăng nhập GitHub.
3. Chọn repository, branch và Main file path `app.py`.
4. Deploy. `data/aircargo.db` được tạo tự động khi khởi chạy.
5. Lưu ý: filesystem trên môi trường cloud có thể không bền vững sau khi app restart/redeploy; đây là demo SQLite, không dùng cho production.

## Cấu trúc
```text
long_thanh_air_cargo/
├── app.py
├── engine.py
├── requirements.txt
├── README.md
├── .gitignore
├── data/
│   ├── .gitkeep
│   └── sample_shipments.csv
└── tests/
    └── test_engine.py
```

## Kiểm thử
```powershell
python -m unittest discover -s tests -v
```
