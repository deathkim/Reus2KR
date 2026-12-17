# Reus2KR 개발 안내

이 저장소는 게임 폴더(`Reus 2.exe`가 있는 폴더) **안**에 두고 작업하는 것을 전제로 합니다. 스크립트가 위로 올라가며 게임 폴더를 찾고, 다른 위치에 두었다면 `-GameDir`(또는 `--game`)으로 지정하세요. .NET SDK와 Python 3이 필요합니다.

## 구성

| 경로 | 내용 |
| --- | --- |
| `README.md` | 사용자용 안내. 설치 프로그램의 **안내** 버튼과 설치 폴더(`BepInEx\plugins\Reus2KR\README.md`)에도 같은 문서가 들어갑니다. |
| `docs/images/` | README 스크린샷 |
| `src/` | 플러그인 소스. 번역 로딩, 조사 처리, 미번역 보충, 원본 버그 보정, 글꼴·글자 크기, ESC로 번역 즉시 반영 |
| `tests/` | 번역 파일 읽기·플레이스홀더·플러그인 동작 검사 프로젝트 |
| `translation/ko_current.csv` | 번역 본문(`KEY` + U+001D + 번역값, 여러 줄 레코드). 게임의 `BepInEx/plugins/Reus2KR/ko.csv`와 같은 파일 |
| `translation/plugin-embedded.md` | 플러그인에 내장된 번역 목록 |
| `tools/ko-tools/`, `ko-tool.bat` | 번역을 JSONL로 내보내고 가져오는 작업 도구와 실행 배치 |
| `installer/` | 설치 프로그램 소스(`Installer.cs`), exe 빌드(`build.py`), 설치·제거 테스트(`test_installer.py`) |

게임 데이터와 실행 파일, 설치 프로그램(exe·zip)은 저장소에 포함하지 않고 [Releases](../../releases)로만 배포합니다.

## 플러그인 빌드

```powershell
pwsh src/build.ps1                          # 또는 -GameDir "C:\Games\Reus 2"
```

결과는 `build/bin/Release/netstandard2.1/Reus2KR.dll`입니다. 게임에 반영하려면 이 DLL을 `BepInEx/plugins/Reus2KR/`에 복사하세요(게임을 끈 상태에서). 번역만 고쳤다면 빌드는 필요 없습니다.

`src/PrewarmExtra.cs`는 빌드할 때 소스의 한글 글자를 모아 자동으로 만들어집니다. 직접 고치지 마세요.

## 번역 작업

`ko-tool.bat`의 메뉴로 `ko.csv`의 읽기 쉬운 작업 사본(`translation/ko-work.jsonl`)을 만들고 고친 내용을 다시 `ko.csv`·`translation/ko_current.csv`에 반영합니다. 번역 파일 형식(`KEY` + U+001D + 번역값, 여러 줄 레코드)은 줄 단위로 저장하면 깨지므로 반드시 이 도구나 레코드 단위 편집을 쓰세요. 게임에서는 설정을 열었다 닫으면(ESC) 바뀐 `ko.csv`가 다시 읽힙니다.

```powershell
dotnet run --project tests/Reus2KRLoaderSmokeTests.csproj -c Release -- --smoke-current "<게임 폴더>\BepInEx\plugins\Reus2KR\ko.csv"
```

## 설치 프로그램 빌드

```powershell
python installer/build.py --zip
python installer/test_installer.py
```

게임 폴더의 `BepInEx` 파일과 `BepInEx/plugins/Reus2KR`(DLL, `ko.csv`, 글꼴)를 읽어 `_release/v버전/`에 `Reus2KR_Setup.exe`와 zip을 만듭니다. 버전은 `installer/build.py`의 `VERSION`이며, README를 고친 뒤에는 다시 빌드해야 exe 안의 안내가 갱신됩니다. 설치 방식은 BepInEx 플러그인 하나뿐이며 원본 게임 파일은 수정하지 않습니다.
