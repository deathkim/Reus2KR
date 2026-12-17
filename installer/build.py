#!/usr/bin/env python3
"""Reus 2 한국어화 설치 exe 빌더.

게임 폴더의 BepInEx 파일과 한글화 플러그인(Reus2KR.dll, ko.csv, 글꼴)을 payload.zip 으로 묶고,
Installer.cs 를 Windows 기본 .NET Framework csc 로 컴파일해 payload 를 리소스로 넣은 단일 exe 를 만든다.

사용: python build.py [--game <게임 폴더>] [--out <출력 폴더>] [--zip] [--keep-work]
  --game  빌드에 쓸 파일을 읽을 게임 폴더(기본: 이 저장소에서 위로 올라가며 'Reus 2.exe' 가 있는 폴더). 플러그인은 BepInEx/plugins/Reus2KR 에서 읽는다.
  --out   결과 폴더(기본: 저장소 루트 아래 _release/v<버전>)
  --zip   exe 와 README.md 를 묶은 배포 zip 도 만든다.
README.md 는 저장소 루트(../README.md)를 쓴다.
"""
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER_SRC = os.path.join(HERE, 'Installer.cs')
VERSION = '1.0.0'
EXE_NAME = 'Reus2KR_Setup.exe'
ZIP_NAME = 'Reus2KR_v%s.zip' % VERSION
GUIDE_ARC = 'docs/README.md'
README_INSTALLED = 'BepInEx/plugins/Reus2KR/README.md'

