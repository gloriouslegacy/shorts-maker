<p align="right">
  <a href="README.md"><img alt="한국어" src="https://img.shields.io/badge/%ED%95%9C%EA%B5%AD%EC%96%B4-2ea44f?style=for-the-badge"></a>
  <a href="README.en.md"><img alt="English" src="https://img.shields.io/badge/English-8b949e?style=for-the-badge"></a>
</p>

# shorts-maker

찍어둔 영상을 인스타 릴스·유튜브 쇼츠·틱톡에 바로 올릴 수 있는 9:16 세로 영상으로 만들어 주는 [Claude](https://claude.ai) 스킬이에요. 도구는 전부 무료이고, 영상은 내 컴퓨터 밖으로 나가지 않아요.

**사용 가이드 (설치부터 업로드까지, 프롬프트 예시 포함): https://gloriouslegacy.github.io/shorts-maker/**

## 할 수 있는 일

> **영상만 넣고 “알아서 쇼츠로 만들어줘”** 한마디면, 중간에 묻지 않고 구간·화면 배치·제목·배경음악까지 정해서 끝까지 만들어요. 새로 넣은 영상 여러 개도 한 번에 처리해요.

- **주변 소음 제거**: 에어컨, 바람, 키보드 소리를 지우고 음량을 맞춰요 (RNNoise, 필요하면 DeepFilterNet). 배경에 깔린 음악은 Demucs로 분리해요.
- **자동 자막**: Whisper로 받아쓰고, 말하는 단어를 강조하는 큰 자막을 입혀요. 조용한 구간에서 지어낸 문장은 걸러내요.
- **세로 변환**: 원본 유지, 인물 크롭, 화면 녹화(위 제목·아래 자막), 흐린 배경 레이아웃 중에서 골라요. 옆으로 누운 영상도 바로 세워요.
- **구간 추천**: 긴 영상에서 15~45초짜리 후보를 골라 보여 주고, 사용자가 고른 것만 만들어요.
- **무료 배경음악**: 저작권 없는 음악을 그 자리에서 합성해요 (잔잔하게, 신나게, 로파이). 직접 받은 곡도 쓸 수 있고, 말할 때는 음악이 자동으로 작아져요.
- **결과물**: 1080×1920 30fps mp4, srt 자막, 캡션과 해시태그 텍스트.

## 설치

필요한 것: 맥, 윈도우 또는 리눅스 컴퓨터와 Claude 유료 플랜(Pro 이상). 운영체제별 자세한 순서는 [가이드](https://gloriouslegacy.github.io/shorts-maker/#setup)에 있어요.

```bash
# 맥·리눅스
git clone https://github.com/gloriouslegacy/shorts-maker.git ~/.claude/skills/shorts-maker
```

```powershell
# 윈도우 (PowerShell)
git clone https://github.com/gloriouslegacy/shorts-maker.git "$HOME\.claude\skills\shorts-maker"
```

설치한 다음 Claude Code에서 “쇼츠 메이커 쓸 준비가 됐는지 점검해줘”라고 하면, 빠진 도구(ffmpeg, Whisper)를 찾아서 설치까지 도와줘요.

| | 맥 | 윈도우 | 리눅스 |
|---|---|---|---|
| ffmpeg | `brew install ffmpeg-full` | `winget install Gyan.FFmpeg` | `apt install ffmpeg` |
| 받아쓰기 | mlx-whisper (M 칩), faster-whisper (인텔) | faster-whisper | faster-whisper |

Claude 데스크톱 앱에서는 **Code** 탭에서 영상 파일을 채팅 입력창으로 끌어다 놓으면 돼요. 일반 채팅에서는 내 컴퓨터의 도구를 쓸 수 없어요.

## Pro 플랜 사용량

소음 제거, 받아쓰기, 렌더링은 내 컴퓨터에서 돌아가서 Claude 사용량을 쓰지 않고, 대화에만 사용량이 들어요. 2026년 12월에 Opus로 재서 Pro 기준으로 환산하면, 자동 모드로 쇼츠 1개에 5시간 한도의 약 3.5%(5시간에 25개 정도)가 들어요. 영상 묶음마다 새 세션을 열고 한 번에 시키면 덜 들어요. 자세한 표는 [가이드](https://gloriouslegacy.github.io/shorts-maker/#usage)에 있어요.

## 구성

```
SKILL.md                작업 흐름 (Claude가 읽는 지시서)
scripts/shorts.py       check · add · prepare · render · bgm · preview · pending
scripts/bgm_synth.py    저작권 없는 배경음악 합성기 (표준 라이브러리만 사용)
references/             운영체제별 설치, 플랫폼 규격, 음악 라이선스, 문제 해결
assets/fonts/           Pretendard (SIL OFL 1.1)
assets/rnnoise/         RNNoise 소음 제거 모델
docs/index.html         사용 가이드 (GitHub Pages)
```

스크립트는 파이썬 표준 라이브러리만 써서 `uv run --no-project python scripts/shorts.py ...`나 `python3`로 바로 돌아가요.

## 라이선스

코드는 MIT. 같이 들어 있는 폰트(Pretendard)는 SIL Open Font License 1.1이고, RNNoise 모델은 원 저장소에 저작권 대상이 아니라고 적혀 있어요. 자세한 내용은 [LICENSE](LICENSE)를 보세요.
