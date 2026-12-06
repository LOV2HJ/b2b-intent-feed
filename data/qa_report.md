# QA — 2026-12-06 수동 정밀도 검수 (수집분 29건 전수)

생성 시각: 2026-12-06T07:18Z · 7일 윈도우 · min_score=50
검수 방법: 발행된 29건 전부를 원문 제목·발췌·트리거 문구로 사람이 판정.

- **명확한 B2B 구매·도입 의도 (TP): 20건 (69%)**
- **애매/B2C·저가치 (검수 보류): 6건 (21%)** — 도구를 찾긴 하나 유료 B2B 수요로 보기 어려움
- **오탐 (FP): 3건 (10%)**
- **스팸/홍보글 발행분: 0건 (0%)**

| # | 점수 | 니치 | 판정 | 근거 |
|---|---|---|---|---|
| 1 | 82 | saas-ops | TP | 결제 게이트웨이 대안을 직접 요청, Stripe/Paddle 언급 |
| 2 | 69 | saas-ops | TP | "What alternatives to Stripe are startups using?" |
| 3 | 69 | saas-ops | TP | MS Project 대안, 간트 툴 탐색 |
| 4 | 68 | sales-marketing-crm | TP | 이메일 아웃리치 스택 구성 툴 비교 |
| 5 | 66 | sales-marketing-crm | TP | 멀티채널 재고/수익 동기화 툴 탐색 |
| 6 | 65 | devtools-infra | TP | 호스팅 스택 재검토, 팀 단위 의사결정 |
| 7 | 65 | saas-ops | FP | 로컬 AI 하드웨어 구매 상담 — 소프트웨어 아님 |
| 8 | 63 | saas-ops | TP | 런치 스택 유료 툴 지불 의향 질문 |
| 9 | 63 | sales-marketing-crm | TP | WordPress 침해 후 이전/재구축 결정 |
| 10 | 63 | sales-marketing-crm | TP | GA4/GSC → LLM 커넥터 탐색 |
| 11 | 63 | ai-automation | TP | 로우코드 빌더 플랫폼 선정 |
| 12 | 62 | ai-automation | TP | 웹사이트 빌더 선정 |
| 13 | 62 | saas-ops | 보류 | Notion 대안 — 무료/FOSS 지향 |
| 14 | 62 | sales-marketing-crm | TP | 에이전트 readiness 툴 탐색 |
| 15 | 61 | sales-marketing-crm | FP | 매출 증대 조언 요청 — 툴 구매 아님 |
| 16 | 59 | saas-ops | 보류 | AI SEO 유료 여부 질문 — 서비스 평가성 |
| 17 | 59 | ai-automation | TP | IDE 전환 검토, Cursor 언급 |
| 18 | 59 | saas-ops | TP | 사내 문서화 툴 탐색 |
| 19 | 58 | sales-marketing-crm | TP | HubSpot 소스 컨트롤 툴 탐색 |
| 20 | 57 | sales-marketing-crm | TP | LinkedIn 캠페인 지속 운용 툴 질문 |
| 21 | 56 | sales-marketing-crm | FP | 유료 광고 효과 경험 질문 — 구매 아님 |
| 22 | 56 | devtools-infra | TP | AWS 3rd-party 보안 리뷰 업체 탐색 |
| 23 | 54 | saas-ops | TP | 오퍼레터 이후 자동화(HRIS) 탐색 |
| 24 | 54 | devtools-infra | TP | 오픈소스 이커머스 시스템 선정 |
| 25 | 52 | saas-ops | TP | 임직원 기프트 플랫폼 비교 |
| 26 | 52 | saas-ops | 보류 | 브라우저 확장 추천 — B2B 아님 |
| 27 | 51 | ai-automation | 보류 | 자동화 툴 회고 질문 — 의견 수집 |
| 28 | 51 | saas-ops | 보류 | 노트 앱 추천 — 개인용 |
| 29 | 50 | saas-ops | 보류 | 프로젝트 관리 툴 탐색 — 일반적 |

## 다음 개선 후보

1. 하드웨어·서비스 구매(#7)를 소프트웨어 니치에서 제외하는 상품 카테고리 분류기.
2. "조언 요청(advice)" vs "툴 구매(tool purchase)" 구분 — #15, #21 유형.
3. B2C 신호(개인용 앱, 취미) 감점 규칙 — #26, #28.
