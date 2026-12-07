# Super Tool of Red Team

เครื่องมือทดสอบ **การตรวจสอบฝั่ง server** สำหรับ backend เกมของตัวเอง
ยิง request ที่ "เป็นไปไม่ได้" (เช่น ราคาติดลบ, จำนวนมหาศาล, ส่งซ้ำ) เข้า API
ของคุณเอง แล้วดูว่า server ปฏิเสธหรือเชื่อ ออกผลเป็น `findings.json` ให้ AI อ่านต่อ

> ใช้กับระบบที่คุณเป็นเจ้าของหรือได้รับอนุญาตให้ทดสอบเท่านั้น
> (authorized testing only) — ใช้ภายในทีม ยังไม่เปิดสาธารณะ

## ปลอดภัยโดยดีฟอลต์
- **dry-run เป็นค่าเริ่มต้น** ไม่สั่ง `--live` = ไม่ส่ง request จริงสักตัว แค่บอกว่าจะส่งอะไร
- ยิงได้เฉพาะ host ใน config เท่านั้น ถ้า path ชี้ไป host อื่นจะปฏิเสธ
- มี rate limit และเพดานจำนวน request กันยิงถล่ม server ตัวเอง
- stdlib ล้วน ไม่มี dependency ภายนอก = ระบบปิด ไม่มีการส่งข้อมูลออก

## ใช้งาน
```bash
# 1) พิสูจน์ว่าเครื่องมือทำงาน โดยไม่แตะเกมจริง (ยิงใส่ mock server พังๆ ในตัว)
python3 tests/test_selftest.py

# 2) ดูว่าจะส่งอะไรบ้าง โดยยังไม่ส่งจริง
python3 -m redteam.cli config.example.json

# 3) ยิงจริงกับ test server ของคุณ (เมื่อพร้อม)
python3 -m redteam.cli your_config.json --live
```

## config
ดู `config.example.json` — คุณกรอกแค่ว่า endpoint ไหนรับ request หน้าตาแบบไหน
และ field ไหนคือค่าที่อ่อนไหว (`tamper_fields` เช่น price, qty, damage)
**ไม่ต้องให้โค้ด server** ก็ทดสอบได้ (โหมด black-box)

## check ที่มีใน v1
- `tamper` — ใส่ค่าที่เป็นไปไม่ได้ลงใน field อ่อนไหว ดูว่า server รับไหม
- `replay` — ส่ง request เดิมซ้ำ ดูว่าได้ผลซ้ำไหม (ถ้าตั้ง `expect_idempotent`)

เพิ่ม check ใหม่ = เพิ่มฟังก์ชันใน `redteam/checks.py` แล้วลงทะเบียนใน `CHECKS`
เพิ่มโปรโตคอลใหม่ (WebSocket ฯลฯ) = เพิ่ม client class ที่มี `send()` แบบเดียวกัน

## ผลลัพธ์
finding ทุกตัวเป็น `severity: review` — คือ "น่าสงสัย ให้คนหรือ AI ดูต่อ"
ไม่ใช่ "เป็นบั๊กแน่นอน" เพราะเครื่องมือไม่รู้ logic เกมของคุณ
