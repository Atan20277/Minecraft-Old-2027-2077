#!/usr/bin/env python3
import argparse, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageEnhance, ImageStat

def run(cmd, cwd=None):
    print('+', ' '.join(cmd))
    subprocess.check_call(cmd, cwd=cwd)

def patch_general_section(path: Path):
    txt = path.read_text(encoding='utf-8', errors='ignore')
    orig = txt
    # Unhide max framerate slider on publish builds (PE release)
    txt = txt.replace(
        '"ignored": "($is_publish)",\n                "$option_label": "#max_framerate_slider_label",',
        '"$option_label": "#max_framerate_slider_label",')
    # Expose particle render distance on pocket/holographic by removing ignored lines for those blocks
    txt = re.sub(r'("option_slider_6@settings_common\.option_slider"\s*:\s*\{)\s*"ignored"\s*:\s*"\(\$pocket_edition or \$is_holographic\)"\s*,', r'\1', txt)
    txt = re.sub(r'("option_slider_7@settings_common\.option_slider"\s*:\s*\{)\s*"ignored"\s*:\s*"\(\$pocket_edition or not \$is_holographic\)"\s*,', r'\1', txt)
    if txt == orig:
        print('WARN: no UI changes applied to', path)
    else:
        path.write_text(txt, encoding='utf-8')
        print('patched', path)

def patch_options_txt_default(path: Path):
    if not path.exists():
        return False
    txt = path.read_text(encoding='utf-8', errors='ignore')
    orig = txt
    def set_kv(t, k, v):
        if re.search(rf'(?m)^{re.escape(k)}:.*$', t):
            return re.sub(rf'(?m)^{re.escape(k)}:.*$', f'{k}:{v}', t)
        else:
            return t + ('' if t.endswith('\n') else '\n') + f'{k}:{v}\n'
    for k,v in {
        'gfx_vsync': '0',
        'gfx_max_framerate': '0',
        'gfx_limit_framerate': '0',
        'gfx_fancygraphics': '1',
        'gfx_fancyskies': '1',
        'gfx_transparentleaves': '1',
        'gfx_animatetextures': '1',
        'gfx_renderdistance_new': '256',
        'gfx_particleviewdistance': '1.0',
        'gfx_field_of_view': '1.0',
        'gfx_gamma': '1.0',
        'gfx_viewbobbing': '1',
        'gfx_smoothlighting': '1',
        'gfx_gui_scale': '0',
    }.items():
        txt = set_kv(txt, k, v)
    if txt != orig:
        path.write_text(txt, encoding='utf-8')
        print('patched', path)
        return True
    return False

def inject_120hz_smali(smali_root: Path):
    # Best-effort: inject preferredRefreshRate=120 into MainActivity.onCreate
    candidates = list(smali_root.rglob('MainActivity.smali'))
    if not candidates:
        print('WARN: MainActivity.smali not found for 120Hz injection')
        return False
    path = candidates[0]
    txt = path.read_text(encoding='utf-8', errors='ignore')
    if 'preferredRefreshRate' in txt:
        print('INFO: 120Hz injection already present')
        return True
    m = re.search(r'(\.method\s+(?:protected|public)\s+onCreate\(Landroid/os/Bundle;\)V\s*\n\s*\.locals\s+)(\d+)', txt)
    if not m:
        print('WARN: could not locate onCreate for 120Hz injection')
        return False
    locals_count = int(m.group(2))
    needed = 3
    new_locals = max(locals_count, needed)
    super_pat = r'(invoke-super \{p0, p1\}, L[^\n;]+;->onCreate\(Landroid/os/Bundle;\)V)'
    sm = re.search(super_pat, txt)
    if not sm:
        print('WARN: could not find super.onCreate call')
        return False
    inject = r'''
    # --- injected: request 120Hz refresh rate (best-effort) ---
    :try_120hz
    invoke-virtual {p0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    move-result-object v0
    invoke-virtual {v0}, Landroid/view/Window;->getAttributes()Landroid/view/WindowManager$LayoutParams;
    move-result-object v1
    const/high16 v2, 0x42f00000    # 120.0f
    iput v2, v1, Landroid/view/WindowManager$LayoutParams;->preferredRefreshRate:F
    invoke-virtual {v0, v1}, Landroid/view/Window;->setAttributes(Landroid/view/WindowManager$LayoutParams;)V
    :try_end_120hz
    .catchall {:try_120hz .. :try_end_120hz} :catch_120hz
    goto :after_120hz
    :catch_120hz
    # ignore
    :after_120hz
    # --- end injected ---
'''
    new_txt = txt[:m.start(2)] + str(new_locals) + txt[m.end(2):]
    sm2 = re.search(super_pat, new_txt)
    new_txt = new_txt[:sm2.end(1)] + inject + new_txt[sm2.end(1):]
    path.write_text(new_txt, encoding='utf-8')
    print('patched 120Hz smali in', path)
    return True

