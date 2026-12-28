# Privacy Policy — TOCVoice (Hoài My)

**Effective Date:** December 28, 2026  
**Repository:** https://github.com/phuongau07-vni/TOCVoice

---

## English

This Privacy Policy explains how the **TOCVoice** (also known as **Hoài My**) Discord bot ("the Bot") handles data.

### 1. Data Stored Persistently
To remember per-server preferences across restarts, the Bot stores only minimal **server-level configuration** in `data/guild_settings.json`:
- `guild_id` (Discord server ID)
- `voice_key` (default voice selection)
- `rate` (default speech speed)
- `auto_read_channel_id` (optional text channel ID configured via `/autoread`)
- `greet_enabled` (whether `/greet` announcements are turned on)

The Bot does **not** store personal user profiles, message histories, email addresses, passwords, or payment details.

### 2. Data Processed Transiently (In Memory)
- Text submitted via `/s` or posted in a server's configured `/autoread` text channel (when a user is in a voice channel) is sanitized in memory and sent to third-party text-to-speech providers (**Microsoft Edge Neural TTS** or **Google TTS**) solely to synthesize speech audio.
- Member display names, role names, and channel names are accessed transiently in memory to resolve Discord mentions and announce joins/leaves when `/greet` is enabled.
- Synthesized audio is kept temporarily in an **in-memory LRU cache (maximum 64 entries)** to reduce playback latency and is **not** written to disk or logged permanently.

### 3. No Voice Recording
The Bot joins voice channels **self-deafened** (`self_deaf=True`). It does **not** listen to, record, transcribe, or store any user's microphone audio.

### 4. Third-Party Services
To generate speech, sanitized text is transmitted to:
- Microsoft Edge Neural TTS (Microsoft)
- Google TTS (Google)

Use of those services is governed by their respective privacy policies. The Bot developer does not sell, rent, or share any data with advertisers or data brokers.

### 5. Data Retention & Removal
Server configuration remains stored only while needed for the Bot to operate in your server. Server administrators may:
- Disable auto-reading anytime with `/autoread` (Tắt) or disable greetings with `/greet` (Tắt).
- Remove the Bot from the server at any time.
- Request deletion of a server's stored configuration by opening an issue at https://github.com/phuongau07-vni/TOCVoice/issues.

### 6. Changes & Contact
This Privacy Policy may be updated as features evolve. For questions or data deletion requests, please open an issue at:  
https://github.com/phuongau07-vni/TOCVoice/issues

---

## Tiếng Việt

Chính sách Bảo mật này mô tả cách bot Discord **TOCVoice** (còn hiển thị là **Hoài My**) xử lý dữ liệu.

### 1. Dữ liệu được lưu trữ lâu dài
Để ghi nhớ cấu hình riêng cho từng máy chủ khi khởi động lại, Bot chỉ lưu **cấu hình tối thiểu ở cấp độ máy chủ** trong tệp `data/guild_settings.json`:
- `guild_id` (ID máy chủ Discord)
- `voice_key` (giọng đọc mặc định)
- `rate` (tốc độ đọc mặc định)
- `auto_read_channel_id` (ID kênh văn bản nếu bật `/autoread`)
- `greet_enabled` (trạng thái bật/tắt `/greet`)

Bot **không** lưu hồ sơ người dùng cá nhân, lịch sử tin nhắn, email, mật khẩu hay thông tin thanh toán.

### 2. Dữ liệu chỉ xử lý tạm thời (trong RAM)
- Văn bản gửi qua lệnh `/s` hoặc trong kênh `/autoread` (khi người gửi đang ở trong phòng thoại) được làm sạch trong bộ nhớ và gửi tới dịch vụ tạo giọng nói bên thứ ba (**Microsoft Edge Neural TTS** hoặc **Google TTS**) chỉ với mục đích tổng hợp âm thanh.
- Tên hiển thị của thành viên, vai trò và kênh được đọc tạm thời trong bộ nhớ để thay thế các tag `@mention` và đọc thông báo vào/rời phòng khi `/greet` đang bật.
- Âm thanh sau khi tạo được lưu tạm trong **bộ nhớ đệm LRU trên RAM (tối đa 64 mục)** nhằm giảm độ trễ và **không** ghi xuống ổ đĩa hay lưu thành lịch sử lâu dài.

### 3. Không ghi âm người dùng
Bot luôn tham gia kênh thoại ở chế độ **tự tắt nghe (`self_deaf=True`)**. Bot **không** nghe, **không** ghi âm, **không** chuyển giọng nói thành văn bản và **không** lưu âm thanh từ micro của bất kỳ người dùng nào.

### 4. Dịch vụ bên thứ ba
Để tạo giọng nói, văn bản đã làm sạch được gửi đến:
- Microsoft Edge Neural TTS (Microsoft)
- Google TTS (Google)

Việc xử lý của các nhà cung cấp này tuân theo chính sách bảo mật của từng đơn vị. Người phát triển Bot không bán, cho thuê hay chia sẻ dữ liệu cho mục đích quảng cáo.

### 5. Lưu giữ & xóa dữ liệu
Cấu hình máy chủ chỉ được giữ khi cần thiết để vận hành Bot trong máy chủ đó. Quản trị viên máy chủ có thể:
- Tắt tự đọc bất kỳ lúc nào bằng `/autoread` (Tắt) hoặc tắt lời chào bằng `/greet` (Tắt).
- Gỡ Bot khỏi máy chủ bất kỳ lúc nào.
- Yêu cầu xóa cấu hình của máy chủ bằng cách mở issue tại https://github.com/phuongau07-vni/TOCVoice/issues.

### 6. Cập nhật & liên hệ
Chính sách này có thể được điều chỉnh khi tính năng thay đổi. Mọi câu hỏi hoặc yêu cầu xóa dữ liệu, vui lòng liên hệ qua:  
https://github.com/phuongau07-vni/TOCVoice/issues
