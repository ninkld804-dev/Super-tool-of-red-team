# Super Tool of Red Team

เครื่องมือตัวเดียวสำหรับตรวจว่า **เกมของเราเอง** มีช่องโหว่ตรงไหน แล้วออกรายงาน
ที่คนหรือ AI อ่านต่อได้ — เป้าหมายคือหาจุดอ่อนเพื่ออุด ไม่ใช่สร้างวิธีโกง

> ใช้กับระบบที่คุณเป็นเจ้าของหรือได้รับอนุญาตให้ทดสอบเท่านั้น
> (authorized testing only) — ใช้ภายในทีม ยังไม่เปิดสาธารณะ

## หลักการออกแบบ
- **ปลอดภัยไว้ก่อน:** ค่าเริ่มต้นคือ dry-run ไม่ส่งอะไรจนกว่าจะสั่ง `--live`
  ส่งได้เฉพาะ host ใน config มี rate limit และเพดานจำนวน request
- **ทำงานในเครื่องตัวเองได้ทั้งหมด:** Python ล้วน ไม่มี dependency ไม่ส่งข้อมูลออก
  รันคู่กับ AI แบบ local ได้ ข้อมูลเกมไม่ต้องออกจากเครื่อง
- **คำสั่งเดียว ได้ผลหลายด้าน:** ทุกด้านรวมอยู่ใน `findings.json` ไฟล์เดียว แยกตามหมวด
- **เพิ่มด้านใหม่ได้ง่าย:** เพิ่ม module ใหม่ ไม่ต้องแก้ของเดิม

## ทำอะไรได้
| ด้าน | ตรวจอะไร | สถานะ |
|---|---|---|
| server-validation | server ยอมรับค่าที่เป็นไปไม่ได้ไหม (ราคาติดลบ, จำนวนเกินจริง, ผิดชนิด) | ✅ |
| replay | ส่ง request เดิมซ้ำแล้วได้รางวัลซ้ำไหม | ✅ |
| static-apk | ใน APK ของเรามี secret / key / endpoint ฝังอยู่ไหม | ✅ (regex พื้นฐาน) |
| client-authority | server เชื่อค่าที่ client คำนวณเองไหม (คะแนน, ผลแมตช์) | ✅ |
| batch | ส่งแอ็กชันเป็นชุดเกินจริงหรือซ้ำ แล้ว server รับทั้งชุดไหม | ✅ |
| auth/IDOR | ดูหรือแก้ข้อมูลผู้เล่นคนอื่นได้ไหม | ✅ |
| transport | traffic เข้ารหัสไหม | ⏳ ภายหลัง |

## ไม่ทำอะไร
- ไม่สร้างตัวโกงที่ใช้งานได้ทันที (memory editor, aimbot, ESP, client ปลอมยิง packet โกง)
- ไม่ทำส่วนที่หลบหรือปิด anti-cheat
- ไม่สร้างเครื่องมือแบบนั้นขึ้นมาแล้วลบทิ้งทีหลัง
- ไม่ยิงใส่ host นอก config และไม่ยิงจน server ล่ม

**ผลจากข้อจำกัดนี้:** ช่องโหว่ฝั่ง server จับได้เทียบเท่าการใช้ตัวโกงจริง
ส่วน "การป้องกันฝั่ง client แข็งแค่ไหน" ใช้ Play Integrity API, บริการ app hardening
หรือจ้าง pentester แทน

## การแบ่งภาษา
| ส่วน | ภาษา |
|---|---|
| แกนกลาง (สั่งงาน + ออกรายงาน) | Python |
| check | scenario JSON (`scenarios/`) |
| สนามทดสอบ | Python (มีแล้ว), Node.js (แผน) |
| ส่วนที่ต้องเร็วมาก | Go/Rust เฉพาะเมื่อวัดแล้วเจอคอขวดจริง |

## ใช้งาน
```bash
# พิสูจน์ว่าเครื่องมือทำงาน โดยไม่แตะเกมจริง
python3 tests/test_selftest.py
python3 tests/test_range.py
python3 tests/test_scenarios.py

# เปิดสนามทดสอบ (server เกมจำลองที่ใส่ช่องโหว่ไว้)
python3 -m testrange.py_server --mode vulnerable --port 8099   # หรือ --mode fixed

# ชุดทดสอบแบบ oracle ตัดสิน pass/fail (ไม่ใส่ --live = ไม่ส่งจริง)
python3 -m redteam.scenarios scenarios/game_range.json --live

# ดูว่าจะส่งอะไร (ยังไม่ส่งจริง) / ยิงจริง
python3 -m redteam.cli config.example.json
python3 -m redteam.cli your_config.json --live
```

config: ดู `config.example.json` — กรอก endpoint, หน้าตา request และ field อ่อนไหว
(`tamper_fields`), ถ้ามี APK ใส่ `apk_path` ไม่ต้องให้โค้ด server

## สนามทดสอบ (`testrange/`)
server เกมจำลองแบบง่าย มีช่องโหว่ที่ตั้งใจใส่ไว้ สลับ `vulnerable` / `fixed` ได้:
ร้านค้าเชื่อราคาจาก client, รางวัลรายวันรับซ้ำได้, ผลแมตช์เชื่อ reward จาก client,
batch ไม่จำกัด, ดูโปรไฟล์คนอื่นได้ — เครื่องมือต้องรายงาน **ไม่ผ่าน** ในโหมด
`vulnerable` และ **ผ่าน** ในโหมด `fixed`

## ผลลัพธ์
- `redteam.cli` (tamper/replay/static): finding เป็น `severity: review` ให้คนหรือ AI ดูต่อ
- `redteam.scenarios`: ใช้ oracle (`expect` + `invariant` ยอดเงิน) ตัดสินเป็น `pass` / `fail`

## แผนถัดไป
1. ✅ สนามทดสอบ Python
2. ✅ ระบบ oracle + scenario JSON (43 เคส)
3. ✅ check: client-authority, batch, IDOR, race (ยิงพร้อมกัน)
4. สนามทดสอบ Node.js
5. วงจร AI: อ่านรายงาน → ถามว่าแก้ไหม → แก้ให้ (รันในเครื่องคุณ)
