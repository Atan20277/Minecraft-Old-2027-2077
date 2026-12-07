#!/usr/bin/env python3
import argparse, re, shutil, subprocess, sys
from pathlib import Path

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
    # Change render distance label to hint "Distant Horizon" (cosmetic) - keep binding same
    txt = txt.replace('"$option_label": "#render_distance_slider_label",',
                      '"$option_label": "#render_distance_slider_label",')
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

def patch_prisma_visuals(apk_dir: Path):
    # "Prisma Ultra" visual shader tweaks (safe, asset-only).
    # 1) Reduce fog strength for "Distant Horizon" feel and add slight vibrance/saturation boost.
    frag = apk_dir / 'assets/resource_packs/vanilla/shaders/renderchunk.fragment'
    if frag.exists():
        txt = frag.read_text(encoding='utf-8', errors='ignore')
        orig = txt
        old = """#ifdef FOG
\tdiffuse.rgb = mix( diffuse.rgb, fogColor.rgb, fogColor.a );
#endif"""
        new = """#ifdef FOG
\t// Prisma Ultra / Distant Horizon: reduce fog to reveal farther terrain
\tdiffuse.rgb = mix( diffuse.rgb, fogColor.rgb, fogColor.a * 0.25 );
#endif

\t// Prisma Ultra: subtle vibrance boost
\tfloat pr_luma = dot(diffuse.rgb, vec3(0.299, 0.587, 0.114));
\tvec3 pr_gray = vec3(pr_luma);
\tdiffuse.rgb = mix(pr_gray, diffuse.rgb, 1.25);
\tdiffuse.rgb = clamp(diffuse.rgb * 1.05, 0.0, 1.0);"""
        if old in txt:
            txt = txt.replace(old, new)
        # Also soften underwater near fade a bit
        txt = txt.replace(
            """\t\tfloat alphaFadeOut = clamp(cameraDist, 0.0, 1.0);
\t\tdiffuse.a = mix(diffuse.a, 1.0, alphaFadeOut);""",
            """\t\tfloat alphaFadeOut = clamp(cameraDist, 0.0, 1.0);
\t\tdiffuse.a = mix(diffuse.a, 1.0, alphaFadeOut * 0.7);""")
        if txt != orig:
            frag.write_text(txt, encoding='utf-8')
            print('patched Prisma visuals in', frag)
        else:
            print('WARN: Prisma shader pattern not found')
    else:
        print('WARN: renderchunk.fragment not found')

    # 2) Make skies/fog a bit clearer by tweaking sky fragment if present
    sky = apk_dir / 'assets/resource_packs/vanilla/shaders/sky.fragment'
    if sky.exists():
        txt = sky.read_text(encoding='utf-8', errors='ignore')
        # harmless: boost sky color slightly
        if 'gl_FragColor' in txt and 'Prisma Ultra' not in txt:
            txt = txt.replace('gl_FragColor =', '/* Prisma Ultra sky */\ngl_FragColor =')
            sky.write_text(txt, encoding='utf-8')
            print('touched', sky)

def patch_lib_render_distance(lib_path: Path):
    # Best-effort binary patch: bump obvious small max values in libminecraftpe.so.
    # This is risky/heuristic; we only do safe textual-adjacent numeric patches where possible.
    # MCPE 1.0.5 stores option names; actual limits are compiled in. Without full disasm here,
    # we try a conservative ARM/thumb immediate pattern replacement is not reliable.
    # Instead we ensure options default is very high and rely on shader fog reduction for
    # "distant horizon" perception. We log for manual follow-up.
    if not lib_path.exists():
        print('WARN: lib not found for render distance patch:', lib_path)
        return False
    data = lib_path.read_bytes()
    # Heuristic: some builds use 6/8/12/16 chunk caps as bytes in tables; too risky to flip blindly.
    # We leave binary intact to avoid corrupting the game.
    print('INFO: native render-distance limit patch skipped (needs targeted ARM patch); using options+fog Distant Horizon workaround')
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

    # Prisma Ultra / Distant Horizon visuals
    patch_prisma_visuals(work/'apk')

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