def patch_prisma_ultra_shaders(apk_dir: Path):
    # "Prisma Ultra" + Distant Horizon visual tweaks (asset-only, no resource pack needed).
    frag = apk_dir / 'assets/resource_packs/vanilla/shaders/renderchunk.fragment'
    if frag.exists():
        txt = frag.read_text(encoding='utf-8', errors='ignore').replace('\r\n','\n')
        orig = txt

        old = """#ifdef FOG
\tdiffuse.rgb = mix( diffuse.rgb, fogColor.rgb, fogColor.a );
#endif"""
        new = """#ifdef FOG
\t// Distant Horizon: keep atmosphere but reveal far terrain
\tfloat dhFog = pow(clamp(fogColor.a, 0.0, 1.0), 1.35) * 0.22;
\t#ifdef NEAR_WATER
\t\tdhFog *= 0.65;
\t#endif
\tdiffuse.rgb = mix( diffuse.rgb, fogColor.rgb, dhFog );
#endif

\t// Prisma Ultra: cinematic color grade + depth pop (no resource pack)
\tvec3 pr_color = diffuse.rgb;
\tfloat pr_luma = dot(pr_color, vec3(0.299, 0.587, 0.114));
\t// vibrance/saturation
\tpr_color = mix(vec3(pr_luma), pr_color, 1.28);
\t// contrast curve around midtones
\tpr_color = (pr_color - 0.5) * 1.12 + 0.5;
\t// subtle warm highlights / cool shadows
\tfloat pr_shadow = smoothstep(0.45, 0.0, pr_luma);
\tfloat pr_high = smoothstep(0.45, 1.0, pr_luma);
\tpr_color += vec3(0.030, 0.015, -0.010) * pr_high;
\tpr_color += vec3(-0.010, 0.000, 0.020) * pr_shadow;
\t// slight exposure/gamma punch
\tpr_color = pow(clamp(pr_color * 1.06, 0.0, 1.0), vec3(0.96));
\tdiffuse.rgb = pr_color;"""
        if old in txt:
            txt = txt.replace(old, new)

        # Boost fake AO / shading contrast from vertex color (makes blocks pop)
        txt = txt.replace(
            "diffuse.rgb *= inColor.rgb;",
            """// Prisma Ultra: stronger block shading/AO depth
\tvec3 pr_shade = inColor.rgb;
\tpr_shade = mix(vec3(1.0), pr_shade, 1.18);
\tdiffuse.rgb *= clamp(pr_shade, 0.0, 1.35);"""
        )
        # Water clarity
        txt = txt.replace(
            """\t\tfloat alphaFadeOut = clamp(cameraDist, 0.0, 1.0);
\t\tdiffuse.a = mix(diffuse.a, 1.0, alphaFadeOut);""",
            """\t\tfloat alphaFadeOut = clamp(cameraDist, 0.0, 1.0);
\t\tdiffuse.a = mix(diffuse.a, 1.0, alphaFadeOut * 0.55);
\t\t// clearer, slightly tinted water
\t\tdiffuse.rgb = mix(diffuse.rgb, diffuse.rgb * vec3(0.90, 1.03, 1.10), 0.35);"""
        )
        # Slightly richer far season tint blend
        txt = txt.replace(
            "diffuse.rgb *= mix(vec3(1.0,1.0,1.0), texture2D( TEXTURE_2, uv).rgb*2.0, inColor.b);",
            "diffuse.rgb *= mix(vec3(1.0,1.0,1.0), texture2D( TEXTURE_2, uv).rgb*2.15, inColor.b);"
        )
        if txt != orig:
            frag.write_text(txt, encoding='utf-8')
            print('patched Prisma Ultra visuals in', frag)
        else:
            print('WARN: Prisma shader pattern not found')
    else:
        print('WARN: renderchunk.fragment not found')

    # Vertex shader: push fog farther (Distant Horizon feel)
    vert = apk_dir / 'assets/resource_packs/vanilla/shaders/renderchunk.vertex'
    if vert.exists():
        txt = vert.read_text(encoding='utf-8', errors='ignore').replace('\r\n','\n')
        orig = txt
        old = """#ifdef FOG
	#ifdef FANCY
		float cameraDepth = length(VIEW_POS - worldPos.xyz);
	#else
		float cameraDepth = pos.z;
	#endif
#endif"""
        new = """#ifdef FOG
	#ifdef FANCY
		float cameraDepth = length(VIEW_POS - worldPos.xyz);
	#else
		float cameraDepth = pos.z;
	#endif
	// Distant Horizon: extend effective depth so fog starts later
	cameraDepth *= 0.55;
#endif"""
        if old in txt:
            txt = txt.replace(old, new)
        # Make far chunk blending softer (if present)
        txt = txt.replace(
            "float len = clamp(length(-worldPos.xyz) / FAR_CHUNKS_DISTANCE, 0.0, 1.0);",
            "float len = clamp(length(-worldPos.xyz) / (FAR_CHUNKS_DISTANCE * 1.8), 0.0, 1.0);"
        )
        if txt != orig:
            vert.write_text(txt, encoding='utf-8')
            print('patched Distant Horizon fog in', vert)
        else:
            print('WARN: vertex fog pattern not found')

    # Sky: slightly richer sky tint by biasing mix toward CURRENT_COLOR less aggressively
    sky = apk_dir / 'assets/resource_packs/vanilla/shaders/sky.vertex'
    if sky.exists():
        txt = sky.read_text(encoding='utf-8', errors='ignore').replace('\r\n','\n')
        orig = txt
        txt = txt.replace(
            "color = mix( CURRENT_COLOR, FOG_COLOR, COLOR.r );",
            """// Prisma Ultra sky: richer sky with softer horizon haze
    vec4 skyCol = CURRENT_COLOR;
    skyCol.rgb *= vec3(1.05, 1.08, 1.18);
    color = mix( skyCol, FOG_COLOR, COLOR.r * 0.65 );"""
        )
        if txt != orig:
            sky.write_text(txt, encoding='utf-8')
            print('patched sky shader', sky)

