# 맥도날드 키오스크 YOLO 학습 사용법

**사진 담당자는 1단계까지만, 검수 담당자는 2단계까지 진행합니다.** 학습과 결과 저장은 GitHub에서 자동으로 처리합니다. 이 비공개 저장소에 자료를 올리려면 팀 계정에 쓰기 권한이 있어야 합니다.

| `main`에 올라온 파일 | GitHub에서 일어나는 일 |
|---|---|
| 새 사진 (`photos/`) | v0.2 모델이 버튼 위치와 종류를 예측해 검수용 초안을 만듭니다. |
| 사람이 승인한 라벨 (`approved/`) | 학습용과 검증용 양쪽에 버튼이 표시된 승인 사진이 있으면 재학습합니다. |

## 1. 사진 담당자 — 촬영한 사진 올리기

1. GitHub Desktop에서 이 저장소의 `main`을 열고 **Fetch origin**을 누릅니다. **Pull origin**이 나타나면 눌러 최신 파일을 받습니다. 처음 참여하는 팀원은 **File → Clone repository**에서 `YoonBohm/kiosk-field-yolo`를 선택합니다.
2. **Repository → Show in Explorer**로 폴더를 엽니다. 아래 두 위치 중 하나에 촬영 폴더를 만들고 JPG, JPEG 또는 PNG 파일을 넣습니다.

   | 사진 용도 | 파일 위치 예시 |
   |---|---|
   | 모델에 가르칠 사진 | `photos/train/20261211-visit1/001.jpg` |
   | 상황별로 지정한 검증 사진 | `photos/val/20261211-visit1/20261211_152655.jpg` |

   이번 방문은 촬영 순서상 13개 상황으로 나누어 각 상황에서 한 장을 val에 고정하고 나머지를 train에 두었습니다. 빈 장바구니와 상품을 담은 뒤의 버거 목록은 별도 상황입니다. 결제 진행 화면은 한 장뿐이어서 검증에만 씁니다. 같은 기기·방문의 다른 사진끼리 비교하는 시험이며, 다른 방문에서의 성능은 별도 확인이 필요합니다.
3. GitHub Desktop에서 추가한 사진을 확인하고 변경 요약을 입력한 뒤 **Commit to main → Push origin**을 누릅니다. 여기까지 하면 사진 담당자의 작업은 끝입니다.

## 2. 검수 담당자 — 버튼 박스 확인하고 승인하기

**새 Windows PC에서 처음 한 번** Python 3.12를 설치하고 저장소를 복제합니다. 저장소 폴더에서 PowerShell을 열고 다음 두 줄을 실행합니다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**검수할 때마다** 아래 순서로 진행합니다.

1. GitHub Desktop에서 최신 `main`을 받습니다. [사진 초안 생성 기록](https://github.com/YoonBohm/kiosk-field-yolo/actions/workflows/draft.yml)에서 해당 사진을 올린 실행을 열고, 성공한 실행 하단 **Artifacts → label-proposals**를 내려받습니다.
2. 저장소 폴더에 `drafts` 폴더를 만들고 ZIP **내용물**을 그 안에 풉니다. `drafts/summary.json`이 보이면 올바른 위치입니다.
3. 저장소의 **`start-review.cmd`**를 두 번 클릭합니다. 클래스 선택 후 **드래그**하면 박스가 생기고, 박스 안을 **우클릭**하면 지워집니다. **Z**는 확대·복귀입니다.
4. 해당 사진에서 대상 버튼을 모두 확인했으면 **승인 저장**을 누릅니다. 기준이 애매하면 **다음**으로 건너뜁니다. 대상을 모두 확인했고 버튼이 하나도 없는 사진만 빈 박스로 승인합니다.
5. GitHub Desktop에서 생성된 `approved/` 파일을 확인하고 **Commit to main → Push origin**을 누릅니다. 기존 보류 건을 승인해 `provisional/` 파일이 삭제된 경우 그 변경도 함께 올립니다.

## 3. 학습 결과 확인하기

[자동 학습 기록](https://github.com/YoonBohm/kiosk-field-yolo/actions/workflows/train.yml)에서 이번 실행을 엽니다.

- **모델이 생성된 경우** — 실행 하단 **Artifacts → field-model-candidate**를 내려받습니다. `best.pt`가 새 후보 모델이고, `comparison.json`에서 같은 검증 사진에 대한 기존 모델과 새 모델의 성능을 비교할 수 있습니다. 휴대폰에 넣을 TFLite 변환과 앱 배포는 이후 단계입니다.
- **실행은 성공했는데 모델이 없는 경우** — 실행의 **train → Run python field.py train** 로그를 확인합니다. `Waiting for reviewed train and val photos`가 보이면 학습용 또는 검증용 승인 자료가 부족한 상태입니다. 부족한 쪽의 사진과 라벨을 승인해 올리면 다시 실행됩니다.

<details>
<summary>검수할 때 참고할 8개 클래스</summary>

| 클래스 | 박스를 그릴 대상 |
|---|---|
| `btn_order` | 주문을 시작하는 버튼 |
| `btn_dinein` / `btn_takeout` | 각각 매장 식사 / 포장 버튼 |
| `menu_item` | 메뉴 목록의 상품 카드 전체. 사진·이름·가격을 포함해 카드마다 한 박스를 그립니다. |
| `btn_plus` / `btn_minus` | 각각 수량 증가 / 감소 버튼 |
| `btn_add` | 장바구니에 담기 버튼 |
| `btn_pay` | 결제하기 버튼 |

광고 속 음식 사진과 교육용 뒤로·처음으로 버튼은 제외합니다. 화면이 잘려도 버튼 종류가 분명하면 보이는 부분까지 표시합니다. 분류 기준을 논의 중인 화면은 승인하지 않고 건너뜁니다. 팀 기준 확인 대기 상태로 보관된 박스는 검수 도구를 다시 열면 표시됩니다. 클래스 번호 순서는 [모델 클래스 목록](baseline/classes.txt)을 따릅니다.

</details>
