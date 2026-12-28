# 🔊 TOCVoice — Discord Text-to-Speech Bot

**TOCVoice** là bot Discord chuyên đọc văn bản thành giọng nói (Text-to-Speech) bằng lệnh `/s`. Bot sử dụng giọng đọc AI tự nhiên của **Microsoft Edge Neural TTS** (miễn phí, hỗ trợ tiếng Việt Hoài My / Nam Minh, Anh, Nhật, Hàn, Trung) và tự động dự phòng sang **gTTS** khi cần.

## Tính năng chính

- **`/s <text> [voice]`**: Đọc văn bản trong kênh thoại (Voice Channel) bạn đang tham gia. Tự động xếp hàng đợi (queue) khi nhiều người dùng cùng lúc.
- **`/autoread <Bật|Tắt> [channel]`**: Chọn 1 kênh text để tự động đọc mọi tin nhắn mới của người đang trong phòng thoại mà không cần gõ `/s` *(cần bật Message Content Intent trong Developer Portal)*.
- **`/greet <Bật|Tắt>`**: Tự động chào khi có người vào phòng và thông báo khi có người rời phòng thoại (mặc định đang bật).
- **`/voice <name>`**: Đổi giọng đọc mặc định cho cả máy chủ (lưu lại theo từng server).
- **`/speed <rate>`**: Chỉnh tốc độ đọc từ `-40%` đến `+60%`.
- **`/skip` / `/stop` / `/leave` / `/status`**: Bỏ qua câu, dừng đọc & xóa hàng đợi, rời phòng thoại, hoặc xem trạng thái hiện tại.
- **Tự hiểu từ viết tắt & slang game**: Tự động mở rộng `ko`, `dc`, `ae`, `mn`, `ntn`, `tks`, `afk`, `brb`, `8h30`, `50k`... cùng tag `@user`/link/emoji thành lời nói tiếng Việt tự nhiên.
- **Tự động rời kênh**: Rời kênh thoại khi mọi người đã thoát hết hoặc không có lệnh mới sau `IDLE_TIMEOUT_SECONDS` giây.

---

## Bước 1: Tạo Bot & lấy Discord Token (Key)

> Discord yêu cầu chủ tài khoản tự tạo Application trong Developer Portal để cấp Bot Token (không có API công khai để tự sinh token không qua đăng nhập).

1. Truy cập [Discord Developer Portal](https://discord.com/developers/applications) và đăng nhập tài khoản Discord của bạn.
2. Nhấn **New Application**, đặt tên **`TOCVoice`** rồi bấm **Create**.
3. Vào mục **Bot** ở thanh bên trái -> nhấn **Reset Token** -> bấm **Copy** để sao chép **Bot Token**.
   *(Không cần bật Privileged Gateway Intents vì TOCVoice dùng Slash Command `/s`.)*

---

## Bước 2: Cài đặt & chạy Bot

### Cách 1: Chạy bằng Python (trực tiếp)

Yêu cầu: **Python 3.10+** và **FFmpeg** (có trong `PATH`).

```bash
git clone https://github.com/phuongau07-vni/TOCVoice.git
cd TOCVoice

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Mở file .env và dán Bot Token vào dòng DISCORD_TOKEN=...
```

Kiểm tra token và lấy **link mời TOCVoice vào server**:

```bash
python scripts/setup_bot.py
```

Chạy bot:

```bash
python bot.py
```

### Cách 2: Chạy bằng Docker

```bash
cp .env.example .env
# Dán DISCORD_TOKEN vào .env
docker compose up -d --build
```

### Cách 3: Treo 24/7 trên VPS Linux Free (Ubuntu/Debian — 1 lệnh tự động)

Phù hợp cho **Oracle Cloud Always Free**, **Google Cloud `e2-micro`**, hoặc bất kỳ VPS Ubuntu/Debian nào (chạy bằng `systemd`, tốn ~50MB RAM, tự động bật lại khi reboot):

```bash
curl -fsSL https://raw.githubusercontent.com/phuongau07-vni/TOCVoice/main/scripts/install_vps.sh -o install_vps.sh
sudo bash install_vps.sh
```

Script sẽ tự cài Python, FFmpeg, Opus, hỏi nhập `DISCORD_TOKEN` (ẩn ký tự) và bật dịch vụ `tocvoice` chạy nền 24/7. Xem log bằng:

```bash
sudo journalctl -u tocvoice -f
```

---

## Bước 3: Thêm TOCVoice vào máy chủ Discord

Khi chạy `python scripts/setup_bot.py` hoặc `python bot.py`, bot sẽ tự động in ra đường link mời OAuth2 có sẵn quyền **Connect**, **Speak**, **View Channel**, **Send Messages**, và **Slash Commands**:

```text
https://discord.com/oauth2/authorize?client_id=<APPLICATION_ID>&permissions=3148800&scope=bot%20applications.commands
```

Bạn chỉ cần mở link đó trên trình duyệt, chọn máy chủ Discord của mình (cần quyền *Manage Server*) và bấm **Authorize**.

---

## Chạy kiểm thử (Tests)

```bash
pytest -v
```
