# 기분최고조 YOLO 학습모델 공유 파이프라인



## 0. 기본적인 매커니즘

사진을 업로드하면 버튼을 찾아 라벨링을 해주고, 라벨링을 사람이 수동으로 검수하면 YOLO 모델이 자동으로 학습을 실행하는 파이프라인입니다.

학습용 사진은 실제로 학습이 이루어지는 사진으로 최대한 많은 데이터셋이 있으면 좋습니다.
검증용 사진은 학습을 완료한 모델이 스스로를 채점할 떄 쓰입니다.
즉 학습용 사진과 검증용 사진은 각각의 구도가 다 다를수록 학습의 품질이 올라갑니다.

start-review.cmd를 실행하면 검수 프로그램이 실행됩니다.
깃허브에 커밋된 학습용 사진과 검증용 사진을 인식하여 0.2v 모델로 임시 라벨링을 해놓고, 사람이 수동으로 검수합니다.
클래스를 지정하여 사진에 라벨링을 씌우고, AI가 잘못 인식한 라벨은 지워야합니다.
검수가 완료된 사진은 **승인 저장**해주시면, approve/에 정답 파일이 생기고, 학습용 사진과 검증용 사진 둘 다 정답 파일이 존재해야 학습이 시작됩니다.

photos/train의 학습용 사진은 approve/train의 정답 사진을 보고 학습합니다.
이후 검증할때는 photos/val에서 스스로 버튼을 찾고, approve/val의 정답과 비교해 신뢰도 수치를 작성합니다.
이 정답 파일들은 삭제되지 않고 다음 학습으로 마이그레이션되어 결과적으로 데이터셋이 늘어납니다.
**(그러나 photos/train 등의 원본을 삭제하면 해당 데이터셋은 학습이 중단됩니다. 원본 삭제 금지)**

결과적으로 사진이 푸쉬되고 사람이 수동으로 검수하여 푸쉬하면 자동으로 github에서 학습이 진행됩니다.
학습을 완료하면 스스로 채점을 진행하고, 학습 도중 가장 성적이 좋았던 시점의 모델을 best.pt로 저장합니다.
결과적으로 best.pt는 기존의 YOLO v0.2에서 모든 검증된 데이터셋들을 학습하고, 가장 성적이 좋은 최신 모델이 됩니다.

사진 업로드 시에는 다음 방식을 꼭 지켜주세요.



## 1. 학습용 사진 올리기

1. GitHub Desktop이 필요합니다. 해당 리포지토리를 로컬로 fetch하거나 pull합니다.
2. **Repository → Show in Explorer**로 폴더를 엽니다. photos/train에 폴더를 만들고 사진을 넣습니다.
3. GitHub Desktop에서 추가한 사진을 확인하고 push합니다.

## 2. 검증용 사진 올리기

1. 검증용 사진은 photos/val에 폴더를 만들고 사진을 넣습니다.
2. GitHub Desktop에서 추가한 사진을 확인하고 push합니다.

## 3. 수동으로 검수

1. GitHub Desktop에서 최신 `main`을 받습니다. [사진 초안 생성 기록](https://github.com/YoonBohm/kiosk-field-yolo/actions/workflows/draft.yml)에서 해당 사진을 올린 실행을 열고, 성공한 실행 하단 **Artifacts → label-proposals**를 내려받습니다.
2. 저장소 폴더에 `drafts` 폴더를 만들고 ZIP **내용물**을 그 안에 풉니다. `drafts/summary.json`이 보이면 올바른 위치입니다.
3. 저장소의 **`start-review.cmd`**를 두 번 클릭합니다. 클래스 선택 후 **드래그**하면 박스가 생기고, 박스 안을 **우클릭**하면 지워집니다. **Z**는 확대·복귀입니다.
4. 해당 사진에서 대상 버튼을 모두 확인했으면 **승인 저장**을 누릅니다. 기준이 애매하면 **다음**으로 건너뜁니다. 대상을 모두 확인했고 버튼이 하나도 없는 사진만 빈 박스로 승인합니다.
5. GitHub Desktop에서 생성된 `approved/` 파일을 확인하고 **Commit to main → Push origin**을 누릅니다. 기존 보류 건을 승인해 `provisional/` 파일이 삭제된 경우 그 변경도 함께 올립니다.

## 4. 학습 결과

[자동 학습 기록](https://github.com/YoonBohm/kiosk-field-yolo/actions/workflows/train.yml)에서 이번 실행을 엽니다.

- **모델이 생성된 경우** — 실행 하단 **Artifacts → field-model-candidate**를 내려받습니다. `best.pt`가 새 후보 모델이고, `comparison.json`에서 같은 검증 사진에 대한 기존 모델과 새 모델의 성능을 비교할 수 있습니다. 휴대폰에 넣을 TFLite 변환과 앱 배포는 이후 단계입니다.
- **실행은 성공했는데 모델이 없는 경우** — 실행의 **train → Run python field.py train** 로그를 확인합니다. `Waiting for reviewed train and independent val sessions`가 보이면 학습용 또는 검증용 승인 자료가 부족한 상태입니다. 부족한 쪽의 사진과 라벨을 승인해 올리면 다시 실행됩니다.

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


</details>