def boost_image(path: Path, sat=1.35, con=1.10, bri=1.03):
    try:
        img = Image.open(path).convert('RGBA')
    except Exception as e:
        print('WARN: cannot open image', path, e)
        return False
    r,g,b,a = img.split()
    rgb = Image.merge('RGB', (r,g,b))
    rgb = ImageEnhance.Color(rgb).enhance(sat)
    rgb = ImageEnhance.Contrast(rgb).enhance(con)
    rgb = ImageEnhance.Brightness(rgb).enhance(bri)
    r2,g2,b2 = rgb.split()
    out = Image.merge('RGBA', (r2,g2,b2,a))
    out.save(path)
    print('boosted image', path)
    return True

def patch_textures(apk_dir: Path):
    # No user resource pack: we tweak built-in vanilla textures/colormaps.
    targets = [
        'assets/resource_packs/vanilla/textures/colormap/grass.png',
        'assets/resource_packs/vanilla/textures/colormap/foliage.png',
        'assets/resource_packs/vanilla/textures/colormap/swamp_grass.png',
        'assets/resource_packs/vanilla/textures/environment/sun.png',
        'assets/resource_packs/vanilla/textures/environment/moon_phases.png',
        'assets/resource_packs/vanilla/textures/blocks/water_still.png',
        'assets/resource_packs/vanilla/textures/blocks/water_flow.png',
    ]
    for rel in targets:
        p = apk_dir / rel
        if p.exists():
            # stronger for foliage/grass, gentler for water/sun
            if 'colormap' in rel:
                boost_image(p, sat=1.45, con=1.12, bri=1.04)
            elif 'water' in rel:
                boost_image(p, sat=1.15, con=1.05, bri=1.06)
            else:
                boost_image(p, sat=1.20, con=1.08, bri=1.03)

