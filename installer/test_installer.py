#!/usr/bin/env python3
"""설치기 통합 테스트: 가짜 Reus 2 폴더로 설치·제거·차단 동작을 실제 exe 로 검증한다."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def run(exe, *args):
    r = subprocess.run([exe] + list(args), capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def main():
    tmp = tempfile.mkdtemp(prefix='reus2kr_inst_')
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(('PASS ' if cond else 'FAIL ') + msg)
        ok = ok and bool(cond)

    try:
        game = os.path.join(tmp, 'Game').replace('\\', '/')
        readme = os.path.join(tmp, 'README.md')
        open(readme, 'w', encoding='utf-8').write(u'# 안내\n')
        files = {
            'Reus 2.exe': b'MZ-fake',
            'Reus 2_Data/Managed/Assembly-CSharp.dll': b'game-dll',
            'winhttp.dll': b'doorstop',
            'doorstop_config.ini': b'cfg',
            'BepInEx/core/BepInEx.dll': b'bepinex',
            'BepInEx/plugins/Reus2KR/Reus2KR.dll': b'plugin',
            'BepInEx/plugins/Reus2KR/ko.csv': u'한글'.encode('utf-8'),
            'BepInEx/plugins/Reus2KR/Font.ttf': b'font',
        }
        for rel, data in files.items():
            p = os.path.join(game, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'wb').write(data)
        # 설치 대상 게임 폴더(원본 상태): BepInEx 와 플러그인이 없는 폴더
        target = os.path.join(tmp, 'Target').replace('\\', '/')
        for rel in ('Reus 2.exe', 'Reus 2_Data/Managed/Assembly-CSharp.dll'):
            p = os.path.join(target, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copyfile(os.path.join(game, rel), p)

        cfg = build.reus2kr_config(game, readme)
        work = os.path.join(tmp, 'out', '_work')
        zipname = build.build_payload(cfg, game, work)
        exe = build.compile_installer(zipname, os.path.join(tmp, 'out', 'Test_Setup.exe'))
        print('built %s %.2f MB' % (exe, os.path.getsize(exe) / 1048576))

        def snapshot():
            s = {}
            for d, _, fs in os.walk(target):
                for f in fs:
                    p = os.path.join(d, f)
                    s[os.path.relpath(p, target)] = sha(p)
            return s

        before = snapshot()

        code, o = run(exe, '--info')
        check(code == 0 and 'Reus 2' in o, '--info 출력')

        code, o = run(exe, '--silent', '--game', target)
        check(code == 0, '설치 종료코드 0')
        check(os.path.exists(os.path.join(target, 'BepInEx', 'core', 'BepInEx.dll')), 'BepInEx 설치')
        check(open(os.path.join(target, 'BepInEx', 'plugins', 'Reus2KR', 'ko.csv'), encoding='utf-8').read() == u'한글', '플러그인 파일(한글) 설치')
        check(os.path.exists(os.path.join(target, 'BepInEx', 'plugins', 'Reus2KR', 'Font.ttf')), '글꼴 설치')
        check(open(os.path.join(target, 'BepInEx', 'plugins', 'Reus2KR', 'README.md'), encoding='utf-8').read() == u'# 안내\n', 'README.md 설치')
        code, o = run(exe, '--status', '--game', target)
        check(u'설치됨' in o, '상태 표시')
        code, o = run(exe, '--silent', '--game', target)
        check(code == 0, '재설치(기존 제거 후 재적용)')
        code, o = run(exe, '--silent', '--uninstall', '--game', target)
        check(code == 0 and snapshot() == before, '제거 후 게임 폴더 원상 복구(BepInEx 포함)')
        check(not os.path.exists(os.path.join(target, '.locpatch')), '설치 기록 폴더 제거')

        os.makedirs(os.path.join(target, 'BepInEx', 'plugins', 'Other'))
        open(os.path.join(target, 'BepInEx', 'plugins', 'Other', 'o.dll'), 'wb').write(b'x')
        run(exe, '--silent', '--game', target)
        run(exe, '--silent', '--uninstall', '--game', target)
        check(os.path.exists(os.path.join(target, 'BepInEx', 'core', 'BepInEx.dll')), '다른 플러그인이 있으면 BepInEx 유지')
        check(not os.path.exists(os.path.join(target, 'BepInEx', 'plugins', 'Reus2KR')), '우리 플러그인 폴더는 제거')

        dll = os.path.join(target, 'Reus 2_Data', 'Managed', 'Assembly-CSharp.dll')
        data = open(dll, 'rb').read()
        open(dll, 'wb').write(data + b'!')
        code, o = run(exe, '--silent', '--game', target)
        check(code == 0 and u'경고' in o, '게임 파일 해시가 다르면 경고 후 진행')
        run(exe, '--silent', '--uninstall', '--game', target)

        # Steam 라이브러리 자동 탐지: ProgramFiles(x86)\Steam 의 libraryfolders.vdf → 다른 라이브러리의
        # appmanifest(installdir) 를 따라간다. --status 는 읽기 전용이라 실제 게임 폴더를 건드리지 않는다.
        pf = os.path.join(tmp, 'pf')
        lib2 = os.path.join(tmp, 'SteamLib2')
        steam_game = os.path.join(lib2, 'steamapps', 'common', 'Reus 2 Alt')
        os.makedirs(os.path.join(pf, 'Steam', 'steamapps'), exist_ok=True)
        open(os.path.join(pf, 'Steam', 'steamapps', 'libraryfolders.vdf'), 'w', encoding='utf-8').write(
            '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n' % lib2.replace('\\', '\\\\'))
        os.makedirs(os.path.join(lib2, 'steamapps'), exist_ok=True)
        open(os.path.join(lib2, 'steamapps', 'appmanifest_1875060.acf'), 'w', encoding='utf-8').write(
            '"AppState"\n{\n\t"appid"\t\t"1875060"\n\t"installdir"\t\t"Reus 2 Alt"\n}\n')
        for rel in ('Reus 2.exe', 'Reus 2_Data/Managed/Assembly-CSharp.dll'):
            p = os.path.join(steam_game, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copyfile(os.path.join(game, rel), p)
        env = dict(os.environ)
        env['PROGRAMFILES(X86)'] = pf
        r = subprocess.run([exe, '--status'], capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=env)
        check(os.path.normcase(steam_game) in os.path.normcase(r.stdout.replace('/', '\\')) or
              'Reus 2 Alt' in r.stdout, 'Steam 다른 라이브러리의 게임 폴더를 appmanifest 로 자동 탐지')

        print('ALL PASS' if ok else 'SOME FAILED')
        return 0 if ok else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
