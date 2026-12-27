# NAS Home

Dashboard tiếng Việt để theo dõi máy chủ NAS chạy Ubuntu trong mạng nội bộ. Giao diện hiển thị CPU, RAM, nhiệt độ CPU và HDD, dung lượng NAS, tốc độ đọc/ghi ổ đĩa và lưu lượng Ethernet. Số liệu đến từ Netdata Agent, với biểu đồ lịch sử 60 giây và làm mới khoảng 2 giây/lần. Khi mất kết nối hoặc thiếu mẫu, giao diện hiển thị trạng thái tương ứng.

## Truy cập

| Dịch vụ | Địa chỉ mặc định |
| --- | --- |
| Dashboard trên máy Ubuntu | `http://127.0.0.1:19998/` |
| Dashboard từ máy khác trong LAN | `http://192.168.100.3:19998/` |
| Netdata chi tiết trên máy Ubuntu | `http://127.0.0.1:19999/` |

Dashboard chỉ hiển thị tình trạng hệ thống. Tệp dùng chung được mở qua Samba bằng File Explorer trên Windows, chẳng hạn qua ổ mạng `V:` đã được cấu hình.

## Chạy trên Ubuntu

Cần Python 3, Netdata Agent chạy trên cổng `19999` và các tiện ích `findmnt` và `lsblk`. Máy chủ dashboard dùng thư viện chuẩn Python.

```bash
git clone https://github.com/votanvu2006/NAS_Home.git
cd NAS_Home
python3 nas_dashboard_server.py
```

Mở `http://127.0.0.1:19998/` để kiểm tra. Nếu dùng máy khác với NAS ban đầu, chỉnh `LAN_HOST`, card mạng và mã cảm biến trong `nas_dashboard_server.py` theo phần cứng thực tế. Biểu đồ dung lượng dựa trên điểm gắn `/srv/nas`.

```bash
curl -fsS http://127.0.0.1:19998/health
curl -fsS http://127.0.0.1:19998/api/metrics
```

`/health` kiểm tra máy chủ dashboard. `/api/metrics` trả dữ liệu và trạng thái kết nối Netdata.

## Tệp trong repo

| Tệp | Vai trò |
| --- | --- |
| `nas-dashboard.html` | Giao diện và biểu đồ |
| `nas_dashboard_server.py` | Máy chủ HTTP và API đọc Netdata |
| `systemd/nas-local-dashboard.service` | Mẫu dịch vụ systemd theo người dùng |
| `autostart/netdata-dashboard-kiosk.desktop` | Mẫu tự mở Firefox kiosk sau khi đăng nhập Ubuntu |
| `start-dashboard.sh`, `open-netdata.sh` | Script mở dashboard và Netdata |

Các mẫu tự khởi động dùng đường dẫn cài đặt `~/nas-setup` trên máy ban đầu. Sửa đường dẫn cứng trong tệp `.service` và `.desktop` trước khi dùng trên tài khoản hoặc thư mục khác. Xem [hướng dẫn vận hành](nas-dashboard-guide.md) để biết nguồn của từng chỉ số và cách kiểm tra dịch vụ.

## Phạm vi

Repo lưu mã dashboard. Số liệu trực tiếp cần máy Ubuntu và Netdata đang chạy. Dữ liệu trong ổ mạng, tài khoản Samba và bản sao lưu được quản lý riêng trên hệ thống lưu trữ.
