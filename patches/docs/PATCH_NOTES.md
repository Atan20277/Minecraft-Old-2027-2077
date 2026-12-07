# Patch notes (A+B: 120FPS/120Hz + Distant Horizon + Prisma Ultra visuals)

เป้าหมายเวอร์ชัน: **MCPE 1.0.5.54 (com.mojang.minecraftpe, versionCode 871000554, armeabi-v7a)**

## สิ่งที่แพตช์อัตโนมัติ (scripts/apply_120fps_graphics_patch.py)

### A) เฟรมเรต / 120Hz
- **UI:** ปลดการซ่อนสไลเดอร์ `max_framerate` ในหน้า Video (แก้ `assets/resource_packs/vanilla/ui/settings_sections/general_section.json`, เอา `ignored: ($is_publish)` ออก)
- **Runtime 120Hz (best-effort, smali):** ฉีดโค้ดใน `MainActivity.onCreate` เพื่อ set `WindowManager.LayoutParams.preferredRefreshRate = 120f` (หุ้ม try/catch)
- **ข้อจำกัด:** เอนจิน v1.0.5 อาจมีตัว cap ฝั่ง native (`Options::getLimitFramerate`/`gfx_max_framerate`) — รอบนี้ยังไม่แพตช์ lib โดยตรงเพื่อกันเกมพัง

### B) Distant Horizon / กราฟิก
- **UI:** พยายามเปิด slider `particle_render_distance` ที่ถูกซ่อนบน Pocket Edition
- **Defaults (เมื่อมี options template ใน apk):**
  - `gfx_vsync:0`
  - `gfx_max_framerate:0`, `gfx_limit_framerate:0`
  - `gfx_fancygraphics:1`, `gfx_fancyskies:1`, `gfx_transparentleaves:1`, `gfx_animatetextures:1`
  - `gfx_renderdistance_new:256` (ดันค่าเริ่มต้นสูงมาก)
  - `gfx_particleviewdistance:1.0`, `gfx_gamma:1.0`, `gfx_field_of_view:1.0`

### C) "Prisma Ultra" visual (asset/shader tweak, ปลอดภัยกว่าแก้ native)
> หมายเหตุ: MCPE 1.0.5 (OpenGL ES2) **ไม่รองรับ RTX จริง** อยู่แล้ว สิ่งที่ทำได้คือปรับ shader/asset ให้ภาพดูสว่าง/ชัด/ไกลขึ้นแบบ "Prisma/Ultra look"
- แก้ `assets/resource_packs/vanilla/shaders/renderchunk.fragment`:
  - ลดความแรงหมอก (`fog * 0.25`) เพื่อให้เห็นไกลขึ้น (เอฟเฟกต์ Distant Horizon)
  - เพิ่มความสดสีแบบ subtle vibrance/saturation และปรับความสว่างเล็กน้อย ("Prisma Ultra")
  - ลดการ fade ใต้น้ำเล็กน้อย

## ความจริงเรื่อง "ระยะไม่จำกัด"
- ตัวเกม 1.0.5 มีเพดานจริงฝั่งเอนจิน/หน่วยความจำ/การเรนเดอร์ชังก์ (และ slider ผูกกับค่าที่ engine ยอมรับ) ดังนั้น "ไม่จำกัดจริง 100%" ต้องแพตช์ native + เสี่ยงแครชหนัก
- แนวทางรอบนี้คือ: ดันค่า default สูง + ลดหมอก + เปิด UI ที่ซ่อน เพื่อให้ได้ระยะที่ *มากที่สุดเท่าที่เครื่อง/เอนจินรับไหว*
- ถ้าต้องการดันเพดาน native จริง (เช่น ปลด max chunks) ต้องทำ reverse engineering เฉพาะจุดใน `libminecraftpe.so` บน runner แล้วทดสอบหลายรอบ

## ผลลัพธ์ที่คาดหวัง / วิธีทดสอบ
1. รัน workflow `Patch MCPE 1.0.5 (120FPS + Graphics)` แล้วโหลด artifact
2. ติดตั้งบนเครื่อง 32-bit, เปิดจอ 120Hz
3. เข้า Settings > Video ดูว่ามี slider max framerate และปรับ render distance ได้
4. วัด FPS ด้วย `adb shell dumpsys gfxinfo com.mojang.minecraftpe framestats`
5. ถ้าภาพไกลขึ้นแต่เครื่องหน่วง ให้ลด render distance ลง (ค่า 256 เป็นแค่ default ที่ดันไว้สูง)

## คำเตือน
- อาจแครช/กินแรมเมื่อ render distance สูงมาก
- รีโป public นี้มี APK ดั้งเดิมของเกม (ประเด็นลิขสิทธิ์) ควรใช้เพื่อทดสอบส่วนตัว
