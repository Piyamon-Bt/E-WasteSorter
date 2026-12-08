# เปิด demo ให้คนอื่นลองบน Vercel

Demo นี้ให้คนอื่นลองใช้ ReSpark ผ่านเว็บได้ **โดยไม่เสียเงินเลย**

| ส่วน | ใน demo |
|---|---|
| ตรวจความคมชัดของรูป (โมเดลที่เราเทรนเอง) | ✅ ทำงานจริง |
| ระดับความเสียหาย, เกรด A–D, คำแนะนำการซ่อม, แชตถามตอบ (ปุ่มตอบ) | ✅ ทำงานจริง |
| AI ตรวจความเสียหายจากรูป, ค้นราคา, ค้นร้านใกล้เคียง | 🧪 ผลตัวอย่าง (เหมือน mock mode) |
| Device Finder (หาเครื่องในรูป) และการอ่านข้อความที่พิมพ์เองในแชต | ❌ ไม่มี: โมเดลใหญ่เกินที่ Vercel รับได้ |

หน้าแรกของ demo มีกล่องอธิบายเรื่องนี้ให้ผู้ใช้เห็นชัดๆ

## ทำไมไม่เสียเงินแน่นอน

- `api/index.py` บังคับ `DEMO_MODE=true` ระบบจะอยู่ใน mock mode เสมอ และ**ไม่สนใจ API key** ต่อให้มีคนเผลอใส่ key ไว้ใน Vercel ก็ตาม
- `.vercelignore` กันไม่ให้ไฟล์ `.env` ถูกอัปโหลดขึ้นไป
- **อย่าใส่** `OPENAI_API_KEY` หรือ `GOOGLE_MAPS_API_KEY` ใน Vercel เพราะไม่จำเป็น

## ขั้นตอน deploy (ทำครั้งเดียว)

1. push โค้ดขึ้น GitHub ให้เรียบร้อยก่อน
2. ไปที่ https://vercel.com แล้วเลือก **Sign up / Log in with GitHub**
3. กด **Add New… → Project** แล้วเลือก repo `E-WasteSorter` → **Import**
4. หน้าตั้งค่า:
   - **Root Directory:** ปล่อยเป็นค่าเริ่มต้น (โฟลเดอร์บนสุดของ repo)
   - **Framework Preset:** Other (ไฟล์ `vercel.json` ตั้งค่าทุกอย่างไว้แล้ว)
   - **Environment Variables:** ไม่ต้องใส่อะไร
5. กด **Deploy** แล้วรอประมาณ 2–4 นาที
6. เปิดลิงก์ที่ได้ (เช่น `https://e-waste-sorter.vercel.app`) แล้วเช็กว่า:
   - แถบดำด้านบนขึ้นว่า "Demo — try it freely"
   - หน้าแรกมีกล่องสีส้ม "This is a demo to try the app"

ปกติ Vercel deploy จาก branch `main` ถ้างานยังอยู่ใน branch อื่น Vercel จะสร้างลิงก์ preview แยกให้ หรือจะ merge เข้า `main` ก่อนก็ได้

## ข้อจำกัดที่ควรรู้

- **รูปจะถูกย่อในเบราว์เซอร์ก่อนส่ง** ให้ด้านยาวไม่เกิน 1600 px เพราะ Vercel รับข้อมูลได้ไม่เกินประมาณ 4.5 MB ต่อครั้ง รูปจากมือถือ 6 รูปรวมประมาณ 12 MB จะเหลือราว 1.4 MB ผลตรวจความคมชัดยังเหมือนเดิม
- **ไฟล์ HEIC ใหญ่ๆ** ใน Chrome หรือ Android อาจอัปโหลดไม่ผ่าน ส่วน Safari ใช้ได้ หรือให้ผู้ใช้ส่งเป็น JPG แทน
- **ครั้งแรกที่มีคนเข้าอาจช้า 2–5 วินาที** เพราะเซิร์ฟเวอร์ต้องโหลดโมเดลก่อน

## ลองแบบ demo บนเครื่องตัวเอง

ใน Claude Code มีตัวเลือก `demo-backend` (port 8010) และ `demo-frontend` (port 5290) ใน `.claude/launch.json` หรือจะรันเองก็ได้:

```bash
FRONTEND_ORIGIN=http://localhost:5290 backend/.venv/bin/uvicorn api.index:app --port 8010
```

```bash
VITE_DEMO=true VITE_API_BASE_URL=http://localhost:8010 npm --prefix frontend run dev -- --port 5290
```

บนเครื่องตัวเอง Device Finder จะยังทำงาน เพราะไฟล์โมเดลอยู่ในเครื่อง แต่บน Vercel จะไม่มี