def patch_lib_render_distance(lib_path: Path):
    # Best-effort binary patch placeholder: risky to blind-patch without disasm.
    if not lib_path.exists():
        print('WARN: lib not found for render distance patch:', lib_path)
        return False
    print('INFO: native render-distance hard-cap patch skipped (needs targeted ARM disasm); using shader+defaults Distant Horizon workaround')
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apk', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--workdir', default='work')
    args = ap.parse_args()

    apk = Path(args.apk).resolve()
    out = Path(args.out).resolve()
    work = Path(args.workdir).resolve()
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    run(['apktool', 'd', '-f', '-o', str(work/'apk'), str(apk)])

    # Patch UI (video/settings)
    ui = work/'apk/assets/resource_packs/vanilla/ui/settings_sections/general_section.json'
    if ui.exists():
        patch_general_section(ui)
    else:
        print('WARN: missing', ui)

    # Patch bundled options templates if any
    patched_any = False
    for p in work.rglob('options.txt'):
        patched_any |= patch_options_txt_default(p)
    if not patched_any:
        print('INFO: no bundled options.txt found inside apk (normal for MCPE); runtime options can be set on device.')

    # 120Hz smali injection (best-effort)
    inject_120hz_smali(work/'apk')

    # Prisma Ultra / Distant Horizon visuals + color
    patch_prisma_ultra_shaders(work/'apk')
    patch_textures(work/'apk')

    # Native render distance (best-effort / logged)
    lib = work/'apk/lib/armeabi-v7a/libminecraftpe.so'
    patch_lib_render_distance(lib)

    # Rebuild
    unsigned = work/'unsigned.apk'
    run(['apktool', 'b', '-o', str(unsigned), str(work/'apk')])

    # zipalign if available
    aligned = work/'aligned.apk'
    zipalign = shutil.which('zipalign')
    if zipalign:
        run([zipalign, '-p', '-f', '4', str(unsigned), str(aligned)])
    else:
        shutil.copyfile(unsigned, aligned)
        print('WARN: zipalign not found, skipped')

    # sign (debug key)
    keystore = work/'debug.keystore'
    if not keystore.exists():
        run(['keytool','-genkeypair','-v','-keystore',str(keystore),'-storepass','android','-keypass','android','-alias','androiddebugkey','-keyalg','RSA','-keysize','2048','-validity','10000','-dname','CN=Android Debug,O=Android,C=US'])
    apksigner = shutil.which('apksigner')
    if not apksigner:
        print('ERROR: apksigner not found', file=sys.stderr)
        sys.exit(2)
    run([apksigner,'sign','--ks',str(keystore),'--ks-pass','pass:android','--key-pass','pass:android','--out',str(out),str(aligned)])
    print('OUTPUT:', out)

if __name__ == '__main__':
    main()
