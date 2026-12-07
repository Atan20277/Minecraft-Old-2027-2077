# Patch notes (A+B: 120FPS/120Hz + graphics)

เป้าหมายเวอร์ชัน: **MCPE 1.0.5.54 (com.mojang.minecraftpe, versionCode 871000554)**

## สิ่งที่แพตช์อัตโนมัติ (scripts/apply_120fps_graphics_patch.py)

### A) เฟรมเรต / 120Hz
- **UI:** พยายามปลดการซ่อนสไลเดอร์ `max_framerate` ในหน้า Video (ไฟล์ `assets/resource_packs/vanilla/ui/settings_sections/general_section.json`) โดยเอาเงื่อนไข `ignored: ($is_publish)` ออก
- **Runtime 120Hz (best-effort, smali):** ฉีดโค้ดใน `MainActivity.onCreate` เพื่อ set `WindowManager.LayoutParams.preferredRefreshRate = 120f` (หุ้ม try/catch) เพื่อให้เครื่อง 120Hz มีโอกาสรันที่ 120Hz
- **หมายเหตุ:** ใน lib ของ v1.0.5 มีสัญลักษณ์ `Options::getLimitFramerate` / `gfx_max_framerate` / `limitFramerate` อยู่ แต่ไม่ได้แพตช์ native binary โดยตรงในเวอร์ชันนี้ (เสี่ยงแตกง่าย) — ถ้าเครื่องยังล็อก 60fps ต้องทำแพตช์ native เพิ่มในเฟสถัดไป

### B) กราฟิก/การแสดงผล
- **UI:** พยายามเปิด slider ระยะอนุภาค (`particle_render_distance`) ที่ถูกซ่อนบน pocket edition
- **Defaults (ถ้ามี options template ใน apk):** ตั้งค่าแนะนำ
  - `gfx_vsync:0`
  - `gfx_max_framerate:0` (0 = ไม่จำกัด/ตามที่เกมรองรับ)
  - `gfx_limit_framerate:0` (กันบางบิลด์)
  - `gfx_fancygraphics:1`
  - `gfx_fancyskies:1`
  - `gfx_renderdistance_new:64` (ค่าเริ่มต้นที่ดันขึ้น; ปรับได้ในเกม)
  - `gfx_field_of_view:1.0`

## ข้อจำกัด/ความเสี่ยง
- APK นี้เป็น **ARMv7 (armeabi-v7a) 32-bit** เท่านั้น เครื่อง 64-bit only จะติดตั้งไม่ได้
- การบังคับ 120Hz ขึ้นกับหน้าจอ/ROM/การตั้งค่าเครื่อง และเอนจินเกมอาจยัง cap เอง
- ดัน render distance สูงเกินไปอาจแครช/กินแรม/โหลดช้า (โดยเฉพาะเครื่องแรมต่ำ)
- แนะนำติดตั้งแบบแยกแพ็กเกจถ้าจะแก้หลายรอบ (ต้องแก้ package name/signature strategy เอง)

## วิธีใช้งาน (แนะนำทำบน GitHub Actions)
1. ไปที่แท็บ Actions -> `Patch MCPE 1.0.5 (120FPS + Graphics)` -> Run workflow
2. ดาวน์โหลด artifact `patched-apk`
3. ติดตั้งบนเครื่องที่รองรับ 32-bit และตั้งหน้าจอเป็น 120Hz
4. วัดผลด้วย `adb shell dumpsys gfxinfo com.mojang.minecraftpe framestats` หรือ overlay FPS
