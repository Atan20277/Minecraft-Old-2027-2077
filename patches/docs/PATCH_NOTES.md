# Patch notes (A+B Ultra: 120FPS/120Hz + Distant Horizon + Prisma Ultra Visuals)

เป้าหมายเวอร์ชัน: **MCPE 1.0.5.54 (com.mojang.minecraftpe, versionCode 871000554, armeabi-v7a 32-bit)**

แพตช์นี้ทำแบบ **ไม่ต้องใช้ resource pack เพิ่มจากผู้ใช้** — แก้ assets/shader/UI ที่ฝังอยู่ใน APK เดิม แล้ว build APK ใหม่ให้

## สิ่งที่แพตช์ (scripts/apply_120fps_graphics_patch.py)

### A) เฟรมเรต / 120Hz
- ปลดการซ่อนสไลเดอร์ `max_framerate` ในหน้า Video (`settings_sections/general_section.json`)
- ฉีด smali ใน `MainActivity.onCreate` เพื่อขอ `preferredRefreshRate = 120f` (best-effort, มี try/catch)
- ตั้งค่า default: `gfx_vsync:0`, `gfx_max_framerate:0`, `gfx_limit_framerate:0`
- *ข้อจำกัด:* ถ้าเอนจินยัง cap ฝั่ง native ต้องแพตช์ `libminecraftpe.so` เพิ่ม (งานเสี่ยง ต้องทำเป็นเฟสแยก)

### B) Distant Horizon / กราฟิกสุด
- ดัน default render distance สูง (`gfx_renderdistance_new:256`) และเปิดค่า fancy graphics/skies/transparent leaves/animate textures
- เปิด slider `particle_render_distance` ที่ถูกซ่อนบน PE
- แก้ `renderchunk.vertex`: ดัน fog depth ให้เริ่มช้าลง (เห็นไกลขึ้น)
- แก้ `renderchunk.fragment`: ลดความแรงหมอก (fog โค้งนุ่ม + คูณ 0.22) เพื่อให้โล่งไกลแบบ Distant Horizon

### C) Prisma Ultra Visual (สวยแบบไม่ใช้ resource pack)
แก้ shader/texture ภายใน APK:
- `renderchunk.fragment`
  - เพิ่ม color grade (vibrance/saturation + contrast curve + warm highlights / cool shadows)
  - เพิ่มความชัดของ shading/AO จาก vertex color ให้บล็อกดูมีมิติ
  - น้ำใส/โทนสวยขึ้นเล็กน้อย
- `sky.vertex` ปรับสีท้องฟ้าให้สด/ลึกขึ้น และลด haze ขอบฟ้า
- ปรับ colormap/texture ในเกม (grass/foliage/swamp_grass/water/sun/moon) ให้สีสวยขึ้นด้วย Pillow (ฝังกลับเข้า APK)

## ข้อจำกัดความจริง
- **RTX / ray tracing จริง ทำไม่ได้** บน MCPE 1.0.5 (GLES2 engine เก่า) — อันนี้คือ visual enhancement แบบ cinematic/prisma
- **ระยะมองเห็น “ไม่จำกัดจริง 100%” ไม่การันตี** เพราะมีเพดานในเอนจิน+หน่วยความจำ; รอบนี้ใช้วิธีปลอดภัย (defaults + fog/shader) เพื่อให้เห็นไกลสุดเท่าที่เครื่องรับไหว
- ค่าที่สูงมากอาจทำให้เครื่องแรมต่ำแครช/กระตุก

## การใช้งาน
1. GitHub Actions -> รัน workflow `Patch MCPE 1.0.5 (120FPS + Graphics)`
2. ดาวน์โหลด artifact `patched-apk`
3. ติดตั้งบนเครื่องที่รองรับ `armeabi-v7a` (32-bit) และเปิดโหมดจอ 120Hz
4. ปรับ Render Distance ในเกมตามกำลังเครื่อง (ถ้าหน่วงให้ลดลง)

## ปรับต่อบนเครื่อง (ไม่ต้องมีแพ็ก)
แก้ `games/com.mojang/minecraftpe/options.txt`:
- `gfx_renderdistance_new` (แนะนำ 32/64/96/128/256 ตามเครื่อง)
- `gfx_max_framerate:0`
- `gfx_vsync:0`