NOTICE = (
    '■ 이 한글화는 BepInEx 플러그인 방식입니다. 게임 원본 파일은 수정하지 않으며, [제거]로 원상 복구됩니다.\\n'
    '■ 검증한 게임 버전은 v1.12.2 입니다.\\n'
    '■ 설치 후 게임 설정의 언어 목록에서 \'한국어 (MOD)\'를 선택하세요.\\n'
    '■ 이 프로그램은 BepInEx(LGPL-2.1) 등 오픈소스를 포함합니다. 오픈소스 고지와 자세한 사용법은 README.md 에 있습니다.\\n\\n'
    '전체 안내 문서(README.md)를 메모장으로 열까요?'
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def reus2kr_config(game, readme):
    """설치기에 들어갈 설정. 경로는 모두 절대 경로(빌드 때 파일을 읽을 위치)다."""
    return {
        'id': 'reus2kr',
        'name': 'Reus 2 한국어화',
        'version': VERSION,
        'description': 'Reus 2 (v1.12.2) 한국어 번역. 게임 폴더를 고르고 설치를 누르면 됩니다.',
        'notice': NOTICE,
        'readme': readme,
        'game': {
            'exe': 'Reus 2.exe',
            'detectFiles': ['Reus 2.exe', 'Reus 2_Data/Managed/Assembly-CSharp.dll'],
            'searchPaths': ['C:\\GOG Games\\Reus 2',
                            'C:\\Program Files (x86)\\GOG Galaxy\\Games\\Reus 2'],
            'steamFolder': 'Reus 2',
            'steamAppId': '1875060',
            'gogId': '1136049934',
        },
        'verify': [{
            'file': 'Reus 2_Data/Managed/Assembly-CSharp.dll',
            'sha256': 'auto',
            'onMismatch': 'warn',
            'message': '검증한 게임 파일(v1.12.2)과 다릅니다. '
                       '게임 버전이 다르면 일부 문구가 맞지 않을 수 있습니다.',
        }],
        'bepinex': {
            'detect': 'BepInEx/core/BepInEx.dll',
            'files': [
                {'from': game + '/winhttp.dll', 'to': 'winhttp.dll'},
                {'from': game + '/doorstop_config.ini', 'to': 'doorstop_config.ini'},
                {'fromDir': game + '/BepInEx/core', 'toDir': 'BepInEx/core', 'include': ['*.dll']},
            ],
        },
        'files': [
            {'fromDir': game + '/BepInEx/plugins/Reus2KR', 'toDir': 'BepInEx/plugins/Reus2KR',
             'include': ['Reus2KR.dll', 'ko.csv', '*.ttf']},
            {'from': readme, 'to': README_INSTALLED},
        ],
    }


def expand(items):
    """파일 항목 → [(원본 절대경로, 설치 상대경로)]"""
    result = []
    for it in items or []:
        if 'fromDir' in it:
            root = it['fromDir']
            pats = it.get('include', ['*'])
            for dirpath, _dirs, files in os.walk(root):
                for fn in sorted(files):
                    if any(fnmatch.fnmatch(fn, p) for p in pats):
                        full = os.path.join(dirpath, fn)
                        rel = os.path.relpath(full, root).replace('\\', '/')
                        result.append((full, (it['toDir'].rstrip('/') + '/' + rel).lstrip('/')))
        else:
            result.append((it['from'], it['to'].replace('\\', '/')))
    return result


def build_payload(config, game, out_dir):
    manifest = {k: v for k, v in config.items() if k not in ('readme', 'bepinex', 'verify', 'files')}
    zipname = os.path.join(out_dir, 'payload.zip')
    os.makedirs(out_dir, exist_ok=True)
    stored = set()

    with zipfile.ZipFile(zipname, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:

        def add_files(group, items):
            out = []
            for src, dst in expand(items):
                if not os.path.isfile(src):
                    raise FileNotFoundError(src)
                arc = 'files/%s/%s' % (group, dst)
                if arc not in stored:
                    z.write(src, arc)
                    stored.add(arc)
                out.append({'src': arc, 'dst': dst, 'sha256': sha256_file(src)})
            return out

        bep = config['bepinex']
        manifest['bepinex'] = {'detect': bep['detect'], 'files': add_files('bepinex', bep['files'])}

        verify = []
        for v in config.get('verify', []):
            v = dict(v)
            if v.get('sha256') == 'auto':
                v['sha256'] = sha256_file(os.path.join(game, v['file']))
            verify.append(v)
        manifest['verify'] = verify

        manifest['files'] = add_files('mod', config['files'])

        z.write(config['readme'], GUIDE_ARC)
        manifest['guide'] = GUIDE_ARC

        z.writestr('package.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    return zipname


def find_csc():
    win = os.environ.get('WINDIR', r'C:\Windows')
    for sub in ('Framework64', 'Framework'):
        p = os.path.join(win, 'Microsoft.NET', sub, 'v4.0.30319', 'csc.exe')
        if os.path.isfile(p):
            return p
    raise FileNotFoundError('csc.exe (.NET Framework 4) 를 찾을 수 없습니다.')


def compile_installer(payload_zip, exe_path):
    csc = find_csc()
    os.makedirs(os.path.dirname(exe_path), exist_ok=True)
    refs = ['System.Windows.Forms.dll', 'System.Drawing.dll', 'System.IO.Compression.dll',
            'System.IO.Compression.FileSystem.dll', 'System.Web.Extensions.dll']
    cmd = [csc, '/nologo', '/target:winexe', '/optimize+', '/codepage:65001',
           '/out:' + exe_path, '/resource:%s,payload.zip' % payload_zip]
    cmd += ['/r:' + r for r in refs]
    cmd.append(INSTALLER_SRC)
    res = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if res.returncode != 0:
        sys.stderr.write(res.stdout + res.stderr)
        raise SystemExit('컴파일 실패')
    return exe_path


def find_readme():
    p = os.path.join(os.path.dirname(HERE), 'README.md')
    if not os.path.isfile(p):
        raise FileNotFoundError('README.md 를 찾을 수 없습니다: ' + p)
    return p


def find_game_dir():
    """이 저장소에서 위로 올라가며 Reus 2.exe 가 있는 폴더를 찾는다."""
    d = HERE
    while True:
        if os.path.isfile(os.path.join(d, 'Reus 2.exe')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            raise SystemExit('게임 폴더를 찾지 못했습니다. --game "<Reus 2.exe 가 있는 폴더>" 를 지정하세요.')
        d = parent


def main():
    args = sys.argv[1:]
    if '-h' in args or '--help' in args:
        print(__doc__)
        return 0
    game = args[args.index('--game') + 1] if '--game' in args else find_game_dir()
    game = game.replace('\\', '/').rstrip('/')
    out = os.path.join(os.path.dirname(HERE), '_release', 'v' + VERSION)
    if '--out' in args:
        out = args[args.index('--out') + 1]
    os.makedirs(out, exist_ok=True)
    readme = find_readme()

    work = os.path.join(out, '_work')
    zipname = build_payload(reus2kr_config(game, readme), game, work)
    print('payload: %s (%.1f MB)' % (zipname, os.path.getsize(zipname) / 1048576))
    exe = os.path.join(out, EXE_NAME)
    compile_installer(zipname, exe)
    print('installer: %s (%.1f MB)' % (exe, os.path.getsize(exe) / 1048576))
    if '--keep-work' not in args and os.path.isdir(work):
        shutil.rmtree(work, ignore_errors=True)
    if '--zip' in args:
        zpath = os.path.join(out, ZIP_NAME)
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(exe, EXE_NAME)
            z.write(readme, 'README.md')
        print('release zip: %s (%.1f MB)' % (zpath, os.path.getsize(zpath) / 1048576))
    return 0


if __name__ == '__main__':
    sys.exit(main())
